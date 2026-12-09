"""M9 parallel evidence-backed dimension scorers."""
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="validation-scorers")
DIMS = ("demand_pain", "competition", "differentiation", "feasibility", "risk")


class ScoreIn(BaseModel):
    dimension: str
    idea: str
    evidence: list[dict] = Field(default_factory=list)
    rubric: str = "rubric@v1"


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready", "scorers": list(DIMS) + ["learning"]}


@app.post("/score")
def score(body: ScoreIn):
    evidence_ids = [e["evidence_id"] for e in body.evidence if e.get("evidence_id")]
    if not evidence_ids:
        return {"dimension": body.dimension, "score": 0, "confidence": 0,
                "evidence_ids": [], "features": {}, "reason": "insufficient evidence",
                "rubric_version": body.rubric, "model": "scorer-rules@v1"}
    if body.dimension == "demand_pain":
        value = min(5.0, 2.5 + 0.25 * len(evidence_ids))
    else:
        value = min(5.0, 2.0 + 0.2 * len(evidence_ids))
    return {"dimension": body.dimension, "score": value, "confidence": min(1.0, 0.4 + 0.1 * len(evidence_ids)),
            "evidence_ids": evidence_ids, "features": {"n_sources": len(set(evidence_ids))},
            "reason": "Evidence-backed deterministic baseline score",
            "rubric_version": body.rubric, "model": "scorer-rules@v1"}
