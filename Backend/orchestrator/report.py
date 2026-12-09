"""
Turns the raw results of every agent into one ranked "why you are not appearing" report.
Pure logic: no network, no LLM. The LLM only writes prose on top of this (see narrative.py).
"""
import re

from audit.scoring import STATUS_POINTS, _weight

SEVERITY_SCORE = {"critical": 100, "high": 60, "medium": 30, "low": 10}

CATEGORY = {
    "ai_crawlers": "access", "bot_probe": "access", "indexing_directives": "access", "js_rendering": "access",
    "sitemap": "technical", "json_ld": "technical", "title": "technical", "meta_description": "technical",
    "h1": "technical", "canonical": "technical", "content": "technical",
    "definition": "content", "faq": "content", "pricing": "content", "marketing": "content",
    "readability": "content", "llm_clarity": "content", "reviews": "authority",
}

# Rough effort to fix, used to order quick wins before big projects.
EFFORT = {
    "ai_crawlers": "low", "bot_probe": "low", "indexing_directives": "low", "js_rendering": "high",
    "sitemap": "low", "json_ld": "low", "title": "low", "meta_description": "low", "h1": "low",
    "canonical": "low", "content": "high", "definition": "low", "faq": "medium", "pricing": "low",
    "marketing": "medium", "readability": "medium", "llm_clarity": "medium", "reviews": "high",
    "prompt_answer": "medium", "not_ranking": "high", "competitor_content_gaps": "medium",
    "third_party_presence": "high", "ai_not_retrieved": "high", "ai_read_not_cited": "medium",
    "ai_inconsistent": "medium", "ai_cited_sources": "high", "entity_unknown": "medium",
}

# Plain-language mechanism for each cause. Worded as "likely", because nobody outside the AI
# companies can see exactly how an answer was chosen.
WHY = {
    "ai_crawlers": "AI search products can only use pages their crawlers are allowed to fetch. If robots.txt blocks them, the page cannot be indexed or cited, however good it is.",
    "bot_probe": "A firewall or CDN can refuse AI crawlers even when robots.txt allows them. A crawler that gets an error never sees your content.",
    "indexing_directives": "A noindex or no-snippet instruction tells search systems not to include or quote the page.",
    "js_rendering": "Independent tests found that most AI crawlers read only the raw HTML. Content that appears only after JavaScript runs is invisible to them, even though Google can see it.",
    "sitemap": "Sitemaps help crawlers find your pages and see when they changed. A missing one slows discovery, though it is rarely the main cause.",
    "json_ld": "Structured data states facts (who you are, what you sell, your FAQs) in a form machines read without guessing.",
    "title": "The title is one of the first things a crawler reads to understand what a page is about.",
    "meta_description": "The meta description is a ready-made summary that search systems often use to describe the page.",
    "h1": "A single clear main heading tells crawlers what the page is about.",
    "canonical": "A canonical URL tells crawlers which version of a page is the real one, avoiding split signals.",
    "content": "If crawlers extract little or no text from the page, there is nothing for an AI to read or quote.",
    "definition": "When someone asks an AI what your product is, it tends to quote a plain definition from the page. Without one it may paraphrase a competitor or skip you.",
    "faq": "AI answers are often assembled from question-and-answer passages. A direct FAQ gives an assistant ready-made text to quote.",
    "pricing": "'Is it free?' and 'how much does it cost?' are common prompts. If the page states plans and any free option plainly, an assistant can answer from it.",
    "reviews": "Independent ratings and named customer reviews give an assistant evidence to recommend you. Claims you make about yourself carry less weight.",
    "marketing": "Promotional adjectives give an AI nothing it can verify or quote. Facts (what it does, for whom, how much) are what get cited.",
    "readability": "Short, self-contained sentences can be quoted cleanly. Long, dense ones are harder to extract and easier to distort.",
    "llm_clarity": "The AI review found sentences that are vague or hard to quote, which lowers the chance an assistant uses them.",
    "prompt_answer": "If the page does not state the answer to the question a user asks, the assistant has nothing to cite and will use another source.",
    "not_ranking": "Many AI search features find pages through conventional search, so a page that does not rank for a topic is less likely to be used. Not every AI answer works this way.",
    "competitor_content_gaps": "Pages that outrank you answer questions and cover topics yours does not, so assistants have more to draw from on their pages.",
    "ai_not_retrieved": "An AI answer can only cite pages its search step actually retrieved. If your site was never even opened, the problem is upstream of your content: ranking, crawler access, or being absent from the sources the AI trusts.",
    "ai_read_not_cited": "The AI retrieved your page but chose other sources for its answer. That points at the content: other pages gave it a clearer, more quotable answer.",
    "ai_inconsistent": "AI answers vary from run to run. Being cited only some of the time means you are on the edge: a clearer answer on the page would make it reliable.",
    "ai_cited_sources": "When AI answers lean on forums, review sites and video, being listed or discussed there matters as much as your own website.",
    "entity_unknown": "Without web search, an AI model answers from what it learned in training. If it does not recognise your brand, it cannot bring it up on its own.",
    "third_party_presence": "AI answers often draw on forums, review sites and video as well as company websites, so being absent from them limits how often you come up.",
}


