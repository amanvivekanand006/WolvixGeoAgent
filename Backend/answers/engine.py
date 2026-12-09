"""
Agent 8: ask an AI search system the user's prompts and see who it cites.

Everything before this step estimated visibility from Google and on-page signals. This measures the
outcome directly: for each prompt, does an AI answer with web search cite your site, did it at least
read it, or does it mention you by name?

Honest limits (also returned to the user): this is ONE vendor's model with web search, answers vary
from run to run, and results vary by country. So each prompt is sampled several times and reported
as a rate, never as a single yes/no.
"""
import asyncio
import logging
import re
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import openai
from pydantic import BaseModel

import config
from competitor.analyzer import _third_party_category
from judge.llm_judge import JudgeNotConfigured, _structured_call, estimate_cost, get_client
from search_provider.google_search import domain_matches, normalize_domain

log = logging.getLogger("geo.answers")

MAX_OUTPUT_TOKENS = 8000      # reasoning tokens count against this; answers themselves are short
SAMPLE_CHARS = 1500


# =====================================================================
# Reading a response
# =====================================================================

def _get(obj, key, default=None):
    """Read a field from an SDK object or a plain dict."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def clean_url(url: str) -> str:
    """Drop tracking parameters (OpenAI appends utm_source=openai) and fragments, so the same page matches."""
    p = urlparse(url or "")
    query = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith("utm_")]
    return urlunparse((p.scheme, p.netloc, p.path, p.params, urlencode(query), ""))


def _domain(url: str):
    try:
        return normalize_domain(url)
    except ValueError:
        return None


def parse_response(response) -> dict:
    """Pull the answer text, citations, searched queries and consulted pages out of a Responses API result."""
    text, citations, consulted, queries, searches = [], [], [], [], 0

    for item in _get(response, "output", []) or []:
        kind = _get(item, "type")
        if kind == "web_search_call":
            action = _get(item, "action")
            action_type = _get(action, "type")
            if action_type in (None, "search"):
                searches += 1                       # only search actions are billed
                found = _get(action, "queries") or ([_get(action, "query")] if _get(action, "query") else [])
                queries.extend(q for q in found if q)
                consulted.extend(_get(s, "url") for s in (_get(action, "sources") or []) if _get(s, "url"))
            elif _get(action, "url"):               # open_page / find_in_page
                consulted.append(_get(action, "url"))
        elif kind == "message":
            for part in _get(item, "content", []) or []:
                if _get(part, "type") != "output_text":
                    continue
                text.append(_get(part, "text", "") or "")
                for a in _get(part, "annotations", []) or []:
                    if _get(a, "type") == "url_citation" and _get(a, "url"):
                        citations.append({"url": _get(a, "url"), "title": _get(a, "title"),
                                          "start": _get(a, "start_index", 0) or 0})

    # distinct pages, in the order they appear in the answer
    seen, ordered = set(), []
    for c in sorted(citations, key=lambda c: c["start"]):
        url = clean_url(c["url"])
        if url.rstrip("/") not in seen:
            seen.add(url.rstrip("/"))
            domain = _domain(url)
            ordered.append({"url": url, "title": c["title"], "domain": domain,
                            "category": _third_party_category(domain) if domain else None})
    return {
        "text": "".join(text),
        "citations": ordered,
        "consulted_urls": list(dict.fromkeys(clean_url(u) for u in consulted)),
        "queries": list(dict.fromkeys(queries)),
        "search_calls": searches,
        "incomplete": _get(response, "status") == "incomplete",
    }


# =====================================================================
# Brand names and "did the AI mention / cite / read you?"
# =====================================================================

_GENERIC_NAMES = {"home", "welcome", "index", "official", "website", "site", "homepage", "online", "app"}


def derive_brand_names(domain: str, parsed: dict | None, extra=()) -> list:
    """Names an AI might use for the site. User-supplied names come first."""
    names = [n.strip() for n in extra if n and n.strip()]
    label = domain.split(".")[0]
    names += [label, label.replace("-", " "), domain]
    parsed = parsed or {}
    site_name = (parsed.get("meta") or {}).get("og:site_name")
    if site_name:
        names.append(site_name)
    title = parsed.get("title") or ""
    first = re.split(r"\s[|\-–—:·]\s", title)[0].strip()
    if first and len(first.split()) <= 4:
        names.append(first)

    out, seen = [], set()
    for n in names:
        key = n.lower()
        if len(n) >= 3 and key not in seen and key not in _GENERIC_NAMES:
            seen.add(key)
            out.append(n)
    return out[:8]


def find_mentions(text: str, names: list) -> list:
    return [n for n in names if re.search(rf"(?<![\w]){re.escape(n)}(?![\w])", text or "", re.I)]


def judge_run(run: dict, domain: str, names: list) -> dict:
    """What happened to the user's site in one AI answer."""
    cited = [c for c in run["citations"] if c["domain"] and domain_matches(domain, c["url"])]
    consulted = any(domain_matches(domain, u) for u in run["consulted_urls"])
    mentions = find_mentions(run["text"], names)

    rank = None
    if cited:
        order = list(dict.fromkeys(c["domain"] for c in run["citations"] if c["domain"]))
        rank = order.index(cited[0]["domain"]) + 1
    if cited:
        outcome = "cited"
    elif consulted:
        outcome = "read_not_cited"
    elif mentions:
        outcome = "mentioned_only"
    else:
        outcome = "absent"
    return {"outcome": outcome, "cited": bool(cited), "cited_url": cited[0]["url"] if cited else None,
            "cited_rank": rank, "consulted": consulted or bool(cited), "mentioned": bool(mentions),
            "mention_names": mentions}


