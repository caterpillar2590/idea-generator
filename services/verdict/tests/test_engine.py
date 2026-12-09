import copy
import pytest

from src.engine import (DIMENSIONS, GO, INSUFFICIENT, NO_GO, PIVOT, apply_challenge, classify,
                        evaluate, load_config, overall_confidence, shift_weight, validate_weights,
                        weighted_score, what_if)

CFG = load_config("../../config/verdict.json")
PORTFOLIO = CFG["presets"]["portfolio"]


def make(scores=None, conf=0.8, **gates):
    base = {"demand_pain": 3.5, "competition": 2.0, "differentiation": 3.0,
            "feasibility": 4.0, "risk": 3.5, "learning": 4.5}
    base.update(scores or {})
    gi = {"n_sources": 5, "n_platforms": 3, "estimated_hours": 100, "available_hours": 120,
          "risk_blocker": None, "duplicate_product": None}
    gi.update(gates)
    return {"idea_id": "i1", "goal": "portfolio",
            "scores": {d: {"score": base[d], "confidence": conf, "evidence_ids": ["c#0"]} for d in DIMENSIONS},
            "gates_input": gi}


# ---- worked example (description section 5.4) ----
def test_worked_example_base_is_go_70_5():
    r = evaluate(make(), CFG)
    assert r["score"] == 70.5 and r["verdict"] == GO


def test_worked_example_feasibility_weight_down_flips_to_pivot():
    s = {d: v for d, v in zip(DIMENSIONS, [3.5, 2.0, 3.0, 4.0, 3.5, 4.5])}
    w = shift_weight(PORTFOLIO, "feasibility", 0.8)
    assert pytest.approx(weighted_score(s, w), abs=0.05) == 69.9
    assert classify(s, w, CFG["thresholds"])[0] == PIVOT
    r = evaluate(make(), CFG)
    assert r["stability"] == "BORDERLINE" and r["sensitivity"]["runs"] == 14
    assert any("feasibility down" in f["what"] for f in r["sensitivity"]["flips"])


def test_worked_example_what_if_competition_to_3_is_stable_go_73_5():
    cands = what_if(make(), CFG)
    comp = next(c for c in cands if c["dimension"] == "competition")
    assert comp["to"] == 3.0 and comp["new_score"] == 73.5 and comp["stability"] == "STABLE"
    w = shift_weight(PORTFOLIO, "feasibility", 0.8)
    s = {d: v for d, v in zip(DIMENSIONS, [3.5, 3.0, 3.0, 4.0, 3.5, 4.5])}
    assert pytest.approx(weighted_score(s, w), abs=0.05) == 73.1


# ---- gates ----
def test_evidence_gate_too_few_sources():
    r = evaluate(make(n_sources=2), CFG)
    assert r["verdict"] == INSUFFICIENT and r["gates"]["evidence"] == "fail" and r["score"] is None


def test_evidence_gate_one_platform():
    assert evaluate(make(n_platforms=1), CFG)["verdict"] == INSUFFICIENT


def test_evidence_gate_boundary_passes():
    assert evaluate(make(n_sources=3, n_platforms=2), CFG)["gates"]["evidence"] == "pass"


def test_feasibility_gate_states_hours_gap():
    r = evaluate(make(estimated_hours=140, available_hours=120), CFG)
    assert r["verdict"] == NO_GO and "gap of 20" in r["gate_details"]["feasibility"]


def test_feasibility_gate_exact_fit_passes():
    assert evaluate(make(estimated_hours=120), CFG)["gates"]["feasibility"] == "pass"


def test_risk_gate_names_blocker():
    r = evaluate(make(risk_blocker="scrapes private data"), CFG)
    assert r["verdict"] == NO_GO and "scrapes private data" in r["reason"]


def test_duplicate_gate_names_product():
    r = evaluate(make({"differentiation": 2.5}, duplicate_product="Notion AI"), CFG)
    assert r["verdict"] == NO_GO and "Notion AI" in r["reason"]


def test_duplicate_gate_overridden_by_differentiation_3():
    r = evaluate(make({"differentiation": 3.0}, duplicate_product="Notion AI"), CFG)
    assert r["gates"]["duplicate"] == "pass"


def test_gate_order_evidence_first():
    r = evaluate(make(n_sources=1, risk_blocker="x", estimated_hours=999), CFG)
    assert r["verdict"] == INSUFFICIENT


# ---- confidence ----
def test_confidence_formula():
    confs = {d: 0.6 for d in DIMENSIONS}
    assert pytest.approx(overall_confidence(confs, 5)) == 0.7 * 0.6 + 0.3
    assert pytest.approx(overall_confidence(confs, 2)) == 0.7 * 0.6 + 0.3 * 0.4


