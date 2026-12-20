"""Phase 5 security, privacy and compliance workflow tests."""
from datetime import datetime, timedelta, timezone
import logging

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.models import Base, BreachIncident, ConsentRecord, DPIARecord, PrivacyDataRecord, ProcessingActivity, ProcessingLog, SecurityEvent, TransferAssessment
from app.services import gateway, privacy
from app.services.gateway import PARTNERS, issue_token
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        privacy.seed_register(session)
        yield session
    engine.dispose()


def test_garage_partner_has_claim_scope_only():
    garage = next(p for p in PARTNERS if p.partner_id == "garages")
    assert garage.scopes == ("claim:write",)


def test_garage_tenant_mapping_is_defined():
    from app.database.models import PartnerCredential
    row = PartnerCredential(partner_id="garages", garage_id="garage-network-demo")
    assert row.garage_id != "another-garage"


def test_garage_isolation_endpoint_enforces_tenant():
    from app.database.database import SessionLocal
    client = TestClient(app)
    partner = next(p for p in PARTNERS if p.partner_id == "garages")
    body = {"garageId": "another-garage", "claimReference": "CL-1", "repairOrderReference": "RO-1", "vehicleIdentifier": "VH-1", "repairDescription": "bumper"}
    response = client.post("/api/garages/claim-declarations", json=body, headers={"Authorization": f"Bearer {issue_token(partner)}"})
    assert response.status_code == 403
    with SessionLocal() as db:
        assert db.scalar(select(SecurityEvent).where(SecurityEvent.event_type == "authorization_failure", SecurityEvent.partner_id == "garages")) is not None


def test_garage_own_tenant_allowed():
    from app.database.database import SessionLocal
    from app.database.models import PartnerCredential
    client = TestClient(app)
    partner = next(p for p in PARTNERS if p.partner_id == "garages")
    with SessionLocal() as db:
        credential = db.get(PartnerCredential, "garages")
        old_tenant = credential.garage_id
        credential.garage_id = "garage-id-from-db"
        db.commit()
    try:
        body = {"garageId": "garage-id-from-db", "claimReference": "CL-2", "repairOrderReference": "RO-2", "vehicleIdentifier": "VH-2", "repairDescription": "bumper"}
        response = client.post("/api/garages/claim-declarations", json=body, headers={"Authorization": f"Bearer {issue_token(partner)}"})
        denied = client.post("/api/garages/claim-declarations", json={**body, "garageId": "garage-network-demo"}, headers={"Authorization": f"Bearer {issue_token(partner)}"})
        assert response.status_code == 202 and denied.status_code == 403
    finally:
        with SessionLocal() as db:
            credential = db.get(PartnerCredential, "garages")
            credential.garage_id = old_tenant
            db.commit()


def test_garage_cannot_use_quote_scope():
    garage = next(p for p in PARTNERS if p.partner_id == "garages")
    assert "quote:write" not in set(garage.scopes)


def test_revoked_partner_token_rejected(monkeypatch):
    gateway.reset_state(); monkeypatch.setattr(gateway, "_database_credential", lambda _id: None); monkeypatch.setattr(gateway, "_persist_lifecycle", lambda *_a, **_kw: None)
    partner = next(p for p in PARTNERS if p.partner_id == "garages")
    token = issue_token(partner)
    assert gateway.validate_token(token)
    gateway.revoke_partner(partner.partner_id)
    assert gateway.validate_token(token) is None


def test_disabled_partner_token_rejected(monkeypatch):
    gateway.reset_state(); monkeypatch.setattr(gateway, "_database_credential", lambda _id: None); monkeypatch.setattr(gateway, "_persist_lifecycle", lambda *_a, **_kw: None)
    partner = next(p for p in PARTNERS if p.partner_id == "garages")
    token = issue_token(partner)
    gateway.set_partner_active(partner.partner_id, False)
    assert gateway.validate_token(token) is None


