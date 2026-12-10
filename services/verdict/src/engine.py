"""M11 Verdict Engine: plain code, no LLM, deterministic.

Models produce evidence-backed scores. This module turns six scores into a
verdict using fixed rules (gates -> confidence -> weighted score -> thresholds
-> sensitivity). Same input always gives the same output.
"""
from __future__ import annotations

import copy
import json
import os
from typing import Any, Dict, List, Optional, Tuple

DIMENSIONS = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
FIRST_FIVE = DIMENSIONS[:5]  # the floor applies to these only
ENGINE_VERSION = "m11@v1"

GO, PIVOT, NO_GO, INSUFFICIENT = "GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"


def load_config(path: Optional[str] = None) -> Dict[str, Any]:
    config_path = path if path is not None else os.getenv("VERDICT_CONFIG") or "config/verdict.json"
    with open(config_path) as f:
        return json.load(f)


# ---------- scoring ----------

def validate_weights(weights: Dict[str, float]) -> None:
    if set(weights) != set(DIMENSIONS):
        raise ValueError(f"weights must cover exactly {DIMENSIONS}")
    if abs(sum(weights.values()) - 100) > 1e-6:
        raise ValueError("weights must add to 100")


def weighted_score(scores: Dict[str, float], weights: Dict[str, float]) -> float:
    """Sum of weight x score (0-5), scaled to 0-100."""
    return sum(weights[d] * scores[d] for d in DIMENSIONS) / 5.0


def weakest_dimension(scores: Dict[str, float]) -> str:
    return min(DIMENSIONS, key=lambda d: (scores[d], DIMENSIONS.index(d)))


def classify(scores: Dict[str, float], weights: Dict[str, float], th: Dict[str, float]) -> Tuple[str, float, List[str]]:
    s = weighted_score(scores, weights)
    breaches = [d for d in FIRST_FIVE if scores[d] < th["floor"]]
    if s >= th["T_go"] and not breaches:
        return GO, s, breaches
    if s >= th["T_no"]:
        return PIVOT, s, breaches
    return NO_GO, s, breaches


def overall_confidence(confs: Dict[str, float], n_sources: int) -> float:
    mean_conf = sum(confs[d] for d in DIMENSIONS) / len(DIMENSIONS)
    return 0.7 * mean_conf + 0.3 * min(1.0, n_sources / 5.0)


# ---------- gates ----------

