"""Database-backed compliance workflow endpoints for the academic prototype."""
import hmac
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Security
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database.database import get_db
from app.database.models import (BreachIncident, ConsentRecord, DPIARecord, ProcessingActivity,
                                 PartnerCredential, ProcessingLog, PrivacyDataRecord, SecurityEvent, TransferAssessment)
from app.services import privacy
from app.api.security import require_quote_partner
from app.services.gateway import event
from fastapi import Request

router = APIRouter(prefix="/api/compliance", tags=["security-and-compliance"])

def require_admin(x_security_admin_token: str | None = Header(default=None)):
    if not settings.security_admin_token or not x_security_admin_token or not hmac.compare_digest(settings.security_admin_token, x_security_admin_token):
        raise HTTPException(403, "Configure and provide the security administration token")

@router.get("/register", dependencies=[Depends(require_admin)])
def register(db: Session = Depends(get_db)):
    return db.scalars(select(ProcessingActivity).order_by(ProcessingActivity.id)).all()

@router.post("/register", dependencies=[Depends(require_admin)])
def add_register_entry(payload: dict, db: Session = Depends(get_db)):
    required = ("id", "purpose", "controller", "processor", "legal_basis")
    if any(not str(payload.get(key, "")).strip() for key in required):
        raise HTTPException(422, "id, purpose, controller, processor and legal_basis are required")
    if db.get(ProcessingActivity, payload["id"]): raise HTTPException(409, "Processing activity already exists")
    allowed = {"id", "purpose", "controller", "dpo_contact", "processor", "data_subject_categories", "data_categories", "recipients", "retention_days", "legal_basis", "hosting_transfer", "security_measures", "status", "synthetic"}
    record = ProcessingActivity(**{key: value for key, value in payload.items() if key in allowed})
    db.add(record); db.commit(); db.refresh(record)
    return record

@router.get("/logbook", dependencies=[Depends(require_admin)])
def logbook(db: Session = Depends(get_db)):
    return db.scalars(select(ProcessingLog).order_by(ProcessingLog.occurred_at.desc()).limit(200)).all()

@router.post("/consents", dependencies=[Depends(require_admin)])
def grant_consent(payload: dict, db: Session = Depends(get_db)):
    try: return privacy.create_consent(db, **payload)
    except (TypeError, ValueError) as exc: raise HTTPException(422, str(exc)) from exc

@router.post("/consents/{consent_ref}/withdraw", dependencies=[Depends(require_admin)])
def withdraw_consent(consent_ref: str, db: Session = Depends(get_db)):
    record = privacy.withdraw_consent(db, consent_ref)
    if not record: raise HTTPException(404, "Consent not found")
    return {"consent_ref": record.consent_ref, "withdrawn": True, "withdrawn_at": record.withdrawn_at}

@router.post("/disclosures/check")
def check_disclosure(payload: dict, request: Request, partner=Security(require_quote_partner, scopes=["quote:write"]), db: Session = Depends(get_db)):
    requested_partner = str(payload.get("partner_id", ""))
    if requested_partner != partner.partner_id:
        event("authorization_failure", partner_id=partner.partner_id, detail="Disclosure partner identity mismatch")
        raise HTTPException(403, "Disclosure partner must match the authenticated client")
    allowed = privacy.may_disclose(db, subject_ref=str(payload.get("subject_ref", "")), partner_id=str(payload.get("partner_id", "")),
        activity_id=str(payload.get("activity_id", "")), purpose=str(payload.get("purpose", "")),
        legal_basis=str(payload.get("legal_basis", "")), consent_ref=payload.get("consent_ref"))
    if not allowed:
        db.add(SecurityEvent(event_type="disclosure_denied", partner_id=partner.partner_id, detail="Basis, purpose, or consent check failed")); db.commit()
        raise HTTPException(403, "No recognized basis or matching active consent for this purpose")
    from app.database.models import ProcessingLog
    db.add(ProcessingLog(activity_id=str(payload["activity_id"]), operation="partner_disclosure", purpose=str(payload["purpose"]),
                         partner_id=partner.partner_id, correlation_id=getattr(request.state, "correlation_id", None), outcome="success"))
    db.commit()
    return {"authorized": True, "data": privacy.minimized_quote_disclosure(payload.get("data", {}))}

@router.post("/dpia", dependencies=[Depends(require_admin)])
def create_dpia(payload: dict, db: Session = Depends(get_db)):
    try: return privacy.create_dpia(db, payload)
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc

@router.post("/transfers", dependencies=[Depends(require_admin)])
def assess_transfer(payload: dict, db: Session = Depends(get_db)):
    try: return privacy.create_transfer(db, payload)
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc

