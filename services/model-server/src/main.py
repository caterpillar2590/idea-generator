"""M10: schema-validated model interface with deterministic fallback."""
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="scoring-model")


class PromptIn(BaseModel):
    dimension: str
    rubric_version: str
    idea: str
    evidence_ids: list[str] = Field(default_factory=list)


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready", "model": "deterministic-fallback@v1"}


@app.post("/score")
def score(body: PromptIn):
    if not body.evidence_ids:
        return {"dimension": body.dimension, "score": 0, "confidence": 0,
                "evidence_ids": [], "reason": "insufficient evidence", "rubric_version": body.rubric_version,
                "model": "deterministic-fallback@v1"}
    score = min(5.0, 2.5 + 0.25 * len(body.evidence_ids))
    return {"dimension": body.dimension, "score": score, "confidence": min(1.0, 0.5 + 0.1 * len(body.evidence_ids)),
            "evidence_ids": body.evidence_ids, "reason": "Evidence-backed fallback score",
            "rubric_version": body.rubric_version, "model": "deterministic-fallback@v1"}
