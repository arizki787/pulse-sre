from fastapi.testclient import TestClient

from main import ChaosConfig, app, state

client = TestClient(app)


def setup_function() -> None:
    state.chaos = ChaosConfig(ready=True, error_rate=0.0, extra_latency_ms=0)
    state.transactions.clear()


def test_healthz() -> None:
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_readyz_and_degraded_toggle() -> None:
    assert client.get("/readyz").status_code == 200

    res = client.post("/admin/chaos", json={"ready": False, "error_rate": 0.0, "extra_latency_ms": 0})
    assert res.status_code == 200
    assert client.get("/readyz").status_code == 503


def test_transaction_lifecycle() -> None:
    create_res = client.post(
        "/api/v1/transactions",
        json={"user_id": "usr_001", "amount": 50000, "currency": "IDR"},
    )
    assert create_res.status_code == 201
    tx = create_res.json()
    assert tx["status"] == "settled"
    assert tx["currency"] == "IDR"

    fetch_res = client.get(f"/api/v1/transactions/{tx['id']}")
    assert fetch_res.status_code == 200
    assert fetch_res.json()["id"] == tx["id"]


def test_chaos_error_injection() -> None:
    client.post("/admin/chaos", json={"ready": True, "error_rate": 1.0, "extra_latency_ms": 0})
    res = client.post(
        "/api/v1/transactions",
        json={"user_id": "usr_002", "amount": 10000, "currency": "IDR"},
    )
    assert res.status_code == 500


def test_metrics_endpoint() -> None:
    client.get("/healthz")
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "http_requests_total" in res.text
    assert "http_request_duration_seconds" in res.text