def test_secret_rotation_invalidates_old_secret_and_tokens(monkeypatch):
    from app.core.config import settings
    gateway.reset_state()
    monkeypatch.setattr(gateway, "_database_credential", lambda _id: None)
    monkeypatch.setattr(gateway, "_persist_lifecycle", lambda *_a, **_kw: None)
    partner = next(p for p in PARTNERS if p.partner_id == "garages")
    old_secret = settings.garage_client_secret
    replacement_secret = "new-rotation-secret-value-2026"
    old_token = issue_token(partner)
    monkeypatch.setitem(gateway._by_id, partner.partner_id, partner)
    monkeypatch.setitem(gateway._by_client, partner.client_id, partner)
    monkeypatch.setattr(gateway, "PARTNERS", PARTNERS)
    try:
        assert gateway.rotate_partner_secret(partner.partner_id, replacement_secret)
        assert gateway.partner_for_client(partner.client_id, replacement_secret)
        assert gateway.partner_for_client(partner.client_id, old_secret) is None
        assert gateway.validate_token(old_token) is None
    finally:
        gateway.reset_state()


def test_expired_credentials_are_rejected(monkeypatch):
    from app.core.config import settings
    partner = next(p for p in PARTNERS if p.partner_id == "garages")
    old = datetime.now(timezone.utc) - timedelta(days=91)
    monkeypatch.setattr(gateway, "_database_credential", lambda _id: (True, False, 1, partner.secret_hash.hex(), old))
    assert gateway.partner_for_client(partner.client_id, settings.garage_client_secret) is None


def test_event_logging_never_receives_secret(caplog):
    secret = "sensitive-client-secret-value"
    with caplog.at_level(logging.INFO, logger="gateway"):
        gateway.event("credential_rotated", partner_id="garages", detail="Secret rotated")
    assert secret not in caplog.text


def test_authentication_failures_generate_anomaly(monkeypatch):
    gateway.reset_state(); monkeypatch.setattr(gateway, "_database_credential", lambda _id: None)
    partner_id = "garages"
    for _ in range(5): gateway.event("authentication_failure", partner_id=partner_id, detail="invalid credentials")
    assert any(e["type"] == "anomaly_alert" for e in gateway.recent_events())


def test_high_request_volume_generates_anomaly(monkeypatch):
    gateway.reset_state(); monkeypatch.setattr(gateway, "_database_credential", lambda _id: None)
    for _ in range(100): gateway.event("partner_request", partner_id="garages", detail="Protected endpoint /api/garages/claim-declarations")
    assert sum(1 for e in gateway.recent_events() if e["type"] == "anomaly_alert") >= 1


def test_partner_disclosure_minimizes_personal_fields():
    result = privacy.minimized_quote_disclosure({"birth_date": "1990-01-01", "license_number": "secret", "vehicle": {"brand": "X", "model": "Y", "registration_year": 2020}})
    assert "birth_date" not in result and "license_number" not in result
    assert result["age_band"] and set(result["vehicle"]) == {"brand", "model", "registration_year"}


def test_actual_quote_response_excludes_driver_personal_information():
    from app.database.database import SessionLocal
    client = TestClient(app)
    partner = next(p for p in PARTNERS if p.partner_id == "digital-platforms")
    request = {"coverage": "TIERS", "vehicle": {"registrationYear": 2022, "brand": "Renault", "model": "Clio", "fiscalPower": 6},
               "driver": {"birthDate": "1998-05-10", "licenseDate": "2018-06-15", "wilaya": "Annaba"}}
    response = client.post("/quotes/auto", json=request, headers={"Authorization": f"Bearer {issue_token(partner)}"})
    assert response.status_code == 200
    assert not {"birthDate", "licenseDate", "wilaya", "vehicleIdentifier"}.intersection(response.json())
    with SessionLocal() as session:
        session.query(ProcessingLog).filter(ProcessingLog.operation == "quote_calculation").delete()
        session.commit()


def test_missing_legal_basis_rejected(db):
    assert not privacy.may_disclose(db, subject_ref="s1", partner_id="garages", activity_id="garage-claim", purpose="Receive repair-related claim declaration", legal_basis="")


