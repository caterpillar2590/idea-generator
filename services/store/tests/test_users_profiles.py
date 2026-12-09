from .conftest import HASH, PROFILE


def test_register_normalises_email_and_hides_hash(client, user):
    assert user["email"] == "ann@example.com" and "hash" not in user


def test_duplicate_email_is_409(client, user):
    r = client.post("/users", json={"email": "ann@example.com", "password_hash": HASH})
    assert r.status_code == 409


def test_bad_email_and_short_hash_rejected(client):
    assert client.post("/users", json={"email": "nope", "password_hash": HASH}).status_code == 422
    assert client.post("/users", json={"email": "a@b.co", "password_hash": "x"}).status_code == 422


def test_by_email_returns_hash_for_login(client, user):
    r = client.get("/users/by-email", params={"email": "ANN@example.com"}).json()
    assert r["id"] == user["id"] and r["hash"] == HASH


def test_unknown_user_404(client):
    assert client.get("/users/u_nope").status_code == 404


def test_profile_create_read_update(client, user):
    uid = user["id"]
    assert client.get(f"/users/{uid}/profile").status_code == 404
    p = client.put(f"/users/{uid}/profile", json=PROFILE).json()
    assert p["version"] == 1 and p["skills"] == ["python", "react"]    # cleaned and sorted
    p2 = client.put(f"/users/{uid}/profile", json={**PROFILE, "hours_per_week": 20}).json()
    assert p2["version"] == 2 and p2["hours_per_week"] == 20


def test_profile_version_does_not_bump_without_change(client, user):
    uid = user["id"]
    client.put(f"/users/{uid}/profile", json=PROFILE)
    again = client.put(f"/users/{uid}/profile", json={**PROFILE, "skills": ["React", "PYTHON"]}).json()
    assert again["version"] == 1


def test_profile_validation(client, user):
    uid = user["id"]
    for bad in ({"hours_per_week": -1}, {"goal": "fame"}, {"team_size": 0}, {"compute": "tpu"}):
        assert client.put(f"/users/{uid}/profile", json={**PROFILE, **bad}).status_code == 422


def test_profile_for_missing_user_404(client):
    assert client.put("/users/u_nope/profile", json=PROFILE).status_code == 404
