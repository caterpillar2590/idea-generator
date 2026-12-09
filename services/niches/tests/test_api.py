from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_put_niche_uses_path_id_and_lists_niche():
    response = client.put(
        "/niches/food-delivery",
        json={"id": "ignored", "name": "Food delivery", "size": 20, "trend_slope": 1.5},
    )

    assert response.status_code == 200
    assert response.json()["id"] == "food-delivery"
    assert client.get("/niches").json()["niches"][0]["id"] == "food-delivery"


def test_ready_reports_current_niche_count():
    assert client.get("/ready").json()["niches"] >= 0
