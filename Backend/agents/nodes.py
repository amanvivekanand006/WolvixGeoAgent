import asyncio
import logging
from typing import Any
from urllib.parse import urlparse

from audit.auditor import run_ai_readiness, run_onpage_audit
from audit.scoring import score_audit
from answers.engine import run_answer_checks
from competitor.analyzer import analyze_competitors
from crawler.site_files import collect_site_data
from crawler.smart_fetch import smart_fetch
from crawler.url_safety import assert_public_url
from judge.llm_judge import judge_to_checks, run_judge
from search_provider.google_search import check_google_visibility, normalize_domain

from agents.llm import get_agent_llm
from agents.schemas import GEOPlan, GEOReport
from agents.state import GEOState

log = logging.getLogger("geo.agents")
AGENT_NAMES = ["audit", "readiness", "visibility", "judge", "answers", "competitors"]


def _log(agent: str, status: str, detail: str = "") -> list[dict[str, str]]:
    return [{"agent": agent, "status": status, "detail": detail}]


async def planner_node(state: GEOState) -> dict[str, Any]:
    """Use OpenAI structured output to select the specialist capabilities."""
    llm = get_agent_llm().with_structured_output(GEOPlan)
    prompt = f"""
You are the planning component of Wolvix GEO Agent.
Select the capabilities needed for the user's goal. Available capabilities:
- audit: on-page SEO/GEO checks such as title, headings, schema, FAQs and readability.
- readiness: robots.txt, sitemap, AI crawler access and rendering checks.
- visibility: Google organic visibility for the supplied search prompts.
- judge: evaluate how clearly the page explains the business and answers the prompts.
- answers: query an AI model with web search and check whether the brand is mentioned/cited.
- competitors: compare the website with pages ranking in Google for the supplied prompts.

Choose only relevant capabilities. For a comprehensive GEO analysis, choose all six.
If competitors is selected, also select visibility because competitor discovery depends on Google results.
Return a concise reason. Do not claim that Google visibility is the same as visibility in ChatGPT or other AI products.

User goal: {state['goal']}
Website: {state['url']}
Search prompts: {state['prompts']}
"""
    plan = await llm.ainvoke(prompt)
    selected = list(dict.fromkeys(plan.selected_agents))
    if "competitors" in selected and "visibility" not in selected:
        selected.append("visibility")
    return {
        "selected_agents": selected,
        "planning_reason": plan.reason,
        "execution_log": _log("planner", "completed", plan.reason),
    }


async def crawl_node(state: GEOState) -> dict[str, Any]:
    """Fetch the target page once and share parsed data with all specialists."""
    
    print("[CRAWLER] Started")
    
    url = state["url"]
    await assert_public_url(url)

    try:
        fetched = await smart_fetch(url)
        page = fetched.get("page") or {}
        status_code = page.get("status_code")
        if status_code and status_code >= 400:
            raise ValueError(f"Website returned HTTP {status_code}.")
        content_type = page.get("content_type") or ""
        if content_type and "html" not in content_type.lower():
            raise ValueError(f"The supplied URL did not return an HTML page ({content_type}).")

        final_url = page.get("url") or url
    
        print("[CRAWLER Try block] Started")

        site_result = await collect_site_data(final_url)
        if not isinstance(site_result, dict):
            site_result = {"error": "Site metadata could not be collected."}
        print("[CRAWLER] Website fetched successfully")
    
    except Exception as exc:
        log.exception("Site metadata collection failed")
        print(f"ACTUAL ERROR: {repr(exc)}", flush=True)
        site_result = {"error": "Site metadata collection failed."}
        # log.warning("Site metadata collection failed (%s)", type(exc).__name__)
        # site_result = {"error": "Site metadata collection failed."}

    return {
        "page_result": fetched,
        "site_data": site_result,
        "url": final_url,
        "execution_log": _log("crawler", "completed", "Website fetched and parsed once."),
    }


async def _load_competitor_page(url: str) -> dict[str, Any]:
    """Safe competitor-page loader; failures are isolated to that competitor."""
    try:
        await assert_public_url(url)
        result = await asyncio.wait_for(smart_fetch(url), timeout=45)
        return result
    except Exception as exc:
        log.info("Competitor page could not be loaded (%s)", type(exc).__name__)
        return {"error": "Competitor page could not be loaded."}


