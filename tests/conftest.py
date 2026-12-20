"""Initialize the application database once before integration tests."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database.database import SessionLocal
from app.database.models import (GarageOrderRecord, ProcessingLog, QuoteRecord, SecurityEvent)
from sqlalchemy import delete, func, select


@pytest.fixture(scope="session", autouse=True)
def initialized_application():
    """Run the real lifespan so clean checkouts have initialized database tables."""
    with TestClient(app):
        yield


@pytest.fixture(autouse=True)
def discard_synthetic_transaction_rows_created_by_test():
    """Keep automated API exercises from filling the user's demonstration database."""
    with SessionLocal() as db:
        quote_ids = set(db.scalars(select(QuoteRecord.quote_id)).all())
        garage_ids = set(db.scalars(select(GarageOrderRecord.declaration_id)).all())
        last_log_id = db.scalar(select(func.max(ProcessingLog.id))) or 0
        last_event_id = db.scalar(select(func.max(SecurityEvent.id))) or 0
    yield
    with SessionLocal() as db:
        if quote_ids:
            db.execute(delete(QuoteRecord).where(QuoteRecord.quote_id.not_in(quote_ids)))
        else:
            db.execute(delete(QuoteRecord))
        if garage_ids:
            db.execute(delete(GarageOrderRecord).where(GarageOrderRecord.declaration_id.not_in(garage_ids)))
        else:
            db.execute(delete(GarageOrderRecord))
        db.execute(delete(ProcessingLog).where(ProcessingLog.id > last_log_id))
        db.execute(delete(SecurityEvent).where(SecurityEvent.id > last_event_id))
        db.commit()