_NUMBERED = re.compile(r"(not_ranking|ai_not_retrieved|ai_read_not_cited|ai_inconsistent)_\d+")


def _key(check_id: str) -> str:
    """Numbered ids (one per prompt) share one explanation."""
    if check_id.startswith("prompt_answer"):
        return "prompt_answer"
    if _NUMBERED.fullmatch(check_id):
        return check_id.rsplit("_", 1)[0]
    return check_id


def _impact(check: dict) -> float:
    return round(_weight(check) * (100 - STATUS_POINTS.get(check["status"], 0)) / 100, 1)


def _severity(category: str, check_id: str, status: str, impact: float) -> str:
    if check_id.startswith("prompt_answer"):
        # The user's own prompts are the point of the product. Their weight is split across prompts,
        # so impact alone would understate them: a fail is always high, a partial answer always medium.
        return "high" if status == "fail" else "medium"
    if category == "access":
        if check_id == "bot_probe":          # a heuristic: never call it critical
            return "medium"
        return "critical" if status == "fail" else "high"
    return "high" if impact >= 12 else "medium" if impact >= 6 else "low"


def _cause(id, category, severity, title, finding, fix, evidence=None, impact=0.0, effort=None,
           competitors_ahead=None):
    key = _key(id)
    return {
        "id": id, "category": category, "severity": severity, "title": title,
        "why_it_matters": WHY.get(key, ""), "finding": finding, "fix": fix, "evidence": evidence,
        "impact": impact, "effort": effort or EFFORT.get(key, "medium"),
        "competitors_ahead": competitors_ahead or [],
    }


def _rank(cause: dict) -> float:
    boost = min(len(cause["competitors_ahead"]) * 5, 10)
    return SEVERITY_SCORE[cause["severity"]] + cause["impact"] + boost



def _pct(x: float) -> str:
    return f"{round(x * 100)}%"


