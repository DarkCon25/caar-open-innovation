import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.monitoring import Monitor


@pytest.mark.parametrize("status,category", [
    (200,"2xx"),(201,"2xx"),(202,"2xx"),(204,"2xx"),
    (400,"4xx"),(401,"4xx"),(403,"4xx"),(404,"4xx"),(422,"4xx"),(429,"4xx"),
    (500,"5xx"),(501,"5xx"),(502,"5xx"),(503,"5xx"),(504,"5xx"),
    (301,"other"),(304,"other"),(99,"other"),(600,"5xx"),
])
def test_status_classification(status, category):
    monitor = Monitor()
    monitor.request(status, 3.5, "digital-platforms", "/quotes/auto")
    result = monitor.snapshot()
    assert result["requests"][category] == 1
    assert result["requests"][f"http_{status}"] == 1
    assert result["requests"]["quotes_received"] == 1


def test_latency_summary_includes_average_median_tail_percentiles_and_bounds():
    monitor = Monitor()
    for duration in range(1, 101): monitor.request(200, duration, "banks", "/quotes/auto")
    result = monitor.snapshot()["latency"]
    assert result == {"count":100,"min_ms":1,"max_ms":100,"average_ms":50.5,"median_ms":50,"p95_ms":95,"p99_ms":99}


def test_empty_latency_summary_is_defined():
    assert Monitor().snapshot()["latency"]["count"] == 0


def test_core_metrics_are_separate_from_http_metrics():
    monitor=Monitor(); monitor.core_call(12,"success"); monitor.core_call(2000,"timeout")
    assert monitor.snapshot()["core"]["counts"] == {"calls":2,"success":1,"timeout":1}


def test_partner_status_counters_are_grouped():
    monitor=Monitor(); monitor.request(200,1,"banks","/quotes/auto"); monitor.request(429,2,"banks","/quotes/auto")
    assert monitor.snapshot()["partners"]["banks"] == {"200":1,"requests":2,"429":1}


def test_gateway_admission_decisions_are_distinguished():
    monitor=Monitor(); monitor.gateway_decision("accepted"); monitor.gateway_decision("rejected_quota")
    assert monitor.snapshot()["requests"] == {"accepted":1,"rejected_quota":1}


def test_reset_clears_all_metric_families():
    monitor=Monitor(); monitor.request(200,5,"banks","/quotes/auto"); monitor.core_call(4,"success"); monitor.gateway_decision("accepted")
    monitor.reset()
    result=monitor.snapshot()
    assert result["requests"] == {} and result["partners"] == {} and result["core"]["counts"] == {}


def test_sample_storage_is_bounded():
    monitor=Monitor(sample_limit=5)
    for n in range(20): monitor.request(200,n,"banks","/quotes/auto")
    assert monitor.snapshot()["latency"]["count"] == 5


def test_metrics_endpoint_requires_admin_token(monkeypatch):
    monkeypatch.setattr(settings, "security_admin_token", "phase6-test-secret")
    with TestClient(app) as client:
        assert client.get("/internal/metrics").status_code == 403


def test_legacy_gateway_status_and_partner_registry_require_admin(monkeypatch):
    monkeypatch.setattr(settings, "security_admin_token", "phase6-test-secret")
    with TestClient(app) as client:
        assert client.get("/api/gateway/status").status_code == 403
        assert client.get("/api/gateway/partners").status_code == 403


def test_internal_health_and_core_controls_require_admin(monkeypatch):
    monkeypatch.setattr(settings, "security_admin_token", "phase6-test-secret")
    with TestClient(app) as client:
        assert client.get("/internal/health").status_code == 403
        assert client.put("/internal/simulation/core-mode?mode=unavailable").status_code == 403


def test_metrics_endpoint_returns_http_and_core_metrics_for_admin(monkeypatch):
    monkeypatch.setattr(settings, "security_admin_token", "phase6-test-secret")
    with TestClient(app) as client:
        response=client.get("/internal/metrics", headers={"X-Security-Admin-Token":"phase6-test-secret"})
    assert response.status_code == 200
    assert {"monitoring","gateway","core"}.issubset(response.json())


def test_gateway_dashboard_renders_measured_metrics():
    with TestClient(app) as client:
        response=client.get("/gateway")
    assert response.status_code == 200
    assert "Average response time" in response.text
