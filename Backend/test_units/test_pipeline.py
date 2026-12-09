# import asyncio, json
# from geo_fixtures import OWN_P, PAGES, RESULTS, R
# from orchestrator.jobs import Job, Progress
# from orchestrator.pipeline import Deps, STAGES, StageError, run_pipeline

# PROMPTS = ["best free crm", "acme pricing", "acme api"]
# SITE_BLOCKED = {"robots": {"status": 200, "error": None, "text": "User-agent: OAI-SearchBot\nDisallow: /\n", "sitemaps": []},
#                 "probe": {"baseline": {"status": 200, "x_robots_tag": None}, "bots": {"ClaudeBot": {"status": 200}}},
#                 "sitemap": {"kind": None, "tried": []}, "llms": {"status": 404, "text": "", "content_type": ""}}
# VIS = {"search_query": "x", "target_domain": "acme.com", "found_in_top_10": False, "position": None, "matched_result": None, "results_checked": 5, "organic_results": RESULTS}

# class Spy:
#     def __init__(self): self.loads, self.judge, self.vis, self.narr = [], [], [], 0

# def make_deps(spy, **over):
#     async def load_page(url): return {"page": {"url": url, "status_code": 200}, "parsed": OWN_P, "rendering": {"used_browser": False}}
#     async def load_comp(url):
#         spy.loads.append(url)
#         for d, p in PAGES.items():
#             if d in url: return {"page": {"url": url, "status_code": 200}, "parsed": p, "rendering": {"used_browser": False}}
#         return {"error": "Website returned HTTP 403."}
#     async def get_vis(url, prompt):
#         spy.vis.append(prompt); return {**VIS, "search_query": prompt}, ("cache" if prompt == "acme api" else "live")
#     async def collect(url): return SITE_BLOCKED
#     async def judge(parsed, url, prompts, include_page=True):
#         spy.judge.append((url, include_page, tuple(prompts)))
#         r = {"ok": True, "errors": [], "page": None, "prompts": [{"prompt": p, "answers_prompt": "partial", "answer_from_page": "a", "evidence_quote": "", "evidence_verified": False,
#               "missing_facts": ["pricing"], "recommended_addition": "Add [PRICE].", "note": None} for p in prompts],
#               "usage": {"input_tokens": 1000, "output_tokens": 200, "estimated_cost_usd": 0.01}}
#         if include_page: r["page"] = {"clarity_score": 62, "what_it_is": "A CRM", "key_facts": [], "unclear_sentences": [], "unverified_sentences_dropped": 0, "faq_quality": "weak", "faq_notes": "", "summary": "Some fluff.", "page_truncated": False}
#         return r
#     async def narrate(causes, headline):
#         spy.narr += 1
#         return {"summary": "AI summary.", "action_plan": [{"cause_id": causes[0]["id"], "step": "Do first.", "effort": "low"}]}, {"input": 800, "output": 100, "reasoning": 0}
#     d = dict(load_page=load_page, load_competitor_page=load_comp, get_visibility=get_vis, collect_site=collect, run_judge=judge, narrate=narrate); d.update(over)
#     return Deps(**d)

# def run(req_over=None, **deps_over):
#     spy = Spy(); req = {"url": "https://acme.com/", "prompts": PROMPTS, "ai_judge": True, "competitor_prompts": 1, "llm_summary": True}; req.update(req_over or {})
#     job = Job(req, STAGES); prog = Progress(job)
#     try: report = asyncio.run(run_pipeline(req, make_deps(spy, **deps_over), prog)); err = None
#     except Exception as e: report, err = None, e
#     prog.finalize()
#     return report, job, spy, err
# st = lambda job: {s["id"]: s["status"] for s in job.stages}