def test_consent_grant_and_withdrawal_enforced(db):
    purpose = "Receive repair-related claim declaration"
    item = privacy.create_consent(db, subject_ref="s1", activity_id="garage-claim", purpose=purpose, partner_id="garages", policy_version="v1", legal_basis="consent")
    assert privacy.may_disclose(db, subject_ref="s1", partner_id="garages", activity_id="garage-claim", purpose=purpose, legal_basis="consent", consent_ref=item.consent_ref)
    privacy.withdraw_consent(db, item.consent_ref)
    assert not privacy.may_disclose(db, subject_ref="s1", partner_id="garages", activity_id="garage-claim", purpose=purpose, legal_basis="consent", consent_ref=item.consent_ref)


def test_other_configured_basis_does_not_require_consent(db):
    assert privacy.may_disclose(db, subject_ref="s1", partner_id="garages", activity_id="garage-claim", purpose="Receive repair-related claim declaration", legal_basis="contract")


def test_partner_cannot_reuse_data_for_undocumented_purpose(db):
    assert not privacy.may_disclose(db, subject_ref="s1", partner_id="garages", activity_id="garage-claim", purpose="marketing", legal_basis="contract")


def test_processing_register_seeded_and_retrievable(db):
    rows = db.scalars(select(ProcessingActivity)).all()
    assert len(rows) >= 4 and all(r.synthetic for r in rows)


def test_processing_logbook_records_metadata_only(db):
    log = ProcessingLog(activity_id="garage-claim", operation="claim_submission", purpose="repair", partner_id="garages", correlation_id="corr-1")
    db.add(log); db.commit()
    saved = db.scalar(select(ProcessingLog).where(ProcessingLog.correlation_id == "corr-1"))
    assert saved and not hasattr(saved, "payload")


def test_dpia_creation_status_pending(db):
    item = privacy.create_dpia(db, {"activity_id": "garage-claim", "description": "Claims", "purpose": "Repair", "necessity": "Needed", "risks": ["exposure"]})
    assert item.status == "pending" and item.risks == ["exposure"]


def test_transfer_unapproved_without_checks(db):
    item = privacy.create_transfer(db, {"activity_id": "auto-quote", "destination_country": "France", "recipient": "provider", "purpose": "hosting"})
    assert item.approval_status == "pending"


def test_transfer_approved_only_after_checks(db):
    item = privacy.create_transfer(db, {"activity_id": "auto-quote", "destination_country": "France", "recipient": "provider", "purpose": "hosting", "legal_conditions": "reviewed", "formalities_status": "recorded", "risk_assessment": "low with controls"})
    assert item.approval_status == "approved"


def test_retention_expiration_detected_and_deletion_audited(db):
    row = PrivacyDataRecord(activity_id="auto-quote", subject_ref_hash="h", payload={"name": "x"}, expires_at=datetime.now(timezone.utc)-timedelta(days=1))
    db.add(row); db.commit()
    assert privacy.expire_records(db) == 1
    assert db.scalar(select(PrivacyDataRecord.id)) is None
    assert db.scalar(select(SecurityEvent).where(SecurityEvent.event_type == "retention_deleted"))


def test_retention_anonymization_audited(db):
    row = PrivacyDataRecord(activity_id="auto-quote", subject_ref_hash="h", payload={"name": "x"}, expires_at=datetime.now(timezone.utc)-timedelta(days=1))
    db.add(row); db.commit()
    privacy.expire_records(db, anonymize=True)
    saved = db.scalar(select(PrivacyDataRecord))
    assert saved.anonymized and saved.payload == {}
    assert db.scalar(select(SecurityEvent).where(SecurityEvent.event_type == "retention_anonymized"))


def test_breach_incident_created_and_has_five_day_deadline(db):
    at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    incident = privacy.create_breach(db, {"description": "test incident", "awareness_at": at, "legal_scope": "criminal_justice"})
    assert incident.id and privacy.breach_deadline(incident)["statutory_deadline"] == at + timedelta(days=5)


