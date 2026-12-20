"""Asynchronous simulated adapter for inbound telematics data."""

import asyncio
import logging
from uuid import uuid4

from app.schemas.flows import TelematicsRecord, TelematicsRequest

logger = logging.getLogger(__name__)


class TelematicsIntegrationService:
    """Accept structured telematics without an MQTT broker or external feed."""

    async def ingest(self, request: TelematicsRequest) -> TelematicsRecord:
        await asyncio.sleep(0)
        record = TelematicsRecord(
            record_id=uuid4(),
            vehicle_identifier=request.vehicle_identifier,
            driving_indicators=request.driving_indicators,
            usage_information=request.usage_information,
            mileage_km=request.mileage_km,
            ingestion_status="accepted",
        )
        logger.info("Simulated telematics record accepted")
        return record


telematics_service = TelematicsIntegrationService()