# # ---------- 1. full run ----------
# rep, job, spy, err = run(); assert err is None
# print("1. stages:", st(job))
# assert set(st(job).values()) == {"done"}
# assert rep["causes"][0]["id"] == "ai_crawlers" and rep["causes"][0]["severity"] == "critical"
# assert rep["headline"]["verdict"].startswith("Technical blockers") and rep["narrative_source"] == "ai" and rep["summary"] == "AI summary."
# assert len(rep["details"]["competitors"]) == 1 and rep["details"]["competitors"][0]["prompt"] == PROMPTS[0], "competitors only for the first prompt"
# assert len(rep["details"]["visibility"]) == 3 and rep["details"]["ai_judge"]["ok"] and len(rep["details"]["audit"]["checks"]) == 22
# u = rep["meta"]["usage"]; print("   usage:", u)
# # own judge 1000+200, competitor judge calls (you + 2 loaded rivals) 3x, narrative 800+100
# assert u["llm_input_tokens"] == 1000 * 4 + 800 and u["llm_output_tokens"] == 200 * 4 + 100 and u["google_searches"] == 2, "the cached lookup costs no search"
# assert u["estimated_llm_cost_usd"] > 0.04
# assert any(c["id"] == "competitor_content_gaps" for c in rep["causes"]) and any(c["competitors_ahead"] for c in rep["causes"])
# json.dumps(rep); print("   report is JSON-serialisable;", len(rep["causes"]), "causes; top 3:", [c["id"] for c in rep["causes"][:3]])

# # ---------- 2. shared competitor loads across prompts ----------
# rep, job, spy, err = run({"competitor_prompts": 3})
# loaded = [u for u in spy.loads]; print("2. competitor page loads with 3 prompts:", len(loaded), "->", sorted(set(loaded)))
# assert len(rep["details"]["competitors"]) == 3 and len(loaded) == len(set(loaded)), "each competitor page is fetched once, not once per prompt"

# # ---------- 3. options ----------
# rep, job, spy, err = run({"ai_judge": False}); assert st(job)["ai_judge"] == "skipped" and spy.judge == [] and rep["details"]["ai_judge"] is None
# assert not any(c["id"].startswith(("llm_clarity", "prompt_answer")) for c in rep["causes"]) and rep["details"]["competitors"][0]["judge"]["mode"] == "off"
# rep, job, spy, err = run({"competitor_prompts": 0}); assert st(job)["competitors"] == "skipped" and spy.loads == [] and rep["details"]["competitors"] == []
# rep, job, spy, err = run({"llm_summary": False}); assert spy.narr == 0 and rep["narrative_source"] == "rules" and rep["summary"].startswith("GEO score")
# async def bad_narrate(c, h): raise RuntimeError("quota")
# rep, job, spy, err = run(narrate=bad_narrate); assert err is None and rep["narrative_source"] == "rules" and st(job)["report"] == "done"
# print("3. ai_judge off / competitors off / llm_summary off / narrative failure: all handled")

# # ---------- 4. failure isolation ----------
# async def vis_down(url, prompt): return {"search_query": prompt, "error": "Search provider returned HTTP 429."}, "live"
# rep, job, spy, err = run(get_visibility=vis_down); print("4. Google down:", st(job)["google"], "|", rep["meta"]["warnings"][:2])
# assert err is None and st(job)["google"] == "failed" and any("Google check failed" in w for w in rep["meta"]["warnings"])
# assert st(job)["competitors"] == "failed" and any("No Google results to compare" in w for w in rep["meta"]["warnings"]) and rep["causes"]
# async def vis_crash(url, prompt): raise ValueError("boom")
# rep, job, spy, err = run(get_visibility=vis_crash); assert err is None and st(job)["google"] == "failed"
# async def site_err(url): return {"error": "TimeoutError"}
# rep, job, spy, err = run(collect_site=site_err); assert err is None and st(job)["site_files"] == "failed" and any("robots.txt" in w for w in rep["meta"]["warnings"])
# async def site_crash(url): raise RuntimeError("x")
# rep, job, spy, err = run(collect_site=site_crash); assert err is None and st(job)["site_files"] == "failed"
# async def judge_crash(*a, **k): raise RuntimeError("x")
# rep, job, spy, err = run({"competitor_prompts": 0}, run_judge=judge_crash); assert err is None and st(job)["ai_judge"] == "failed" and rep["details"]["ai_judge"]["ok"] is False
# async def judge_down(parsed, url, prompts, include_page=True): return {"ok": False, "errors": ["OPENAI_API_KEY is not set."], "page": None, "prompts": None, "usage": None}
# rep, job, spy, err = run({"competitor_prompts": 0}, run_judge=judge_down); assert st(job)["ai_judge"] == "failed" and "OPENAI_API_KEY is not set." in rep["meta"]["warnings"]
# print("   Google / site files / AI judge failures each become a warning; the report is still built")

