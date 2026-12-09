import pytest
from fastapi.testclient import TestClient

from src.main import create_app
from .conftest import HN


@pytest.fixture()
def client(fetcher):
    return TestClient(create_app(fetcher))


def test_health_ready_lists_allowed_domains(client):
    assert client.get("/health").json() == {"status": "alive"}
    assert "api.github.com" in client.get("/ready").json()["domains"]


def test_fetch_ok(client, net):
    net.add(f"{HN}/item/5.json", json={"id": 5})
    r = client.post("/fetch", json={"connector": "hackernews", "params": {"item": 5}, "run_id": "run_1"})
    assert r.status_code == 200 and r.json()["content"] == {"id": 5}


def test_error_shape_and_status(client):
    r = client.post("/fetch", json={"url": "https://evil.com/x"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "domain_not_allowed"


def test_retry_after_header_on_429(make, net, cfg):
    cfg["domains"]["api.github.com"].update(rate_per_sec=0.01, burst=1)
    c = TestClient(create_app(make(cfg)))
    net.add("https://api.github.com/repos/a/b", json={}), net.add("https://api.github.com/repos/a/c", json={})
    c.post("/fetch", json={"connector": "github", "params": {"repo": "a/b"}})
    r = c.post("/fetch", json={"connector": "github", "params": {"repo": "a/c"}})
    assert r.status_code == 429 and int(r.headers["retry-after"]) >= 100


def test_must_send_exactly_one_target(client):
    assert client.post("/fetch", json={}).status_code == 422
    assert client.post("/fetch", json={"connector": "hackernews", "url": "https://api.github.com/"}).status_code == 422


def test_unknown_connector_name_rejected_by_schema(client):
    assert client.post("/fetch", json={"connector": "twitter"}).status_code == 422


def test_metrics_endpoint(client, net):
    client.post("/fetch", json={"url": "https://evil.com/x"})
    assert 'fetch_total{result="domain_not_allowed"} 1' in client.get("/metrics").text