async def _run_specialist(state: GEOState, agent: str) -> dict[str, Any]:
    """Run one named specialist; the graph exposes each specialist as its own node."""
    if agent not in state.get("selected_agents", []):
        return {
            "agent_results": {agent: {"skipped": True, "reason": "Not selected by planner."}},
            "execution_log": _log(agent, "skipped", "Not selected by planner."),
        }
    page_result = state["page_result"]
    parsed = page_result["parsed"]
    page = page_result["page"]
    final_url = page.get("url") or state["url"]
    rendering = page_result.get("rendering") or {}
    site = state.get("site_data") or {}
    prompts = state["prompts"]

    try:
        if agent == "audit":
            checks = run_onpage_audit(parsed)
            result = {"summary": score_audit(checks), "checks": checks}

        elif agent == "readiness":
            checks = run_ai_readiness(parsed, site, rendering, final_url)
            result = {"summary": score_audit(checks), "checks": checks}

        elif agent == "visibility":
            async def one(prompt: str):
                try:
                    return await check_google_visibility(final_url, prompt)
                except Exception as exc:
                    log.warning("Visibility check failed (%s)", type(exc).__name__)
                    return {"search_query": prompt, "error": f"Visibility check failed ({type(exc).__name__})."}
            result = await asyncio.gather(*(one(prompt) for prompt in prompts))

        elif agent == "judge":
            judge = await run_judge(parsed, final_url, prompts)
            result = {"ai_judge": judge, "checks": judge_to_checks(judge)}

        elif agent == "answers":
            result = await run_answer_checks(
                prompts[:3],
                state.get("ai_answer_runs", 1),
                state.get("country", "US"),
                normalize_domain(final_url),
                parsed,
                state.get("brand_names", []),
            )

        else:
            raise ValueError(f"Unknown specialist agent: {agent}")

        return {
            "agent_results": {agent: result},
            "execution_log": _log(agent, "completed"),
        }
    except Exception as exc:
        log.exception("Specialist %s failed", agent)
        return {
            "agent_results": {agent: {"error": f"Agent failed ({type(exc).__name__})."}},
            "execution_log": _log(agent, "failed", type(exc).__name__),
        }


async def audit_node(state: GEOState):
    return await _run_specialist(state, "audit")


async def readiness_node(state: GEOState):
    return await _run_specialist(state, "readiness")


async def visibility_node(state: GEOState):
    return await _run_specialist(state, "visibility")


async def judge_node(state: GEOState):
    return await _run_specialist(state, "judge")


async def answers_node(state: GEOState):
    return await _run_specialist(state, "answers")


async def supervisor_node(state: GEOState) -> dict[str, Any]:
    """Review specialist coverage before the dependent competitor stage and synthesis."""
    results = state.get("agent_results", {})
    selected = state.get("selected_agents", [])
    missing = [name for name in selected if name not in results and name != "competitors"]
    failed = [name for name, result in results.items() if isinstance(result, dict) and result.get("error")]
    review = {
        "selected_agents": selected,
        "completed_agents": list(results.keys()),
        "missing_agents": missing,
        "failed_agents": failed,
        "can_continue": not missing,
        "note": "Failed specialist results will be reported as limitations; available evidence will still be synthesized.",
    }
    return {
        "supervisor_review": review,
        "execution_log": _log("supervisor", "completed", f"{len(results)} specialist result(s) reviewed."),
    }


async def competitor_node(state: GEOState) -> dict[str, Any]:
    """Run competitor comparison after visibility results are available."""
    selected = state.get("selected_agents", [])
    if "competitors" not in selected:
        return {"agent_results": {"competitors": {"skipped": True, "reason": "Not selected by planner."}}}

    visibility_results = state.get("agent_results", {}).get("visibility", [])
    page_result = state["page_result"]
    page = page_result["page"]
    own = {
        "url": page.get("url") or state["url"],
        "parsed": page_result["parsed"],
        "rendering": page_result.get("rendering"),
    }
    comparisons = []
    limit = min(state.get("competitor_prompts", 1), len(state["prompts"]), len(visibility_results))
    for prompt, visibility in zip(state["prompts"][:limit], visibility_results[:limit]):
        if visibility.get("error") or not visibility.get("organic_results"):
            comparisons.append({"prompt": prompt, "skipped": True, "reason": visibility.get("error", "No organic results returned.")})
            continue
        try:
            comparison = await analyze_competitors(
                own=own,
                visibility=visibility,
                prompt=prompt,
                load_page=_load_competitor_page,
                judge_fn=run_judge,
                max_competitors=state.get("max_competitors", 3),
                judge_mode="prompt",
            )
            comparisons.append(comparison)
        except Exception as exc:
            log.exception("Competitor comparison failed")
            comparisons.append({"prompt": prompt, "error": f"Comparison failed ({type(exc).__name__})."})

    return {
        "agent_results": {"competitors": comparisons},
        "execution_log": _log("competitors", "completed", f"{len(comparisons)} prompt comparison(s) processed."),
    }


async def strategy_node(state: GEOState) -> dict[str, Any]:
    """Synthesize evidence into an actionable, structured GEO strategy."""
    llm = get_agent_llm().with_structured_output(GEOReport)
    evidence = {
        "url": state["url"],
        "goal": state["goal"],
        "prompts": state["prompts"],
        "agent_results": state.get("agent_results", {}),
        "supervisor_review": state.get("supervisor_review", {}),
    }
    prompt = f"""
You are the GEO strategy agent for Wolvix GEO Agent.
Create a practical website optimization report using ONLY the supplied evidence.
Do not invent scores, search positions, crawler findings, citations, or competitor facts.
If an agent failed or returned an error, mention that as a limitation rather than guessing.
Distinguish Google organic visibility from AI-answer visibility. AI-answer results are sampled and may vary.
Recommendations must be specific, prioritized, and traceable to evidence in the supplied results.
Avoid claiming that a recommendation guarantees ranking or AI citations.

Evidence:
{evidence}
"""
    report = await llm.ainvoke(prompt)
    return {
        "final_report": report.model_dump(),
        "execution_log": _log("strategy", "completed", "Evidence-based GEO report generated."),
    }
