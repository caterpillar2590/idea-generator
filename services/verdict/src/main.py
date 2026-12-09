"""M11 service: POST /verdict, POST /whatif, /health, /ready."""
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .engine import DIMENSIONS, apply_challenge, evaluate, load_config, what_if

app = FastAPI(title="verdict-engine")
CFG = load_config()


class DimScore(BaseModel):
    score: float = Field(ge=0, le=5)
    confidence: float = Field(ge=0, le=1)
    evidence_ids: List[str] = []
    reason: Optional[str] = None


class GatesInput(BaseModel):
    n_sources: int = Field(ge=0)
    n_platforms: int = Field(ge=0)
    estimated_hours: float = Field(ge=0)
    available_hours: float = Field(ge=0)
    risk_blocker: Optional[str] = None
    duplicate_product: Optional[str] = None


class VerdictRequest(BaseModel):
    idea_id: Optional[str] = None
    version: int = 1
    run_id: Optional[str] = None
    goal: str = "portfolio"
    weights: Optional[Dict[str, float]] = None
    scores: Dict[str, DimScore]
    gates_input: GatesInput
    accepted_objections: List[str] = []   # dimensions the critic accepted (challenge)
    rubric_version: Optional[str] = None


def _prep(req: VerdictRequest) -> Dict[str, Any]:
    if set(req.scores) != set(DIMENSIONS):
        raise HTTPException(422, f"scores must contain exactly {DIMENSIONS}")
    if req.goal not in CFG["presets"] and not req.weights:
        raise HTTPException(422, f"goal must be one of {list(CFG['presets'])}")
    inp = req.model_dump()
    if req.accepted_objections:
        inp["scores"] = apply_challenge(inp["scores"], req.accepted_objections, CFG)
    return inp


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready", "config": CFG["version"]}


@app.post("/verdict")
def verdict(req: VerdictRequest):
    try:
        return evaluate(_prep(req), CFG)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/whatif")
def whatif(req: VerdictRequest):
    try:
        return {"what_would_make_go": what_if(_prep(req), CFG)}
    except ValueError as e:
        raise HTTPException(422, str(e))
