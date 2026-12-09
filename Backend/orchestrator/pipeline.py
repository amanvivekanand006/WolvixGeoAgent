"""
The orchestrator. A fixed pipeline, not a free-roaming agent: the order of steps never changes, so
cost and behaviour are predictable. The LLM is used inside two stages (the AI review and the
narrative), never to decide what to run.

Everything external is passed in through `Deps`, so this module can be tested without a network.
"""
import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Callable

from audit.auditor import run_full_audit
from competitor.analyzer import analyze_competitors
from judge.llm_judge import estimate_cost, judge_to_checks
from search_provider.google_search import normalize_domain
from orchestrator.jobs import UserFacingError
from orchestrator.report import build_causes, build_headline, rules_narrative

log = logging.getLogger("geo.pipeline")

STAGES = [
    ("load_page", "Loading your page"),
    ("site_files", "Checking robots.txt, sitemap and AI crawler access"),
    ("google", "Checking Google rankings"),
    ("ai_judge", "AI review of your page"),
    ("ai_answers", "Asking AI search your prompts"),
    ("audit", "Scoring the audit"),
    ("competitors", "Comparing with competitors"),
    ("report", "Writing the report"),
]


class StageError(UserFacingError):
    """A stage failed in a way that stops the report."""


@dataclass
class Deps:
    load_page: Callable            # async (url) -> {"page","parsed","rendering"}; raises StageError
    load_competitor_page: Callable  # async (url) -> same dict, or {"error": "..."}; never raises
    get_visibility: Callable       # async (url, prompt) -> (result_dict, "live" | "cache")
    collect_site: Callable         # async (url) -> site dict; never raises
    run_judge: Callable            # async (parsed, url, prompts, include_page=True) -> judge dict; never raises
    check_ai_answers: Callable     # async (prompts, runs, country, domain, parsed, brand_names) -> dict; never raises
    narrate: Callable              # async (causes, headline) -> (narrative_dict, usage); may raise


class _Usage:
    """Adds up what the run cost."""

    def __init__(self):
        self.tokens_in = self.tokens_out = self.google_searches = self.ai_searches = 0
        self.cost = 0.0
        self.cost_known = True

    def add_llm(self, tokens_in, tokens_out, cost):
        self.tokens_in += tokens_in or 0
        self.tokens_out += tokens_out or 0
        if cost is None:
            self.cost_known = False
        else:
            self.cost += cost

    def add_judge(self, usage):
        if usage:
            self.add_llm(usage.get("input_tokens"), usage.get("output_tokens"), usage.get("estimated_cost_usd"))

    def to_dict(self):
        return {"llm_input_tokens": self.tokens_in, "llm_output_tokens": self.tokens_out,
                "estimated_llm_cost_usd": round(self.cost, 4) if self.cost_known else None,
                "google_searches": self.google_searches, "ai_search_calls": self.ai_searches}