# =====================================================================
# Calling the API
# =====================================================================

def _explain(exc: Exception) -> str:
    """User-facing message for a failed sample. Details stay in the server log."""
    model = config.ANSWER_MODEL
    if isinstance(exc, JudgeNotConfigured):
        return str(exc)
    if isinstance(exc, openai.AuthenticationError):
        return "OPENAI_API_KEY was rejected by the API."
    if isinstance(exc, openai.PermissionDeniedError):
        return f"This OpenAI account is not allowed to use '{model}' with web search."
    if isinstance(exc, openai.NotFoundError):
        return f"The model '{model}' was not found for this API key. Check ANSWER_MODEL."
    if isinstance(exc, openai.RateLimitError):
        if getattr(exc, "code", None) == "insufficient_quota":
            return "OpenAI reports no remaining API credit for this key. Check billing on platform.openai.com."
        return "The AI answer check is rate limited right now. Try again shortly."
    if isinstance(exc, (openai.APITimeoutError, openai.APIConnectionError)):
        return "Could not reach the AI answer check in time."
    if isinstance(exc, openai.BadRequestError):
        log.error("AI answer request rejected", exc_info=exc)
        return f"The API rejected the web search request for '{model}'. Try another ANSWER_MODEL."
    log.error("AI answer check failed", exc_info=exc)
    return "The AI answer check failed."


async def _ask_once(prompt: str, country: str) -> dict:
    client = get_client()
    tool = {"type": "web_search", "search_context_size": config.ANSWER_CONTEXT_SIZE,
            "user_location": {"type": "approximate", "country": country}}
    base = dict(model=config.ANSWER_MODEL, input=prompt, tools=[tool],
                tool_choice="required",                       # search must run, or there is nothing to measure
                include=["web_search_call.action.sources"],   # every page consulted, not only the cited ones
                store=False, max_output_tokens=MAX_OUTPUT_TOKENS)
    try:
        response = await client.responses.create(**base, reasoning={"effort": config.ANSWER_EFFORT})
    except openai.BadRequestError as exc:
        log.warning("Reasoning setting rejected (%s); retrying with defaults", getattr(exc, "message", exc))
        response = await client.responses.create(**base)

    run = parse_response(response)
    usage = getattr(response, "usage", None)
    run["usage"] = {"input": getattr(usage, "input_tokens", 0) or 0, "output": getattr(usage, "output_tokens", 0) or 0}
    return run


class EntityKnowledge(BaseModel):
    recognized: Literal["yes", "partly", "no"]
    description: str


ENTITY_SYSTEM = ("You answer only from your own training knowledge. You have no internet access in this "
                 "conversation. Never guess: if you do not recognise something, say so.")


async def _entity_check(brand: str, domain: str):
    user = (f'Do you know of a company, product or website called "{brand}" (domain: {domain})?\n'
            'recognized: "yes" only if you can say what it is from memory; "partly" if you recognise the name but '
            'are unsure what it does; "no" if you do not recognise it.\n'
            'description: one sentence of what you know, or an empty string if you do not know it.')
    parsed, usage = await _structured_call(ENTITY_SYSTEM, user, EntityKnowledge)
    return {"brand": brand, "recognized": parsed.recognized, "description": parsed.description.strip()[:300],
            "note": "The model's own claim about what it remembers; it can be wrong. Not seeing a small or new "
                    "brand is normal."}, usage


