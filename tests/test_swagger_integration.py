"""Swagger/OpenAPI contract and OAuth client-credentials integration checks."""

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


client = TestClient(app)

QUOTE = {
    "coverage": "TIERS",
    "vehicle": {"registrationYear": 2022, "brand": "Renault", "model": "Clio", "fiscalPower": 6},
    "driver": {"birthDate": "1998-05-10", "licenseDate": "2018-06-15", "wilaya": "Annaba"},
}


def test_swagger_and_openapi_are_available_without_basic_challenge() -> None:
    docs = client.get("/docs")
    schema_response = client.get("/openapi.json")
    assert docs.status_code == 200 and "swagger-ui" in docs.text.lower()
    assert schema_response.status_code == 200
    assert "basic" not in (docs.headers.get("www-authenticate") or "").lower()

    schema = schema_response.json()
    oauth = schema["components"]["securitySchemes"]["GatewayOAuth2"]
    assert oauth["type"] == "oauth2"
    assert "clientCredentials" in oauth["flows"]
    assert oauth["flows"]["clientCredentials"]["tokenUrl"] == "/oauth/token"
    assert schema["paths"]["/oauth/token"]["post"]["requestBody"]["content"].get(
        "application/x-www-form-urlencoded"
    )

    quote = schema["paths"]["/quotes/auto"]["post"]
    assert quote["security"] == [{"GatewayOAuth2": ["quote:write"]}]
    assert {"200", "400", "401", "403", "422", "429", "500", "503"}.issubset(quote["responses"])
    assert "Retry-After" in quote["responses"]["429"]["headers"]
    assert schema["paths"]["/health"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]


def test_swagger_oauth_client_credentials_basic_auth_issues_token_and_quote() -> None:
    token = client.post(
        "/oauth/token",
        data={"grant_type": "client_credentials", "scope": "quote:write"},
        auth=(settings.ouedkniss_client_id, settings.ouedkniss_client_secret),
    )
    assert token.status_code == 200
    assert token.json()["token_type"] == "bearer"
    assert "quote:write" in token.json()["scope"].split()

    quote = client.post(
        "/quotes/auto",
        json=QUOTE,
        headers={"Authorization": f"Bearer {token.json()['access_token']}"},
    )
    assert quote.status_code == 200
    assert quote.json()["currency"] == "DZD"
    assert quote.headers["X-API-Version"] == "v1.0.0"


def test_token_errors_and_quote_validation_are_structured_and_safe() -> None:
    invalid_credentials = client.post(
        "/oauth/token",
        data={"grant_type": "client_credentials"},
        auth=("invalid-client", "invalid-secret"),
    )
    assert invalid_credentials.status_code == 401
    assert invalid_credentials.json() == {"detail": "Invalid client credentials"}
    assert "basic" not in (invalid_credentials.headers.get("www-authenticate") or "").lower()

    malformed_quote = client.post(
        "/quotes/auto",
        content='{"coverage":"TIERS","vehicle":{"registrationYear":"private-input"}',
        headers={"Content-Type": "application/json"},
    )
    assert malformed_quote.status_code == 422
    assert "private-input" not in malformed_quote.text