# # ---------- 5. the page itself cannot load: the only fatal case ----------
# async def no_page(url): raise StageError("Website returned HTTP 403. The page may not exist, or the site may block automated requests.")
# rep, job, spy, err = run(load_page=no_page)
# print("5. page fails ->", type(err).__name__, "|", st(job))
# assert isinstance(err, StageError) and rep is None and st(job)["load_page"] == "failed"
# assert all(v == "skipped" for k, v in st(job).items() if k != "load_page"), "later stages must not look pending"
# assert spy.vis == [] and spy.loads == [], "no search credit or page loads spent when your own page fails"

# # ---------- 6. the stages run in parallel ----------
# import time
# async def slow_collect(url): await asyncio.sleep(0.3); return SITE_BLOCKED
# async def slow_vis(url, p): await asyncio.sleep(0.3); return {**VIS, "search_query": p}, "live"
# async def slow_judge(parsed, url, prompts, include_page=True): await asyncio.sleep(0.3); return {"ok": True, "errors": [], "page": None, "prompts": [], "usage": None}
# t = time.monotonic(); run({"competitor_prompts": 0, "llm_summary": False}, collect_site=slow_collect, get_visibility=slow_vis, run_judge=slow_judge); took = time.monotonic() - t
# print(f"6. site files + Google + AI review took {took:.2f}s (sequential would be >= 1.2s)"); assert took < 0.9
# print("\nALL PIPELINE TESTS PASSED")













































































































import asyncio, json
from geo_fixtures import OWN_P, PAGES, RESULTS, R
from orchestrator.jobs import Job, Progress
from orchestrator.pipeline import Deps, STAGES, StageError, run_pipeline

PROMPTS = ["best free crm", "acme pricing", "acme api"]
SITE_BLOCKED = {"robots": {"status": 200, "error": None, "text": "User-agent: OAI-SearchBot\nDisallow: /\n", "sitemaps": []},
                "probe": {"baseline": {"status": 200, "x_robots_tag": None}, "bots": {"ClaudeBot": {"status": 200}}},
                "sitemap": {"kind": None, "tried": []}, "llms": {"status": 404, "text": "", "content_type": ""}}
VIS = {"search_query": "x", "target_domain": "acme.com", "found_in_top_10": False, "position": None, "matched_result": None, "results_checked": 5, "organic_results": RESULTS}

class Spy:
    def __init__(self): self.loads, self.judge, self.vis, self.narr = [], [], [], 0

