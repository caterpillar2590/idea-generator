import json
from pathlib import Path


def test_retrieval_cases_are_valid():
    cases = json.loads((Path(__file__).parent / "retrieval_cases.json").read_text())
    assert len(cases) >= 20
