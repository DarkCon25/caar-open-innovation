"""Python-owned source of truth and query functions for ecosystem data."""

from app.schemas.ecosystem import (
    ControlledResource,
    EcosystemFlow,
    EcosystemOverview,
    EcosystemParticipant,
    EcosystemPosition,
    EcosystemPrinciple,
    FlowDirection,
    Keystone,
    ServiceMode,
)


KEYSTONE = Keystone(
    name="CAAR",
    description=(
        "The insurer is the pivot player: it governs access to central insurance "
        "resources through standardized interfaces."
    ),
    access_governance=(
        "A proposed API Gateway applies documented identity, authorization, "
        "quota and isolation rules. Partners do not connect directly to the Legacy Core."
    ),
)

RESOURCES = (
    ControlledResource(
        id="insured-customer-base",
        name="Insured customer base",
        description="Customer relationships and policy context; access is purpose-limited.",
    ),
    ControlledResource(
        id="claims-history",
        name="Claims history",
        description="Claims information governed by CAAR and exposed only when authorized.",
    ),
    ControlledResource(
        id="pricing-capability",
        name="Pricing capability",
        description="Insurance pricing expertise; calculations remain under insurer control.",
    ),
    ControlledResource(
        id="insurance-license",
        name="Insurance license",
        description="The insurer's regulated ability to provide insurance products.",
    ),
    ControlledResource(
        id="legacy-information-system",
        name="Legacy Information System",
        description="Represented by a simulated Core; never directly accessible to partners.",
    ),
)

PARTNERS = (
    EcosystemParticipant(
        id="insurtech-startups",
        name="InsurTech Startups",
        category="InsurTech",
        position=EcosystemPosition.UPSTREAM,
        direction=FlowDirection.INBOUND,
        service="AI damage-assessment API",
        service_mode=ServiceMode.CONTRIBUTES,
        purpose="Analyze vehicle damage photographs and return a damage assessment.",
        data_exchanged=("Damage photographs", "Claim reference", "Assessment result"),
        value_for_caar=(
            "Faster, more efficient claims assessment. The workshop's <2 hours versus "
            "5 days is an illustrative target, not a measured result."
        ),
        value_for_partner="Access to an insurance use case and potential business opportunities.",
    ),
    EcosystemParticipant(
        id="car-makers",
        name="Car Makers",
        category="Automotive manufacturer / telematics provider",
        position=EcosystemPosition.UPSTREAM,
        direction=FlowDirection.INBOUND,
        service="Telematics data feed",
        service_mode=ServiceMode.CONTRIBUTES,
        purpose="Provide vehicle usage and driving-related indicators.",
        data_exchanged=("Vehicle reference", "Driving indicators", "Measurement period"),
        value_for_caar="Better risk assessment and potential behavior-based pricing.",
        value_for_partner="Data-service monetization opportunities.",
    ),
    EcosystemParticipant(
        id="automotive-experts",
        name="Automotive Experts",
        category="Automotive expert",
        position=EcosystemPosition.UPSTREAM,
        direction=FlowDirection.INBOUND,
        service="Expert reports",
        service_mode=ServiceMode.CONTRIBUTES,
        purpose="Provide technical assessments and vehicle damage expertise.",
        data_exchanged=("Claim reference", "Technical report", "Repair estimate"),
        value_for_caar="More reliable claim evaluation.",
        value_for_partner="Digital collaboration with an insurance ecosystem.",
    ),
    EcosystemParticipant(
        id="garages",
        name="Garages",
        category="Repair network",
        position=EcosystemPosition.DOWNSTREAM,
        direction=FlowDirection.OUTBOUND,
        service="Repair-order API",
        service_mode=ServiceMode.CONSUMES,
        purpose="Exchange authorized repair orders and claim-related information.",
        data_exchanged=("Repair order", "Authorized claim reference", "Workflow status"),
        value_for_caar="Reduced manual processing and call-center workload.",
        value_for_partner="Simplified workflow and faster claim handling.",
    ),
    EcosystemParticipant(
        id="banks",
        name="Banks",
        category="Financial institution",
        position=EcosystemPosition.DOWNSTREAM,
        direction=FlowDirection.OUTBOUND,
        service="Insurance certificate API",
        service_mode=ServiceMode.CONSUMES,
        purpose="Retrieve permitted insurance certificate information when authorized.",
        data_exchanged=("Certificate reference", "Permitted certificate details"),
        value_for_caar="Better digital distribution and partner integration.",
        value_for_partner="Additional digital services for customers.",
    ),
    EcosystemParticipant(
        id="digital-platforms",
        name="Digital Platforms (example: Ouedkniss)",
        category="Digital platform",
        position=EcosystemPosition.DOWNSTREAM,
        direction=FlowDirection.OUTBOUND,
        service="Instant-quote API",
        service_mode=ServiceMode.CONSUMES,
        purpose="Let customers request illustrative motor quotations through a platform.",
        data_exchanged=("QuoteRequest", "QuoteResponse"),
        value_for_caar="Qualified prospect acquisition.",
        value_for_partner="Additional service and potential commission opportunities.",
    ),
)

