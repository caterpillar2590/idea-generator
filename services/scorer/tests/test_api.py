from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_score_without_evidence_returns_zero_confidence():
    response = client.post("/score", json={"dimension": "demand_pain", "idea": "Example"})

    assert response.status_code == 200
    assert response.json()["score"] == 0
    assert response.json()["confidence"] == 0
    assert response.json()["reason"] == "insufficient evidence"


def test_score_reports_unique_evidence_sources():
    response = client.post(
        "/score",
        json={
            "dimension": "demand_pain",
            "idea": "Example",
            "evidence": [{"evidence_id": "ev-1"}, {"evidence_id": "ev-1"}, {"evidence_id": "ev-2"}],
        },
    )

    result = response.json()
    assert response.status_code == 200
    assert result["evidence_ids"] == ["ev-1", "ev-1", "ev-2"]
    assert result["features"]["n_sources"] == 2