@router.post("/breaches", dependencies=[Depends(require_admin)])
def report_breach(payload: dict, db: Session = Depends(get_db)):
    if not payload.get("description"): raise HTTPException(422, "description is required")
    try: return privacy.create_breach(db, payload)
    except (TypeError, ValueError) as exc: raise HTTPException(422, str(exc)) from exc

@router.get("/breaches", dependencies=[Depends(require_admin)])
def breaches(db: Session = Depends(get_db)):
    rows = db.scalars(select(BreachIncident).order_by(BreachIncident.awareness_at.desc())).all()
    return [{"incident": row, "deadlines": privacy.breach_deadline(row)} for row in rows]

@router.post("/breaches/{incident_id}/notifications", dependencies=[Depends(require_admin)])
def update_breach_notifications(incident_id: int, payload: dict, db: Session = Depends(get_db)):
    from datetime import datetime
    row = db.get(BreachIncident, incident_id)
    if not row: raise HTTPException(404, "Incident not found")
    for field in ("processor_notified_at", "authority_notified_at"):
        value = payload.get(field)
        if value:
            try: setattr(row, field, datetime.fromisoformat(str(value).replace("Z", "+00:00")))
            except ValueError as exc: raise HTTPException(422, f"{field} must be an ISO-8601 timestamp") from exc
    if payload.get("status"): row.status = str(payload["status"])
    db.commit(); db.refresh(row)
    return {"incident_id": row.id, "deadlines": privacy.breach_deadline(row)}

@router.post("/retention/run", dependencies=[Depends(require_admin)])
def run_retention(anonymize: bool = False, db: Session = Depends(get_db)):
    return {"processed": privacy.expire_records(db, anonymize=anonymize), "mode": "anonymize" if anonymize else "delete"}

@router.post("/partners/{partner_id}/revoke", dependencies=[Depends(require_admin)])
def revoke_partner(partner_id: str):
    from app.services.gateway import revoke_partner as revoke
    if not revoke(partner_id): raise HTTPException(404, "Unknown partner")
    return {"partner_id": partner_id, "revoked": True}

@router.post("/partners/{partner_id}/active", dependencies=[Depends(require_admin)])
def partner_active(partner_id: str, active: bool):
    from app.services.gateway import set_partner_active
    if not set_partner_active(partner_id, active): raise HTTPException(404, "Unknown partner")
    return {"partner_id": partner_id, "active": active}

@router.post("/partners/{partner_id}/rotate", dependencies=[Depends(require_admin)])
def rotate_partner(partner_id: str, payload: dict):
    from app.services.gateway import rotate_partner_secret
    if not rotate_partner_secret(partner_id, str(payload.get("client_secret", ""))): raise HTTPException(422, "Unknown partner or secret must be at least 24 characters")
    return {"partner_id": partner_id, "rotated": True, "secret": "accepted; never returned"}

@router.get("/dashboard", dependencies=[Depends(require_admin)])
def compliance_dashboard(db: Session = Depends(get_db)):
    from app.services import gateway
    activities = db.scalars(select(ProcessingActivity)).all()
    partners = []
    for p in gateway.PARTNERS:
        credential = db.get(PartnerCredential, p.partner_id)
        rotated = credential.rotated_at if credential else datetime.now(timezone.utc)
        if rotated.tzinfo is None: rotated = rotated.replace(tzinfo=timezone.utc)
        due = (datetime.now(timezone.utc) - rotated).days >= settings.credential_rotation_days
        partners.append({"id": p.partner_id, "scopes": list(p.scopes), "active": bool(credential.active) if credential else p.partner_id not in gateway._disabled,
                        "revoked": bool(credential.revoked) if credential else p.partner_id in gateway._revoked,
                        "rotation_days": settings.credential_rotation_days, "rotation_due": due})
    return {"partners": partners,
            "security_events": db.scalars(select(SecurityEvent).order_by(SecurityEvent.occurred_at.desc()).limit(100)).all(),
            "activities": activities, "logs": db.scalars(select(ProcessingLog).order_by(ProcessingLog.occurred_at.desc()).limit(100)).all(),
            "consents": db.scalars(select(ConsentRecord)).all(), "dpias": db.scalars(select(DPIARecord)).all(),
            "transfers": db.scalars(select(TransferAssessment)).all(), "breaches": db.scalars(select(BreachIncident)).all(),
            "retention_due": db.scalar(select(PrivacyDataRecord.id).where(PrivacyDataRecord.expires_at <= datetime.now(timezone.utc)).limit(1)) is not None,
            "internal_breach_target_hours": settings.internal_breach_target_hours,
            "dpo_status": "Organizational responsibility: designate and notify; no appointment asserted by this simulation"}
