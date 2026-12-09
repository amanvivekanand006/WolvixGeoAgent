import asyncio
import logging
import re
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import httpx
from bson import ObjectId
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

import config
from agents.api import router as geo_agent_router
from answers.engine import run_answer_checks
from audit.auditor import run_ai_readiness, run_audit, run_full_audit
from audit.scoring import score_audit
from competitor.analyzer import analyze_competitors
from crawler.site_files import collect_site_data
from crawler.smart_fetch import smart_fetch
from crawler.url_safety import UnsafeURLError, assert_public_url
from db import analyses_col, close_db, competitors_col, google_data_col, reports_col
from judge.llm_judge import judge_to_checks, run_judge
from orchestrator.jobs import JobManager, JobQueueFull
from orchestrator.narrative import write_narrative
from orchestrator.pipeline import STAGES, Deps, StageError, run_pipeline
from schemas import (AIAnswersRequest, AnalyzeRequest, AuditRequest, CompetitorRequest, JudgeRequest,
                     ReportRequest, VisibilityRequest)
from search_provider.google_search import (
    check_google_visibility,
    normalize_domain,
)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("geo")


async def _persist_job(job) -> None:
    await reports_col.replace_one({"_id": job.id}, {"_id": job.id, **job.to_dict()}, upsert=True)


