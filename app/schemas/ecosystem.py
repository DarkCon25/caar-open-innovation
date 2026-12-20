"""Validated domain and API response models for the CAAR ecosystem map."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class FlowDirection(StrEnum):
    """Direction of a contribution or service relative to the Keystone."""

    INBOUND = "Inbound"
    OUTBOUND = "Outbound"


class EcosystemPosition(StrEnum):
    """Upstream or downstream position used in the professor's map."""

    UPSTREAM = "Upstream"
    DOWNSTREAM = "Downstream"


class ParticipantKind(StrEnum):
    """Participant role in the open innovation ecosystem."""

    KEYSTONE = "Keystone Player"
    NICHE = "Niche Player"


class ServiceMode(StrEnum):
    """Whether the partner contributes to CAAR or consumes a CAAR service."""

    CONTRIBUTES = "Contributes to CAAR"
    CONSUMES = "Consumes CAAR service"


class EcosystemParticipant(BaseModel):
    """A fictional/proposed Niche Player and its ecosystem relationship."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=2)
    name: str = Field(min_length=2)
    category: str
    role: ParticipantKind = ParticipantKind.NICHE
    position: EcosystemPosition
    direction: FlowDirection
    service: str
    service_mode: ServiceMode
    purpose: str
    data_exchanged: tuple[str, ...]
    value_for_caar: str
    value_for_partner: str
    illustrative: bool = True


class Keystone(BaseModel):
    """Central insurer and rule-setting role in the ecosystem."""

    model_config = ConfigDict(frozen=True)

    name: str = "CAAR"
    role: ParticipantKind = ParticipantKind.KEYSTONE
    description: str
    access_governance: str


class ControlledResource(BaseModel):
    """An insurer resource governed by the Keystone."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    description: str


class EcosystemFlow(BaseModel):
    """A directional partner relationship, contribution and value exchange."""

    model_config = ConfigDict(frozen=True)

    id: str
    partner_id: str
    direction: FlowDirection
    position: EcosystemPosition
    initiative: str
    service: str
    purpose: str
    data_exchanged: tuple[str, ...]
    value_for_caar: str
    value_for_partner: str
    interface: str


class EcosystemPrinciple(BaseModel):
    """A workshop governance principle and its proposed prototype controls."""

    model_config = ConfigDict(frozen=True)

    title: str
    workshop_meaning: str
    prototype_controls: tuple[str, ...]


class EcosystemOverview(BaseModel):
    """Complete API representation consumed by the ecosystem website."""

    model_config = ConfigDict(frozen=True)

    case_organization: str = "CAAR"
    keystone: Keystone
    niche_players: tuple[EcosystemParticipant, ...]
    resources: tuple[ControlledResource, ...]
    flows: tuple[EcosystemFlow, ...]
    principles: tuple[EcosystemPrinciple, ...]
    academic_scope: str