def make_deps(spy, **over):
    async def load_page(url): return {"page": {"url": url, "status_code": 200}, "parsed": OWN_P, "rendering": {"used_browser": False}}
    async def load_comp(url):
        spy.loads.append(url)
        for d, p in PAGES.items():
            if d in url: return {"page": {"url": url, "status_code": 200}, "parsed": p, "rendering": {"used_browser": False}}
        return {"error": "Website returned HTTP 403."}
    async def get_vis(url, prompt):
        spy.vis.append(prompt); return {**VIS, "search_query": prompt}, ("cache" if prompt == "acme api" else "live")
    async def collect(url): return SITE_BLOCKED
    async def judge(parsed, url, prompts, include_page=True):
        spy.judge.append((url, include_page, tuple(prompts)))
        r = {"ok": True, "errors": [], "page": None, "prompts": [{"prompt": p, "answers_prompt": "partial", "answer_from_page": "a", "evidence_quote": "", "evidence_verified": False,
              "missing_facts": ["pricing"], "recommended_addition": "Add [PRICE].", "note": None} for p in prompts],
              "usage": {"input_tokens": 1000, "output_tokens": 200, "estimated_cost_usd": 0.01}}
        if include_page: r["page"] = {"clarity_score": 62, "what_it_is": "A CRM", "key_facts": [], "unclear_sentences": [], "unverified_sentences_dropped": 0, "faq_quality": "weak", "faq_notes": "", "summary": "Some fluff.", "page_truncated": False}
        return r
    async def check_ai(prompts, runs, country, domain, parsed, brands):
        spy.ai = getattr(spy, "ai", []) + [(tuple(prompts), runs, country, domain, tuple(brands))]
        rows = [{"prompt": p, "runs_ok": runs, "outcome_counts": {"cited": 0, "read_not_cited": 1, "mentioned_only": 0, "absent": runs - 1}, "cited_rate": 0.0, "consulted_rate": 0.5, "mentioned_rate": 0.0,
                 "best_cited_rank": None, "top_cited": [{"domain": "rival-a.com", "runs": runs, "category": None, "is_you": False}], "search_queries": ["best crm"], "sample_answer": "x", "sample_citations": [], "incomplete_runs": 0, "errors": []} for p in prompts]
        return {"ok": True, "errors": [], "not_configured": False, "model": "m", "country": country, "brands": ["acme"], "prompts": rows,
                "entity": {"brand": "acme", "recognized": "no", "description": "", "note": "n"}, "caveats": [],
                "usage": {"input_tokens": 5000, "output_tokens": 300, "search_calls": 4, "estimated_cost_usd": 0.07}}
    async def narrate(causes, headline):
        spy.narr += 1
        return {"summary": "AI summary.", "action_plan": [{"cause_id": causes[0]["id"], "step": "Do first.", "effort": "low"}]}, {"input": 800, "output": 100, "reasoning": 0}
    d = dict(load_page=load_page, load_competitor_page=load_comp, get_visibility=get_vis, collect_site=collect, run_judge=judge, check_ai_answers=check_ai, narrate=narrate); d.update(over)
    return Deps(**d)

def run(req_over=None, **deps_over):
    spy = Spy(); req = {"url": "https://acme.com/", "prompts": PROMPTS, "ai_judge": True, "competitor_prompts": 1, "llm_summary": True,
           "ai_answers": 2, "ai_answer_runs": 2, "country": "IN", "brand_names": ["Acme"]}; req.update(req_over or {})
    job = Job(req, STAGES); prog = Progress(job)
    try: report = asyncio.run(run_pipeline(req, make_deps(spy, **deps_over), prog)); err = None
    except Exception as e: report, err = None, e
    prog.finalize()
    return report, job, spy, err
st = lambda job: {s["id"]: s["status"] for s in job.stages}