def test_low_confidence_abstains():
    r = evaluate(make(conf=0.2, n_sources=3), CFG)  # 0.14 + 0.18 = 0.32
    assert r["verdict"] == INSUFFICIENT and "confidence" in r["reason"]


# ---- thresholds ----
@pytest.mark.parametrize("scores,verdict", [
    ([5, 5, 5, 5, 5, 5], GO),
    ([0, 0, 0, 0, 0, 0], NO_GO),
])
def test_extremes(scores, verdict):
    s = dict(zip(DIMENSIONS, scores))
    assert classify(s, PORTFOLIO, CFG["thresholds"])[0] == verdict


def test_threshold_edges():
    th = {"T_go": 70, "T_no": 50, "floor": 1.5}
    w = {d: 100 / 6 for d in DIMENSIONS}
    def at(total):
        return dict.fromkeys(DIMENSIONS, total / 20)  # equal weights -> weighted score == total
    assert classify(at(70), w, th)[0] == GO          # exactly T_go
    assert classify(at(69.9), w, th)[0] == PIVOT
    assert classify(at(50), w, th)[0] == PIVOT       # exactly T_no
    assert classify(at(49.9), w, th)[0] == NO_GO


def test_floor_breach_gives_pivot_and_names_weakest():
    r = evaluate(make({"competition": 1.0, "demand_pain": 5, "differentiation": 5, "feasibility": 5,
                       "risk": 5, "learning": 5}), CFG)
    assert r["verdict"] == PIVOT and r["weakest_dimension"] == "competition" and "Floor" in r["reason"]


def test_floor_exactly_at_floor_is_not_breach():
    s = dict.fromkeys(DIMENSIONS, 5.0)
    s["competition"] = 1.5
    assert classify(s, PORTFOLIO, CFG["thresholds"])[0] == GO


def test_floor_ignores_learning():
    s = dict.fromkeys(DIMENSIONS, 5.0)
    s["learning"] = 0.0
    assert classify(s, PORTFOLIO, CFG["thresholds"])[2] == []


def test_low_score_is_no_go_even_with_floor_breach():
    r = evaluate(make({d: 1.0 for d in DIMENSIONS}), CFG)
    assert r["verdict"] == NO_GO


# ---- weights / goals ----
def test_presets_add_to_100():
    for w in CFG["presets"].values():
        validate_weights(w)


def test_bad_weights_rejected():
    with pytest.raises(ValueError):
        validate_weights({**PORTFOLIO, "risk": 20})


def test_shift_weight_keeps_total_100():
    for d in DIMENSIONS:
        for f in (0.8, 1.2):
            assert pytest.approx(sum(shift_weight(PORTFOLIO, d, f).values())) == 100


def test_same_idea_differs_by_goal():
    a = make({"feasibility": 5, "learning": 5, "demand_pain": 1.6, "competition": 1.6})
    a["goal"] = "course_project"
    b = copy.deepcopy(a)
    b["goal"] = "startup"
    assert evaluate(a, CFG)["score"] != evaluate(b, CFG)["score"]


# ---- sensitivity ----
def test_clear_go_is_stable():
    r = evaluate(make({d: 4.8 for d in DIMENSIONS}), CFG)
    assert r["verdict"] == GO and r["stability"] == "STABLE" and r["sensitivity"]["flipped"] == 0


def test_least_confident_score_shift_can_flip():
    inp = make({"competition": 2.0})
    inp["scores"]["competition"]["confidence"] = 0.3
    r = evaluate(inp, CFG)
    assert any("competition" in f["what"] for f in r["sensitivity"]["flips"])


# ---- challenge ----
def test_challenge_lowers_score_and_confidence():
    out = apply_challenge(make()["scores"], ["demand_pain"], CFG)
    assert out["demand_pain"]["score"] == 3.0 and pytest.approx(out["demand_pain"]["confidence"]) == 0.7


def test_challenge_caps_penalty_at_1_0():
    out = apply_challenge(make()["scores"], ["demand_pain"] * 5, CFG)
    assert out["demand_pain"]["score"] == 2.5


def test_challenge_can_remove_go():
    inp = make()
    inp["scores"] = apply_challenge(inp["scores"], ["learning", "learning"], CFG)
    assert evaluate(inp, CFG)["verdict"] == PIVOT


# ---- determinism and what-if edges ----
def test_deterministic():
    assert evaluate(make(), CFG) == evaluate(make(), CFG)


def test_what_if_empty_for_stable_go():
    assert what_if(make({d: 4.8 for d in DIMENSIONS}), CFG) == []


def test_what_if_each_candidate_really_gives_go():
    inp = make({d: 2.0 for d in DIMENSIONS})
    for c in what_if(inp, CFG):
        t = copy.deepcopy(inp)
        t["scores"][c["dimension"]]["score"] = c["to"]
        assert evaluate(t, CFG, with_whatif=False)["verdict"] == GO
