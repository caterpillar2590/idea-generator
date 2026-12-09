from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_trace_summary_and_replay():
    trace = {
        "run_id": "run_test",
        "step_id": 1,
        "agent": "scorer",
        "kind": "llm_call",
        "input": {"dimension": "demand_pain"},
        "output": {"score": 3.5},
        "cost_usd": 0.01,
        "latency_ms": 100,
        "tokens_in": 20,
        "tokens_out": 10,
        "cache_hit": True,
    }
    assert client.post("/trace", json=trace).status_code == 201
    result = client.get("/runs/run_test/trace").json()
    assert result["summary"]["cost_usd"] == 0.01
    replay = client.post("/runs/run_test/replay")
    assert replay.status_code == 200
    assert replay.json()["status"] == "replayed"
