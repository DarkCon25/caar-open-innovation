"""SQLAlchemy models for Phase 5 security and privacy controls."""
from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Common metadata registry for SQL tables."""


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SecurityEvent(Base):
    __tablename__ = "security_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    event_type: Mapped[str] = mapped_column(String(80), index=True)
    partner_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    detail: Mapped[str] = mapped_column(String(240), default="")


class ProcessingActivity(Base):
    __tablename__ = "processing_activities"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    purpose: Mapped[str] = mapped_column(String(240))
    controller: Mapped[str] = mapped_column(String(160))
    dpo_contact: Mapped[str] = mapped_column(String(160), default="Not appointed in academic simulation")
    processor: Mapped[str] = mapped_column(String(160))
    data_subject_categories: Mapped[list] = mapped_column(JSON, default=list)
    data_categories: Mapped[list] = mapped_column(JSON, default=list)
    recipients: Mapped[list] = mapped_column(JSON, default=list)
    retention_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    legal_basis: Mapped[str] = mapped_column(String(120))
    hosting_transfer: Mapped[str] = mapped_column(String(240), default="Algeria (simulation)")
    security_measures: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(40), default="simulated")
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True)


class ProcessingLog(Base):
    __tablename__ = "processing_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    activity_id: Mapped[str] = mapped_column(String(80), index=True)
    operation: Mapped[str] = mapped_column(String(60))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    purpose: Mapped[str] = mapped_column(String(240))
    partner_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    outcome: Mapped[str] = mapped_column(String(40), default="success")


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    consent_ref: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    subject_ref_hash: Mapped[str] = mapped_column(String(64))
    purpose: Mapped[str] = mapped_column(String(240))
    activity_id: Mapped[str] = mapped_column(String(80), default="")
    partner_id: Mapped[str] = mapped_column(String(100))
    policy_version: Mapped[str] = mapped_column(String(40))
    legal_basis: Mapped[str] = mapped_column(String(120))
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PrivacyDataRecord(Base):
    __tablename__ = "privacy_data_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    activity_id: Mapped[str] = mapped_column(String(80), index=True)
    subject_ref_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    anonymized: Mapped[bool] = mapped_column(Boolean, default=False)


class DPIARecord(Base):
    __tablename__ = "dpia_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    activity_id: Mapped[str] = mapped_column(String(80), index=True)
    description: Mapped[str] = mapped_column(Text)
    purpose: Mapped[str] = mapped_column(String(240))
    data_categories: Mapped[list] = mapped_column(JSON, default=list)
    necessity: Mapped[str] = mapped_column(Text)
    risks: Mapped[list] = mapped_column(JSON, default=list)
    safeguards: Mapped[list] = mapped_column(JSON, default=list)
    residual_risks: Mapped[list] = mapped_column(JSON, default=list)
    recommendations: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(40), default="pending")


class TransferAssessment(Base):
    __tablename__ = "transfer_assessments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    activity_id: Mapped[str] = mapped_column(String(80), index=True)
    destination_country: Mapped[str] = mapped_column(String(100))
    recipient: Mapped[str] = mapped_column(String(160))
    data_categories: Mapped[list] = mapped_column(JSON, default=list)
    purpose: Mapped[str] = mapped_column(String(240))
    legal_conditions: Mapped[str] = mapped_column(Text, default="")
    formalities_status: Mapped[str] = mapped_column(String(60), default="pending")
    risk_assessment: Mapped[str] = mapped_column(Text, default="")
    approval_status: Mapped[str] = mapped_column(String(40), default="pending")


class BreachIncident(Base):
    __tablename__ = "breach_incidents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    awareness_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    description: Mapped[str] = mapped_column(Text)
    affected_categories: Mapped[list] = mapped_column(JSON, default=list)
    activity_ids: Mapped[list] = mapped_column(JSON, default=list)
    containment: Mapped[str] = mapped_column(Text, default="")
    processor_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    authority_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="open")
    legal_scope: Mapped[str] = mapped_column(String(60), default="general_insurance")


class PartnerCredential(Base):
    __tablename__ = "partner_credentials"
    partner_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    garage_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    credential_version: Mapped[int] = mapped_column(Integer, default=1)
    rotated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    secret_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)


class EcosystemPartnerRecord(Base):
    """Stable, database-backed partner directory shown in the web interface."""

    __tablename__ = "ecosystem_partners"
    partner_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    display_order: Mapped[int] = mapped_column(Integer, unique=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(160))
    direction: Mapped[str] = mapped_column(String(30))
    service: Mapped[str] = mapped_column(String(200))
    integration_method: Mapped[str] = mapped_column(String(160))
    scopes: Mapped[list] = mapped_column(JSON, default=list)


class QuoteRecord(Base):
    """Minimal durable record of a completed simulated quote operation."""

    __tablename__ = "quote_records"
    quote_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    partner_id: Mapped[str] = mapped_column(String(100), index=True)
    coverage: Mapped[str] = mapped_column(String(40))
    annual_premium: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(3), default="DZD")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    correlation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)


class GarageOrderRecord(Base):
    """Durable simulated repair-order declaration and its returned status."""

    __tablename__ = "garage_order_records"
    declaration_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    partner_id: Mapped[str] = mapped_column(String(100), index=True)
    claim_reference: Mapped[str] = mapped_column(String(100), index=True)
    repair_order_reference: Mapped[str] = mapped_column(String(100), index=True)
    vehicle_identifier: Mapped[str] = mapped_column(String(100))
    repair_description: Mapped[str] = mapped_column(String(240))
    status: Mapped[str] = mapped_column(String(40), default="received")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    correlation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