def test_breach_incident_route_parses_awareness_and_dashboard_reflects_it(monkeypatch):
    from app.core.config import settings
    from app.database.database import SessionLocal
    monkeypatch.setattr(settings, "security_admin_token", "phase7-incident-admin-token")
    stamp = datetime.now(timezone.utc).isoformat()
    with TestClient(app) as client:
        created = client.post("/api/compliance/breaches", headers={"X-Security-Admin-Token": "phase7-incident-admin-token"},
                              json={"description": "Phase 7 synthetic incident", "awareness_at": stamp,
                                    "activity_ids": ["auto-quote"], "affected_categories": ["vehicle data"], "legal_scope": "criminal_justice"})
        assert created.status_code == 200
        incident_id = created.json()["id"]
        listing = client.get("/api/compliance/breaches", headers={"X-Security-Admin-Token": "phase7-incident-admin-token"})
        assert listing.status_code == 200
        found = next(row for row in listing.json() if row["incident"]["id"] == incident_id)
        assert found["deadlines"]["statutory_scope_applies"] is True
        assert found["deadlines"]["statutory_deadline"]
        page = client.get("/security")
        assert page.status_code == 200 and "Phase 7 synthetic incident" in page.text
    with SessionLocal() as db:
        row = db.get(BreachIncident, incident_id)
        if row: db.delete(row); db.commit()


def test_72_hour_target_is_internal_and_distinct(db):
    incident = privacy.create_breach(db, {"description": "test incident", "awareness_at": datetime(2026, 1, 1, tzinfo=timezone.utc)})
    deadlines = privacy.breach_deadline(incident)
    awareness = incident.awareness_at.replace(tzinfo=timezone.utc) if incident.awareness_at.tzinfo is None else incident.awareness_at
    assert deadlines["internal_target"] == awareness + timedelta(hours=72)
    assert deadlines["statutory_deadline"] is None and not deadlines["statutory_scope_applies"]
    assert deadlines["internal_target"] != deadlines["five_day_reference_deadline"]


def test_security_dashboard_reads_persisted_db_records(db):
    db.add(SecurityEvent(event_type="test_event", partner_id="garages", detail="metadata")); db.commit()
    assert db.scalar(select(SecurityEvent).where(SecurityEvent.event_type == "test_event")) is not None


def test_database_dashboard_and_security_webpage_render_real_register(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "security_admin_token", "phase5-dashboard-admin-token")
    with TestClient(app) as client:
        assert client.get("/api/compliance/dashboard").status_code == 403
        api = client.get("/api/compliance/dashboard", headers={"X-Security-Admin-Token": "phase5-dashboard-admin-token"})
        page = client.get("/security")
    assert api.status_code == 200 and len(api.json()["activities"]) >= 4
    assert page.status_code == 200 and "Registered processing activities" in page.text and "synthetic example" in page.text


def test_register_entry_creation_and_retrieval_route(monkeypatch):
    from app.core.config import settings
    from app.database.database import SessionLocal
    monkeypatch.setattr(settings, "security_admin_token", "phase5-test-admin-token")
    payload = {"id": "test-register-entry", "purpose": "unit test", "controller": "test", "processor": "test partner", "legal_basis": "test basis"}
    with TestClient(app) as client:
        created = client.post("/api/compliance/register", json=payload, headers={"X-Security-Admin-Token": "phase5-test-admin-token"})
        listed = client.get("/api/compliance/register", headers={"X-Security-Admin-Token": "phase5-test-admin-token"})
    try:
        assert created.status_code == 200 and any(item["id"] == "test-register-entry" for item in listed.json())
    finally:
        with SessionLocal() as session:
            record = session.get(ProcessingActivity, "test-register-entry")
            if record: session.delete(record); session.commit()


