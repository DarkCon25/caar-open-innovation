"""Persistence-backed privacy workflows used by the academic prototype."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import (BreachIncident, ConsentRecord, DPIARecord, PrivacyDataRecord,
                                 ProcessingActivity, ProcessingLog, SecurityEvent, TransferAssessment)
from app.core.config import settings


def hash_reference(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def classify_data(field: str, value: object) -> str:
    """Internal security handling label, not a statement of statutory data classes."""
    name = field.lower()
    if any(word in name for word in ("password", "secret", "token", "license", "claim", "medical")): return "sensitive_operational"
    if any(word in name for word in ("birth", "name", "email", "phone", "vehicle", "driver")): return "personal_data"
    return "internal"


def minimized_quote_disclosure(data: dict) -> dict:
    """Return an age band and only vehicle attributes needed to compare a quote."""
    birth = data.get("birth_date")
    age_band = None
    if birth:
        if isinstance(birth, str): birth = datetime.fromisoformat(birth).date()
        age = max(0, datetime.now(timezone.utc).date().year - birth.year)
        age_band = "under_25" if age < 25 else "25_44" if age < 45 else "45_plus"
    return {"age_band": age_band, "vehicle": {k: data["vehicle"][k] for k in ("brand", "model", "registration_year") if k in data.get("vehicle", {})}}


def seed_register(db: Session) -> None:
    """Add explicitly synthetic register examples once, for a useful live dashboard."""
    examples = [
        ("auto-quote", "Calculate and present an illustrative auto quote", "Ouedkniss / Bank partner", ["driver age/date", "vehicle details"], "quote calculation; configurable basis", 30),
        ("garage-claim", "Receive repair-related claim declaration", "Garage network", ["claim reference", "vehicle identifier", "repair description"], "claim handling; configurable basis", 90),
        ("telematics", "Receive authorized driving indicators", "Telematics provider", ["vehicle identifier", "driving indicators"], "telematics service; configurable basis", 30),
        ("damage-assessment", "Assess supplied vehicle damage images", "InsurTech provider", ["image references", "claim reference"], "damage assessment; configurable basis", 60),
        ("expert-report", "Receive technical automotive claim report", "Automotive expert network", ["claim reference", "technical findings", "repair estimate"], "claim assessment; configurable basis", 90),
    ]
    for aid, purpose, processor, categories, basis, retention in examples:
        if db.get(ProcessingActivity, aid) is None:
            db.add(ProcessingActivity(id=aid, purpose=purpose, controller="CAAR (academic scenario)", processor=processor,
                data_subject_categories=["customer or prospective policyholder"], data_categories=categories, recipients=[processor], retention_days=retention, legal_basis=basis,
                hosting_transfer="Algeria (simulation); transfer requires separate assessment",
                security_measures=["OAuth2 scope checks", "partner isolation", "metadata audit", "TLS deployment assumption"],
                status="synthetic demonstration", synthetic=True))
    db.commit()


def record_processing(activity_id: str, operation: str, purpose: str, partner_id: str | None, correlation_id: str | None,
                      outcome: str = "success") -> None:
    from app.database.database import SessionLocal
    with SessionLocal() as db:
        if db.get(ProcessingActivity, activity_id):
            db.add(ProcessingLog(activity_id=activity_id, operation=operation, purpose=purpose, partner_id=partner_id,
                                 correlation_id=correlation_id, outcome=outcome))
            db.commit()


def create_consent(db: Session, *, subject_ref: str, purpose: str, partner_id: str, policy_version: str,
                   legal_basis: str, activity_id: str) -> ConsentRecord:
    if not all(x.strip() for x in (subject_ref, purpose, partner_id, policy_version, legal_basis, activity_id)):
        raise ValueError("purpose, activity, partner, policy version, subject and legal basis are required")
    if not _authorized_purpose(db, activity_id, partner_id, purpose): raise ValueError("Partner or purpose is not authorized by the processing register")
    record = ConsentRecord(consent_ref=secrets.token_urlsafe(24), subject_ref_hash=hash_reference(subject_ref),
        purpose=purpose, activity_id=activity_id, partner_id=partner_id, policy_version=policy_version, legal_basis=legal_basis)
    db.add(record); db.commit(); db.refresh(record)
    return record


def withdraw_consent(db: Session, consent_ref: str) -> ConsentRecord | None:
    record = db.scalar(select(ConsentRecord).where(ConsentRecord.consent_ref == consent_ref))
    if record:
        record.withdrawn_at = datetime.now(timezone.utc); db.commit(); db.refresh(record)
    return record


def _authorized_purpose(db: Session, activity_id: str, partner_id: str, purpose: str) -> bool:
    activity = db.get(ProcessingActivity, activity_id)
    partner_activity = {"garages": "garage-claim", "digital-platforms": "auto-quote", "banks": "auto-quote",
                        "car-makers": "telematics", "insurtech-startups": "damage-assessment",
                        "automotive-experts": "expert-report"}
    return bool(activity and partner_activity.get(partner_id) == activity_id and purpose == activity.purpose)


def may_disclose(db: Session, *, subject_ref: str, partner_id: str, activity_id: str, purpose: str, legal_basis: str,
                 consent_ref: str | None = None) -> bool:
    # This validates the application's configured basis label and purpose binding;
    # it cannot determine whether that basis is legally applicable in reality.
    recognized_bases = {"consent", "contract", "legal_obligation", "vital_interests", "public_task", "legitimate_interests"}
    if legal_basis.strip().lower() not in recognized_bases or not _authorized_purpose(db, activity_id, partner_id, purpose): return False
    if legal_basis.lower() != "consent": return True  # Real-world applicability still requires controller/legal review.
    consent = db.scalar(select(ConsentRecord).where(ConsentRecord.consent_ref == consent_ref)) if consent_ref else None
    return bool(consent and consent.withdrawn_at is None and consent.subject_ref_hash == hash_reference(subject_ref)
                and consent.partner_id == partner_id and consent.activity_id == activity_id and consent.purpose == purpose and consent.legal_basis.lower() == "consent")


def create_dpia(db: Session, data: dict) -> DPIARecord:
    required = ("activity_id", "description", "purpose", "necessity")
    if any(not str(data.get(k, "")).strip() for k in required): raise ValueError("DPIA description, purpose, necessity and activity are required")
    record = DPIARecord(**{k: data[k] for k in required}, data_categories=data.get("data_categories", []), risks=data.get("risks", []),
        safeguards=data.get("safeguards", []), residual_risks=data.get("residual_risks", []), recommendations=data.get("recommendations", []),
        status=data.get("status", "pending"))
    db.add(record); db.commit(); db.refresh(record); return record


def create_transfer(db: Session, data: dict) -> TransferAssessment:
    required = ("activity_id", "destination_country", "recipient", "purpose")
    if any(not str(data.get(k, "")).strip() for k in required): raise ValueError("Transfer activity, destination, recipient and purpose are required")
    status = "approved" if data.get("legal_conditions") and data.get("formalities_status") == "recorded" and data.get("risk_assessment") else "pending"
    record = TransferAssessment(**{k: data[k] for k in required}, data_categories=data.get("data_categories", []),
        legal_conditions=data.get("legal_conditions", ""), formalities_status=data.get("formalities_status", "pending"),
        risk_assessment=data.get("risk_assessment", ""), approval_status=status)
    db.add(record); db.commit(); db.refresh(record); return record


def create_breach(db: Session, data: dict) -> BreachIncident:
    def parse_time(value, field):
        if value is None: return datetime.now(timezone.utc)
        if isinstance(value, str):
            try: value = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError as exc: raise ValueError(f"{field} must be an ISO-8601 timestamp") from exc
        if not isinstance(value, datetime): raise ValueError(f"{field} must be an ISO-8601 timestamp")
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    awareness = parse_time(data.get("awareness_at"), "awareness_at")
    detected = parse_time(data.get("detected_at"), "detected_at")
    processor_notified = data.get("processor_notified_at")
    if processor_notified is not None: processor_notified = parse_time(processor_notified, "processor_notified_at")
    record = BreachIncident(detected_at=detected, awareness_at=awareness,
        description=data["description"], affected_categories=data.get("affected_categories", []), activity_ids=data.get("activity_ids", []),
        containment=data.get("containment", ""), processor_notified_at=processor_notified, status=data.get("status", "open"))
    record.legal_scope = data.get("legal_scope", "general_insurance")
    if record.legal_scope not in {"general_insurance", "criminal_justice", "other"}:
        raise ValueError("legal_scope must be general_insurance, criminal_justice, or other")
    db.add(record); db.commit(); db.refresh(record); return record


def breach_deadline(incident: BreachIncident) -> dict:
    awareness = incident.awareness_at
    if awareness.tzinfo is None: awareness = awareness.replace(tzinfo=timezone.utc)
    five_day_reference = awareness + timedelta(days=5)
    applies = incident.legal_scope == "criminal_justice"
    statutory = five_day_reference if applies else None
    internal = awareness + timedelta(hours=settings.internal_breach_target_hours)
    now = datetime.now(timezone.utc)
    status = "notified" if incident.authority_notified_at else (
        "overdue" if now > statutory else "approaching" if (statutory-now).total_seconds() < 86400 else "within_deadline"
    ) if statutory else "applicability_review_required"
    internal_status = "notified" if incident.authority_notified_at else "overdue" if now > internal else "within_target"
    return {"statutory_deadline": statutory, "five_day_reference_deadline": five_day_reference,
            "statutory_scope_applies": applies, "legal_scope": incident.legal_scope,
            "internal_target": internal, "internal_status": internal_status, "status": status}


def expire_records(db: Session, now: datetime | None = None, anonymize: bool = False) -> int:
    now = now or datetime.now(timezone.utc)
    count = 0
    rows = db.scalars(select(PrivacyDataRecord).where(PrivacyDataRecord.expires_at <= now, PrivacyDataRecord.anonymized.is_(False))).all()
    for row in rows:
        if anonymize:
            row.subject_ref_hash = "anonymized"; row.payload = {}; row.anonymized = True
            action = "retention_anonymized"
        else:
            db.delete(row); action = "retention_deleted"
        db.add(SecurityEvent(event_type=action, partner_id=None, detail=f"privacy record {row.id}"))
        count += 1
    db.commit(); return count
