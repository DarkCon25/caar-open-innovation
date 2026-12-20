"""Slide 6 flow matrix, linked to Phase 2's single partner registry."""

from app.schemas.ecosystem import EcosystemParticipant
from app.schemas.flows import FlowParticipantValue, OpenInnovationFlow
from app.services.ecosystem import get_partner


_FLOW_SPECS = (
    {
        "id": "damage-assessment",
        "direction": "Inbound",
        "partner_ids": ("insurtech-startups",),
        "initiative": "Photo-based damage recognition API",
        "service": "AI vehicle damage recognition",
        "communication": "REST/JSON",
        "input_data": ("Claim reference", "Vehicle damage photographs", "Relevant claim information"),
        "output_data": ("Damage assessment", "Estimated damage information", "Assessment result"),
        "caar_value": "Reduce assessment time from five days to under two hours (workshop target).",
        "partner_value": "Insurance claims volume and a reference customer opportunity.",
        "integration_path": "CAAR application → proposed API Gateway → simulated InsurTech provider → CAAR",
    },
    {
        "id": "telematics-feed",
        "direction": "Inbound",
        "partner_ids": ("car-makers",),
        "initiative": "Telematics data feed",
        "service": "Vehicle usage and driving indicators",
        "communication": "MQTT / asynchronous REST",
        "input_data": ("Vehicle identifier", "Driving indicators", "Usage information", "Mileage metrics"),
        "output_data": ("Validated and structured telematics record",),
        "caar_value": "Support behavior-based insurance pricing and improved risk assessment.",
        "partner_value": "Data monetization opportunities.",
        "integration_path": "Simulated Car Maker / Telematics Provider → proposed API Gateway → CAAR",
    },
    {
        "id": "instant-quote",
        "direction": "Outbound",
        "partner_ids": ("digital-platforms", "banks"),
        "initiative": "Instant quote API",
        "service": "POST /quotes/auto",
        "communication": "REST/JSON",
        "input_data": ("QuoteRequest: coverage, vehicle and driver fields" ,),
        "output_data": ("QuoteResponse: quoteId, annualPremium, currency, validUntil, subscriptionUrl",),
        "caar_value": "Qualified prospect acquisition.",
        "partner_value": "Additional digital service and potential commission opportunities.",
        "integration_path": "Approved partner → proposed API Gateway → simulated Legacy Insurance Core",
    },
    {
        "id": "garage-claim-declaration",
        "direction": "Outbound",
        "partner_ids": ("garages",),
        "initiative": "Claim declaration API",
        "service": "Claim declaration and repair-order integration",
        "communication": "REST + webhooks (webhook delivery reserved for a later iteration)",
        "input_data": ("Claim reference", "Repair-order reference", "Vehicle identifier", "Repair description"),
        "output_data": ("Declaration ID", "Garage receipt status", "Next workflow step"),
        "caar_value": "Reduced call-center congestion and simpler claim processing.",
        "partner_value": "Simplified workflow and faster payment processing.",
        "integration_path": "CAAR simulated Core → proposed API Gateway → simulated Garage Network",
    },
)


def _partner_label(partner: EcosystemParticipant) -> str:
    """Render the workshop label for a partner already resolved by Phase 2 ID."""

    workshop_labels = {
        "insurtech-startups": "InsurTech Startup",
        "car-makers": "Car Maker / Telematics Provider",
        "digital-platforms": "Ouedkniss",
        "banks": "Banks",
        "garages": "Garage Network",
    }
    return workshop_labels.get(partner.id, partner.name)


def get_flow_matrix() -> tuple[OpenInnovationFlow, ...]:
    """Resolve Slide 6 definitions against the existing Phase 2 partner models."""

    matrix: list[OpenInnovationFlow] = []
    for spec in _FLOW_SPECS:
        partners = tuple(get_partner(partner_id) for partner_id in spec["partner_ids"])
        if any(partner is None for partner in partners):
            raise RuntimeError(f"Flow {spec['id']} references an unknown ecosystem partner")
        existing_partners = tuple(partner for partner in partners if partner is not None)
        matrix.append(
            OpenInnovationFlow(
                id=spec["id"],
                direction=spec["direction"],
                partner_ids=spec["partner_ids"],
                partner_name=" / ".join(_partner_label(partner) for partner in existing_partners),
                initiative=spec["initiative"],
                service=spec["service"],
                communication=spec["communication"],
                input_data=spec["input_data"],
                output_data=spec["output_data"],
                value=FlowParticipantValue(caar=spec["caar_value"], partner=spec["partner_value"]),
                integration_path=spec["integration_path"],
            )
        )
    return tuple(matrix)


def get_flow_detail(flow_id: str) -> OpenInnovationFlow | None:
    """Look up one of the four Phase 3 flows."""

    return next((flow for flow in get_flow_matrix() if flow.id == flow_id), None)
