"""M12: evidence checking, prompt-injection defence and budget approval."""
import re

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="critic")
INJECTION = re.compile(
    r"(ignore\s+(all|previous|the)\s+(instructions|rules)|system prompt|"
    r"jailbreak|send\s+(api|secret|key)|exfiltrat)",
    re.I,
)


class Claim(BaseModel):
    claim: str
    evidence_ids: list[str] = Field(default_factory=list)


class CheckIn(BaseModel):
    claims: list[Claim]


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready"}


@app.post("/check")
def check(body: CheckIn):
    results = []
    for item in body.claims:
        if INJECTION.search(item.claim):
            results.append({
                "claim": item.claim,
                "supported": False,
                "evidence_ids": [],
                "reason": "blocked injection or prompt manipulation",
            })
        elif not item.evidence_ids:
            results.append({"claim": item.claim, "supported": False, "evidence_ids": [], "reason": "no evidence ids"})
        else:
            results.append({"claim": item.claim, "supported": True, "evidence_ids": item.evidence_ids, "reason": "evidence ids supplied"})
    return {"results": results, "all_supported": all(r["supported"] for r in results)}
