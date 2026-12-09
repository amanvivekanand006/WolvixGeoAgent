# import asyncio, json, time, httpx
# from fastapi.testclient import TestClient
# import main
# from crawler.url_safety import UnsafeURLError
# from geo_fixtures import OWN_P, PAGES, RESULTS, R

# PUBLIC = "http://93.184.216.34/"
# class FakeCol:
#     def __init__(self, fail=False): self.docs, self.fail = {}, fail; self.rows = []
#     async def insert_one(self, d):
#         if self.fail: raise RuntimeError("db down")
#         self.rows.append(d)
#     async def replace_one(self, f, d, upsert=False):
#         if self.fail: raise RuntimeError("db down")
#         self.docs[f["_id"]] = d
#     async def find_one(self, f, projection=None, sort=None):
#         if self.fail: raise RuntimeError("db down")
#         if "_id" in f: d = self.docs.get(f["_id"]); return dict(d) if d else None
#         hits = [d for d in self.rows if all((d.get(k) == v) for k, v in f.items() if not isinstance(v, dict))]
#         return dict(hits[0]) if hits else None

# calls = {"serp": 0, "judge": 0}
# SITE = {"robots": {"status": 200, "error": None, "text": "User-agent: OAI-SearchBot\nDisallow: /\n", "sitemaps": []},
#         "probe": {"baseline": {"status": 200, "x_robots_tag": None}, "bots": {"ClaudeBot": {"status": 200}}},
#         "sitemap": {"kind": None, "tried": []}, "llms": {"status": 404, "text": "", "content_type": ""}}
# OWN_RESULTS = RESULTS + [R(6, "http://93.184.216.34/pricing")]
# DELAY = {"judge": 0.0}

# async def fake_vis(url, q):
#     calls["serp"] += 1
#     return {"website": url, "search_query": q, "target_domain": "93.184.216.34", "found_in_top_10": False, "position": None, "matched_result": None, "results_checked": 6, "organic_results": RESULTS}
# async def fake_fetch(url):
#     if "403.test" in url: return {"page": {"url": url, "status_code": 403, "content_type": "text/html"}, "parsed": {}, "rendering": {}}
#     if "93.184.216.34" in url: return {"page": {"url": url, "status_code": 200, "content_type": "text/html"}, "parsed": OWN_P, "rendering": {"used_browser": False}}
#     for d, p in PAGES.items():
#         if d in url: return {"page": {"url": url, "status_code": 200, "content_type": "text/html"}, "parsed": p, "rendering": {"used_browser": False}}
#     return {"page": {"url": url, "status_code": 403, "content_type": "text/html"}, "parsed": {}, "rendering": {}}
# async def fake_public(url):
#     from urllib.parse import urlparse
#     h = urlparse(url).hostname or ""
#     if h.startswith(("10.", "127.", "169.254.", "localhost")): raise UnsafeURLError("That address points to a private or internal network and cannot be audited.")
# async def fake_site(url): return SITE
# async def fake_judge(parsed, url, prompts, include_page=True):
#     calls["judge"] += 1; await asyncio.sleep(DELAY["judge"])
#     return {"ok": True, "errors": [], "page": {"clarity_score": 60, "what_it_is": "", "key_facts": [], "unclear_sentences": [], "unverified_sentences_dropped": 0, "faq_quality": "weak", "faq_notes": "", "summary": "Some fluff.", "page_truncated": False} if include_page else None,
#             "prompts": [{"prompt": p, "answers_prompt": "partial", "answer_from_page": "a", "evidence_quote": "", "evidence_verified": False, "missing_facts": ["pricing"], "recommended_addition": "Add [PRICE].", "note": None} for p in prompts],
#             "usage": {"input_tokens": 1000, "output_tokens": 200, "estimated_cost_usd": 0.01}}
# async def fake_narrate(causes, headline):
#     return {"summary": "AI summary.", "action_plan": [{"cause_id": causes[0]["id"], "step": "Unblock the crawler.", "effort": "low"}]}, {"input": 800, "output": 100, "reasoning": 0}

