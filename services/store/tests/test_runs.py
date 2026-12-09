def _run(client, user, idea=None, kind="validate"):
    return client.post("/runs", json={"user_id": user["id"], "kind": kind,
                                      "idea_id": idea["id"] if idea else None}).json()


def test_run_lifecycle(client, user, idea):
    run = _run(client, user, idea)
    assert run["status"] == "running" and run["finished_at"] is None
    done = client.patch(f"/runs/{run['id']}", json={"status": "done"}).json()
    assert done["status"] == "done" and done["finished_at"] is not None


def test_run_unknown_user_404(client):
    assert client.post("/runs", json={"user_id": "u_x", "kind": "discover"}).status_code == 404


def test_approval_flow_approve(client, user):
    run = _run(client, user)
    a = client.post(f"/runs/{run['id']}/approvals", json={"action": "deep search", "cost_usd": 0.42}).json()
    assert a["decision"] == "pending" and client.get(f"/runs/{run['id']}").json()["status"] == "waiting_approval"
    client.post(f"/approvals/{a['id']}/decision", json={"decision": "approved"})
    assert client.get(f"/runs/{run['id']}").json()["status"] == "running"


def test_approval_flow_decline_stops_run(client, user):
    run = _run(client, user)
    a = client.post(f"/runs/{run['id']}/approvals", json={"action": "deep search", "cost_usd": 1.0}).json()
    client.post(f"/approvals/{a['id']}/decision", json={"decision": "declined"})
    assert client.get(f"/runs/{run['id']}").json()["status"] == "stopped"


def test_approval_cannot_be_decided_twice(client, user):
    run = _run(client, user)
    a = client.post(f"/runs/{run['id']}/approvals", json={"action": "x", "cost_usd": 0}).json()
    assert client.post(f"/approvals/{a['id']}/decision", json={"decision": "approved"}).status_code == 200
    assert client.post(f"/approvals/{a['id']}/decision", json={"decision": "declined"}).status_code == 409
    assert client.post("/approvals/9999/decision", json={"decision": "approved"}).status_code == 404


def test_trace_index_upsert(client, user):
    run = _run(client, user)
    client.put(f"/runs/{run['id']}/trace-index", json={"cost_usd": 0.01, "latency_ms": 900, "status": "running"})
    t = client.put(f"/runs/{run['id']}/trace-index", json={"cost_usd": 0.03, "latency_ms": 2100, "status": "done"}).json()
    assert t["cost_usd"] == 0.03 and t["status"] == "done"
    assert client.get(f"/runs/{run['id']}/trace-index").json()["latency_ms"] == 2100