async def run_pipeline(req: dict, deps: Deps, progress) -> dict:
    """
    req: {"url", "prompts", "ai_judge", "competitor_prompts", "llm_summary",
          "ai_answers", "ai_answer_runs", "country", "brand_names"}   (the last four are optional)
    Returns the report dict. Raises StageError only if the page itself cannot be loaded.
    """
    started = time.monotonic()
    prompts = req["prompts"]
    warnings, usage = [], _Usage()

    # ---------- 1. your page (the only fatal stage) ----------
    progress.start("load_page")
    try:
        page = await deps.load_page(req["url"])
    except StageError as exc:
        progress.fail("load_page", str(exc))
        raise
    parsed, rendering, final_url = page["parsed"], page["rendering"], page["page"]["url"]
    progress.done("load_page", f"{len(parsed.get('body_text', '').split())} words read")

    # ---------- 2. independent stages, run together ----------
    async def site_stage():
        progress.start("site_files")
        try:
            site = await deps.collect_site(final_url)
        except Exception:
            log.exception("site_files stage crashed")
            site = {"error": "Crashed"}
        if site.get("error"):
            progress.fail("site_files", "Could not fetch robots.txt and sitemap")
            warnings.append("robots.txt, sitemap and crawler-access checks could not run.")
        else:
            progress.done("site_files")
        return site

    async def google_stage():
        progress.start("google")

        async def one(prompt):
            try:
                return await deps.get_visibility(final_url, prompt)
            except Exception:
                log.exception("visibility crashed for %r", prompt)
                return {"search_query": prompt, "error": "Visibility check failed."}, "live"

        pairs = await asyncio.gather(*[one(p) for p in prompts])
        ok = [r for r, _src in pairs if "error" not in r]
        usage.google_searches += sum(1 for r, src in pairs if "error" not in r and src == "live")
        for r, _src in pairs:
            if "error" in r:
                warnings.append(f'Google check failed for "{r.get("search_query")}": {r["error"]}')
        (progress.done if ok else progress.fail)("google", f"{len(ok)} of {len(prompts)} prompts checked")
        return [r for r, _src in pairs]

    async def judge_stage():
        if not req["ai_judge"]:
            progress.skip("ai_judge", "Turned off")
            return None
        progress.start("ai_judge")
        try:
            judge = await deps.run_judge(parsed, final_url, prompts)
        except Exception:
            log.exception("judge crashed")
            judge = {"ok": False, "errors": ["The AI review failed."], "page": None, "prompts": None, "usage": None}
        usage.add_judge(judge.get("usage"))
        if judge["ok"]:
            progress.done("ai_judge")
        else:
            progress.fail("ai_judge", (judge["errors"] or ["Unavailable"])[0])
        warnings.extend(judge["errors"])
        return judge

    async def answers_stage():
        n = min(req.get("ai_answers", 0), len(prompts))
        if n == 0:
            progress.skip("ai_answers", "Turned off")
            return None
        runs = req.get("ai_answer_runs", 2)
        progress.start("ai_answers", f"{n} prompt(s) x {runs} samples")
        try:
            ai = await deps.check_ai_answers(prompts[:n], runs, req.get("country", "US"), normalize_domain(final_url),
                                             parsed, req.get("brand_names", []))
        except Exception:
            log.exception("AI answer stage crashed")
            ai = {"ok": False, "errors": ["The AI answer check failed."], "prompts": [], "entity": None, "usage": None}
        u = ai.get("usage") or {}
        usage.add_llm(u.get("input_tokens"), u.get("output_tokens"), u.get("estimated_cost_usd"))
        usage.ai_searches += u.get("search_calls", 0)
        (progress.done if ai["ok"] else progress.fail)("ai_answers", None if ai["ok"] else (ai["errors"] or ["Unavailable"])[0])
        warnings.extend(ai.get("errors", []))
        return ai

    site, visibility, judge, ai = await asyncio.gather(site_stage(), google_stage(), judge_stage(), answers_stage())

    # ---------- 3. scoring ----------
    progress.start("audit")
    audit = run_full_audit(parsed, site=site, rendering=rendering, page_url=final_url,
                           extra_checks=judge_to_checks(judge))
    progress.done("audit", f"{len(audit['checks'])} checks")

    # ---------- 4. competitors (optional, the expensive stage) ----------
    competitor_results = []
    n = min(req["competitor_prompts"], len(prompts))
    if n == 0:
        progress.skip("competitors", "Turned off")
    else:
        progress.start("competitors")
        loaded = {}   # one page load per competitor URL, shared by every prompt

        def load_once(url):
            if url not in loaded:
                loaded[url] = asyncio.ensure_future(deps.load_competitor_page(url))
            return loaded[url]

        for prompt, vis in zip(prompts[:n], visibility[:n]):
            if "error" in vis or not vis.get("organic_results"):
                warnings.append(f'No Google results to compare for "{prompt}".')
                continue
            try:
                result = await analyze_competitors(
                    own={"url": final_url, "parsed": parsed, "rendering": rendering},
                    visibility=vis, prompt=prompt, load_page=load_once, judge_fn=deps.run_judge,
                    max_competitors=3, judge_mode="prompt" if req["ai_judge"] else "off")
            except Exception:
                log.exception("competitor analysis crashed for %r", prompt)
                warnings.append(f'Competitor comparison failed for "{prompt}".')
                continue
            usage.add_judge((result.get("judge") or {}).get("usage"))
            competitor_results.append(result)
        (progress.done if competitor_results else progress.fail)(
            "competitors", f"{len(competitor_results)} prompt(s) compared")

    # ---------- 5. the report ----------
    progress.start("report")
    causes = build_causes(audit["checks"], visibility, competitor_results, ai)
    headline = build_headline(audit["summary"], causes, visibility, ai)

    narrative, source = None, "rules"
    if req["llm_summary"] and causes:
        try:
            narrative, llm_usage = await deps.narrate(causes, headline)
            source = "ai"
            usage.add_llm(llm_usage["input"], llm_usage["output"],
                          estimate_cost(_model(), llm_usage["input"], llm_usage["output"]))
        except Exception:
            log.warning("Narrative unavailable; using the rules-based summary", exc_info=True)
            narrative = None
    if narrative is None:
        narrative = rules_narrative(causes, headline)
    progress.done("report", f"{len(causes)} likely causes")

    return {
        "url": final_url,
        "prompts": prompts,
        "headline": headline,
        "summary": narrative["summary"],
        "action_plan": narrative["action_plan"],
        "narrative_source": source,
        "causes": causes,
        "details": {"audit": audit, "visibility": visibility, "ai_judge": judge, "ai_answers": ai,
                    "competitors": competitor_results},
        "meta": {"warnings": list(dict.fromkeys(warnings)), "usage": usage.to_dict(),
                 "duration_seconds": round(time.monotonic() - started, 1)},
    }


def _model() -> str:
    import config
    return config.JUDGE_MODEL