# main.check_google_visibility, main.smart_fetch, main.assert_public_url = fake_vis, fake_fetch, fake_public
# main.collect_site_data, main.run_judge, main.write_narrative = fake_site, fake_judge, fake_narrate
# main.google_data_col, main.reports_col, main.analyses_col, main.competitors_col = FakeCol(), FakeCol(), FakeCol(), FakeCol()

# def poll(c, job_id, until=("done", "failed"), secs=10):
#     seen = []
#     for _ in range(int(secs / 0.02)):
#         r = c.get(f"/api/reports/{job_id}"); b = r.json(); seen.append(b["status"])
#         if b["status"] in until: return b, seen
#         time.sleep(0.02)
#     raise AssertionError(f"timed out; last status {seen[-1]}")

# body = {"url": PUBLIC, "prompts": ["best free crm", "acme pricing"]}
# with TestClient(main.app) as c:
#     # ---------- 1. start, poll, finish ----------
#     DELAY["judge"] = 0.15
#     r = c.post("/api/reports", json=body); b = r.json()
#     print("1. POST ->", r.status_code, {k: (v if k != "job_id" else v[:8] + "…") for k, v in b.items()})
#     assert r.status_code == 202 and b["status"] == "queued" and b["status_url"] == f"/api/reports/{b['job_id']}" and len(b["job_id"]) == 32
#     job_id = b["job_id"]
#     mid, seen = poll(c, job_id, until=("running", "done")); assert mid["status"] == "running" and "result" not in mid
#     assert [s["id"] for s in mid["stages"]] == ["load_page", "site_files", "google", "ai_judge", "audit", "competitors", "report"]
#     print("   while running:", {s["id"]: s["status"] for s in mid["stages"]})
#     final, seen = poll(c, job_id); DELAY["judge"] = 0
#     print("   statuses seen:", sorted(set(seen), key=seen.index), "-> final:", final["status"])
#     assert final["status"] == "done" and all(s["status"] in ("done", "skipped") for s in final["stages"])
#     res = final["result"]
#     assert res["causes"][0]["id"] == "ai_crawlers" and res["headline"]["verdict"].startswith("Technical blockers") and res["summary"] == "AI summary."
#     assert res["action_plan"][0]["cause_id"] == "ai_crawlers" and res["narrative_source"] == "ai" and res["meta"]["usage"]["google_searches"] == 2
#     assert final["request"]["prompts"] == body["prompts"] and final["created_at"] and final["finished_at"] and final["error"] is None
#     saved = main.reports_col.docs[job_id]; assert saved["status"] == "done" and saved["result"]["headline"] == res["headline"]
#     print("   report: score", res["headline"]["score"], res["headline"]["grade"], "|", len(res["causes"]), "causes | saved to database")

#     # ---------- 2. validation: nothing is started for bad input ----------
#     before = len(main.job_manager._jobs)
#     for payload, code in [({**body, "prompts": []}, 422), ({**body, "prompts": ["a"] * 1 + ["b", "c", "d", "e", "f"]}, 422), ({**body, "competitor_prompts": 4}, 422),
#                           ({**body, "competitor_prompts": -1}, 422), ({"url": "notaurl", "prompts": ["x"]}, 422), ({**body, "prompts": ["   "]}, 422)]:
#         assert c.post("/api/reports", json=payload).status_code == code, payload
#     for bad in ("http://127.0.0.1:27017", "http://169.254.169.254/latest", "http://localhost:8000"):
#         r = c.post("/api/reports", json={"url": bad, "prompts": ["x"]}); assert r.status_code == 400 and "private" in r.json()["detail"], bad
#     assert len(main.job_manager._jobs) == before, "rejected requests must not create jobs"
#     print("2. 422 for bad input, 400 for private URLs; no jobs created")

