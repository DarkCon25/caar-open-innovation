"""Phase 4 security, quota, Core resilience and monitoring scenarios."""
import base64
import hashlib
import hmac
import json
import time
from dataclasses import replace

from fastapi.testclient import TestClient
import pytest

from app.core.config import settings
from app.main import app
from app.services import gateway
from app.services.gateway import PARTNERS, issue_token, reset_state
from app.legacy.adapter import CircuitBreaker, CoreUnavailable, core_adapter

client = TestClient(app)
QUOTE = {"coverage":"TIERS","vehicle":{"registrationYear":2022,"brand":"Renault","model":"Clio","fiscalPower":6},"driver":{"birthDate":"1998-05-10","licenseDate":"2018-06-15","wilaya":"Annaba"}}


def auth(partner_id="digital-platforms"):
    p = next(p for p in PARTNERS if p.partner_id == partner_id)
    return {"Authorization":f"Bearer {issue_token(p)}"}


def admin_auth():
    return {"X-Security-Admin-Token": settings.security_admin_token}


@pytest.fixture(autouse=True)
def clean_state():
    reset_state()
    core_adapter.breaker.state = "closed"; core_adapter.breaker.failures = 0; core_adapter.breaker.opened_at = 0; core_adapter.breaker._probe_in_flight = False
    core_adapter.forwarded = 0
    yield


def test_oauth_client_credentials_issues_token_and_invalid_credentials_rejected():
    p = PARTNERS[0]
    ok = client.post("/oauth/token", data={"grant_type":"client_credentials","client_id":p.client_id,"client_secret":settings.ouedkniss_client_secret})
    assert ok.status_code == 200 and ok.json()["token_type"] == "bearer"
    quote = client.post("/quotes/auto", json=QUOTE, headers={"Authorization": f"Bearer {ok.json()['access_token']}"})
    assert quote.status_code == 200 and quote.json()["currency"] == "DZD"
    bad = client.post("/oauth/token", data={"grant_type":"client_credentials","client_id":p.client_id,"client_secret":"wrong"})
    assert bad.status_code == 401


def test_invalid_and_expired_jwt_return_401():
    assert client.post("/quotes/auto", json=QUOTE, headers={"Authorization":"Bearer not.a.jwt"}).status_code == 401
    token = issue_token(PARTNERS[0]); head, body, _ = token.split(".")
    claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))); claims["exp"] = int(time.time()) - 1
    payload = base64.urlsafe_b64encode(json.dumps(claims,separators=(",",":")).encode()).rstrip(b"=").decode()
    message = f"{head}.{payload}"
    signature = base64.urlsafe_b64encode(hmac.new(settings.gateway_signing_secret.encode(),message.encode(),hashlib.sha256).digest()).rstrip(b"=").decode()
    expired = f"{message}.{signature}"
    assert client.post("/quotes/auto", json=QUOTE, headers={"Authorization":f"Bearer {expired}"}).status_code == 401
    assert client.post("/quotes/auto", json=QUOTE).status_code == 401


def test_correct_scope_quote_success_and_insufficient_scope():
    ok = client.post("/quotes/auto", json=QUOTE, headers=auth())
    assert ok.status_code == 200 and ok.json()["annualPremium"] == 45000
    denied = client.post("/quotes/auto", json=QUOTE, headers=auth("garages"))
    assert denied.status_code == 403


def test_invalid_quote_request_returns_400():
    response = client.post("/quotes/auto", json={**QUOTE,"coverage":"BAD"}, headers=auth())
    assert response.status_code == 400


def test_partner_quota_returns_429_retry_after(monkeypatch):
    from app.database.database import SessionLocal
    from app.database.models import SecurityEvent
    from sqlalchemy import select
    partner = PARTNERS[0]
    monkeypatch.setitem(gateway._by_id, partner.partner_id, replace(partner, limit=1))
    first = client.post("/quotes/auto", json=QUOTE, headers=auth())
    second = client.post("/quotes/auto", json=QUOTE, headers=auth())
    assert first.status_code == 200 and second.status_code == 429
    assert int(second.headers["Retry-After"]) >= 1
    with SessionLocal() as db:
        event = db.scalar(select(SecurityEvent).where(
            SecurityEvent.event_type == "rate_limit_violation",
            SecurityEvent.partner_id == partner.partner_id,
        ).order_by(SecurityEvent.id.desc()))
        assert event is not None