# ---------- 1. full run ----------
rep, job, spy, err = run(); assert err is None
print("1. stages:", st(job))
assert set(st(job).values()) == {"done"}
assert rep["causes"][0]["id"] == "ai_crawlers" and rep["causes"][0]["severity"] == "critical"
assert any(c["id"].startswith("ai_read_not_cited") for c in rep["causes"]) and any(c["id"] == "entity_unknown" for c in rep["causes"]), "AI findings reach the report"
assert rep["headline"]["verdict"].startswith("Technical blockers") and rep["narrative_source"] == "ai" and rep["summary"] == "AI summary."
assert len(rep["details"]["competitors"]) == 1 and rep["details"]["competitors"][0]["prompt"] == PROMPTS[0], "competitors only for the first prompt"
assert len(rep["details"]["visibility"]) == 3 and rep["details"]["ai_judge"]["ok"] and len(rep["details"]["audit"]["checks"]) == 22
u = rep["meta"]["usage"]; print("   usage:", u)
assert spy.ai == [(tuple(PROMPTS[:2]), 2, "IN", "acme.com", ("Acme",))], "first 2 prompts, 2 samples, country and brand names passed through"
assert rep["details"]["ai_answers"]["ok"] and u["ai_search_calls"] == 4
# own judge 1000+200, competitor judge calls (you + 2 loaded rivals) 3x, narrative 800+100
assert u["llm_input_tokens"] == 1000 * 4 + 800 + 5000 and u["llm_output_tokens"] == 200 * 4 + 100 + 300 and u["google_searches"] == 2, "the cached lookup costs no search"
assert u["estimated_llm_cost_usd"] == round(0.01 * 4 + 0.07 + (800 / 1e6 * 1 + 100 / 1e6 * 5), 4), u
assert any(c["id"] == "competitor_content_gaps" for c in rep["causes"]) and any(c["competitors_ahead"] for c in rep["causes"])
json.dumps(rep); print("   report is JSON-serialisable;", len(rep["causes"]), "causes; top 3:", [c["id"] for c in rep["causes"][:3]])

# ---------- 2. shared competitor loads across prompts ----------
rep, job, spy, err = run({"competitor_prompts": 3})
loaded = [u for u in spy.loads]; print("2. competitor page loads with 3 prompts:", len(loaded), "->", sorted(set(loaded)))
assert len(rep["details"]["competitors"]) == 3 and len(loaded) == len(set(loaded)), "each competitor page is fetched once, not once per prompt"

# ---------- 3. options ----------
rep, job, spy, err = run({"ai_judge": False}); assert st(job)["ai_judge"] == "skipped" and spy.judge == [] and rep["details"]["ai_judge"] is None
assert not any(c["id"].startswith(("llm_clarity", "prompt_answer")) for c in rep["causes"]) and rep["details"]["competitors"][0]["judge"]["mode"] == "off"
rep, job, spy, err = run({"competitor_prompts": 0}); assert st(job)["competitors"] == "skipped" and spy.loads == [] and rep["details"]["competitors"] == []
rep, job, spy, err = run({"llm_summary": False}); assert spy.narr == 0 and rep["narrative_source"] == "rules" and rep["summary"].startswith("GEO score")
async def bad_narrate(c, h): raise RuntimeError("quota")
rep, job, spy, err = run(narrate=bad_narrate); assert err is None and rep["narrative_source"] == "rules" and st(job)["report"] == "done"
print("3. ai_judge off / competitors off / llm_summary off / narrative failure: all handled")