FLOWS = (
    EcosystemFlow(
        id="damage-assessment",
        partner_id="insurtech-startups",
        direction=FlowDirection.INBOUND,
        position=EcosystemPosition.UPSTREAM,
        initiative="Photo-based damage recognition API",
        service="AI damage-assessment API",
        purpose="Assess vehicle damage from supplied photographs.",
        data_exchanged=("Damage photographs", "Claim reference", "Assessment result"),
        value_for_caar="Faster assessment; workshop target is illustrative only.",
        value_for_partner="Claims use case and reference opportunity.",
        interface="REST/JSON (proposed)",
    ),
    EcosystemFlow(
        id="telematics-feed",
        partner_id="car-makers",
        direction=FlowDirection.INBOUND,
        position=EcosystemPosition.UPSTREAM,
        initiative="Telematics data feed",
        service="Vehicle usage and driving indicators",
        purpose="Support risk assessment and potential behavior-based pricing.",
        data_exchanged=("Driving indicators", "Vehicle reference", "Measurement period"),
        value_for_caar="Behavior-based risk assessment.",
        value_for_partner="Data-service monetization.",
        interface="MQTT/REST asynchronous (workshop example)",
    ),
    EcosystemFlow(
        id="expert-reports",
        partner_id="automotive-experts",
        direction=FlowDirection.INBOUND,
        position=EcosystemPosition.UPSTREAM,
        initiative="Technical claim assessment",
        service="Expert reports",
        purpose="Provide technical expertise for claim evaluation.",
        data_exchanged=("Claim reference", "Report", "Repair estimate"),
        value_for_caar="More reliable claim evaluation.",
        value_for_partner="Digital collaboration with the insurer ecosystem.",
        interface="Standardized partner interface (proposed)",
    ),
    EcosystemFlow(
        id="repair-order",
        partner_id="garages",
        direction=FlowDirection.OUTBOUND,
        position=EcosystemPosition.DOWNSTREAM,
        initiative="Claim declaration and repair-order API",
        service="Repair-order API",
        purpose="Exchange repair and claim workflow information with the authorized garage.",
        data_exchanged=("Authorized claim reference", "Repair order", "Status"),
        value_for_caar="Reduced call-center congestion and manual processing.",
        value_for_partner="Simplified workflow and faster handling.",
        interface="REST + webhooks (workshop example)",
    ),
    EcosystemFlow(
        id="certificate-service",
        partner_id="banks",
        direction=FlowDirection.OUTBOUND,
        position=EcosystemPosition.DOWNSTREAM,
        initiative="Insurance certificate service",
        service="Insurance certificate API",
        purpose="Expose permitted certificate information to an authorized bank.",
        data_exchanged=("Certificate reference", "Permitted certificate details"),
        value_for_caar="Digital distribution and partner integration.",
        value_for_partner="Additional customer-facing digital service.",
        interface="REST/JSON (proposed)",
    ),
    EcosystemFlow(
        id="instant-quote",
        partner_id="digital-platforms",
        direction=FlowDirection.OUTBOUND,
        position=EcosystemPosition.DOWNSTREAM,
        initiative="Instant quote API",
        service="POST /quotes/auto",
        purpose="Allow a digital platform such as Ouedkniss to request a quote.",
        data_exchanged=("QuoteRequest", "QuoteResponse"),
        value_for_caar="Qualified prospect acquisition.",
        value_for_partner="Additional service and potential commission.",
        interface="REST/JSON",
    ),
)

PRINCIPLES = (
    EcosystemPrinciple(
        title="Rules, not content",
        workshop_meaning="The Keystone defines interaction rules; Niche Players retain their specialized contribution.",
        prototype_controls=(
            "Standardized interfaces are proposed at the Gateway.",
            "The Gateway is the access boundary; direct partner access to the Core is excluded.",
        ),
    ),
    EcosystemPrinciple(
        title="Fair access",
        workshop_meaning="Niche Players may be competitors; the Gateway should guarantee equal access.",
        prototype_controls=(
            "Consistent identity and authorization checks for each partner.",
            "Role- and scope-based permissions; equal process does not mean identical permissions.",
            "Per-partner quotas and partner isolation are proposed Gateway controls.",
        ),
    ),
    EcosystemPrinciple(
        title="Inbound vs outbound",
        workshop_meaning="Inbound absorbs external contributions; outbound exposes selected insurer services.",
        prototype_controls=(
            "Inbound arrows point from upstream Niche Players toward CAAR.",
            "Outbound arrows point from CAAR toward downstream Niche Players.",
        ),
    ),
)

OVERVIEW = EcosystemOverview(
    keystone=KEYSTONE,
    niche_players=PARTNERS,
    resources=RESOURCES,
    flows=FLOWS,
    principles=PRINCIPLES,
    academic_scope=(
        "Academic prototype only. All relationships are proposed and illustrative; "
        "no real CAAR partner contract, production API, internal system or customer data is asserted."
    ),
)


def get_ecosystem() -> EcosystemOverview:
    """Return the validated ecosystem overview from Python-owned data."""

    return OVERVIEW


def get_partners() -> tuple[EcosystemParticipant, ...]:
    """Return the six Niche Players in the workshop ecosystem map."""

    return PARTNERS


def get_partner(partner_id: str) -> EcosystemParticipant | None:
    """Find a participant by stable identifier, returning None if unknown."""

    return next((partner for partner in PARTNERS if partner.id == partner_id), None)


def get_resources() -> tuple[ControlledResource, ...]:
    """Return the five resources controlled by the CAAR Keystone."""

    return RESOURCES


def get_flows() -> tuple[EcosystemFlow, ...]:
    """Return the six directional ecosystem service relationships."""

    return FLOWS
