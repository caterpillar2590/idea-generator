from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_validate_workflow_and_budget():
    response = client.post("/validate", json={
        "run_id": "run_1",
        "kind": "validate",
        "payload": {"idea": "Study planner"},
        "max_steps": 20,
        "max_cost_usd": 1.0,
    })
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done"
    assert len(body["steps"]) == 8


def test_zero_budget_is_rejected():
    response = client.post("/discover", json={
        "run_id": "run_2",
        "kind": "discover",
        "max_cost_usd": 0,
    })
    assert response.status_code == 402
