"""SQLite engine and SQLAlchemy session dependency."""

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import PROJECT_ROOT, settings
from app.database.models import Base


def _resolve_database_url(database_url: str) -> URL:
    """Anchor relative SQLite paths to the project, regardless of shell cwd."""

    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or url.database in (None, ":memory:"):
        return url

    database_path = Path(url.database)
    if not database_path.is_absolute():
        database_path = PROJECT_ROOT / database_path
    database_path.parent.mkdir(parents=True, exist_ok=True)
    return url.set(database=str(database_path))


database_url = _resolve_database_url(settings.database_url)

connect_args = {"check_same_thread": False} if make_url(database_url).get_backend_name() == "sqlite" else {}
engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def initialize_database() -> None:
    """Create tables registered with Base; later phases add domain models."""

    Base.metadata.create_all(bind=engine)
    # Minimal additive SQLite schema update for databases created during earlier
    # project phases; preserve existing records and never rebuild tables.
    inspector = inspect(engine)
    if "partner_credentials" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("partner_credentials")}
        if "secret_digest" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE partner_credentials ADD COLUMN secret_digest VARCHAR(64)"))
    inspector = inspect(engine)
    if "breach_incidents" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("breach_incidents")}
        if "legal_scope" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE breach_incidents ADD COLUMN legal_scope VARCHAR(60) NOT NULL DEFAULT 'general_insurance'"))
    inspector = inspect(engine)
    if "consent_records" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("consent_records")}
        if "activity_id" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE consent_records ADD COLUMN activity_id VARCHAR(80) NOT NULL DEFAULT ''"))
    inspector = inspect(engine)
    if "processing_activities" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("processing_activities")}
        with engine.begin() as connection:
            if "dpo_contact" not in columns:
                connection.execute(text("ALTER TABLE processing_activities ADD COLUMN dpo_contact VARCHAR(160) NOT NULL DEFAULT 'Not appointed in academic simulation'"))
            if "data_subject_categories" not in columns:
                connection.execute(text("ALTER TABLE processing_activities ADD COLUMN data_subject_categories JSON NOT NULL DEFAULT '[]'"))
    from app.database.models import EcosystemPartnerRecord, PartnerCredential
    from app.services.gateway import PARTNERS
    from app.services.ecosystem import get_flows, get_partners
    configured_ids = {partner.partner_id for partner in PARTNERS}
    gateway_partners = {partner.partner_id: partner for partner in PARTNERS}
    flow_methods = {flow.partner_id: flow.interface for flow in get_flows()}
    with SessionLocal() as session:
        for partner in PARTNERS:
            row = session.get(PartnerCredential, partner.partner_id)
            if row is None:
                session.add(PartnerCredential(partner_id=partner.partner_id,
                    garage_id="garage-network-demo" if partner.partner_id == "garages" else None,
                    secret_digest=partner.secret_hash.hex() if partner.secret_hash else None))
            elif partner.partner_id == "garages" and not row.garage_id:
                row.garage_id = "garage-network-demo"
        for partner in get_partners():
            if session.get(EcosystemPartnerRecord, partner.id) is None:
                configured = gateway_partners.get(partner.id)
                session.add(EcosystemPartnerRecord(
                    partner_id=partner.id,
                    display_order=get_partners().index(partner) + 1,
                    name=partner.name,
                    category=partner.category,
                    direction=partner.direction.value,
                    service=partner.service,
                    integration_method=flow_methods.get(partner.id, partner.service_mode.value),
                    scopes=list(configured.scopes) if configured else [],
                ))
            if partner.id not in configured_ids and session.get(PartnerCredential, partner.id) is None:
                session.add(PartnerCredential(partner_id=partner.id, active=True, revoked=False,
                    credential_version=1, secret_digest=None))
        session.commit()


def get_db() -> Generator[Session, None, None]:
    """Yield one request-scoped SQLAlchemy session and always close it."""

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