#     # ---------- 3. ids ----------
#     for bad in ("xyz", "../etc/passwd", "A" * 32, "a" * 31, "g" * 32): assert c.get(f"/api/reports/{bad}").status_code == 404, bad
#     assert c.get("/api/reports/" + "a" * 32).status_code == 404
#     print("3. malformed or unknown ids -> 404")

#     # ---------- 4. your own page fails ----------
#     r = c.post("/api/reports", json={"url": "http://93.184.216.34/", "prompts": ["x"]}); ok_id = r.json()["job_id"]
#     good_fetch = main.smart_fetch
#     async def own_403(url): return await fake_fetch("http://403.test/")
#     main.smart_fetch = own_403; serp_before = calls["serp"]
#     r = c.post("/api/reports", json={"url": "http://93.184.216.35/", "prompts": ["new prompt"]}); fb, _ = poll(c, r.json()["job_id"])
#     main.smart_fetch = good_fetch
#     print("4. own page 403 ->", fb["status"], "|", fb["error"][:55], "|", {s["id"]: s["status"] for s in fb["stages"]})
#     assert fb["status"] == "failed" and fb["error"].startswith("Website returned HTTP 403") and "result" not in fb
#     assert fb["stages"][0]["status"] == "failed" and all(s["status"] == "skipped" for s in fb["stages"][1:]) and calls["serp"] == serp_before

#     # ---------- 5. busy server ----------
#     old = main.job_manager.max_queued; main.job_manager.max_queued = 0
#     r = c.post("/api/reports", json=body); main.job_manager.max_queued = old
#     assert r.status_code == 429 and "busy" in r.json()["detail"]; print("5. queue full -> 429")

#     # ---------- 6. several at once ----------
#     ids = [c.post("/api/reports", json={**body, "prompts": [f"prompt {i}"]}).json()["job_id"] for i in range(5)]
#     results = [poll(c, i)[0]["status"] for i in ids]; assert results == ["done"] * 5
#     print("6. 5 jobs submitted together (limit", main.config.MAX_CONCURRENT_JOBS, "at a time) -> all done")

#     # ---------- 7. server restarted: memory is gone, the database remains ----------
#     main.job_manager._jobs.clear()
#     again = c.get(f"/api/reports/{job_id}").json(); assert again["status"] == "done" and again["result"]["headline"] == res["headline"]
#     main.reports_col.docs["f" * 32] = {"_id": "f" * 32, "status": "running", "request": {}, "error": None, "result": None, "created_at": "t", "started_at": "t", "finished_at": None,
#         "job_id": "f" * 32, "stages": [{"id": "a", "label": "A", "status": "done", "detail": None}, {"id": "b", "label": "B", "status": "running", "detail": None}, {"id": "c", "label": "C", "status": "pending", "detail": None}]}
#     lost = c.get("/api/reports/" + "f" * 32).json()
#     print("7. after restart: finished report still served;  in-flight one ->", lost["status"], "|", lost["error"][:50])
#     assert lost["status"] == "failed" and "restarted" in lost["error"] and [s["status"] for s in lost["stages"]] == ["done", "failed", "skipped"]

#     # ---------- 8. database down ----------
#     main.reports_col = FakeCol(fail=True); main.google_data_col = FakeCol(fail=True)
#     r = c.post("/api/reports", json=body); assert r.status_code == 202
#     d, _ = poll(c, r.json()["job_id"]); assert d["status"] == "done" and d["result"]["causes"]
#     assert c.get("/api/reports/" + "b" * 32).status_code == 503
#     print("8. database down: reports still run and are served from memory; unknown id -> 503")

#     # ---------- 9. docs ----------
#     spec = c.get("/openapi.json").json()["paths"]
#     assert "202" in spec["/api/reports"]["post"]["responses"] and "/api/reports/{job_id}" in spec and "/api/compare" not in spec
# print("\nALL REPORT API TESTS PASSED")










































































import asyncio, json, time, httpx
from fastapi.testclient import TestClient
import main
from crawler.url_safety import UnsafeURLError
from geo_fixtures import OWN_P, PAGES, RESULTS, R