job_manager = JobManager(
    max_concurrent=config.MAX_CONCURRENT_JOBS,
    max_queued=config.MAX_QUEUED_JOBS,
    timeout=config.JOB_TIMEOUT_SECONDS,
    ttl_seconds=config.JOB_TTL_SECONDS,
    persist=_persist_job,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await job_manager.shutdown()
    await close_db()


app = FastAPI(
    title="GEO Auditor API",
    description="Audit websites for Generative Engine Optimization readiness.",
    version="0.7.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(geo_agent_router)


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------

async def _load_page(url: str) -> dict:
    """Fetch + parse a page and turn every failure into a clear HTTP error."""
    try:
        await assert_public_url(url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    try:
        result = await smart_fetch(url)
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="The website took too long to respond.")
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to connect to website: {type(exc).__name__}: {exc}",
        )
    except Exception:
        log.exception("Page load failed for %s", url)
        raise HTTPException(
            status_code=502,
            detail="Could not load the page (the browser rendering step failed).",
        )

    page = result["page"]
    status = page.get("status_code")
    if status and status >= 400:
        raise HTTPException(
            status_code=422,
            detail=f"Website returned HTTP {status}. The page may not exist, "
                   f"or the site may block automated requests.",
        )

    content_type = page.get("content_type") or ""
    if content_type and "html" not in content_type.lower():
        raise HTTPException(
            status_code=422,
            detail=f"That URL is not an HTML page (content-type: {content_type}).",
        )

    return result


async def _visibility(url: str, prompt: str) -> dict:
    """Google visibility for one prompt. Never raises: failures become an `error` field."""
    try:
        return await check_google_visibility(url, prompt)
    except httpx.HTTPStatusError as exc:
        # Do not use str(exc) here: it contains the request URL, which includes the API key.
        return {"search_query": prompt,
                "error": f"Search provider returned HTTP {exc.response.status_code}."}
    except httpx.RequestError:
        return {"search_query": prompt, "error": "Could not reach the search provider."}
    except RuntimeError as exc:  # missing key, or an error message from SerpAPI
        return {"search_query": prompt, "error": str(exc)}
    except Exception:
        log.exception("Visibility check failed for %r", prompt)
        return {"search_query": prompt, "error": "Visibility check failed."}


async def _try_load(url: str) -> dict:
    """Like _load_page, but a failure becomes {"error": ...} instead of an exception.
    Used for competitor pages: one broken competitor must not fail the whole comparison."""
    try:
        return await asyncio.wait_for(_load_page(url), timeout=45)
    except HTTPException as exc:
        return {"error": exc.detail}
    except asyncio.TimeoutError:
        return {"error": "The page took too long to load."}


async def _visibility_cached(url: str, prompt: str, refresh: bool):
    """Reuse Google results saved in the last 24 hours (saves SerpAPI credits). Returns (result, source)."""
    domain = normalize_domain(url)
    now = datetime.now(timezone.utc)
    if not refresh:
        try:
            doc = await google_data_col.find_one(
                {"target_domain": domain, "search_query": prompt,
                 "created_at": {"$gte": now - timedelta(hours=24)}},
                sort=[("created_at", -1)],
            )
        except Exception:
            log.exception("Mongo read failed; fetching live results instead")
            doc = None
        if doc:
            return {k: v for k, v in doc.items() if k not in ("_id", "analysis_id", "created_at")}, "cache"

    result = await _visibility(url, prompt)
    if "error" not in result:
        await _save(google_data_col, {**result, "created_at": now})
    return result, "live"


async def _save(collection, document: dict) -> bool:
    """Best-effort save. A database problem should not lose the user's results."""
    try:
        await collection.insert_one(dict(document))  # copy: insert_one adds _id to the dict
        return True
    except Exception:
        log.exception("Mongo insert failed")
        return False


def _trim_parsed(parsed: dict) -> dict:
    trimmed = dict(parsed)
    trimmed["body_text"] = parsed.get("body_text", "")[:100_000]
    return trimmed


async def _skipped():
    return None


def _trim_site(site: dict) -> dict:
    """Keep stored documents small: robots.txt can be up to 500 KB."""
    trimmed = dict(site)
    if isinstance(trimmed.get("robots"), dict):
        trimmed["robots"] = {**trimmed["robots"], "text": trimmed["robots"].get("text", "")[:50_000]}
    if isinstance(trimmed.get("llms"), dict):
        trimmed["llms"] = {**trimmed["llms"], "text": trimmed["llms"].get("text", "")[:5_000]}
    return trimmed


# ---------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------

@app.get("/")
async def root():
    return {"message": "GEO Auditor API is running"}


@app.post("/api/analyze")
async def analyze(req: AnalyzeRequest):
    """
    The main endpoint: crawl the page, run the on-page audit, and check
    Google visibility for each prompt.
    """
    # Fetch first: if the page cannot be audited we stop before spending search credits.
    page_result = await _load_page(str(req.url))
    parsed = page_result["parsed"]
    final_url = page_result["page"]["url"]

    # Site files, Google checks and the AI judge are independent: run them together.
    site, visibility, judge = await asyncio.gather(
        collect_site_data(final_url),
        asyncio.gather(*[_visibility(final_url, p) for p in req.prompts]),
        run_judge(parsed, final_url, req.prompts) if req.ai_judge else _skipped(),
    )

    audit = run_full_audit(parsed, site=site, rendering=page_result["rendering"], page_url=final_url,
                           extra_checks=judge_to_checks(judge))

    analysis_id = ObjectId()
    created_at = datetime.now(timezone.utc)

    saved = await _save(analyses_col, {
        "_id": analysis_id,
        "url": str(req.url),
        "final_url": final_url,
        "prompts": req.prompts,
        "created_at": created_at,
        "rendering": page_result["rendering"],
        "audit": audit,
        "visibility": visibility,
        "site": _trim_site(site),
        "ai_judge": judge,
        "parsed": _trim_parsed(parsed),
    })

    for item in visibility:
        if "error" not in item:
            await _save(google_data_col, {
                **item, "analysis_id": str(analysis_id), "created_at": created_at,
            })

    return {
        "success": True,
        "saved": saved,
        "analysis_id": str(analysis_id) if saved else None,
        "created_at": created_at.isoformat(),
        "url": final_url,
        "prompts": req.prompts,
        "rendering": page_result["rendering"],
        "audit": audit,
        "visibility": visibility,
        "ai_judge": judge,
    }


@app.get("/api/analyses/{analysis_id}")
async def get_analysis(analysis_id: str, include_parsed: bool = False):
    if not ObjectId.is_valid(analysis_id):
        raise HTTPException(status_code=404, detail="Analysis not found.")

    try:
        doc = await analyses_col.find_one(
            {"_id": ObjectId(analysis_id)},
            projection=None if include_parsed else {"parsed": 0},
        )
    except Exception:
        log.exception("Mongo read failed")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    if not doc:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    doc["analysis_id"] = str(doc.pop("_id"))
    doc["created_at"] = doc["created_at"].isoformat()
    return doc


# ----- individual "agents", still available one by one ----------------

@app.post("/api/audit")
async def audit_website(request: AuditRequest):
    """Agent 1: crawl a page and return the parsed content (no scoring)."""
    result = await _load_page(str(request.url))
    return {
        "success": True,
        "website": result["page"]["url"],
        "status_code": result["page"]["status_code"],
        "rendering": result["rendering"],
        "parsed": result["parsed"],
    }


@app.post("/api/ai-readiness")
async def ai_readiness(request: AuditRequest):
    """Agent 4: can AI crawlers reach and read this page? (robots.txt, firewall, JS, sitemap)"""
    result = await _load_page(str(request.url))
    final_url = result["page"]["url"]
    site = await collect_site_data(final_url)
    checks = run_ai_readiness(result["parsed"], site, result["rendering"], final_url)
    return {
        "success": True,
        "url": final_url,
        "summary": score_audit(checks),
        "checks": checks,
    }


@app.post("/api/ai-judge")
async def ai_judge(req: JudgeRequest):
    """Agent 5: an LLM reads the page: is it clear to an AI, and does it answer these prompts?"""
    result = await _load_page(str(req.url))
    final_url = result["page"]["url"]
    judge = await run_judge(result["parsed"], final_url, req.prompts)

    if not judge["ok"]:
        code = 503 if judge["not_configured"] else 502
        raise HTTPException(status_code=code, detail=" ".join(judge["errors"]) or "AI judge failed.")

    checks = judge_to_checks(judge)
    return {"success": True, "url": final_url, "summary": score_audit(checks), "checks": checks, "ai_judge": judge}


@app.post("/api/ai-answers")
async def ai_answers(req: AIAnswersRequest):
    """
    Agent 8: ask an AI system with web search your prompts and see whether it cites, reads or mentions you.
    Each prompt is sampled several times because AI answers vary. Costs roughly a cent per search plus
    tokens: see usage.estimated_cost_usd. Prefer POST /api/reports for the full picture.
    """
    url = str(req.url)
    try:
        await assert_public_url(url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    page = await _try_load(url)                     # only used to learn the brand name; failure is fine
    parsed = page.get("parsed")
    final_url = page.get("page", {}).get("url", url)

    result = await run_answer_checks(req.prompts, req.runs, req.country, normalize_domain(final_url),
                                     parsed, req.brand_names)
    if not result["ok"]:
        code = 503 if result["not_configured"] else 502
        raise HTTPException(status_code=code, detail=" ".join(result["errors"]) or "The AI answer check failed.")
    return {"success": True, "url": final_url, **result}


@app.post("/api/visibility")
async def google_visibility(req: VisibilityRequest):
    """Agent 2: is this domain in Google's top 10 for this prompt?"""
    result = await _visibility(str(req.url), req.prompt)
    if "error" in result:
        raise HTTPException(status_code=502, detail=result["error"])

    saved = await _save(google_data_col, {**result, "created_at": datetime.now(timezone.utc)})
    return {"success": True, "saved": saved, **result}


@app.post("/api/competitors")
async def competitors(req: CompetitorRequest):
    """
    Agent 6: who outranks you on Google for this prompt, and what do their pages have that yours lacks?
    Costs: up to one SerpAPI search (skipped if saved in the last 24h), up to max_competitors page
    loads, and 1 LLM call per page (2 in judge_mode "full").
    """
    own_page = await _load_page(str(req.url))          # your own page must load, or we stop
    final_url = own_page["page"]["url"]

    visibility, source = await _visibility_cached(final_url, req.prompt, req.refresh)
    if "error" in visibility:
        raise HTTPException(status_code=502, detail=visibility["error"])
    if not visibility.get("organic_results"):
        raise HTTPException(status_code=404, detail="Google returned no results for this prompt.")

    result = await analyze_competitors(
        own={"url": final_url, "parsed": own_page["parsed"], "rendering": own_page["rendering"]},
        visibility=visibility,
        prompt=req.prompt,
        load_page=_try_load,
        judge_fn=run_judge,
        max_competitors=req.max_competitors,
        judge_mode=req.judge_mode,
    )

    created_at = datetime.now(timezone.utc)
    saved = await _save(competitors_col, {
        "url": final_url, "created_at": created_at, "visibility_source": source,
        "google_position": visibility.get("position"), **result,
    })
    return {"success": True, "saved": saved, "created_at": created_at.isoformat(),
            "visibility_source": source, "google_position": visibility.get("position"), **result}


# ----- the full report (runs every agent, in the background) -----------

async def _load_for_pipeline(url: str) -> dict:
    try:
        return await _load_page(url)
    except HTTPException as exc:
        raise StageError(str(exc.detail))


async def _report_runner(req: dict, progress) -> dict:
    # Dependencies are looked up when the job runs, so each call uses the current helpers.
    deps = Deps(
        load_page=_load_for_pipeline,
        load_competitor_page=_try_load,
        get_visibility=lambda url, prompt: _visibility_cached(url, prompt, False),
        collect_site=collect_site_data,
        run_judge=run_judge,
        check_ai_answers=run_answer_checks,
        narrate=write_narrative,
    )
    return await run_pipeline(req, deps, progress)


@app.post("/api/reports", status_code=202)
async def create_report(req: ReportRequest):
    """
    Starts a full analysis (page audit, AI-crawler access, AI review, Google rankings, competitors)
    and returns immediately. Poll GET /api/reports/{job_id} for progress and the finished report.
    """
    try:
        await assert_public_url(str(req.url))      # fail fast, before a job is created
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    try:
        job = job_manager.submit(req.model_dump(mode="json"), STAGES, _report_runner)
    except JobQueueFull:
        raise HTTPException(status_code=429, detail="The server is busy. Please try again in a few minutes.")
    return {"job_id": job.id, "status": job.status, "status_url": f"/api/reports/{job.id}"}


@app.get("/api/reports/{job_id}")
async def get_report(job_id: str):
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise HTTPException(status_code=404, detail="Report not found.")

    job = job_manager.get(job_id)
    if job:
        return job.to_dict()

    try:                                            # not in memory: finished earlier, or the server restarted
        doc = await reports_col.find_one({"_id": job_id})
    except Exception:
        log.exception("Mongo read failed")
        raise HTTPException(status_code=503, detail="Database unavailable.")
    if not doc:
        raise HTTPException(status_code=404, detail="Report not found.")

    doc.pop("_id", None)
    if doc.get("status") in ("queued", "running"):  # it was in flight when the server stopped
        doc["status"] = "failed"
        doc["error"] = "The server restarted while this report was running. Please run it again."
        for stage in doc.get("stages", []):
            if stage["status"] in ("running", "pending"):
                stage["status"] = "failed" if stage["status"] == "running" else "skipped"
    return doc


# ----- legacy ----------------------------------------------------------

@app.post("/checking_audits", deprecated=True)
def audit_checks(data: dict):
    """Old endpoint kept for your current tests. Prefer /api/analyze."""
    parsed = data.get("additionalProp1") or data.get("parsed") or data
    return run_audit(parsed)