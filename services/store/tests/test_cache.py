from src import cache as ck

KEY = {"idea_id": "idea_1", "idea_version": 1, "profile_version": 1, "rubric_version": "r5", "config_version": "c1"}


def test_key_contains_all_versions():
    k = ck.verdict_key("idea_1", 2, 3, "r5", "c1")
    assert all(part in k for part in ("idea_1", "v2", "p3", "rr5", "cc1"))


def test_changing_any_version_changes_key():
    base = ck.verdict_key("i", 1, 1, "r5", "c1")
    assert len({base, ck.verdict_key("i", 2, 1, "r5", "c1"), ck.verdict_key("i", 1, 2, "r5", "c1"),
                ck.verdict_key("i", 1, 1, "r6", "c1"), ck.verdict_key("i", 1, 1, "r5", "c2")}) == 5


def test_retrieval_key_is_stable_for_filter_order():
    a = ck.retrieval_key("q", {"niche": "x", "source": "hn"}, "kb1")
    b = ck.retrieval_key("q", {"source": "hn", "niche": "x"}, "kb1")
    assert a == b and a != ck.retrieval_key("q", {}, "kb1") and a != ck.retrieval_key("q", {"niche": "x", "source": "hn"}, "kb2")


def test_miss_then_hit_with_visible_header(client):
    r = client.post("/cache/verdict/get", json=KEY)
    assert r.headers["X-Cache"] == "MISS" and r.json()["hit"] is False
    client.put("/cache/verdict", json={**KEY, "value": {"verdict": "GO"}})
    r = client.post("/cache/verdict/get", json=KEY)
    assert r.headers["X-Cache"] == "HIT" and r.json()["value"] == {"verdict": "GO"}


def test_old_answer_not_served_after_profile_or_rubric_change(client):
    client.put("/cache/verdict", json={**KEY, "value": {"verdict": "GO"}})
    for change in ({"profile_version": 2}, {"rubric_version": "r6"}, {"config_version": "c2"}, {"idea_version": 2}):
        assert client.post("/cache/verdict/get", json={**KEY, **change}).json()["hit"] is False


def test_ttl_is_applied(client, redis_client):
    k = client.put("/cache/verdict", json={**KEY, "value": {}, "ttl": 60}).json()["key"]
    assert 0 < redis_client.ttl(k) <= 60


def test_stats_and_metrics_count_hits_and_misses(client):
    client.post("/cache/verdict/get", json=KEY)                      # miss
    client.put("/cache/verdict", json={**KEY, "value": {"v": 1}})
    client.post("/cache/verdict/get", json=KEY)                      # hit
    client.post("/cache/verdict/get", json=KEY)                      # hit
    st = client.get("/cache/stats").json()["verdict"]
    assert (st["hits"], st["misses"]) == (2, 1) and st["hit_rate"] == round(2 / 3, 4)
    assert 'cache_hits_total{namespace="verdict"} 2' in client.get("/metrics").text


def test_retrieval_cache_roundtrip(client):
    body = {"query": "slow export", "filters": {"niche": "devtools"}, "kb_version": "kb1"}
    assert client.post("/cache/retrieval/get", json=body).json()["hit"] is False
    client.put("/cache/retrieval", json={**body, "value": [{"evidence_id": "card_1#c0"}]})
    assert client.post("/cache/retrieval/get", json=body).json()["value"][0]["evidence_id"] == "card_1#c0"


def test_new_idea_version_invalidates_cached_verdicts(client, user, idea):
    key = {**KEY, "idea_id": idea["id"]}
    client.put("/cache/verdict", json={**key, "value": {"verdict": "GO"}})
    client.post(f"/ideas/{idea['id']}/versions", json={"text": "changed"})
    assert client.post("/cache/verdict/get", json=key).json()["hit"] is False


def test_explicit_invalidation(client):
    client.put("/cache/verdict", json={**KEY, "value": {}})
    assert client.delete("/cache/verdict/idea_1").json()["deleted"] == 1


def test_cache_requires_all_versions(client):
    assert client.post("/cache/verdict/get", json={"idea_id": "i", "idea_version": 1}).status_code == 422


def test_health_and_ready(client):
    assert client.get("/health").status_code == 200
    r = client.get("/ready")
    assert r.status_code == 200 and r.json()["postgres"] and r.json()["redis"]
