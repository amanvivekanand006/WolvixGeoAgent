# How much each check matters for GEO. Higher = bigger effect on the overall score.
WEIGHTS = {
    "ai_crawlers": 18,
    "definition": 15,
    "faq": 15,
    "pricing": 15,
    "reviews": 12,
    "llm_clarity": 12,
    # prompt_answer_N checks carry an explicit "weight" (20 split across all prompts)
    "js_rendering": 12,
    "content": 10,
    "indexing_directives": 10,
    "marketing": 10,
    "bot_probe": 8,
    "readability": 8,
    "json_ld": 7,
    "sitemap": 6,
    "title": 5,
    "meta_description": 5,
    "h1": 5,
    "canonical": 3,
}
DEFAULT_WEIGHT = 5


def _weight(check: dict) -> float:
    """A check can carry its own weight; otherwise look it up by id."""
    if check.get("weight"):
        return check["weight"]
    return WEIGHTS.get(check.get("id"), DEFAULT_WEIGHT)

STATUS_POINTS = {"pass": 100, "warning": 50, "fail": 0}
# "info" checks are shown to the user but never counted in the score.


def _grade(score: int) -> str:
    for cutoff, letter in ((85, "A"), (70, "B"), (55, "C"), (40, "D")):
        if score >= cutoff:
            return letter
    return "F"


def score_audit(checks: list) -> dict:
    """Turn a list of check results into an overall score and a prioritised fix list."""
    total_weight = 0
    earned = 0.0
    fixes = []

    for c in checks:
        if c["status"] == "info":
            continue
        weight = _weight(c)
        points = STATUS_POINTS.get(c["status"], 0)
        total_weight += weight
        earned += weight * points / 100

        if c["status"] != "pass" and c.get("recommendation"):
            fixes.append({
                "id": c.get("id"),
                "name": c["name"],
                "status": c["status"],
                "impact": round(weight * (100 - points) / 100, 1),
                "recommendation": c["recommendation"],
            })

    fixes.sort(key=lambda f: -f["impact"])
    overall = round(earned / total_weight * 100) if total_weight else 0

    return {
        "overall_score": overall,
        "grade": _grade(overall),
        "counts": {s: sum(1 for c in checks if c["status"] == s) for s in (*STATUS_POINTS, "info")},
        "priority_fixes": fixes[:5],
    }