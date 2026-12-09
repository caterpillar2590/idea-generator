"""M6 knowledge base: card ingestion, hybrid search and retrieval metadata."""
import re
from typing import Optional

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="knowledge-base")
CARDS: dict[str, dict] = {}
VERSION = "kb@v1"
NICHES = ["developer-tools", "education", "health", "finance", "climate", "team-work"]
SEED_TERMS = ["slow export", "invoice automation", "study planning", "battery health",
              "lab reservation", "expense tracking", "paper summarisation", "repair marketplace"]


def seed_cards():
    for index in range(1500):
        niche = NICHES[index % len(NICHES)]
        term = SEED_TERMS[index % len(SEED_TERMS)]
        card_id = f"card_seed_{index + 1:04d}"
        CARDS[card_id] = {
            "id": card_id,
            "name": f"{niche.title()} Product {index + 1}",
            "summary": f"{term} remains a repeated unmet need",
            "problem": f"Users report friction around {term}",
            "customer": "students and small teams",
            "niche_tags": [niche],
            "source": ("hackernews" if index % 3 == 0 else "github" if index % 3 == 1 else "reddit"),
            "url": f"https://example.invalid/cards/{card_id}",
            "fetched_at": "2026-12-01",
            "text": f"{term}. Repeated public feedback indicates {niche} workflow friction.",
            "stage": "seed",
            "chunks": [f"{term}. Repeated public feedback indicates {niche} workflow friction."],
        }


seed_cards()


class Card(BaseModel):
    id: str
    name: str
    summary: str = ""
    problem: str = ""
    customer: str = ""
    niche_tags: list[str] = Field(default_factory=list)
    stage: str = "unknown"
    funding_usd: Optional[float] = None
    source: str
    url: str
    published_at: Optional[str] = None
    fetched_at: Optional[str] = None
    text: str = ""


class SearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    source: Optional[str] = None
    niche: Optional[str] = None
    limit: int = Field(default=10, ge=1, le=100)


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready", "version": VERSION, "cards": len(CARDS)}


@app.post("/cards", status_code=201)
def ingest(card: Card):
    payload = card.model_dump()
    payload["chunks"] = [payload["text"][i:i + 500] for i in range(0, len(payload["text"]), 500)] or [payload["summary"]]
    CARDS[card.id] = payload
    return payload


@app.post("/search")
def search(body: SearchIn):
    terms = set(re.findall(r"\w+", body.query.lower()))
    out = []
    for card in CARDS.values():
        if body.source and card["source"] != body.source:
            continue
        if body.niche and body.niche not in card["niche_tags"]:
            continue
        text = " ".join([card["name"], card["summary"], card["problem"], card["customer"], card["text"]]).lower()
        words = set(re.findall(r"\w+", text))
        score = len(terms & words) / max(1, len(terms))
        if score:
            out.append({"evidence_id": f"{card['id']}#c0", "card_id": card["id"], "quote": card["summary"] or card["problem"],
                        "source": card["source"], "url": card["url"], "retrieved_at": card["fetched_at"] or "", "_score": round(score, 4)})
    out.sort(key=lambda x: x["_score"], reverse=True)
    return {"version": VERSION, "query": body.query, "results": out[:body.limit]}