# =====================================================================
# One prompt, several samples
# =====================================================================

def _aggregate(prompt: str, runs: list, errors: list, domain: str) -> dict:
    n = len(runs)
    if n == 0:
        return {"prompt": prompt, "runs_ok": 0, "error": errors[0] if errors else "No answers were returned."}

    counts = {k: sum(1 for r in runs if r["you"]["outcome"] == k) for k in ("cited", "read_not_cited", "mentioned_only", "absent")}
    tally = {}
    for r in runs:
        for c in {c["domain"]: c for c in r["citations"] if c["domain"]}.values():
            t = tally.setdefault(c["domain"], {"domain": c["domain"], "runs": 0, "category": c["category"],
                                               "is_you": domain_matches(domain, c["url"])})
            t["runs"] += 1
    top = sorted(tally.values(), key=lambda t: -t["runs"])[:8]

    return {
        "prompt": prompt,
        "runs_ok": n,
        "outcome_counts": counts,
        "cited_rate": round(counts["cited"] / n, 2),
        "consulted_rate": round(sum(1 for r in runs if r["you"]["consulted"]) / n, 2),
        "mentioned_rate": round(sum(1 for r in runs if r["you"]["mentioned"]) / n, 2),
        "best_cited_rank": min((r["you"]["cited_rank"] for r in runs if r["you"]["cited_rank"]), default=None),
        "top_cited": top,
        "search_queries": list(dict.fromkeys(q for r in runs for q in r["queries"]))[:10],
        "sample_answer": runs[0]["text"][:SAMPLE_CHARS],
        "sample_citations": runs[0]["citations"][:8],
        "incomplete_runs": sum(1 for r in runs if r["incomplete"]),
        "errors": errors,
    }


async def run_answer_checks(prompts: list, runs: int, country: str, domain: str, parsed: dict | None,
                            brand_names=(), entity_check: bool = True) -> dict:
    """
    Never raises. Returns {ok, errors, not_configured, model, country, brands, prompts, entity, usage, caveats}.
    `prompts` holds one aggregated entry per prompt, in order.
    """
    out = {"ok": False, "errors": [], "not_configured": False, "model": config.ANSWER_MODEL, "country": country,
           "brands": derive_brand_names(domain, parsed, brand_names), "prompts": [], "entity": None, "usage": None,
           "caveats": ["One AI vendor's model with web search, not every AI product.",
                       "Answers vary from run to run, so results are rates over several samples.",
                       f"Results are for searches from country {country}; other countries can differ."]}
    names = out["brands"]
    sem = asyncio.Semaphore(config.ANSWER_CONCURRENCY)

    async def sample(prompt):
        async with sem:
            run = await _ask_once(prompt, country)
        run["you"] = judge_run(run, domain, names)
        return run

    async def entity():
        async with sem:
            return await _entity_check(names[0], domain)

    jobs = [[sample(p) for _ in range(runs)] for p in prompts]
    flat = [coro for group in jobs for coro in group]
    extra = [entity()] if entity_check and names else []
    results = await asyncio.gather(*flat, *extra, return_exceptions=True)

    sampled, entity_res = results[:len(flat)], (results[len(flat):] or [None])[0]
    tokens_in = tokens_out = searches = 0
    for i, prompt in enumerate(prompts):
        group = sampled[i * runs:(i + 1) * runs]
        good = [r for r in group if not isinstance(r, Exception)]
        errs = list(dict.fromkeys(_explain(r) for r in group if isinstance(r, Exception)))
        for r in good:
            tokens_in += r["usage"]["input"]
            tokens_out += r["usage"]["output"]
            searches += r["search_calls"]
        out["prompts"].append(_aggregate(prompt, good, errs, domain))
        out["errors"] += errs
        out["not_configured"] |= any(isinstance(r, JudgeNotConfigured) for r in group)

    if isinstance(entity_res, Exception):
        log.info("Entity check failed: %s", type(entity_res).__name__)
    elif entity_res:
        out["entity"], eu = entity_res
        tokens_in += eu["input"]
        tokens_out += eu["output"]

    out["errors"] = list(dict.fromkeys(out["errors"]))
    out["ok"] = any(p["runs_ok"] for p in out["prompts"])
    base = estimate_cost(config.ANSWER_MODEL, tokens_in, tokens_out)
    out["usage"] = {"input_tokens": tokens_in, "output_tokens": tokens_out, "search_calls": searches,
                    "estimated_cost_usd": None if base is None else round(base + searches * config.SEARCH_CALL_USD, 4)}
    return out