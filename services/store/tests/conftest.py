import os

import pytest
import redis
from fastapi.testclient import TestClient

from src.db import make_pool
from src.main import create_app
from src.migrate import migrate

DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://idea:idea@localhost:5432/idea_test")
REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")
HASH = "scrypt$" + "x" * 40


@pytest.fixture(scope="session")
def pool():
    p = make_pool(DB_URL)
    with p.connection() as c:
        c.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        c.commit()
    migrate(p)
    yield p
    p.close()


@pytest.fixture()
def redis_client():
    r = redis.Redis.from_url(REDIS_URL)
    r.flushdb()
    yield r
    r.flushdb()


@pytest.fixture()
def client(pool, redis_client):
    with pool.connection() as c:
        c.execute("TRUNCATE users, runs RESTART IDENTITY CASCADE")
        c.commit()
    return TestClient(create_app(pool, redis_client))


PROFILE = {"skills": ["Python", "react"], "hours_per_week": 10, "weeks_available": 12, "team_size": 2,
           "compute": "laptop", "goal": "portfolio", "interests": ["education"]}


@pytest.fixture()
def user(client):
    return client.post("/users", json={"email": "Ann@Example.com", "password_hash": HASH}).json()


@pytest.fixture()
def idea(client, user):
    return client.post(f"/users/{user['id']}/ideas", json={"title": "Study planner", "text": "An app that ..."}).json()


def verdict_payload(verdict="GO", score=70.5, scores=None, conf=0.8):
    dims = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
    vals = scores or [3.5, 2.0, 3.0, 4.0, 3.5, 4.5]
    return {"verdict": verdict, "stability": "BORDERLINE", "score": score, "confidence": 0.74,
            "versions": {"rubrics": "r5"},
            "scores": [{"dimension": d, "score": s, "confidence": conf, "evidence_ids": [f"card_{i}#c0"]}
                       for i, (d, s) in enumerate(zip(dims, vals))]}
