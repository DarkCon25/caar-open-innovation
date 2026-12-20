"""Persistence helpers for completed quote and garage business operations."""

import logging

from app.database.database import SessionLocal
from app.database.models import GarageOrderRecord, ProcessingLog, QuoteRecord
from app.schemas.flows import GarageClaimRequest, GarageClaimResponse, QuoteRequest, QuoteResponse

logger = logging.getLogger(__name__)


class TransactionPersistenceError(RuntimeError):
    """A simulated operation completed but could not be recorded durably."""


def save_quote_transaction(
    partner_id: str, request: QuoteRequest, response: QuoteResponse, correlation_id: str | None,
) -> None:
    try:
        with SessionLocal() as db:
            db.add(QuoteRecord(
                quote_id=str(response.quote_id), partner_id=partner_id, coverage=request.coverage,
                annual_premium=response.annual_premium, currency=response.currency,
                correlation_id=correlation_id,
            ))
            db.add(ProcessingLog(
                activity_id="auto-quote", operation="quote_calculation",
                purpose="Calculate illustrative quotation", partner_id=partner_id,
                correlation_id=correlation_id, outcome="success",
            ))
            db.commit()
    except Exception as exc:
        logger.exception("quote_transaction_persistence_failed correlation_id=%s", correlation_id or "-")
        raise TransactionPersistenceError("Quote result could not be saved") from exc


def save_garage_transaction(
    partner_id: str, request: GarageClaimRequest, response: GarageClaimResponse,
    correlation_id: str | None,
) -> None:
    try:
        with SessionLocal() as db:
            db.add(GarageOrderRecord(
                declaration_id=str(response.declaration_id), partner_id=partner_id,
                claim_reference=request.claim_reference,
                repair_order_reference=request.repair_order_reference,
                vehicle_identifier=request.vehicle_identifier,
                repair_description=request.repair_description, status=response.garage_status,
                correlation_id=correlation_id,
            ))
            db.add(ProcessingLog(
                activity_id="garage-claim", operation="claim_submission",
                purpose="Repair-related information received", partner_id=partner_id,
                correlation_id=correlation_id, outcome=response.garage_status,
            ))
            db.commit()
    except Exception as exc:
        logger.exception("garage_transaction_persistence_failed correlation_id=%s", correlation_id or "-")
        raise TransactionPersistenceError("Repair order could not be saved") from exc
