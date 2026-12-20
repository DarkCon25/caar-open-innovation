"""Tests for the Slide 6–8 Open Innovation Flow Matrix phase."""

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.main import app
from app.schemas.flows import QuoteRequest
from app.services.flow_matrix import get_flow_matrix
from app.services.gateway import PARTNERS, issue_token
from app.core.config import settings
from app.database.database import SessionLocal
from app.database.models import GarageOrderRecord, ProcessingLog, QuoteRecord, SecurityEvent
from sqlalchemy import delete, select


client = TestClient(app)
def auth(partner_id="digital-platforms"):
    partner = next(p for p in PARTNERS if p.partner_id == partner_id)
    return {"Authorization":f"Bearer {issue_token(partner)}"}

VALID_QUOTE = {
    "coverage": "TIERS",
    "vehicle": {
        "registrationYear": 2022,
        "brand": "Renault",
        "model": "Clio",
        "fiscalPower": 6,
    },
    "driver": {
        "birthDate": "1998-05-10",
        "licenseDate": "2018-06-15",
        "wilaya": "Annaba",
    },
}


def test_quote_request_accepts_professor_slide_camel_case_fields() -> None:
    request = QuoteRequest.model_validate(VALID_QUOTE)
    assert request.vehicle.registration_year == 2022
    assert request.driver.birth_date.isoformat() == "1998-05-10"
    assert request.model_dump(by_alias=True)["vehicle"]["registrationYear"] == 2022


def test_quote_request_rejects_invalid_coverage() -> None:
    with pytest.raises(ValidationError):
        QuoteRequest.model_validate({**VALID_QUOTE, "coverage": "FULL"})


@pytest.mark.parametrize("missing", ["vehicle", "driver"])
def test_quote_request_requires_vehicle_and_driver(missing: str) -> None:
    invalid = {key: value for key, value in VALID_QUOTE.items() if key != missing}
    with pytest.raises(ValidationError):
        QuoteRequest.model_validate(invalid)


def test_quote_api_returns_slide_7_response_shape_and_dzd() -> None:
    response = client.post("/quotes/auto", json=VALID_QUOTE, headers=auth())
    assert response.status_code == 200
    assert response.headers["X-API-Version"] == "v1.0.0"
    assert response.headers["X-Prototype-Result"] == "simulated"
    assert set(response.json()) == {
        "quoteId", "annualPremium", "currency", "validUntil", "subscriptionUrl"
    }
    assert response.json()["annualPremium"] == 45000.0
    assert response.json()["currency"] == "DZD"


def test_quote_api_maps_invalid_and_missing_fields_to_http_400() -> None:
    invalid_coverage = {**VALID_QUOTE, "coverage": "FULL"}
    missing_vehicle = {key: value for key, value in VALID_QUOTE.items() if key != "vehicle"}
    assert client.post("/quotes/auto", json=invalid_coverage, headers=auth()).status_code == 400
    assert client.post("/quotes/auto", json=missing_vehicle, headers=auth()).status_code == 400


def test_quote_openapi_documents_oauth_scope_and_gateway_errors() -> None:
    operation = app.openapi()["paths"]["/quotes/auto"]["post"]
    assert operation["security"] == [{"GatewayOAuth2": ["quote:write"]}]
    assert {"400", "401", "403", "429"}.issubset(operation["responses"])
    assert "Retry-After" in operation["responses"]["429"]["headers"]
    assert operation["x-api-version"] == "v1.0.0"
    assert operation["x-gateway-security-enforced"] is True


def test_damage_assessment_simulator_returns_structured_result() -> None:
    response = client.post(
        "/api/integrations/damage-assessments",
        json={
            "claimReference": "CLM-DEMO-001",
            "damagePhotographs": [{"reference": "demo-front.jpg", "mediaType": "image/jpeg"}],
            "claimInformation": {"incidentType": "collision", "vehicleType": "passenger car"},
        }, headers=auth("insurtech-startups"),
    )
    assert response.status_code == 200
    assert response.json()["assessmentResult"] == "completed"
    assert response.json()["simulated"] is True


def test_telematics_ingestion_accepts_and_structures_data() -> None:
    response = client.post(
        "/api/integrations/telematics",
        json={
            "vehicleIdentifier": "VEH-DEMO-001",
            "drivingIndicators": {"harshBrakingEvents": 2, "averageSpeedKph": 47.5},
            "usageInformation": {"period": "2026-05", "tripCount": "21"},
            "mileageKm": 845,
        }, headers=auth("car-makers"),
    )
    assert response.status_code == 202
    assert response.json()["ingestionStatus"] == "accepted"
    assert response.json()["drivingIndicators"]["averageSpeedKph"] == 47.5


def test_garage_claim_declaration_is_simulated_and_structured() -> None:
    response = client.post(
        "/api/garages/claim-declarations",
        json={
            "garageId": "garage-network-demo",
            "claimReference": "CLM-DEMO-002",
            "repairOrderReference": "RO-DEMO-002",
            "vehicleIdentifier": "VEH-DEMO-002",
            "repairDescription": "Replace front bumper",
        }, headers=auth("garages"),
    )
    assert response.status_code == 202
    assert response.json()["garageStatus"] == "received"
    assert response.json()["partner"] == "Garage Network"
    assert response.json()["simulated"] is True