PUBLIC = "http://93.184.216.34/"
class FakeCol:
    def __init__(self, fail=False): self.docs, self.fail = {}, fail; self.rows = []
    async def insert_one(self, d):
        if self.fail: raise RuntimeError("db down")
        self.rows.append(d)
    async def replace_one(self, f, d, upsert=False):
        if self.fail: raise RuntimeError("db down")
        self.docs[f["_id"]] = d
    async def find_one(self, f, projection=None, sort=None):
        if self.fail: raise RuntimeError("db down")
        if "_id" in f: d = self.docs.get(f["_id"]); return dict(d) if d else None
        hits = [d for d in self.rows if all((d.get(k) == v) for k, v in f.items() if not isinstance(v, dict))]
        return dict(hits[0]) if hits else None

calls = {"serp": 0, "judge": 0}
SITE = {"robots": {"status": 200, "error": None, "text": "User-agent: OAI-SearchBot\nDisallow: /\n", "sitemaps": []},
        "probe": {"baseline": {"status": 200, "x_robots_tag": None}, "bots": {"ClaudeBot": {"status": 200}}},
        "sitemap": {"kind": None, "tried": []}, "llms": {"status": 404, "text": "", "content_type": ""}}
OWN_RESULTS = RESULTS + [R(6, "http://93.184.216.34/pricing")]
DELAY = {"judge": 0.0}

async def fake_vis(url, q):
    calls["serp"] += 1
    return {"website": url, "search_query": q, "target_domain": "93.184.216.34", "found_in_top_10": False, "position": None, "matched_result": None, "results_checked": 6, "organic_results": RESULTS}
async def fake_fetch(url):
    if "403.test" in url: return {"page": {"url": url, "status_code": 403, "content_type": "text/html"}, "parsed": {}, "rendering": {}}
    if "93.184.216.34" in url: return {"page": {"url": url, "status_code": 200, "content_type": "text/html"}, "parsed": OWN_P, "rendering": {"used_browser": False}}
    for d, p in PAGES.items():
        if d in url: return {"page": {"url": url, "status_code": 200, "content_type": "text/html"}, "parsed": p, "rendering": {"used_browser": False}}
    return {"page": {"url": url, "status_code": 403, "content_type": "text/html"}, "parsed": {}, "rendering": {}}
async def fake_public(url):
    from urllib.parse import urlparse
    h = urlparse(url).hostname or ""
    if h.startswith(("10.", "127.", "169.254.", "localhost")): raise UnsafeURLError("That address points to a private or internal network and cannot be audited.")
async def fake_site(url): return SITE
async def fake_judge(parsed, url, prompts, include_page=True):
    calls["judge"] += 1; await asyncio.sleep(DELAY["judge"])
    return {"ok": True, "errors": [], "page": {"clarity_score": 60, "what_it_is": "", "key_facts": [], "unclear_sentences": [], "unverified_sentences_dropped": 0, "faq_quality": "weak", "faq_notes": "", "summary": "Some fluff.", "page_truncated": False} if include_page else None,
            "prompts": [{"prompt": p, "answers_prompt": "partial", "answer_from_page": "a", "evidence_quote": "", "evidence_verified": False, "missing_facts": ["pricing"], "recommended_addition": "Add [PRICE].", "note": None} for p in prompts],
            "usage": {"input_tokens": 1000, "output_tokens": 200, "estimated_cost_usd": 0.01}}
