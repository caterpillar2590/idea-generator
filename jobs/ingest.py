"""M6i repeatable ingestion skeleton. Run after M5 fetches source pages."""
import json
from pathlib import Path


def dedupe(cards):
    seen = set()
    for card in cards:
        key = card.get("url") or card.get("id")
        if key and key not in seen:
            seen.add(key)
            yield card


def chunk(card, size=500):
    text = card.get("text") or card.get("summary") or ""
    return [text[i:i + size] for i in range(0, len(text), size)]


if __name__ == "__main__":
    source = Path("eval/cards.json")
    cards = json.loads(source.read_text()) if source.exists() else []
    output = list(dedupe(cards))
    print(json.dumps({"added": len(output), "dropped": len(cards) - len(output),
                      "chunks": sum(len(chunk(card)) for card in output)}))
