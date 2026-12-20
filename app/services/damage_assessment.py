"""Simulated adapter for the inbound InsurTech damage-assessment service."""

import logging
from uuid import uuid4

from app.schemas.flows import DamageAssessmentRequest, DamageAssessmentResponse

logger = logging.getLogger(__name__)


class SimulatedDamageAssessmentProvider:
    """Stand-in for an external provider; no AI service or image is contacted."""

    def assess(self, request: DamageAssessmentRequest) -> DamageAssessmentResponse:
        result = DamageAssessmentResponse(
            assessment_id=uuid4(),
            claim_reference=request.claim_reference,
            damage_assessment="Illustrative assessment: moderate vehicle body damage.",
            estimated_damage="Illustrative estimate: 3–5 repair hours; no real valuation.",
            assessment_result="completed",
        )
        logger.info("Simulated damage assessment completed")
        return result


damage_provider = SimulatedDamageAssessmentProvider()