rep, job, spy, err = run({"ai_answers": 0}); assert st(job)["ai_answers"] == "skipped" and getattr(spy, "ai", []) == [] and rep["details"]["ai_answers"] is None
rep, job, spy, err = run({"ai_answers": 5}); assert len(spy.ai[0][0]) == 3, "never more prompts than the user gave"
legacy = {"url": "https://acme.com/", "prompts": PROMPTS, "ai_judge": True, "competitor_prompts": 0, "llm_summary": False}   # a request from before step 8
spy2 = Spy(); job2 = Job(legacy, STAGES); asyncio.run(run_pipeline(legacy, make_deps(spy2), Progress(job2))); assert st(job2)["ai_answers"] == "skipped"
print("   ai_answers 0 / too many / missing field (older request shape) -> skipped or clamped")
# ---------- 4. failure isolation ----------
async def vis_down(url, prompt): return {"search_query": prompt, "error": "Search provider returned HTTP 429."}, "live"
rep, job, spy, err = run(get_visibility=vis_down); print("4. Google down:", st(job)["google"], "|", rep["meta"]["warnings"][:2])
assert err is None and st(job)["google"] == "failed" and any("Google check failed" in w for w in rep["meta"]["warnings"])
assert st(job)["competitors"] == "failed" and any("No Google results to compare" in w for w in rep["meta"]["warnings"]) and rep["causes"]
async def vis_crash(url, prompt): raise ValueError("boom")
rep, job, spy, err = run(get_visibility=vis_crash); assert err is None and st(job)["google"] == "failed"
async def site_err(url): return {"error": "TimeoutError"}
rep, job, spy, err = run(collect_site=site_err); assert err is None and st(job)["site_files"] == "failed" and any("robots.txt" in w for w in rep["meta"]["warnings"])
async def site_crash(url): raise RuntimeError("x")
rep, job, spy, err = run(collect_site=site_crash); assert err is None and st(job)["site_files"] == "failed"
async def judge_crash(*a, **k): raise RuntimeError("x")
rep, job, spy, err = run({"competitor_prompts": 0}, run_judge=judge_crash); assert err is None and st(job)["ai_judge"] == "failed" and rep["details"]["ai_judge"]["ok"] is False
async def judge_down(parsed, url, prompts, include_page=True): return {"ok": False, "errors": ["OPENAI_API_KEY is not set."], "page": None, "prompts": None, "usage": None}
rep, job, spy, err = run({"competitor_prompts": 0}, run_judge=judge_down); assert st(job)["ai_judge"] == "failed" and "OPENAI_API_KEY is not set." in rep["meta"]["warnings"]
print("   Google / site files / AI judge failures each become a warning; the report is still built")

async def ai_down(*a): return {"ok": False, "errors": ["OpenAI reports no remaining API credit for this key. Check billing on platform.openai.com."], "prompts": [], "entity": None, "usage": None}
rep, job, spy, err = run(check_ai_answers=ai_down); assert err is None and st(job)["ai_answers"] == "failed" and any("no remaining API credit" in w for w in rep["meta"]["warnings"]) and rep["causes"]
async def ai_crash(*a): raise RuntimeError("boom")
rep, job, spy, err = run(check_ai_answers=ai_crash); assert err is None and st(job)["ai_answers"] == "failed" and rep["details"]["ai_answers"]["ok"] is False
print("   AI answer stage failing (no credit / crash) -> warning, report still built")
# ---------- 5. the page itself cannot load: the only fatal case ----------
async def no_page(url): raise StageError("Website returned HTTP 403. The page may not exist, or the site may block automated requests.")
rep, job, spy, err = run(load_page=no_page)
print("5. page fails ->", type(err).__name__, "|", st(job))
assert isinstance(err, StageError) and rep is None and st(job)["load_page"] == "failed"
assert all(v == "skipped" for k, v in st(job).items() if k != "load_page"), "later stages must not look pending"
assert spy.vis == [] and spy.loads == [], "no search credit or page loads spent when your own page fails"

# ---------- 6. the stages run in parallel ----------
import time
async def slow_collect(url): await asyncio.sleep(0.3); return SITE_BLOCKED
async def slow_vis(url, p): await asyncio.sleep(0.3); return {**VIS, "search_query": p}, "live"
async def slow_judge(parsed, url, prompts, include_page=True): await asyncio.sleep(0.3); return {"ok": True, "errors": [], "page": None, "prompts": [], "usage": None}
async def slow_ai(*a): await asyncio.sleep(0.3); return {"ok": True, "errors": [], "prompts": [], "entity": None, "usage": None}
t = time.monotonic(); run({"competitor_prompts": 0, "llm_summary": False}, collect_site=slow_collect, get_visibility=slow_vis, run_judge=slow_judge, check_ai_answers=slow_ai); took = time.monotonic() - t
print(f"6. site files + Google + AI review + AI answers took {took:.2f}s (sequential would be >= 1.2s)"); assert took < 0.9
print("\nALL PIPELINE TESTS PASSED")