from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_health_and_ui():
    assert client.get("/health").status_code == 200
    response = client.get("/")
    assert response.status_code == 200
    assert "Idea Generator" in response.text


def test_create_idea_proxies_validated_payload(monkeypatch):
    calls = []

    def fake_proxy(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return {"id": "idea_1"}

    monkeypatch.setattr("src.main.proxy", fake_proxy)
    response = client.post(
        "/users/user_1/ideas",
        json={"title": "Study planner", "text": "A planner for students"},
    )

    assert response.status_code == 201
    assert calls == [
        (
            "POST",
            "http://store/users/user_1/ideas",
            {"json": {"title": "Study planner", "text": "A planner for students", "source": "own"}},
        )
    ]


def test_compare_ideas_proxies_both_ids(monkeypatch):
    calls = []

    def fake_proxy(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return {"dimensions": []}

    monkeypatch.setattr("src.main.proxy", fake_proxy)
    response = client.get("/compare", params={"a": "idea_1", "b": "idea_2"})

    assert response.status_code == 200
    assert calls == [
        ("GET", "http://store/compare", {"params": {"a": "idea_1", "b": "idea_2"}})
    ]


def test_read_and_version_idea_proxy_to_store(monkeypatch):
    calls = []

    def fake_proxy(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return {"id": "idea_1"}

    monkeypatch.setattr("src.main.proxy", fake_proxy)
    detail = client.get("/ideas/idea_1")
    version = client.post("/ideas/idea_1/versions", json={"text": "A narrower concept"})

    assert detail.status_code == 200
    assert version.status_code == 201
    assert calls == [
        ("GET", "http://store/ideas/idea_1", {}),
        ("POST", "http://store/ideas/idea_1/versions", {"json": {"text": "A narrower concept"}}),
    ]
