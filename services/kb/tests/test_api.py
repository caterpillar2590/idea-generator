from fastapi.testclient import TestClient
from src.main import app


client = TestClient(app)


def test_search_requires_evidence():
    response = client.post("/search", json={"query": "developer export"})
    assert response.status_code == 200
    assert "results" in response.json()


def test_ingest_and_search():
    card = {"id": "card_test", "name": "ExportTool", "summary": "Export is slow",
            "source": "hackernews", "url": "https://example.com"}
    assert client.post("/cards", json=card).status_code == 201
    response = client.post("/search", json={"query": "slow export"})
    assert response.status_code == 200