ANSWER_CALLS = []
async def fake_answers(prompts, runs, country, domain, parsed, brand_names=(), entity_check=True):
    ANSWER_CALLS.append((list(prompts), runs, country, domain, list(brand_names)))
    if country == "ZZ": return {"ok": False, "errors": ["OPENAI_API_KEY is not set."], "not_configured": True, "prompts": [], "entity": None, "usage": None}
    if country == "YY": return {"ok": False, "errors": ["The AI answer check is rate limited right now. Try again shortly."], "not_configured": False, "prompts": [], "entity": None, "usage": None}
    rows = [{"prompt": p, "runs_ok": runs, "outcome_counts": {"cited": 0, "read_not_cited": 0, "mentioned_only": 0, "absent": runs}, "cited_rate": 0.0, "consulted_rate": 0.0, "mentioned_rate": 0.0, "best_cited_rank": None,
             "top_cited": [{"domain": "reddit.com", "runs": runs, "category": "community", "is_you": False}], "search_queries": ["q"], "sample_answer": "a", "sample_citations": [], "incomplete_runs": 0, "errors": []} for p in prompts]
    return {"ok": True, "errors": [], "not_configured": False, "model": "m", "country": country, "brands": ["acme"], "prompts": rows, "entity": None, "caveats": ["c"],
            "usage": {"input_tokens": 100, "output_tokens": 10, "search_calls": len(prompts) * runs, "estimated_cost_usd": 0.05}}
async def fake_narrate(causes, headline):
    return {"summary": "AI summary.", "action_plan": [{"cause_id": causes[0]["id"], "step": "Unblock the crawler.", "effort": "low"}]}, {"input": 800, "output": 100, "reasoning": 0}

main.check_google_visibility, main.smart_fetch, main.assert_public_url = fake_vis, fake_fetch, fake_public
main.collect_site_data, main.run_judge, main.write_narrative = fake_site, fake_judge, fake_narrate
main.run_answer_checks = fake_answers
main.google_data_col, main.reports_col, main.analyses_col, main.competitors_col = FakeCol(), FakeCol(), FakeCol(), FakeCol()

def poll(c, job_id, until=("done", "failed"), secs=10):
    seen = []
    for _ in range(int(secs / 0.02)):
        r = c.get(f"/api/reports/{job_id}"); b = r.json(); seen.append(b["status"])
        if b["status"] in until: return b, seen
        time.sleep(0.02)
    raise AssertionError(f"timed out; last status {seen[-1]}")

