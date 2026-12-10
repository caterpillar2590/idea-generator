from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_generate_requires_evidence():
    response = client.post("/generate", json={"niche": "education"})

    assert response.status_code == 200
    assert response.json() == {"ideas": [], "reason": "No gap evidence is available"}


def test_generate_returns_evidence_and_respects_debate_rounds():
    response = client.post(
        "/generate",
        json={"niche": "education", "evidence_ids": ["ev-1"], "max_rounds": 2},
    )

    assert response.status_code == 200
    idea = response.json()["ideas"][0]
    assert idea["evidence_ids"] == ["ev-1"]
    assert idea["rounds"] == 2
