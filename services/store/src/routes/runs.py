from fastapi import APIRouter, Depends

from ..schemas import ApprovalIn, DecisionIn, RunIn, RunStatusIn, TraceIndexIn
from .deps import services

router = APIRouter()


@router.post("/runs", status_code=201)
def create_run(body: RunIn, s=Depends(services)):
    return s.runs.runs.create(body.user_id, body.kind, body.idea_id)


@router.get("/runs/{run_id}")
def get_run(run_id: str, s=Depends(services)):
    return s.runs.runs.get(run_id)


@router.patch("/runs/{run_id}")
def set_status(run_id: str, body: RunStatusIn, s=Depends(services)):
    return s.runs.runs.set_status(run_id, body.status)


@router.post("/runs/{run_id}/approvals", status_code=201)
def create_approval(run_id: str, body: ApprovalIn, s=Depends(services)):
    return s.runs.runs.create_approval(run_id, body.action, body.cost_usd)


@router.get("/runs/{run_id}/approvals")
def list_approvals(run_id: str, s=Depends(services)):
    return s.runs.runs.list_approvals(run_id)


@router.post("/approvals/{approval_id}/decision")
def decide(approval_id: int, body: DecisionIn, s=Depends(services)):
    return s.runs.decide(approval_id, body.decision)


@router.put("/runs/{run_id}/trace-index")
def put_trace_index(run_id: str, body: TraceIndexIn, s=Depends(services)):
    return s.runs.runs.upsert_trace_index(run_id, body.cost_usd, body.latency_ms, body.status)


@router.get("/runs/{run_id}/trace-index")
def get_trace_index(run_id: str, s=Depends(services)):
    return s.runs.runs.get_trace_index(run_id)
