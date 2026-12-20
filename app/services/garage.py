"""Simulated outbound claim-declaration integration for the Garage Network."""

import logging
from uuid import uuid4

from app.schemas.flows import GarageClaimRequest, GarageClaimResponse

logger = logging.getLogger(__name__)


class GarageIntegrationService:
    """Simulate CAAR dispatching a claim declaration to an authorized garage."""

    def declare_claim(self, request: GarageClaimRequest) -> GarageClaimResponse:
        response = GarageClaimResponse(
            declaration_id=uuid4(),
            claim_reference=request.claim_reference,
            repair_order_reference=request.repair_order_reference,
            garage_status="received",
            next_step="Garage simulator received the declaration; no real repair was ordered.",
        )
        logger.info("Simulated garage declaration created")
        return response


garage_service = GarageIntegrationService()
