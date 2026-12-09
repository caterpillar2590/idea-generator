"""M13: trace, budget and replay."""
from collections import defaultdict
from typing import Any, Optional

from fastapi import FastAPI
from pydantic import BaseModel, Field
from datetime import datetime, timezone

app = FastAPI(title="agenticops")
TRACES: dict[str, list[dict]] = defaultdict(list)
REPLAY_RESULTS: dict[str, list[dict]] = defaultdict(list)


class Trace(BaseModel):
    run_id: str
    step_id: int = Field(ge=0)
    parent_step: Optional[int] = None
    agent: str
    kind: str
    tool: Optional[str] = None
    input: Any = None
    output: Any = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0
    latency_ms: int = 0
    retries: int = 0
    model: Optional[str] = None
    cache_hit: bool = False
    error: Optional[str] = None
    ts: Optional[str] = None


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready"}


@app.post("/trace", status_code=201)
def add_trace(body: Trace):
    payload = body.model_dump()
    TRACES[body.run_id].append(payload)
    return payload


@app.get("/runs/{run_id}/trace")
def get_trace(run_id: str):
    traces = sorted(TRACES[run_id], key=lambda x: x["step_id"])
    cost = sum(float(t.get("cost_usd") or 0) for t in traces)
    latency = sum(int(t.get("latency_ms") or 0) for t in traces)
    tokens = sum(int(t.get("tokens_in") or 0) + int(t.get("tokens_out") or 0) for t in traces)
    return {
        "run_id": run_id,
        "traces": traces,
        "summary": {"cost_usd": round(cost, 6), "latency_ms": latency, "tokens": tokens,
                    "status": "done" if traces else "empty"},
    }


@app.post("/runs/{run_id}/replay")
def replay(run_id: str):
    original = sorted(TRACES[run_id], key=lambda x: x["step_id"])
    replayed = []
    for trace in original:
        replayed.append({
            "step_id": trace["step_id"],
            "agent": trace["agent"],
            "kind": trace["kind"],
            "input": trace["input"],
            "output": trace["output"],
            "source": "recorded",
            "replayed_at": datetime.now(timezone.utc).isoformat(),
        })
    REPLAY_RESULTS[run_id] = replayed
    return {"run_id": run_id, "status": "replayed", "steps": replayed}


@app.get("/metrics")
def metrics():
    traces = [trace for run in TRACES.values() for trace in run]
    cost = sum(float(t.get("cost_usd") or 0) for t in traces)
    errors = sum(1 for t in traces if t.get("error"))
    cache_hits = sum(1 for t in traces if t.get("cache_hit"))
    return {
        "traces_total": len(traces),
        "cost_usd_total": round(cost, 6),
        "errors_total": errors,
        "cache_hits_total": cache_hits,
        "runs_total": len(TRACES),
    }
