from .conftest import PROFILE, verdict_payload


def test_create_idea_has_version_1(client, idea):
    assert idea["latest_version"] == 1
    vs = client.get(f"/ideas/{idea['id']}/versions").json()
    assert [v["version"] for v in vs] == [1] and vs[0]["verdict"] is None


def test_add_versions_increment(client, idea):
    v2 = client.post(f"/ideas/{idea['id']}/versions", json={"text": "narrower"}).json()
    v3 = client.post(f"/ideas/{idea['id']}/versions", json={"text": "even narrower"}).json()
    assert (v2["version"], v3["version"]) == (2, 3)
    assert client.get(f"/ideas/{idea['id']}").json()["latest_version"] == 3


def test_save_and_read_verdict_with_dimension_scores(client, user, idea):
    client.put(f"/users/{user['id']}/profile", json=PROFILE)
    r = client.post(f"/ideas/{idea['id']}/versions/1/verdict", json={"payload": verdict_payload()})
    assert r.status_code == 201
    body = r.json()
    assert body["verdict"] == "GO" and body["profile_version"] == 1 and body["rubric_version"] == "r5"
    assert len(body["dimension_scores"]) == 6
    got = client.get(f"/ideas/{idea['id']}/versions/1/verdict").json()
    assert got["payload"]["score"] == 70.5
    comp = next(d for d in got["dimension_scores"] if d["dimension"] == "competition")
    assert comp["score"] == 2.0 and comp["evidence"] == ["card_1#c0"]


def test_verdict_validation(client, idea):
    bad = client.post(f"/ideas/{idea['id']}/versions/1/verdict", json={"payload": {"verdict": "MAYBE"}})
    assert bad.status_code == 422
    unknown = client.post(f"/ideas/{idea['id']}/versions/1/verdict",
                          json={"payload": {"verdict": "GO", "scores": [{"dimension": "vibes", "score": 1, "confidence": 1}]}})
    assert unknown.status_code == 422


def test_verdict_for_missing_version_404(client, idea):
    r = client.post(f"/ideas/{idea['id']}/versions/9/verdict", json={"payload": verdict_payload()})
    assert r.status_code == 404


def test_db_rejects_out_of_range_score(client, idea):
    bad = verdict_payload(scores=[6, 2, 3, 4, 3.5, 4.5])
    assert client.post(f"/ideas/{idea['id']}/versions/1/verdict", json={"payload": bad}).status_code >= 400


def test_history_shows_latest_verdict_per_version(client, user, idea):
    iid = idea["id"]
    client.post(f"/ideas/{iid}/versions/1/verdict", json={"payload": verdict_payload("PIVOT", 55.0)})
    client.post(f"/ideas/{iid}/versions", json={"text": "v2"})
    client.post(f"/ideas/{iid}/versions/2/verdict", json={"payload": verdict_payload("GO", 73.5)})
    versions = client.get(f"/ideas/{iid}/versions").json()
    assert [(v["version"], v["verdict"]) for v in versions] == [(1, "PIVOT"), (2, "GO")]
    listing = client.get(f"/users/{user['id']}/ideas").json()
    assert listing[0]["latest_verdict"] == "GO" and listing[0]["latest_version"] == 2


def test_compare_two_ideas_on_six_dimensions(client, user, idea):
    other = client.post(f"/users/{user['id']}/ideas", json={"title": "B", "text": "t"}).json()
    client.post(f"/ideas/{idea['id']}/versions/1/verdict", json={"payload": verdict_payload()})
    client.post(f"/ideas/{other['id']}/versions/1/verdict",
                json={"payload": verdict_payload("NO-GO", 40, [1, 1, 1, 1, 1, 1])})
    r = client.get("/compare", params={"a": idea["id"], "b": other["id"]}).json()
    assert len(r["dimensions"]) == 6 and r["a"]["verdict"] == "GO" and r["b"]["verdict"] == "NO-GO"
    assert next(d for d in r["dimensions"] if d["dimension"] == "feasibility")["diff"] == 3.0


def test_compare_same_idea_422_and_no_verdict_404(client, user, idea):
    assert client.get("/compare", params={"a": idea["id"], "b": idea["id"]}).status_code == 422
    other = client.post(f"/users/{user['id']}/ideas", json={"title": "B", "text": "t"}).json()
    assert client.get("/compare", params={"a": idea["id"], "b": other["id"]}).status_code == 404


def test_conversation_turns_append(client, idea):
    iid = idea["id"]
    client.post(f"/ideas/{iid}/conversation/turns", json={"role": "assistant", "content": "Who is the user?"})
    client.post(f"/ideas/{iid}/conversation/turns", json={"role": "user", "content": "University students"})
    turns = client.get(f"/ideas/{iid}/conversation").json()["turns"]
    assert [t["role"] for t in turns] == ["assistant", "user"]


def test_insufficient_evidence_verdict_can_be_stored_without_score(client, idea):
    p = {"verdict": "INSUFFICIENT_EVIDENCE", "score": None, "reason": "Evidence gate failed", "scores": []}
    r = client.post(f"/ideas/{idea['id']}/versions/1/verdict", json={"payload": p})
    assert r.status_code == 201 and r.json()["score"] is None



def test_foreign_key_violation_is_clean_404_not_500(client, user):
    """The run repo checks the user but not idea_id, so the DB foreign key fires and the
    safety-net handler must turn it into a 404."""
    r = client.post("/runs", json={"user_id": user["id"], "kind": "validate", "idea_id": "idea_missing"})
    assert r.status_code == 404 and "referenced" in r.json()["detail"]
