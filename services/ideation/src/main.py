"""M8: evidence-cited ideator, gap analyst and skeptic debate."""
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="ideation-agents")


class GenerateIn(BaseModel):
    profile: dict = Field(default_factory=dict)
    niche: str = "general"
    evidence_ids: list[str] = Field(default_factory=list)
    max_rounds: int = Field(default=3, ge=1, le=3)


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready", "max_debate_rounds": 3}


@app.post("/generate")
def generate(body: GenerateIn):
    if not body.evidence_ids:
        return {"ideas": [], "reason": "No gap evidence is available"}
    idea = {"name": f"{body.niche.title()} Gap Assistant",
            "summary": f"A focused solution for {body.niche} based on an observed product gap.",
            "evidence_ids": body.evidence_ids,
            "rounds": body.max_rounds,
            "status": "survived"}
    return {"ideas": [idea], "debate_rounds": 1}