def _ai_causes(ai):
    """Causes from the AI answer check. Returns (causes, whether third-party sources dominate)."""
    if not ai or not ai.get("ok"):
        return [], False
    out = []
    tally = {}
    for i, p in enumerate(ai.get("prompts", []), 1):
        if not p.get("runs_ok"):
            continue
        n, prompt = p["runs_ok"], p["prompt"]
        instead = [t["domain"] for t in p["top_cited"] if not t.get("is_you")][:4]
        for t in p["top_cited"]:
            if not t.get("is_you"):
                row = tally.setdefault(t["domain"], {"domain": t["domain"], "runs": 0, "category": t["category"]})
                row["runs"] += t["runs"]
        evidence = {"runs": n, "cited_instead": instead, "search_queries": p["search_queries"],
                    "cited_rate": p["cited_rate"], "consulted_rate": p["consulted_rate"],
                    "mentioned_rate": p["mentioned_rate"]}
        named = (" Your name did appear in the answer text without a link." if p["mentioned_rate"] > 0 else "")
        cited_instead = f" It cited: {', '.join(instead)}." if instead else ""

        if p["cited_rate"] == 0 and p["consulted_rate"] == 0:
            out.append(_cause(
                f"ai_not_retrieved_{i}", "visibility", "high", f'AI search did not use your site for "{prompt}"',
                f'In {n} AI answer(s) to "{prompt}", your site was never cited or even opened.{cited_instead}{named}',
                "The search step never retrieved your page. Check crawler access and rankings, make sure one page "
                "answers this exact question, and get listed where the cited sources are. The searches the AI ran "
                "are in the evidence: your page should answer those.", evidence, impact=12))
        elif p["cited_rate"] == 0:
            out.append(_cause(
                f"ai_read_not_cited_{i}", "visibility", "high", f'AI search read your site but cited others for "{prompt}"',
                f'In {_pct(p["consulted_rate"])} of {n} answer(s) to "{prompt}" the AI retrieved your site, '
                f'but it never cited it.{cited_instead}{named}',
                "Your page was found but did not give the AI a quotable answer. Put a direct 1-3 sentence answer "
                "to this question near the top, state the facts it needs, and compare with the cited pages.",
                evidence, impact=10))
        elif p["cited_rate"] < 1:
            cited = p["outcome_counts"]["cited"]
            out.append(_cause(
                f"ai_inconsistent_{i}", "visibility", "low", f'Cited in only {cited} of {n} answers for "{prompt}"',
                f'Your site was cited in {cited} of {n} AI answers to "{prompt}", so the result is not reliable.',
                "Make the answer more prominent and complete so it is chosen every time.", evidence, impact=3))

    total = sum(t["runs"] for t in tally.values())
    third = sum(t["runs"] for t in tally.values() if t["category"])
    dominated = total >= 3 and third / total >= 0.5
    if dominated:
        top = sorted((t for t in tally.values() if t["category"]), key=lambda t: -t["runs"])[:6]
        cats = sorted({t["category"] for t in top})
        out.append(_cause(
            "ai_cited_sources", "authority", "medium", "AI answers lean on third-party sources",
            f"{_pct(third / total)} of the sources AI answers cited were third-party sites "
            f"({', '.join(cats)}), such as {', '.join(t['domain'] for t in top[:3])}.",
            "Check whether your brand is listed, reviewed or discussed on these sites, and where it is not, take part "
            "there with genuine answers, listings and reviews.", top, impact=6))

    entity = ai.get("entity")
    if entity and entity["recognized"] == "no":
        out.append(_cause(
            "entity_unknown", "authority", "low", "The AI model does not recognise your brand",
            f'Asked without web search, the model said it does not know "{entity["brand"]}".',
            "Build the signals models learn from: a clear About page, Organization schema with sameAs links "
            "(LinkedIn, Crunchbase, Wikipedia or Wikidata if you qualify), a consistent brand name, and mentions "
            "in press and directories. New brands are often not recognised yet.", entity, impact=2))
    return out, dominated


def build_causes(checks: list, visibility: list, competitor_results: list, ai: dict | None = None) -> list:
    """
    checks:             the audit's check list (on-page, AI-readiness, AI judge)
    visibility:         one Google-visibility result per prompt (each may carry an "error")
    competitor_results: outputs of analyze_competitors (may be empty)
    ai:                 output of run_answer_checks (optional): what AI search actually cited
    """
    causes = []

    # --- from audit checks ---
    ahead_by_check = {}
    for res in competitor_results:
        for gap in res["comparison"]["gaps"]:
            ahead_by_check.setdefault(gap["id"], set()).update(a["domain"] for a in gap["competitors_ahead"])

    for c in checks:
        if c["status"] in ("pass", "info"):
            continue
        key = _key(c["id"])
        category = CATEGORY.get(key, "content")
        impact = _impact(c)
        causes.append(_cause(
            c["id"], category, _severity(category, c["id"], c["status"], impact), c["name"],
            c["message"], c.get("recommendation") or "", c.get("evidence"), impact,
            competitors_ahead=sorted(ahead_by_check.get(c["id"], [])),
        ))

    # --- not ranking on Google ---
    for i, v in enumerate(visibility, 1):
        if not v or "error" in v:
            continue
        prompt = v.get("search_query", "")
        top = [r["url"] for r in v.get("organic_results", [])[:3] if r.get("url")]
        if not v.get("found_in_top_10"):
            causes.append(_cause(
                f"not_ranking_{i}", "visibility", "high", f'Not in Google\'s top 10 for "{prompt}"',
                f'Your domain did not appear in the first 10 Google results for "{prompt}".',
                "Fix the on-page issues in this report, make sure a page targets this exact question and "
                "answers it directly, and compare it with the pages that rank (see the competitor section).",
                {"top_results": top}, impact=SEVERITY_SCORE["high"] / 5))
        elif (v.get("position") or 0) >= 6:
            causes.append(_cause(
                f"not_ranking_{i}", "visibility", "low", f'Ranks #{v["position"]} on Google for "{prompt}"',
                f'Your page ranks at position {v["position"]}, lower down the first page.',
                "Close the gaps in the competitor comparison to move up.",
                {"top_results": top}, impact=2))

    # --- what competitors have that you do not ---
    questions, topics, third = {}, {}, {}
    for res in competitor_results:
        for q in res["content_gaps"]["questions"]:
            questions.setdefault(q["question"], q)
        for t in res["content_gaps"]["topics"]:
            topics.setdefault(t["topic"], t)
        for t in res["third_party_sources"]:
            third.setdefault(t["domain"], t)
    if questions or topics:
        qs, ts = list(questions.values())[:6], list(topics.values())[:5]
        severity = "medium" if len(qs) >= 3 or len(ts) >= 2 else "low"
        causes.append(_cause(
            "competitor_content_gaps", "content", severity, "Questions and topics competitors cover that you do not",
            f"Competitor pages answer {len(qs)} question(s) and cover {len(ts)} topic(s) your page does not.",
            "Add short, direct answers to these questions, each as its own heading with a 1-3 sentence answer.",
            {"questions": [q["question"] for q in qs], "topics": [t["topic"] for t in ts]},
            impact=6 if severity == "medium" else 3))
    ai_found, suppress_third_party = _ai_causes(ai)
    causes.extend(ai_found)
    if third and not suppress_third_party:     # AI citation data is stronger evidence than Google results
        items = list(third.values())[:6]
        cats = sorted({t["category"] for t in items})
        causes.append(_cause(
            "third_party_presence", "authority", "low", "Third-party sites rank for your prompts",
            f"Results include {', '.join(cats)} sites ({', '.join(t['domain'] for t in items[:4])}).",
            "Check whether your brand is listed or mentioned on these sites, and where it is not, "
            "contribute there (genuine answers, listings, reviews).",
            [{"domain": t["domain"], "category": t["category"]} for t in items], impact=2))

    causes.sort(key=_rank, reverse=True)
    for rank, cause in enumerate(causes, 1):
        cause["rank"] = rank
    return causes


