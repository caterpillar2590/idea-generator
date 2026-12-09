from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_health_and_ui():
    assert client.get("/health").status_code == 200
    response = client.get("/")
    assert response.status_code == 200
    assert "Idea Generator" in response.text
