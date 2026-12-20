"""Read-only API for ecosystem data rendered in the web application."""

from fastapi import APIRouter, HTTPException

from app.schemas.ecosystem import (
    ControlledResource,
    EcosystemFlow,
    EcosystemOverview,
    EcosystemParticipant,
)
from app.services.ecosystem import (
    get_ecosystem,
    get_flows,
    get_partner,
    get_partners,
    get_resources,
)


router = APIRouter(prefix="/api/ecosystem", tags=["ecosystem"])


@router.get("", response_model=EcosystemOverview, summary="Get the ecosystem map")
def ecosystem_overview() -> EcosystemOverview:
    """Return the Keystone, six Niche Players, resources, flows and principles."""

    return get_ecosystem()


@router.get("/partners", response_model=list[EcosystemParticipant])
def ecosystem_partners() -> tuple[EcosystemParticipant, ...]:
    """List the upstream and downstream Niche Players."""

    return get_partners()


@router.get("/partners/{partner_id}", response_model=EcosystemParticipant)
def ecosystem_partner_detail(partner_id: str) -> EcosystemParticipant:
    """Get one participant; return 404 for an unknown identifier."""

    partner = get_partner(partner_id)
    if partner is None:
        raise HTTPException(status_code=404, detail="Ecosystem partner not found")
    return partner


@router.get("/resources", response_model=list[ControlledResource])
def ecosystem_resources() -> tuple[ControlledResource, ...]:
    """List resources governed by the CAAR Keystone."""

    return get_resources()


@router.get("/flows", response_model=list[EcosystemFlow])
def ecosystem_flows() -> tuple[EcosystemFlow, ...]:
    """List inbound and outbound partner relationships."""

    return get_flows()
