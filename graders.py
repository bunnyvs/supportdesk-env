# graders.py
# Deterministic graders for all three tasks.
# Fixed: scores are strictly between (0, 1)

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

_PRIORITY_ORDER = ["low", "medium", "high", "critical"]


# 🔧 Clamp function (IMPORTANT FIX)
def _clamp_score(score: float) -> float:
    """Ensure score is strictly between 0 and 1."""
    if score <= 0.0:
        return 0.01
    if score >= 1.0:
        return 0.99
    return score


# ── Scoring helpers ───────────────────────────────────────────────────────────

def _category_score(predicted: Optional[str], ground_truth: str) -> float:
    if not predicted:
        return 0.01
    score = 1.0 if predicted.strip().lower() == ground_truth.strip().lower() else 0.0
    return _clamp_score(score)


def _priority_score(predicted: Optional[str], ground_truth: str) -> float:
    if not predicted:
        return 0.01
    pred = predicted.strip().lower()
    gt   = ground_truth.strip().lower()
    if pred not in _PRIORITY_ORDER or gt not in _PRIORITY_ORDER:
        return 0.01

    diff = abs(_PRIORITY_ORDER.index(pred) - _PRIORITY_ORDER.index(gt))

    if diff == 0:
        score = 1.0
    elif diff == 1:
        score = 0.5
    else:
        score = 0.0

    return _clamp_score(score)


def _team_score(predicted: Optional[str], ground_truth: str) -> float:
    if not predicted:
        return 0.01
    score = 1.0 if predicted.strip().lower() == ground_truth.strip().lower() else 0.0
    return _clamp_score(score)


def _response_quality_score(
    response: Optional[str],
    keywords: List[str],
) -> float:
    if not response or not response.strip():
        return 0.01

    text  = response.strip()
    lower = text.lower()
    score = 0.0

    # 1. Length
    length = len(text)
    if 60 <= length <= 800:
        score += 0.25
    elif length > 20:
        score += 0.08

    # 2. Keyword coverage
    if keywords:
        hits = sum(1 for kw in keywords if kw.lower() in lower)
        score += 0.40 * (hits / len(keywords))

    # 3. Professionalism
    greetings = [r"\bhello\b", r"\bhi\b", r"\bdear\b", r"\bgreetings\b",
                 r"thank you for", r"thanks for"]
    signoffs  = [r"\bregards\b", r"\bsincerely\b", r"\bbest\b",
                 r"let me know", r"please don.?t hesitate", r"feel free to",
                 r"we.?re here to help"]

    prof = 0.0
    if any(re.search(p, lower) for p in greetings):
        prof += 0.5
    if any(re.search(p, lower) for p in signoffs):
        prof += 0.5

    score += 0.20 * prof

    # 4. No placeholders
    placeholders = [r"\[your name\]", r"\[agent\]", r"\bTODO\b",
                    r"\bPLACEHOLDER\b", r"\[insert", r"<n>"]

    if not any(re.search(p, text, re.IGNORECASE) for p in placeholders):
        score += 0.15

    score = min(score, 1.0)
    return round(_clamp_score(score), 4)


# ── Task graders ──────────────────────────────────────────────────────────────

def grade_classify(actions_taken: List[Dict[str, Any]], ticket: Dict[str, Any]) -> Dict[str, float]:
    category = None
    for a in actions_taken:
        if a.get("action_type") == "classify":
            category = a.get("category")

    cat_s = _category_score(category, ticket["gt_category"])
    total = _clamp_score(cat_s)

    return {
        "total": round(total, 4),
        "category": round(cat_s, 4)
    }


def grade_triage(actions_taken: List[Dict[str, Any]], ticket: Dict[str, Any]) -> Dict[str, float]:
    category = priority = team = None

    for a in actions_taken:
        atype = a.get("action_type")
        if atype == "classify":
            category = a.get("category")
        elif atype == "set_priority":
            priority = a.get("priority")
        elif atype == "route":
            team = a.get("team")

    cat_s  = _category_score(category, ticket["gt_category"])
    prio_s = _priority_score(priority, ticket["gt_priority"])
    team_s = _team_score(team, ticket["gt_team"])

    total = 0.40 * cat_s + 0.30 * prio_s + 0.30 * team_s
    total = _clamp_score(total)

    return {
        "total": round(total, 4),
        "category": round(cat_s, 4),
        "priority": round(prio_s, 4),
        "team": round(team_s, 4),
    }


def grade_resolve(actions_taken: List[Dict[str, Any]], ticket: Dict[str, Any]) -> Dict[str, float]:
    category = priority = team = response = None

    for a in actions_taken:
        atype = a.get("action_type")
        if atype == "classify":
            category = a.get("category")
        elif atype == "set_priority":
            priority = a.get("priority")
        elif atype == "route":
            team = a.get("team")
        elif atype == "draft_response":
            response = a.get("response_draft")

    cat_s  = _category_score(category, ticket["gt_category"])
    prio_s = _priority_score(priority, ticket["gt_priority"])
    team_s = _team_score(team, ticket["gt_team"])
    resp_s = _response_quality_score(response, ticket.get("response_keywords", []))

    total = (
        0.20 * cat_s +
        0.15 * prio_s +
        0.15 * team_s +
        0.50 * resp_s
    )
    total = _clamp_score(total)

    return {
        "total": round(total, 4),
        "category": round(cat_s, 4),
        "priority": round(prio_s, 4),
        "team": round(team_s, 4),
        "response_quality": round(resp_s, 4),
    }


# ── Dispatcher ────────────────────────────────────────────────────────────────

def grade(task_name: str, actions_taken: List[Dict[str, Any]], ticket: Dict[str, Any]) -> Dict[str, float]:
    if task_name == "classify":
        return grade_classify(actions_taken, ticket)
    elif task_name == "triage":
        return grade_triage(actions_taken, ticket)
    elif task_name == "resolve":
        return grade_resolve(actions_taken, ticket)
    else:
        raise ValueError(f"Unknown task: {task_name!r}")