body = {"url": PUBLIC, "prompts": ["best free crm", "acme pricing"]}
with TestClient(main.app) as c:
    # ---------- 1. start, poll, finish ----------
    DELAY["judge"] = 0.15
    r = c.post("/api/reports", json=body); b = r.json()
    print("1. POST ->", r.status_code, {k: (v if k != "job_id" else v[:8] + "…") for k, v in b.items()})
    assert r.status_code == 202 and b["status"] == "queued" and b["status_url"] == f"/api/reports/{b['job_id']}" and len(b["job_id"]) == 32
    job_id = b["job_id"]
    mid, seen = poll(c, job_id, until=("running", "done")); assert mid["status"] == "running" and "result" not in mid
    assert [s["id"] for s in mid["stages"]] == ["load_page", "site_files", "google", "ai_judge", "ai_answers", "audit", "competitors", "report"]
    print("   while running:", {s["id"]: s["status"] for s in mid["stages"]})
    final, seen = poll(c, job_id); DELAY["judge"] = 0
    print("   statuses seen:", sorted(set(seen), key=seen.index), "-> final:", final["status"])
    assert final["status"] == "done" and all(s["status"] in ("done", "skipped") for s in final["stages"])
    res = final["result"]
    assert res["causes"][0]["id"] == "ai_crawlers" and res["headline"]["verdict"].startswith("Technical blockers") and res["summary"] == "AI summary."
    assert res["action_plan"][0]["cause_id"] == "ai_crawlers" and res["narrative_source"] == "ai" and res["meta"]["usage"]["google_searches"] == 2
    assert ANSWER_CALLS[0] == (body["prompts"], 2, "US", "93.184.216.34", []), ANSWER_CALLS[0]
    assert any(c["id"].startswith("ai_not_retrieved") for c in res["causes"]) and any(c["id"] == "ai_cited_sources" for c in res["causes"])
    assert res["headline"]["ai_visibility"][0]["cited_rate"] == 0.0 and res["details"]["ai_answers"]["ok"] and res["meta"]["usage"]["ai_search_calls"] == 4
    assert final["request"]["prompts"] == body["prompts"] and final["created_at"] and final["finished_at"] and final["error"] is None
    saved = main.reports_col.docs[job_id]; assert saved["status"] == "done" and saved["result"]["headline"] == res["headline"]
    print("   report: score", res["headline"]["score"], res["headline"]["grade"], "|", len(res["causes"]), "causes | saved to database")

    # ---------- 2. validation: nothing is started for bad input ----------
    before = len(main.job_manager._jobs)
    for payload, code in [({**body, "prompts": []}, 422), ({**body, "prompts": ["a"] * 1 + ["b", "c", "d", "e", "f"]}, 422), ({**body, "competitor_prompts": 4}, 422),
                          ({**body, "competitor_prompts": -1}, 422), ({"url": "notaurl", "prompts": ["x"]}, 422), ({**body, "prompts": ["   "]}, 422)]:
        assert c.post("/api/reports", json=payload).status_code == code, payload
    for bad in ("http://127.0.0.1:27017", "http://169.254.169.254/latest", "http://localhost:8000"):
        r = c.post("/api/reports", json={"url": bad, "prompts": ["x"]}); assert r.status_code == 400 and "private" in r.json()["detail"], bad
    assert len(main.job_manager._jobs) == before, "rejected requests must not create jobs"
    print("2. 422 for bad input, 400 for private URLs; no jobs created")

    for payload in ({**body, "ai_answers": 6}, {**body, "ai_answers": -1}, {**body, "ai_answer_runs": 4}, {**body, "ai_answer_runs": 0},
                    {**body, "country": "USA"}, {**body, "country": "1"}, {**body, "brand_names": ["x"] * 6}, {**body, "brand_names": ["a"]}):
        assert c.post("/api/reports", json=payload).status_code == 422, payload
    r = c.post("/api/reports", json={**body, "country": "in", "brand_names": ["  Acme  "], "ai_answers": 1, "ai_answer_runs": 3}); poll(c, r.json()["job_id"])
    assert ANSWER_CALLS[-1] == (body["prompts"][:1], 3, "IN", "93.184.216.34", ["Acme"]), "country upper-cased, names trimmed, only the first prompt"
    r = c.post("/api/reports", json={**body, "ai_answers": 0}); d, _ = poll(c, r.json()["job_id"]); assert d["result"]["details"]["ai_answers"] is None and [s for s in d["stages"] if s["id"] == "ai_answers"][0]["status"] == "skipped"
    print("   AI answer options validated and passed through; ai_answers=0 skips the stage")
    # ---------- 3. ids ----------
    for bad in ("xyz", "../etc/passwd", "A" * 32, "a" * 31, "g" * 32): assert c.get(f"/api/reports/{bad}").status_code == 404, bad
    assert c.get("/api/reports/" + "a" * 32).status_code == 404
    print("3. malformed or unknown ids -> 404")

    # ---------- 4. your own page fails ----------
    r = c.post("/api/reports", json={"url": "http://93.184.216.34/", "prompts": ["x"]}); ok_id = r.json()["job_id"]
    good_fetch = main.smart_fetch
    async def own_403(url): return await fake_fetch("http://403.test/")
    main.smart_fetch = own_403; serp_before = calls["serp"]
    r = c.post("/api/reports", json={"url": "http://93.184.216.35/", "prompts": ["new prompt"]}); fb, _ = poll(c, r.json()["job_id"])
    main.smart_fetch = good_fetch
    print("4. own page 403 ->", fb["status"], "|", fb["error"][:55], "|", {s["id"]: s["status"] for s in fb["stages"]})
    assert fb["status"] == "failed" and fb["error"].startswith("Website returned HTTP 403") and "result" not in fb
    assert fb["stages"][0]["status"] == "failed" and all(s["status"] == "skipped" for s in fb["stages"][1:]) and calls["serp"] == serp_before

    # ---------- 5. busy server ----------
    old = main.job_manager.max_queued; main.job_manager.max_queued = 0
    r = c.post("/api/reports", json=body); main.job_manager.max_queued = old
    assert r.status_code == 429 and "busy" in r.json()["detail"]; print("5. queue full -> 429")

    # ---------- 6. several at once ----------
    ids = [c.post("/api/reports", json={**body, "prompts": [f"prompt {i}"]}).json()["job_id"] for i in range(5)]
    results = [poll(c, i)[0]["status"] for i in ids]; assert results == ["done"] * 5
    print("6. 5 jobs submitted together (limit", main.config.MAX_CONCURRENT_JOBS, "at a time) -> all done")

    # ---------- 7. server restarted: memory is gone, the database remains ----------
    main.job_manager._jobs.clear()
    again = c.get(f"/api/reports/{job_id}").json(); assert again["status"] == "done" and again["result"]["headline"] == res["headline"]
    main.reports_col.docs["f" * 32] = {"_id": "f" * 32, "status": "running", "request": {}, "error": None, "result": None, "created_at": "t", "started_at": "t", "finished_at": None,
        "job_id": "f" * 32, "stages": [{"id": "a", "label": "A", "status": "done", "detail": None}, {"id": "b", "label": "B", "status": "running", "detail": None}, {"id": "c", "label": "C", "status": "pending", "detail": None}]}
    lost = c.get("/api/reports/" + "f" * 32).json()
    print("7. after restart: finished report still served;  in-flight one ->", lost["status"], "|", lost["error"][:50])
    assert lost["status"] == "failed" and "restarted" in lost["error"] and [s["status"] for s in lost["stages"]] == ["done", "failed", "skipped"]

    # ---------- 8. database down ----------
    main.reports_col = FakeCol(fail=True); main.google_data_col = FakeCol(fail=True)
    r = c.post("/api/reports", json=body); assert r.status_code == 202
    d, _ = poll(c, r.json()["job_id"]); assert d["status"] == "done" and d["result"]["causes"]
    assert c.get("/api/reports/" + "b" * 32).status_code == 503
    print("8. database down: reports still run and are served from memory; unknown id -> 503")

    # ---------- 8b. the standalone AI-answers endpoint ----------
    ab = {"url": PUBLIC, "prompts": ["best free crm"], "runs": 2, "country": "gb"}
    r = c.post("/api/ai-answers", json=ab); j = r.json()
    print("8b. /api/ai-answers ->", r.status_code, "| country:", j["country"], "| runs_ok:", j["prompts"][0]["runs_ok"], "| cost:", j["usage"]["estimated_cost_usd"])
    assert r.status_code == 200 and j["success"] and j["country"] == "GB" and ANSWER_CALLS[-1][3] == "93.184.216.34"
    assert c.post("/api/ai-answers", json={**ab, "country": "ZZ"}).status_code == 503
    r = c.post("/api/ai-answers", json={**ab, "country": "YY"}); assert r.status_code == 502 and "rate limited" in r.json()["detail"]
    assert c.post("/api/ai-answers", json={**ab, "prompts": ["a", "b", "c", "d"]}).status_code == 422, "at most 3 prompts per direct call"
    assert c.post("/api/ai-answers", json={**ab, "runs": 4}).status_code == 422 and c.post("/api/ai-answers", json={**ab, "prompts": []}).status_code == 422
    assert c.post("/api/ai-answers", json={**ab, "url": "http://127.0.0.1:8000"}).status_code == 400
    print("    503 not configured, 502 provider error, 422 limits, 400 private URL")
    # ---------- 9. docs ----------
    spec = c.get("/openapi.json").json()["paths"]
    assert "/api/ai-answers" in spec and "202" in spec["/api/reports"]["post"]["responses"] and "/api/reports/{job_id}" in spec and "/api/compare" not in spec
print("\nALL REPORT API TESTS PASSED")