"""Phase 2 tests for the ecosystem API and professor-aligned domain data."""

import asyncio

import httpx

from app.main import app
from app.services.ecosystem import get_ecosystem
from app.database.database import SessionLocal, initialize_database
from app.database.models import EcosystemPartnerRecord
from sqlalchemy import select


def get(path: str) -> httpx.Response:
    """Make one in-process HTTPX request while running the app lifespan."""

    async def request() -> httpx.Response:
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
            ) as client:
                return await client.get(path)

    return asyncio.run(request())


def test_ecosystem_overview_retrieval() -> None:
    response = get("/api/ecosystem")

    assert response.status_code == 200
    assert response.json()["case_organization"] == "CAAR"


def test_partner_directory_initialization_is_idempotent() -> None:
    initialize_database()
    initialize_database()
    with SessionLocal() as db:
        rows = db.scalars(select(EcosystemPartnerRecord).order_by(EcosystemPartnerRecord.display_order)).all()
        assert len(rows) == 6
        assert len({row.partner_id for row in rows}) == 6


def test_caar_is_the_keystone() -> None:
    overview = get_ecosystem()

    assert overview.keystone.name == "CAAR"
    assert overview.keystone.role.value == "Keystone Player"


def test_all_six_niche_players_have_correct_classification() -> None:
    overview = get_ecosystem()
    partners = {partner.id: partner for partner in overview.niche_players}

    assert len(partners) == 6
    assert all(partner.role.value == "Niche Player" for partner in partners.values())
    assert {partner.id for partner in overview.niche_players if partner.direction.value == "Inbound"} == {
        "insurtech-startups",
        "car-makers",
        "automotive-experts",
    }
    assert {partner.id for partner in overview.niche_players if partner.direction.value == "Outbound"} == {
        "garages",
        "banks",
        "digital-platforms",
    }


def test_upstream_and_downstream_relationships_match_direction() -> None:
    overview = get_ecosystem()

    for partner in overview.niche_players:
        expected = "Upstream" if partner.direction.value == "Inbound" else "Downstream"
        assert partner.position.value == expected
    assert all(flow.position.value == ("Upstream" if flow.direction.value == "Inbound" else "Downstream")
               for flow in overview.flows)


def test_caar_resource_retrieval() -> None:
    response = get("/api/ecosystem/resources")

    assert response.status_code == 200
    assert {item["name"] for item in response.json()} == {
        "Insured customer base",
        "Claims history",
        "Pricing capability",
        "Insurance license",
        "Legacy Information System",
    }


def test_services_match_workshop_ecosystem() -> None:
    response = get("/api/ecosystem/partners")
    partners = {item["id"]: item for item in response.json()}

    assert response.status_code == 200
    assert len(partners) == 6
    assert partners["insurtech-startups"]["service"] == "AI damage-assessment API"
    assert partners["car-makers"]["service"] == "Telematics data feed"
    assert partners["automotive-experts"]["service"] == "Expert reports"
    assert partners["garages"]["service"] == "Repair-order API"
    assert partners["banks"]["service"] == "Insurance certificate API"
    assert partners["digital-platforms"]["service"] == "Instant-quote API"


def test_flows_api_and_response_structure() -> None:
    response = get("/api/ecosystem/flows")
    flows = response.json()

    assert response.status_code == 200
    assert len(flows) == 6
    required = {
        "id",
        "partner_id",
        "direction",
        "position",
        "initiative",
        "service",
        "purpose",
        "data_exchanged",
        "value_for_caar",
        "value_for_partner",
        "interface",
    }
    assert all(required.issubset(flow) for flow in flows)
    assert {flow["direction"] for flow in flows} == {"Inbound", "Outbound"}


def test_unknown_partner_returns_meaningful_404() -> None:
    response = get("/api/ecosystem/partners/not-a-partner")

    assert response.status_code == 404
    assert response.json()["detail"] == "Ecosystem partner not found"


def test_ecosystem_website_renders_python_data() -> None:
    response = get("/ecosystem")

    assert response.status_code == 200
    assert "CAAR" in response.text
    assert "InsurTech Startups" in response.text
    assert "Banks" in response.text
    assert "Partner services and access status" in response.text
    assert "Manage access" in response.text
    assert "Requests" in response.text
    assert "ecosystem-map" not in response.text


def test_slide_five_governance_principles_are_exposed() -> None:
    response = get("/api/ecosystem")
    principles = {item["title"]: item for item in response.json()["principles"]}

    assert set(principles) == {"Rules, not content", "Fair access", "Inbound vs outbound"}
    fair_access_text = " ".join(principles["Fair access"]["prototype_controls"])
    assert "scope" in fair_access_text.lower()
    assert "quotas" in fair_access_text.lower()