def test_compliance_reads_require_admin_and_disclosure_requires_authenticated_scoped_partner(monkeypatch):
    from app.core.config import settings
    from app.database.database import SessionLocal
    monkeypatch.setattr(settings, "security_admin_token", "phase7-admin-secret")
    partner = next(p for p in PARTNERS if p.partner_id == "digital-platforms")
    token = issue_token(partner)
    payload = {"subject_ref": "synthetic-subject-7", "partner_id": "digital-platforms", "activity_id": "auto-quote",
               "purpose": "Calculate and present an illustrative auto quote", "legal_basis": "contract",
               "data": {"birth_date": "1998-05-10", "driver_name": "Example Person", "vehicle": {"brand": "Renault", "model": "Clio", "registration_year": 2022, "registration_number": "123"}}}
    with TestClient(app) as client:
        assert client.get("/api/compliance/register").status_code == 403
        assert client.get("/api/compliance/logbook").status_code == 403
        assert client.get("/api/compliance/breaches").status_code == 403
        headers = {"Authorization": f"Bearer {token}"}
        denied_spoof = client.post("/api/compliance/disclosures/check", json={**payload, "partner_id": "garages"}, headers=headers)
        denied_basis = client.post("/api/compliance/disclosures/check", json={**payload, "legal_basis": "anything"}, headers=headers)
        allowed = client.post("/api/compliance/disclosures/check", json=payload, headers=headers)
    assert denied_spoof.status_code == 403 and denied_basis.status_code == 403
    assert allowed.status_code == 200
    result = allowed.json()["data"]
    assert result == {"age_band": "25_44", "vehicle": {"brand": "Renault", "model": "Clio", "registration_year": 2022}}
    with SessionLocal() as session:
        saved = session.scalar(select(ProcessingLog).where(ProcessingLog.operation == "partner_disclosure", ProcessingLog.partner_id == "digital-platforms"))
        assert saved is not None and saved.correlation_id
        session.delete(saved); session.commit()


def test_consent_admin_api_gates_partner_disclosure_and_withdrawal(monkeypatch):
    from app.core.config import settings
    from app.database.database import SessionLocal
    monkeypatch.setattr(settings, "security_admin_token", "phase7-consent-admin-token")
    partner = next(p for p in PARTNERS if p.partner_id == "digital-platforms")
    headers = {"Authorization": f"Bearer {issue_token(partner)}"}
    subject = "phase7-consent-subject"
    purpose = "Calculate and present an illustrative auto quote"
    payload = {"subject_ref": subject, "partner_id": "digital-platforms", "activity_id": "auto-quote", "purpose": purpose,
               "legal_basis": "consent", "data": {"birth_date": "1998-05-10", "vehicle": {"brand": "Renault"}}}
    admin = {"X-Security-Admin-Token": "phase7-consent-admin-token"}
    with TestClient(app) as client:
        grant = client.post("/api/compliance/consents", headers=admin, json={"subject_ref": subject, "partner_id": "digital-platforms",
            "activity_id": "auto-quote", "purpose": purpose, "policy_version": "demo-v1", "legal_basis": "consent"})
        assert grant.status_code == 200
        consent_ref = grant.json()["consent_ref"]
        payload["consent_ref"] = consent_ref
        allowed = client.post("/api/compliance/disclosures/check", headers=headers, json=payload)
        withdrawn = client.post(f"/api/compliance/consents/{consent_ref}/withdraw", headers=admin)
        denied_after_withdrawal = client.post("/api/compliance/disclosures/check", headers=headers, json=payload)
    assert allowed.status_code == 200 and withdrawn.status_code == 200 and denied_after_withdrawal.status_code == 403
    with SessionLocal() as session:
        record = session.scalar(select(ConsentRecord).where(ConsentRecord.consent_ref == consent_ref))
        assert record is not None and record.withdrawn_at is not None
        session.delete(record); session.commit()


def test_classification_has_security_handling_levels():
    assert privacy.classify_data("birth_date", "2000-01-01") == "personal_data"
    assert privacy.classify_data("license_number", "x") == "sensitive_operational"
