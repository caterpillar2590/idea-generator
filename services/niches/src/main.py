"""M7: named niches, monthly series and gaps."""
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="niche-trend-analyst")
NICHES: dict[str, dict] = {}


class Niche(BaseModel):
    id: str
    name: str
    size: int
    trend_slope: float
    gaps: list[str] = []


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready", "niches": len(NICHES)}


@app.put("/niches/{niche_id}")
def put_niche(niche_id: str, body: Niche):
    data = body.model_dump()
    data["id"] = niche_id
    NICHES[niche_id] = data
    return data


@app.get("/niches")
def list_niches():
    return {"niches": list(NICHES.values())}