def test_10000_traffic_scenario_only_forwards_allowed_requests():
    response = client.post("/api/gateway/demo/traffic", headers=auth())
    data = response.json()
    assert response.status_code == 200
    assert data["attempts"] == 10_000 and data["accepted"] == PARTNERS[0].limit
    assert data["rejected429"] == 10_000 - PARTNERS[0].limit
    assert data["forwardedToCore"] == PARTNERS[0].limit
    assert core_adapter.forwarded == PARTNERS[0].limit
    live_partner = next(p for p in gateway.partner_data() if p["id"] == "digital-platforms")
    assert live_partner["used"] == 1  # only the authenticated demo route itself used the live quota
    assert client.post("/quotes/auto", json=QUOTE, headers=auth()).status_code == 200


def test_timeout_unavailable_and_open_circuit_return_503(monkeypatch):
    monkeypatch.setattr(settings, "simulated_core_mode", "slow")
    monkeypatch.setattr(settings, "core_request_timeout_seconds", .01)
    assert client.post("/quotes/auto", json=QUOTE, headers=auth()).status_code == 503
    monkeypatch.setattr(settings, "simulated_core_mode", "unavailable")
    monkeypatch.setattr(settings, "core_request_timeout_seconds", 1.0)
    assert client.post("/quotes/auto", json=QUOTE, headers=auth()).status_code == 503
    assert client.post("/quotes/auto", json=QUOTE, headers=auth()).status_code == 503
    monkeypatch.setattr(settings, "circuit_failure_threshold", 1)
    assert client.post("/quotes/auto", json=QUOTE, headers=auth()).status_code == 503
    assert core_adapter.breaker.state == "open"
    attempts_before_open_call = core_adapter.forwarded
    assert client.post("/quotes/auto", json=QUOTE, headers=auth()).status_code == 503
    assert core_adapter.forwarded == attempts_before_open_call


def test_half_open_circuit_allows_only_one_recovery_probe(monkeypatch):
    breaker = CircuitBreaker()
    breaker.state = "open"
    breaker.opened_at = time.monotonic() - 20
    monkeypatch.setattr(settings, "circuit_recovery_seconds", 1)
    breaker.before_call()
    assert breaker.state == "half-open"
    with pytest.raises(CoreUnavailable):
        breaker.before_call()
    breaker.success()
    assert breaker.state == "closed"


def test_structured_audit_and_dashboard_show_real_runtime_counts(caplog):
    settings.security_admin_token = "test-admin-token"
    client.post("/quotes/auto", json=QUOTE, headers=auth())
    client.post("/quotes/auto", json=QUOTE)
    assert "authentication_failure" in caplog.text
    assert settings.ouedkniss_client_secret not in caplog.text
    assert issue_token(PARTNERS[0]) not in caplog.text
    page = client.get("/gateway")
    assert page.status_code == 200 and "API Testing Console" in page.text
    assert 'value="/health"' in page.text and "POST /quotes/auto" in page.text
    assert "Bearer token / JWT" in page.text and "Request body" in page.text
    data = client.get("/api/gateway/status", headers=admin_auth()).json()
    assert data["requests"]["requests_successful"] == 1
    assert data["requests"]["authentication_failure"] == 1


def test_core_success_and_dashboard_partner_data_are_dynamic():
    settings.security_admin_token = "test-admin-token"
    assert client.post("/quotes/auto", json=QUOTE, headers=auth()).status_code == 200
    response = client.get("/api/gateway/partners", headers=admin_auth())
    assert response.status_code == 200
    ouedkniss = next(p for p in response.json() if p["id"] == "digital-platforms")
    assert ouedkniss["used"] == 1 and ouedkniss["limit"] == PARTNERS[0].limit
