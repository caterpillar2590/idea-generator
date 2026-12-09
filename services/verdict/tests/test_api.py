import os
os.environ["VERDICT_CONFIG"] = "../../config/verdict.json"
from fastapi.testclient import TestClient
from src.main import app

c = TestClient(app)
BODY = {"goal": "portfolio",
        "scores": {d: {"score": s, "confidence": 0.8, "evidence_ids": ["c#0"]}
                   for d, s in zip(["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"],
                                   [3.5, 2.0, 3.0, 4.0, 3.5, 4.5])},
        "gates_input": {"n_sources": 5, "n_platforms": 3, "estimated_hours": 100, "available_hours": 120}}


def test_health_ready():
    assert c.get("/health").status_code == 200 and c.get("/ready").status_code == 200


def test_verdict_endpoint():
    r = c.post("/verdict", json=BODY).json()
    assert r["verdict"] == "GO" and r["stability"] == "BORDERLINE"


def test_whatif_endpoint():
    assert c.post("/whatif", json=BODY).json()["what_would_make_go"]


def test_rejects_missing_dimension():
    b = {**BODY, "scores": {k: v for k, v in list(BODY["scores"].items())[:5]}}
    assert c.post("/verdict", json=b).status_code == 422