# =====================================================================
# Headline and the rules-based narrative (used when the LLM is off or fails)
# =====================================================================

def build_headline(summary: dict, causes: list, visibility: list, ai: dict | None = None) -> dict:
    google = [{"prompt": v.get("search_query"), "found": v.get("found_in_top_10"), "position": v.get("position")}
              for v in visibility if v and "error" not in v]
    critical = [c for c in causes if c["severity"] == "critical"]
    none_ranking = bool(google) and not any(g["found"] for g in google)

    ai_rows = [{"prompt": p["prompt"], "runs": p["runs_ok"], "cited_rate": p["cited_rate"],
                "consulted_rate": p["consulted_rate"], "mentioned_rate": p["mentioned_rate"]}
               for p in (ai or {}).get("prompts", []) if p.get("runs_ok")]
    ai_cited_any = any(r["cited_rate"] > 0 for r in ai_rows)

    if critical:
        verdict = "Technical blockers likely stop AI systems from reading or using this page."
    elif ai_rows and not ai_cited_any:
        verdict = "AI search answers did not cite this site for any of your prompts."
    elif none_ranking and not ai_cited_any:
        verdict = "AI crawlers can read this page, but it does not rank for your prompts."
    elif summary["overall_score"] < 55:
        verdict = "The page is reachable, but its content is hard for an AI to quote."
    else:
        verdict = "The page is in reasonable shape; the remaining fixes are incremental."

    return {"score": summary["overall_score"], "grade": summary["grade"], "verdict": verdict,
            "issue_counts": {s: sum(1 for c in causes if c["severity"] == s) for s in SEVERITY_SCORE},
            "google": google, "ai_visibility": ai_rows}


def _first_sentence(text: str, limit: int = 220) -> str:
    text = (text or "").split("\n")[0].strip()
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text)[:limit]


def rules_narrative(causes: list, headline: dict) -> dict:
    n = headline["issue_counts"]
    top = [c["title"] for c in causes[:3]]
    summary = f"GEO score {headline['score']}/100 (grade {headline['grade']}). {headline['verdict']}"
    if causes:
        summary += (f" {len(causes)} likely causes found ({n['critical']} critical, {n['high']} high)."
                    f" Start with: {'; '.join(top)}.")
    steps = [{"cause_id": c["id"], "step": _first_sentence(c["fix"]) or c["title"], "effort": c["effort"]}
             for c in causes[:6]]
    return {"summary": summary, "action_plan": steps}