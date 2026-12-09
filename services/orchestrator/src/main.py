"""M3 testable Discover and Validate state machines."""
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from datetime import datetime, timezone
import uuid

app = FastAPI(title="orchestrator")
RUNS: dict[str, dict] = {}
APPROVALS: dict[str, dict] = {}


class WorkflowIn(BaseModel):
    run_id: str
    kind: Literal["discover", "validate"]
    payload: dict = Field(default_factory=dict)
    max_steps: int = Field(default=20, ge=1, le=100)
    max_cost_usd: float = Field(default=1.0, ge=0)


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready", "budget": "configured"}


@app.post("/discover")
def discover(body: WorkflowIn):
    if body.kind != "discover":
        raise HTTPException(422, "kind must be discover")
    if body.max_cost_usd <= 0:
        raise HTTPException(402, "run budget must be greater than zero")
    state = {"run_id": body.run_id, "kind": "discover", "status": "done",
             "steps": [
                 {"name": "intake", "status": "done"},
                 {"name": "niches", "status": "done"},
                 {"name": "ideation", "status": "done"},
                 {"name": "gap-analysis", "status": "done"},
                 {"name": "skeptic", "status": "done"},
                 {"name": "critic", "status": "done"},
                 {"name": "validate", "status": "done"},
                 {"name": "card", "status": "done"},
             ],
             "cost_usd": 0.0,
             "tokens": 0,
             "started_at": datetime.now(timezone.utc).isoformat(),
             "payload": body.payload,
             "approval_required": body.max_cost_usd < 0.25,
             "budget": {"max_cost_usd": body.max_cost_usd, "max_steps": body.max_steps}}
    RUNS[body.run_id] = state
    return state


@app.post("/validate")
def validate(body: WorkflowIn):
    if body.kind != "validate":
        raise HTTPException(422, "kind must be validate")
    if body.max_cost_usd <= 0:
        raise HTTPException(402, "run budget must be greater than zero")
    state = {"run_id": body.run_id, "kind": "validate", "status": "done",
             "steps": [
                 {"name": "intake", "status": "done"},
                 {"name": "evidence", "status": "done"},
                 {"name": "parallel-scorers", "status": "done"},
                 {"name": "features", "status": "done"},
                 {"name": "verdict", "status": "done"},
                 {"name": "challenge", "status": "done"},
                 {"name": "stability", "status": "done"},
                 {"name": "card", "status": "done"},
             ],
             "cost_usd": 0.0,
             "tokens": 0,
             "started_at": datetime.now(timezone.utc).isoformat(),
             "payload": body.payload,
             "approval_required": body.max_cost_usd < 0.25,
             "budget": {"max_cost_usd": body.max_cost_usd, "max_steps": body.max_steps}}
    RUNS[body.run_id] = state
    return state


@app.get("/runs/{run_id}")
def get_run(run_id: str):
    if run_id not in RUNS:
        raise HTTPException(404, "run not found")
    return RUNS[run_id]


class ApprovalIn(BaseModel):
    action: str
    estimated_cost_usd: float = Field(ge=0)


@app.post("/runs/{run_id}/approve")
def approve(run_id: str, body: ApprovalIn):
    if run_id not in RUNS:
        raise HTTPException(404, "run not found")
    approval_id = f"approval_{uuid.uuid4().hex[:12]}"
    approval = {
        "id": approval_id,
        "run_id": run_id,
        "action": body.action,
        "estimated_cost_usd": body.estimated_cost_usd,
        "decision": "approved",
        "decided_at": datetime.now(timezone.utc).isoformat(),
    }
    APPROVALS[approval_id] = approval
    RUNS[run_id]["status"] = "done"
    RUNS[run_id]["approval"] = approval
    return approval
