"""
Agent 6: who outranks you for a prompt, and what do their pages have that yours doesn't?

Pure logic. Page loading and the LLM judge are passed in, so this module does no network
calls of its own and is easy to test.
"""
import asyncio
import re
from urllib.parse import urlparse

from audit.auditor import run_onpage_audit
from audit.checks import _extract_qa
from audit.scoring import DEFAULT_WEIGHT, WEIGHTS, score_audit
from search_provider.google_search import domain_matches, normalize_domain

# =====================================================================
# 1. Choosing competitors
# =====================================================================

# Sites that rank for almost everything but are not competitors you can audit.
# They still matter for GEO, so they are reported separately.
THIRD_PARTY = {
    "community":  ["reddit.com", "quora.com", "stackoverflow.com", "stackexchange.com", "news.ycombinator.com"],
    "video":      ["youtube.com", "youtu.be", "vimeo.com", "tiktok.com"],
    "reference":  ["wikipedia.org", "wikihow.com", "britannica.com"],
    "reviews":    ["g2.com", "capterra.com", "trustpilot.com", "softwareadvice.com", "getapp.com",
                   "gartner.com", "producthunt.com", "trustradius.com"],
    "social":     ["linkedin.com", "facebook.com", "x.com", "twitter.com", "instagram.com", "pinterest.com"],
    "publishing": ["medium.com", "substack.com", "dev.to", "hashnode.com", "blogspot.com", "wordpress.com"],
}
_LOOKUP = {domain: cat for cat, domains in THIRD_PARTY.items() for domain in domains}
NON_HTML = (".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".zip")


def _third_party_category(domain: str):
    for d, cat in _LOOKUP.items():
        if domain == d or domain.endswith("." + d):
            return cat
    return None


def select_competitors(results, own_domain, n=3):
    """
    From Google's results, pick up to n competitor pages (one per domain, in rank order).
    Returns (competitors, third_party_sources).
    """
    competitors, third_party, seen = [], [], set()
    for r in results or []:
        url = r.get("url") or ""
        if not url:
            continue
        try:
            domain = normalize_domain(url)
        except ValueError:
            continue
        if "." not in domain or not re.fullmatch(r"[a-z0-9.\-]+", domain):   # not a real hostname
            continue
        if domain_matches(own_domain, url):
            continue

        item = {"position": r.get("position"), "domain": domain, "url": url,
                "title": r.get("title"), "snippet": r.get("snippet")}
        category = _third_party_category(domain)
        if category:
            third_party.append({**item, "category": category})
            continue
        if urlparse(url).path.lower().endswith(NON_HTML) or domain in seen:
            continue
        seen.add(domain)
        if len(competitors) < n:
            competitors.append(item)
    return competitors, third_party[:6]


# =====================================================================
# 2. Feature-by-feature comparison
# =====================================================================

COMPARED = ["definition", "faq", "pricing", "reviews", "marketing", "readability",
            "json_ld", "meta_description", "content"]
POINTS = {"pass": 2, "warning": 1, "fail": 0}
MAX_SPARES = 3   # extra candidates tried when a competitor page cannot be loaded


def _brief(check) -> str | None:
    """One short line describing HOW a page satisfies a check, taken from its evidence."""
    ev, cid = check.get("evidence"), check["id"]
    try:
        if cid == "definition" and isinstance(ev, str):
            return ev[:200]
        if cid == "faq" and isinstance(ev, dict) and ev.get("questions"):
            return "e.g. " + "; ".join(ev["questions"][:2])
        if cid == "pricing" and isinstance(ev, dict):
            parts = []
            if ev.get("price_examples"):
                parts.append("prices: " + ", ".join(ev["price_examples"][:3]))
            if ev.get("free_statement"):
                parts.append("free option: " + ev["free_statement"][:100])
            return "; ".join(parts) or None
        if cid == "reviews" and isinstance(ev, dict):
            return ", ".join(k.replace("_", " ") for k, v in ev.items() if v) or None
        if cid == "marketing" and isinstance(ev, dict):
            return f"{ev['fluff_per_100_words']} promotional terms per 100 words"
        if cid == "readability" and isinstance(ev, dict):
            return f"average {ev['avg_words']} words per sentence"
        if cid in ("json_ld", "meta_description", "content") and isinstance(ev, str):
            return ev[:150]
    except (KeyError, TypeError):
        pass
    return None


def compare_sites(own_checks, competitors):
    """competitors: [{"domain", "checks"}]. Returns (matrix, gaps, advantages)."""
    own = {c["id"]: c for c in own_checks}
    matrix, gaps, advantages = [], [], []

    for cid in COMPARED:
        mine = own.get(cid)
        if not mine:
            continue
        theirs = {c["domain"]: next((x for x in c["checks"] if x["id"] == cid), None) for c in competitors}
        matrix.append({"id": cid, "name": mine["name"], "you": mine["status"],
                       "competitors": {d: (x["status"] if x else None) for d, x in theirs.items()}})

        my_points = POINTS.get(mine["status"])
        if my_points is None:
            continue
        ahead = [(d, x) for d, x in theirs.items() if x and POINTS.get(x["status"], -1) > my_points]
        behind = [d for d, x in theirs.items() if x and POINTS.get(x["status"], 99) < my_points]
        weight = WEIGHTS.get(cid, DEFAULT_WEIGHT)

        if ahead:
            gaps.append({
                "id": cid, "name": mine["name"], "your_status": mine["status"],
                "competitors_ahead": [{"domain": d, "status": x["status"], "how": _brief(x)} for d, x in ahead],
                "recommendation": mine.get("recommendation"),
                "_rank": (len(ahead), weight),
            })
        if behind and len(behind) * 2 >= len(competitors):
            advantages.append({"id": cid, "name": mine["name"], "your_status": mine["status"],
                               "competitors_behind": behind, "_rank": (len(behind), weight)})

    for lst in (gaps, advantages):
        lst.sort(key=lambda g: g["_rank"], reverse=True)
        for g in lst:
            del g["_rank"]
    return matrix, gaps[:8], advantages[:5]


# =====================================================================
# 3. Content gaps: topics and questions competitors cover and you don't
# =====================================================================

_STOP = set("""a an the and or but of to in on at for from by with about as is are was were be been being it its this
that these those what which who whom how why when where can could should would will do does did have has had not no
you your yours we our ours us they their i my me""".split())
# Ignored in HEADINGS only (never in questions, where "free" and "price" are the point):
# navigation/call-to-action words, plus topics the feature comparison already covers (pricing, reviews, FAQ).
_GENERIC = set("""home menu footer header navigation contact about blog news login log sign signup subscribe newsletter
copyright privacy terms cookie cookies follow share related resources resource more learn read get started start
free trial demo book request call now today new latest top best our team company careers jobs
pricing price prices plan plans cost review reviews testimonial testimonials faq faqs frequently asked
question questions answer answers""".split())


def _tokens(text: str, drop=frozenset(), generic: bool = True) -> frozenset:
    """
    Meaningful words of a heading or question, lightly stemmed.
    generic=True also drops call-to-action words ("free trial", "get started") that are noise in headings
    but essential in questions like "Is it free?", so questions use generic=False.
    """
    out = set()
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if len(w) < 3 or w in _STOP or w in drop or (generic and w in _GENERIC):
            continue
        out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return frozenset(out)


def _jaccard(a, b) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def _brand_tokens(domain: str) -> frozenset:
    """Words that identify a site's own name, so 'Is RivalA free?' and 'Is Acme free?' compare equal."""
    label = domain.split(".")[0].lower()
    return frozenset({label.replace("-", "")} | set(re.findall(r"[a-z0-9]+", label)))


def _cluster(items, key_index=2, threshold=0.5):
    """Group near-identical headings/questions. item = (domain, text, tokens, extra)."""
    clusters = []
    for item in items:
        for c in clusters:
            if _jaccard(item[2], c["tokens"]) >= threshold:
                c["items"].append(item)
                break
        else:
            clusters.append({"tokens": item[2], "items": [item]})
    return clusters


def content_gaps(own_parsed, own_domain, competitors):
    """competitors: [{"domain", "parsed"}]. Topics = headings, questions = FAQ-style Q&A."""
    own_drop = _brand_tokens(own_domain)
    own_headings = [h["text"] for h in own_parsed.get("headings", [])]
    own_questions = [q for q, _a in _extract_qa(own_parsed)]
    body = own_parsed.get("body_text", "")

    # two views of your page: one for topics (call-to-action words ignored), one for questions (kept)
    topic_pool = [_tokens(t, own_drop) for t in own_headings + own_questions]
    topic_body = _tokens(body, own_drop)
    question_pool = [_tokens(t, own_drop, generic=False) for t in own_headings + own_questions]
    question_body = _tokens(body, own_drop, generic=False)

    def covered(tokens, pool, body_tokens) -> bool:
        if any(_jaccard(tokens, p) >= 0.5 or (tokens and tokens <= p) for p in pool):
            return True
        return bool(tokens) and tokens <= body_tokens   # discussed in prose, just without a heading

    topic_items, question_items = [], []
    for comp in competitors:
        drop = _brand_tokens(comp["domain"]) | own_drop
        parsed = comp["parsed"]
        for h in parsed.get("headings", []):
            if h["level"] not in (2, 3, 4) or not 1 <= len(h["text"].split()) <= 12:
                continue
            if h["text"].strip().endswith("?"):      # question headings are reported under "questions"
                continue
            t = _tokens(h["text"], drop)
            if t and not covered(t, topic_pool, topic_body):
                topic_items.append((comp["domain"], h["text"], t, None))
        for q, a in _extract_qa(parsed):
            t = _tokens(q, drop, generic=False)
            if t and not covered(t, question_pool, question_body):
                question_items.append((comp["domain"], q, t, a))

    min_domains = 2 if len(competitors) >= 2 else 1

    topics = []
    for c in _cluster(topic_items):
        domains = list(dict.fromkeys(i[0] for i in c["items"]))
        if len(domains) >= min_domains:
            topics.append({"topic": c["items"][0][1], "seen_on": domains,
                           "examples": list(dict.fromkeys(i[1] for i in c["items"]))[:3]})
    topics.sort(key=lambda t: -len(t["seen_on"]))

    questions = []
    for c in _cluster(question_items):
        domains = list(dict.fromkeys(i[0] for i in c["items"]))
        first = c["items"][0]
        questions.append({"question": first[1], "seen_on": domains,
                          "example_answer": (first[3] or "")[:200]})
    questions.sort(key=lambda q: -len(q["seen_on"]))

    return {"topics": topics[:8], "questions": questions[:8]}


# =====================================================================
# 4. Summaries and takeaways
# =====================================================================

def _summary(domain, url, parsed, checks, rendering):
    return {
        "domain": domain,
        "url": url,
        "title": parsed.get("title"),
        "words": len(parsed.get("body_text", "").split()),
        "headings": len(parsed.get("headings", [])),
        "faq_questions": len(_extract_qa(parsed)),
        "schema_types": parsed.get("schema_types", []),
        "needs_javascript": bool((rendering or {}).get("used_browser")),
        "onpage_score": score_audit(checks)["overall_score"],
        "checks_status": {c["id"]: c["status"] for c in checks if c["status"] != "info"},
    }


def _answer_entry(judge):
    if not judge or not judge.get("prompts"):
        return None
    r = judge["prompts"][0]
    if r.get("answers_prompt") is None:
        return None
    return {k: r.get(k) for k in ("answers_prompt", "answer_from_page", "evidence_quote",
                                  "evidence_verified", "missing_facts")}


def _same_page(a: str, b: str) -> bool:
    def norm(u):
        p = urlparse(u or "")
        return (p.hostname or "").removeprefix("www.") + p.path.rstrip("/")
    return norm(a) == norm(b)


def _takeaways(you, comps, gaps, advantages, content, answers, third_party):
    loaded = [c for c in comps if c.get("loaded")]
    out = []
    if not loaded:
        return ["None of the competitor pages could be loaded, so there is nothing to compare against."]

    mine = (answers.get("you") or {}).get("answers_prompt")
    leading = [d for d, a in (answers.get("competitors") or {}).items() if a and a["answers_prompt"] == "yes"]
    if answers.get("available") and mine:
        if leading and mine != "yes":
            out.append(f"{len(leading)} of {len(loaded)} competitors answer this prompt directly; "
                       f"your page {'only partly answers' if mine == 'partial' else 'does not answer'} it.")
        elif mine == "yes" and len(leading) < len(loaded):
            out.append(f"Your page answers this prompt directly, and only {len(leading)} of "
                       f"{len(loaded)} competitors do.")

    if gaps:
        top = ", ".join(f"{g['name']} ({len(g['competitors_ahead'])} of {len(loaded)})" for g in gaps[:3])
        out.append(f"Competitors lead you on: {top}.")
    if content["questions"]:
        out.append(f"Competitors answer {len(content['questions'])} question(s) your page does not, "
                   f"for example: \"{content['questions'][0]['question']}\"")
    if content["topics"]:
        out.append("Topics competitors cover that you do not: " +
                   "; ".join(t["topic"] for t in content["topics"][:3]) + ".")
    if advantages:
        out.append("You are ahead on: " + ", ".join(a["name"] for a in advantages[:3]) + ".")
    if third_party:
        cats = sorted({t["category"] for t in third_party})
        out.append(f"Top results also include third-party sites ({', '.join(cats)}). "
                   "Pages like these often feed AI answers, so check whether you are listed or mentioned there.")
    if you.get("google_ranking_url"):
        out.append(f"Google ranks {you['google_ranking_url']} for this prompt, not the page you submitted.")
    return out[:7]


# =====================================================================
# 5. Orchestrator
# =====================================================================

async def analyze_competitors(own, visibility, prompt, load_page, judge_fn,
                              max_competitors=3, judge_mode="prompt", concurrency=2):
    """
    own:        {"url", "parsed", "rendering"} for the page being audited (already loaded)
    visibility: result of check_google_visibility for this url + prompt
    load_page:  async fn(url) -> {"page","parsed","rendering"} or {"error": "..."} (never raises)
    judge_fn:   async fn(parsed, url, [prompt], include_page=bool) -> run_judge() result
    judge_mode: "off" | "prompt" (does each page answer the prompt) | "full" (also clarity score)
    """
    own_domain = normalize_domain(own["url"])
    # Candidates beyond the requested number are spares: competitor pages often block bots (403,
    # Cloudflare) or time out, and a failed page should not cost you a comparison.
    candidates, third_party = select_competitors(visibility.get("organic_results"), own_domain,
                                                 max_competitors + MAX_SPARES)

    sem = asyncio.Semaphore(concurrency)   # real browsers are heavy: do not open many at once

    async def fetch(c):
        async with sem:
            return c, await load_page(c["url"])

    fetched, queue, succeeded = [], list(candidates), 0
    while queue and succeeded < max_competitors:
        batch, queue = queue[: max_competitors - succeeded], queue[max_competitors - succeeded:]
        results = await asyncio.gather(*[fetch(c) for c in batch])
        fetched += results
        succeeded += sum(1 for _c, res in results if res.get("parsed") and not res.get("error"))
    fetched.sort(key=lambda pair: pair[0].get("position") or 999)

    own_checks = run_onpage_audit(own["parsed"])
    sites = []   # internal view with parsed pages and checks
    for c, res in fetched:
        if res.get("error") or not res.get("parsed"):
            sites.append({**c, "loaded": False, "error": res.get("error") or "Could not load the page."})
            continue
        checks = run_onpage_audit(res["parsed"])
        sites.append({**c, "loaded": True, "parsed": res["parsed"], "checks": checks,
                      **_summary(c["domain"], res["page"]["url"], res["parsed"], checks, res["rendering"])})
    loaded = [s for s in sites if s["loaded"]]

    # ---- LLM: does each page answer the prompt? ----
    judge_errors, usage = [], {"input_tokens": 0, "output_tokens": 0, "estimated_cost_usd": 0.0}
    judged = {}
    if judge_mode != "off":
        include_page = judge_mode == "full"
        targets = [("__you__", own["parsed"], own["url"])] + [(s["domain"], s["parsed"], s["url"]) for s in loaded]
        results = await asyncio.gather(*[judge_fn(p, u, [prompt], include_page=include_page) for _k, p, u in targets],
                                       return_exceptions=True)
        for (key, _p, _u), res in zip(targets, results):
            if isinstance(res, Exception):
                judge_errors.append("The AI judge failed for one page.")
                continue
            judged[key] = res
            judge_errors += res.get("errors", [])
            u = res.get("usage") or {}
            usage["input_tokens"] += u.get("input_tokens", 0)
            usage["output_tokens"] += u.get("output_tokens", 0)
            cost = u.get("estimated_cost_usd")
            usage["estimated_cost_usd"] = None if cost is None or usage["estimated_cost_usd"] is None \
                else round(usage["estimated_cost_usd"] + cost, 4)

    answers = {"available": False, "you": None, "competitors": {}}
    if judge_mode != "off":
        answers["you"] = _answer_entry(judged.get("__you__"))
        answers["competitors"] = {s["domain"]: _answer_entry(judged.get(s["domain"])) for s in loaded}
        answers["available"] = answers["you"] is not None
    answers["errors"] = list(dict.fromkeys(judge_errors))

    def clarity(key):
        j = judged.get(key)
        return (j or {}).get("page", {}).get("clarity_score") if j and j.get("page") else None

    # ---- comparisons ----
    matrix, gaps, advantages = compare_sites(own_checks, loaded)
    content = content_gaps(own["parsed"], own_domain, loaded)

    you = _summary(own_domain, own["url"], own["parsed"], own_checks, own.get("rendering"))
    you["google_position"] = visibility.get("position")
    ranking = (visibility.get("matched_result") or {}).get("url")
    if ranking and not _same_page(ranking, own["url"]):
        you["google_ranking_url"] = ranking
    if clarity("__you__") is not None:
        you["ai_clarity_score"] = clarity("__you__")

    public = []
    for s in sites:
        view = {k: v for k, v in s.items() if k not in ("parsed", "checks")}
        if s["loaded"] and clarity(s["domain"]) is not None:
            view["ai_clarity_score"] = clarity(s["domain"])
        public.append(view)

    return {
        "prompt": prompt,
        "you": you,
        "competitors": public,
        "third_party_sources": third_party,
        "comparison": {"matrix": matrix, "gaps": gaps, "advantages": advantages},
        "content_gaps": content,
        "answerability": answers,
        "takeaways": _takeaways(you, sites, gaps, advantages, content, answers, third_party),
        "judge": {"mode": judge_mode, "usage": usage if judge_mode != "off" else None},
    }