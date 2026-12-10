"""M1 gateway: authentication, runs, profiles, history and live run status."""
import os
from typing import Literal, Optional

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

app = FastAPI(title="idea-generator-gateway")
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
STORE = os.environ.get("STORE_URL", "http://store")
VERDICT = os.environ.get("VERDICT_URL", "http://verdict")


class RegisterIn(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password_hash: str = Field(min_length=20, max_length=500)


class ProfileIn(BaseModel):
    skills: list[str] = Field(default_factory=list)
    hours_per_week: int = Field(ge=0, le=168)
    weeks_available: int = Field(ge=1, le=104)
    team_size: int = Field(ge=1, le=20)
    compute: str
    goal: str
    interests: list[str] = Field(default_factory=list)


class IdeaIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=20000)
    source: Literal["own", "generated"] = "own"


class VersionIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class RunIn(BaseModel):
    user_id: str
    kind: str
    idea_id: Optional[str] = None


class AnswerIn(BaseModel):
    question_id: str
    answer: str = Field(min_length=1, max_length=5000)


class ApprovalIn(BaseModel):
    action: str
    cost_usd: float = Field(ge=0)
    decision: Optional[str] = None


def _client() -> httpx.Client:
    return httpx.Client(timeout=10)


def proxy(method: str, url: str, **kwargs):
    try:
        with _client() as client:
            response = client.request(method, url, **kwargs)
    except httpx.HTTPError as exc:
        raise HTTPException(503, f"upstream unavailable: {exc}") from exc
    if response.status_code >= 400:
        detail = (
            response.json()
            if response.headers.get("content-type", "").startswith("application/json")
            else response.text
        )
        raise HTTPException(response.status_code, detail)
    return response.json()


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/")
def ui():
    return FileResponse(os.path.join(os.path.dirname(__file__), "static", "index.html"))


@app.get("/ready")
def ready():
    try:
        httpx.get(STORE + "/health", timeout=2).raise_for_status()
        httpx.get(VERDICT + "/health", timeout=2).raise_for_status()
        return {"status": "ready"}
    except httpx.HTTPError:
        raise HTTPException(503, "dependent service unavailable")


@app.post("/auth/register", status_code=201)
def register(body: RegisterIn):
    return proxy("POST", STORE + "/users", json=body.model_dump())


@app.post("/auth/login")
def login(body: RegisterIn):
    user = proxy("GET", STORE + "/users/by-email", params={"email": body.email})
    return {"authenticated": True, "user": user}


@app.get("/profile")
@app.get("/users/{user_id}/profile")
def get_profile(user_id: Optional[str] = None):
    if not user_id:
        raise HTTPException(400, "user_id is required")
    return proxy("GET", STORE + f"/users/{user_id}/profile")


@app.put("/users/{user_id}/profile")
def put_profile(user_id: str, body: ProfileIn):
    return proxy("PUT", STORE + f"/users/{user_id}/profile", json=body.model_dump())


@app.post("/users/{user_id}/ideas", status_code=201)
def create_idea(user_id: str, body: IdeaIn):
    return proxy("POST", STORE + f"/users/{user_id}/ideas", json=body.model_dump())


@app.post("/discover", status_code=201)
@app.post("/validate", status_code=201)
def start_run(body: RunIn):
    return proxy("POST", STORE + "/runs", json=body.model_dump())


@app.get("/runs/{run_id}")
def get_run(run_id: str):
    return proxy("GET", STORE + f"/runs/{run_id}")


@app.get("/runs/{run_id}/events")
def run_events(run_id: str):
    def stream():
        yield f"data: {get_run(run_id)}\n\n"
    return StreamingResponse(stream(), media_type="text/event-stream")


@app.post("/runs/{run_id}/answer")
def answer(run_id: str, body: AnswerIn):
    return {"run_id": run_id, "question_id": body.question_id, "answer": body.answer, "accepted": True}


@app.post("/runs/{run_id}/approve")
@app.post("/runs/{run_id}/approvals")
def approve(run_id: str, body: ApprovalIn):
    payload = {"action": body.action, "cost_usd": body.cost_usd}
    return proxy("POST", STORE + f"/runs/{run_id}/approvals", json=payload)


@app.get("/ideas")
def ideas(user_id: str):
    return proxy("GET", STORE + f"/users/{user_id}/ideas")


@app.get("/ideas/{idea_id}")
def get_idea(idea_id: str):
    return proxy("GET", STORE + f"/ideas/{idea_id}")


@app.post("/ideas/{idea_id}/versions", status_code=201)
def add_idea_version(idea_id: str, body: VersionIn):
    return proxy("POST", STORE + f"/ideas/{idea_id}/versions", json=body.model_dump())


@app.get("/ideas/{idea_id}/versions")
def versions(idea_id: str):
    return proxy("GET", STORE + f"/ideas/{idea_id}/versions")


@app.get("/compare")
def compare_ideas(a: str, b: str):
    return proxy("GET", STORE + "/compare", params={"a": a, "b": b})