def check_gates(gi: Dict[str, Any], differentiation: float, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Gates run in order: evidence, feasibility, risk, duplicate."""
    g = cfg["gates"]
    out: Dict[str, Any] = {}
    details: Dict[str, str] = {}

    ev_ok = gi["n_sources"] >= g["min_sources"] and gi["n_platforms"] >= g["min_platforms"]
    out["evidence"] = "pass" if ev_ok else "fail"
    if not ev_ok:
        details["evidence"] = (f"needs >= {g['min_sources']} independent sources on >= {g['min_platforms']} platforms; "
                               f"found {gi['n_sources']} sources on {gi['n_platforms']} platforms")

    gap = gi["estimated_hours"] - gi["available_hours"]
    out["feasibility"] = "pass" if gap <= 0 else "fail"
    if gap > 0:
        details["feasibility"] = f"estimated {gi['estimated_hours']}h vs {gi['available_hours']}h available: gap of {gap}h"

    out["risk"] = "pass" if not gi.get("risk_blocker") else "fail"
    if gi.get("risk_blocker"):
        details["risk"] = f"blocker: {gi['risk_blocker']}"

    dup = gi.get("duplicate_product")
    dup_ok = (not dup) or differentiation >= g["duplicate_differentiation_override"]
    out["duplicate"] = "pass" if dup_ok else "fail"
    if not dup_ok:
        details["duplicate"] = f"same core features for the same user as {dup}"
    return {"gates": out, "details": details}


# ---------- sensitivity ----------

def shift_weight(weights: Dict[str, float], dim: str, factor: float) -> Dict[str, float]:
    """Scale one weight; share the difference among the others in proportion."""
    new_w = weights[dim] * factor
    others_total = 100 - weights[dim]
    out = {}
    for d in DIMENSIONS:
        out[d] = new_w if d == dim else weights[d] * (100 - new_w) / others_total
    return out


def sensitivity(scores, confs, weights, th, base_verdict, cfg) -> Dict[str, Any]:
    sc = cfg["sensitivity"]
    flips: List[Dict[str, Any]] = []
    runs = 0
    for d in DIMENSIONS:
        for label, factor in (("up", 1 + sc["weight_shift"]), ("down", 1 - sc["weight_shift"])):
            runs += 1
            v, s, _ = classify(scores, shift_weight(weights, d, factor), th)
            if v != base_verdict:
                flips.append({"what": f"weight of {d} {label} {int(sc['weight_shift'] * 100)}%", "verdict": v, "score": round(s, 2)})
    least = min(DIMENSIONS, key=lambda d: (confs[d], DIMENSIONS.index(d)))
    for label, delta in (("up", sc["score_shift"]), ("down", -sc["score_shift"])):
        runs += 1
        shifted = dict(scores)
        shifted[least] = min(5.0, max(0.0, shifted[least] + delta))
        v, s, _ = classify(shifted, weights, th)
        if v != base_verdict:
            flips.append({"what": f"score of {least} {label} {sc['score_shift']:g}", "verdict": v, "score": round(s, 2)})
    return {"runs": runs, "flipped": len(flips), "flips": flips}


# ---------- challenge ----------

def apply_challenge(scores_in: Dict[str, Dict[str, Any]], accepted_objections: List[str], cfg: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Each critic-accepted objection lowers the matching score by 0.5 (max 1.0
    per dimension) and its confidence by 0.1. Unsupported objections are not
    passed in at all (the critic, M12, discards them)."""
    c = cfg["challenge"]
    out = copy.deepcopy(scores_in)
    penalised: Dict[str, float] = {}
    for dim in accepted_objections:
        if dim not in out:
            raise ValueError(f"unknown dimension {dim}")
        room = c["max_score_penalty"] - penalised.get(dim, 0.0)
        cut = min(c["score_penalty"], max(0.0, room))
        penalised[dim] = penalised.get(dim, 0.0) + cut
        out[dim]["score"] = max(0.0, out[dim]["score"] - cut)
        out[dim]["confidence"] = max(0.0, out[dim]["confidence"] - c["confidence_penalty"])
    return out


# ---------- main entry ----------

def _weights_for(inp: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, float]:
    w = inp.get("weights") or cfg["presets"][inp["goal"]]
    validate_weights(w)
    return w


def evaluate(inp: Dict[str, Any], cfg: Dict[str, Any], with_whatif: bool = True) -> Dict[str, Any]:
    scores = {d: float(inp["scores"][d]["score"]) for d in DIMENSIONS}
    confs = {d: float(inp["scores"][d]["confidence"]) for d in DIMENSIONS}
    weights = _weights_for(inp, cfg)
    th = cfg["thresholds"]
    gi = inp["gates_input"]

    result: Dict[str, Any] = {
        "idea_id": inp.get("idea_id"), "version": inp.get("version", 1), "run_id": inp.get("run_id"),
        "verdict": None, "stability": None, "score": None, "confidence": None,
        "gates": {}, "gate_details": {}, "weights": weights, "thresholds": th,
        "scores": [{"dimension": d, **inp["scores"][d]} for d in DIMENSIONS],
        "weakest_dimension": None, "reason": "", "what_would_make_go": [],
        "sensitivity": {"runs": 0, "flipped": 0, "flips": []},
        "versions": {"engine": ENGINE_VERSION, "config": cfg.get("version"),
                     "rubrics": inp.get("rubric_version"), "profile_weights": inp.get("weights_version")},
    }

    # 1. hard gates (an idea that fails one is not scored)
    g = check_gates(gi, scores["differentiation"], cfg)
    result["gates"], result["gate_details"] = g["gates"], g["details"]
    if g["gates"]["evidence"] == "fail":
        result.update(verdict=INSUFFICIENT, reason="Evidence gate failed: " + g["details"]["evidence"])
        return result
    for name in ("feasibility", "risk", "duplicate"):
        if g["gates"][name] == "fail":
            result.update(verdict=NO_GO, reason=f"{name.capitalize()} gate failed: {g['details'][name]}")
            return result

    # 2. confidence (abstain instead of guessing)
    conf = overall_confidence(confs, gi["n_sources"])
    result["confidence"] = round(conf, 4)
    if conf < cfg["min_confidence"]:
        result.update(verdict=INSUFFICIENT, reason=f"Overall confidence {conf:.2f} is below {cfg['min_confidence']}")
        return result

    # 3. weighted score and thresholds
    verdict, score, breaches = classify(scores, weights, th)
    weakest = weakest_dimension(scores)
    result.update(verdict=verdict, score=round(score, 2), weakest_dimension=weakest)
    if verdict == GO:
        result["reason"] = "Score meets T_go and no dimension is below the floor"
    elif verdict == PIVOT:
        result["reason"] = (f"Floor breached on {', '.join(breaches)}" if breaches
                            else "Score between T_no and T_go") + f"; weakest dimension: {weakest}"
    else:
        result["reason"] = "Score below T_no"

    # 4. sensitivity
    sens = sensitivity(scores, confs, weights, th, verdict, cfg)
    result["sensitivity"] = sens
    result["stability"] = "BORDERLINE" if sens["flipped"] else "STABLE"

    # 5. what would make this GO
    if with_whatif and (verdict != GO or result["stability"] == "BORDERLINE"):
        result["what_would_make_go"] = what_if(inp, cfg)
    return result


def what_if(inp: Dict[str, Any], cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Per dimension, the smallest raise that gives a STABLE GO (else the
    smallest raise that gives any GO). Sorted: stable first, then smallest."""
    scores = {d: float(inp["scores"][d]["score"]) for d in DIMENSIONS}
    confs = {d: float(inp["scores"][d]["confidence"]) for d in DIMENSIONS}
    weights, th, step = _weights_for(inp, cfg), cfg["thresholds"], cfg["whatif_step"]
    found: List[Dict[str, Any]] = []
    for d in DIMENSIONS:
        fallback = None
        n = 1
        while scores[d] + n * step <= 5.0 + 1e-9:
            trial = dict(scores)
            trial[d] = scores[d] + n * step
            v, s, _ = classify(trial, weights, th)
            if v == GO:
                sens = sensitivity(trial, confs, weights, th, GO, cfg)
                cand = {"dimension": d, "from": scores[d], "to": trial[d], "delta": n * step,
                        "change": f"Raise {d} from {scores[d]:g} to {trial[d]:g}",
                        "new_score": round(s, 2), "new_verdict": GO,
                        "stability": "BORDERLINE" if sens["flipped"] else "STABLE"}
                if cand["stability"] == "STABLE":
                    found.append(cand)
                    fallback = None
                    break
                fallback = fallback or cand
            n += 1
        if fallback:
            found.append(fallback)
    found.sort(key=lambda c: (c["stability"] != "STABLE", c["delta"], DIMENSIONS.index(c["dimension"])))
    return found
