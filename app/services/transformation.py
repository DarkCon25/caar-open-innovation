"""Convert quote data between the public API and the simulated Core."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from pydantic import HttpUrl

from app.schemas.flows import QuoteRequest, QuoteResponse


def to_core_quote(payload: QuoteRequest) -> dict:
    """Rename public API fields to the names used by the simulated Core."""
    return {
        "coverage": payload.coverage,
        "vehicle": {
            "registration_year": payload.vehicle.registration_year,
            "brand": payload.vehicle.brand,
            "model": payload.vehicle.model,
            "fiscal_power": payload.vehicle.fiscal_power,
        },
        "driver": {
            "birth_date": payload.driver.birth_date.isoformat(),
            "license_date": payload.driver.license_date.isoformat(),
            "wilaya": payload.driver.wilaya,
        },
    }


def to_public_quote(core_result: dict) -> QuoteResponse:
    """Build the response returned to an API partner."""
    quote_id = UUID(core_result["quote_id"])

    return QuoteResponse(
        quoteId=quote_id,
        annualPremium=core_result["annual_premium"],
        currency="DZD",
        validUntil=datetime.now(timezone.utc) + timedelta(days=30),
        subscriptionUrl=HttpUrl(f"https://example.com/subscription/{quote_id}"),
    )