def test_quote_and_garage_operations_are_durable_and_audited() -> None:
    quote = client.post("/quotes/auto", json=VALID_QUOTE, headers=auth())
    garage_payload = {
        "garageId": "garage-network-demo", "claimReference": "INTEGRATION-CLAIM-001",
        "repairOrderReference": "INTEGRATION-REPAIR-001", "vehicleIdentifier": "SYNTHETIC-VEHICLE-01",
        "repairDescription": "Integration test repair inspection",
    }
    garage = client.post("/api/garages/claim-declarations", json=garage_payload, headers=auth("garages"))
    assert quote.status_code == 200
    assert garage.status_code == 202 and garage.json()["garageStatus"] == "received"
    quote_id = quote.json()["quoteId"]
    declaration_id = garage.json()["declarationId"]
    with SessionLocal() as db:
        quote_row = db.get(QuoteRecord, quote_id)
        garage_row = db.get(GarageOrderRecord, declaration_id)
        operations = db.scalars(select(ProcessingLog).where(
            ProcessingLog.correlation_id.in_([quote.headers["x-correlation-id"], garage.headers["x-correlation-id"]])
        )).all()
        audit_types = db.scalars(select(SecurityEvent.event_type).where(
            SecurityEvent.detail.contains(quote_id) | SecurityEvent.detail.contains("INTEGRATION-REPAIR-001")
        )).all()
        assert quote_row and quote_row.partner_id == "digital-platforms" and quote_row.annual_premium == quote.json()["annualPremium"]
        assert garage_row and garage_row.partner_id == "garages" and garage_row.status == "received"
        assert {item.operation for item in operations} >= {"quote_calculation", "claim_submission"}
        assert {"quote_created", "garage_order_received"}.issubset(set(audit_types))
    dashboard = client.get("/")
    assert dashboard.status_code == 200 and "Quotes stored" in dashboard.text and "quote_calculation" in dashboard.text
    audit_page = client.get("/audit?partner_id=garages")
    assert audit_page.status_code == 200 and "INTEGRATION-REPAIR-001" in audit_page.text
    with SessionLocal() as db:
        db.execute(delete(QuoteRecord).where(QuoteRecord.quote_id == quote_id))
        db.execute(delete(GarageOrderRecord).where(GarageOrderRecord.declaration_id == declaration_id))
        db.execute(delete(ProcessingLog).where(ProcessingLog.correlation_id.in_(
            [quote.headers["x-correlation-id"], garage.headers["x-correlation-id"]]
        )))
        events = db.scalars(select(SecurityEvent).where(SecurityEvent.detail.contains(quote_id)
            | SecurityEvent.detail.contains("INTEGRATION-REPAIR-001"))).all()
        for event in events: db.delete(event)
        db.commit()


def test_partner_activation_is_persistent_and_revokes_existing_access(monkeypatch) -> None:
    from app.database.models import PartnerCredential
    from app.services.gateway import validate_token

    partner = next(p for p in PARTNERS if p.partner_id == "garages")
    token = issue_token(partner)
    monkeypatch.setattr(settings, "security_admin_token", "integration-admin-token")
    headers = {"X-Security-Admin-Token": "integration-admin-token"}
    with TestClient(app) as test_client:
        disabled = test_client.post("/api/compliance/partners/garages/active?active=false", headers=headers)
        with SessionLocal() as db:
            row = db.get(PartnerCredential, "garages")
            assert disabled.status_code == 200 and row is not None and row.active is False
        assert validate_token(token) is None
        denied = test_client.post("/api/garages/claim-declarations", json={
            "garageId": "garage-network-demo", "claimReference": "BLOCKED-CLAIM",
            "repairOrderReference": "BLOCKED-ORDER", "vehicleIdentifier": "SYNTHETIC-VEHICLE",
            "repairDescription": "Not dispatched while inactive",
        }, headers={"Authorization": f"Bearer {token}"})
        dashboard = test_client.get("/")
        enabled = test_client.post("/api/compliance/partners/garages/active?active=true", headers=headers)
        with SessionLocal() as db:
            row = db.get(PartnerCredential, "garages")
            audit_types = db.scalars(select(SecurityEvent.event_type).where(
                SecurityEvent.event_type.in_(["partner_disabled", "partner_activated"]),
                SecurityEvent.partner_id == "garages",
            ).order_by(SecurityEvent.id.desc()).limit(2)).all()
            assert row is not None and row.active is True
            assert {"partner_disabled", "partner_activated"}.issubset(set(audit_types))
        assert denied.status_code == 401
        assert enabled.status_code == 200 and '5 / 6' in dashboard.text
    with TestClient(app) as restarted_client:
        refreshed = restarted_client.get("/partners")
        assert refreshed.status_code == 200
        garage_card = refreshed.text.split('id="garages"', 1)[1].split("</article>", 1)[0]
        assert 'data-active="true"' in garage_card


def test_flow_matrix_has_four_directions_and_existing_partner_links() -> None:
    flows = get_flow_matrix()
    assert [flow.id for flow in flows] == [
        "damage-assessment", "telematics-feed", "instant-quote", "garage-claim-declaration"
    ]
    assert [flow.direction for flow in flows] == ["Inbound", "Inbound", "Outbound", "Outbound"]
    assert flows[2].partner_ids == ("digital-platforms", "banks")
    assert flows[3].partner_ids == ("garages",)
    api_flows = client.get("/api/flows")
    assert api_flows.status_code == 200
    assert api_flows.json()[2]["service"] == "POST /quotes/auto"


def test_flow_matrix_website_and_quote_schema_are_available() -> None:
    page = client.get("/flows")
    assert page.status_code == 200
    assert "Insurance services" in page.text
    assert "Request quote through Gateway" in page.text
    assert page.text.count("data-flow=") == 4
    assert "expert-report" not in page.text
    schema = app.openapi()["components"]["schemas"]
    quote_schema = schema["QuoteRequest"]
    assert quote_schema["properties"]["coverage"]["enum"] == ["TIERS", "TOUS_RISQUES"]
    vehicle_schema = schema[quote_schema["properties"]["vehicle"]["$ref"].rsplit("/", 1)[-1]]
    assert "registrationYear" in vehicle_schema["properties"]
