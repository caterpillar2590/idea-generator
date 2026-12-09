from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_score_without_evidence_returns_zero_confidence():
    response = client.post(
        "/score",
        json={"dimension": "demand_pain", "rubric_version": "rubric@v1", "idea": "Example"},
    )

    assert response.status_code == 200
    assert response.json()["score"] == 0
    assert response.json()["confidence"] == 0
    assert response.json()["model"] == "deterministic-fallback@v1"


def test_score_with_evidence_preserves_rubric_and_evidence():
    response = client.post(
        "/score",
        json={
            "dimension": "demand_pain",
            "rubric_version": "rubric@v2",
            "idea": "Example",
            "evidence_ids": ["ev-1", "ev-2"],
        },
    )

    result = response.json()
    assert response.status_code == 200
    assert result["score"] == 3.0
    assert result["evidence_ids"] == ["ev-1", "ev-2"]
    assert result["rubric_version"] == "rubric@v2"
