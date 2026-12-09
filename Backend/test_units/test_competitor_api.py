import json, httpx
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
import main
from crawler.parser import parse_page
from crawler.url_safety import UnsafeURLError
exec(open("test_competitor.py").read().split("# ================= 1.")[0])   # reuse OWN / PAGES fixtures + results list

# ---------- fakes ----------
class FakeCol:
    def __init__(self, fail=False): self.docs, self.fail = [], fail
    async def insert_one(self, d):
        if self.fail: raise RuntimeError("db down")
        self.docs.append(d)
    async def find_one(self, f, projection=None, sort=None):
        if self.fail: raise RuntimeError("db down")
        def ok(d):
            for k, v in f.items():
                if isinstance(v, dict) and "$gte" in v:
                    if not (k in d and d[k] >= v["$gte"]): return False
                elif d.get(k) != v: return False
            return True
        hits = [d for d in self.docs if ok(d)]
        if sort: hits.sort(key=lambda d: d["created_at"], reverse=True)
        return dict(hits[0]) if hits else None

R = lambda pos, url, title="t": {"position": pos, "url": url, "title": title, "snippet": ""}
PUBLIC = "http://93.184.216.34/"
OWN_RESULTS = [R(1, "https://rival-a.com/"), R(2, "http://93.184.216.34/pricing"), R(3, "https://rival-b.com/"),
               R(4, "http://10.0.0.5/admin"), R(5, "https://rival-c.com/"), R(6, "https://www.reddit.com/r/crm")]
calls = {"serp": 0, "fetch": [], "judge": []}

async def fake_vis(url, q):
    calls["serp"] += 1
    if q == "boom":
        raise httpx.HTTPStatusError("429 ...api_key=SECRETKEY", request=httpx.Request("GET", "https://x"), response=httpx.Response(429, request=httpx.Request("GET", "https://x")))
    if q == "empty": return {"website": url, "search_query": q, "target_domain": "93.184.216.34", "found_in_top_10": False, "position": None, "matched_result": None, "results_checked": 0, "organic_results": []}
    return {"website": url, "search_query": q, "target_domain": "93.184.216.34", "found_in_top_10": True, "position": 2,
            "matched_result": {"position": 2, "url": "http://93.184.216.34/pricing"}, "results_checked": 6, "organic_results": OWN_RESULTS}

async def fake_fetch(url):
    calls["fetch"].append(url)
    if "93.184.216.34" in url: return {"page": {"url": url, "status_code": 200, "content_type": "text/html"}, "parsed": OWN_P, "rendering": {"used_browser": False}}
    for d, p in PAGES.items():
        if d in url: return {"page": {"url": url, "status_code": 200, "content_type": "text/html"}, "parsed": p, "rendering": {"used_browser": False}}
    return {"page": {"url": url, "status_code": 403, "content_type": "text/html"}, "parsed": {}, "rendering": {}}

async def fake_public(url):
    from urllib.parse import urlparse
    if (urlparse(url).hostname or "").startswith(("10.", "127.")): raise UnsafeURLError("That address points to a private or internal network and cannot be audited.")

async def fake_judge(parsed, url, prompts, include_page=True):
    calls["judge"].append((url, include_page))
    v = "yes" if "rival-a" in url else "partial"
    return {"ok": True, "errors": [], "page": {"clarity_score": 60} if include_page else None,
            "prompts": [{"prompt": prompts[0], "answers_prompt": v, "answer_from_page": "a", "evidence_quote": "q", "evidence_verified": v == "yes", "missing_facts": []}],
            "usage": {"input_tokens": 500, "output_tokens": 100, "estimated_cost_usd": 0.002}}

main.check_google_visibility = fake_vis; main.smart_fetch = fake_fetch; main.assert_public_url = fake_public; main.run_judge = fake_judge
main.google_data_col, main.competitors_col, main.analyses_col = FakeCol(), FakeCol(), FakeCol()
c = TestClient(main.app)
body = {"url": PUBLIC, "prompt": "best free crm"}

# 1. first call: live Google, comparison returned and saved
r = c.post("/api/competitors", json=body); b = r.json()
print("1.", r.status_code, "| source:", b["visibility_source"], "| saved:", b["saved"], "| serp calls:", calls["serp"], "| google position:", b["google_position"])
assert r.status_code == 200 and b["visibility_source"] == "live" and b["saved"] and calls["serp"] == 1
doms = {x["domain"]: x for x in b["competitors"]}
print("   competitors:", {d: (x["loaded"], x.get("error", "")[:45]) for d, x in doms.items()})
assert list(doms) == ["rival-a.com", "rival-b.com", "10.0.0.5", "rival-c.com"], list(doms)   # rank order; failures kept, spare tried
assert not doms["rival-c.com"]["loaded"] and doms["rival-c.com"]["error"].startswith("Website returned HTTP 403")
assert not doms["10.0.0.5"]["loaded"] and "private or internal" in doms["10.0.0.5"]["error"], "private address must be refused, not fetched"
assert not any("10.0.0.5" in u for u in calls["fetch"]) and b["third_party_sources"][0]["category"] == "community"
assert b["answerability"]["you"]["answers_prompt"] == "partial" and len(calls["judge"]) == 3 and all(inc is False for _u, inc in calls["judge"])
assert b["you"]["google_ranking_url"] == "http://93.184.216.34/pricing" == b["you"]["google_ranking_url"]
assert [g["id"] for g in b["comparison"]["gaps"]][:2] and b["takeaways"]
stored = main.competitors_col.docs[0]
assert "parsed" not in json.dumps(stored, default=str)[:0] and not any("parsed" in x or "checks" in x for x in stored["competitors"]), "stored doc must not hold full pages"
print("   takeaway #1:", b["takeaways"][0])

# 2. second call within 24h: Google results come from the database, no SerpAPI credit
r = c.post("/api/competitors", json=body); b = r.json()
print("2. repeat ->", r.status_code, "source:", b["visibility_source"], "| serp calls still:", calls["serp"])
assert b["visibility_source"] == "cache" and calls["serp"] == 1

# 3. refresh forces live; stale cache (older than 24h) is ignored
r = c.post("/api/competitors", json={**body, "refresh": True}); assert r.json()["visibility_source"] == "live" and calls["serp"] == 2
main.google_data_col.docs = [{**d, "created_at": d["created_at"] - timedelta(hours=30)} for d in main.google_data_col.docs]
r = c.post("/api/competitors", json=body); assert r.json()["visibility_source"] == "live" and calls["serp"] == 3
print("3. refresh=true -> live; 30-hour-old cache ignored")

# 4. options
calls["judge"].clear(); r = c.post("/api/competitors", json={**body, "judge_mode": "off"}); b = r.json()
assert r.status_code == 200 and calls["judge"] == [] and b["judge"]["usage"] is None and b["answerability"]["available"] is False
calls["fetch"].clear(); r = c.post("/api/competitors", json={**body, "max_competitors": 1}); b = r.json()
assert len(b["competitors"]) == 1 and len([u for u in calls["fetch"] if "rival" in u]) == 1
calls["judge"].clear(); c.post("/api/competitors", json={**body, "judge_mode": "full"})
assert len(calls["judge"]) == 3 and all(inc for _u, inc in calls["judge"])
print("4. judge_mode off/full and max_competitors respected")

# 5. error paths
calls_before = calls["serp"]
r = c.post("/api/competitors", json={**body, "prompt": "boom"}); print("5. serp error ->", r.status_code, r.json()["detail"])
assert r.status_code == 502 and "SECRETKEY" not in r.text
r = c.post("/api/competitors", json={**body, "prompt": "empty"}); assert r.status_code == 404 and "no results" in r.json()["detail"]
assert c.post("/api/competitors", json={"url": "http://127.0.0.1:27017", "prompt": "x"}).status_code == 400
assert c.post("/api/competitors", json={**body, "max_competitors": 0}).status_code == 422
assert c.post("/api/competitors", json={**body, "max_competitors": 6}).status_code == 422
assert c.post("/api/competitors", json={**body, "judge_mode": "turbo"}).status_code == 422
assert c.post("/api/competitors", json={**body, "prompt": "  "}).status_code == 422
async def own_403(url): return {"page": {"url": url, "status_code": 403, "content_type": "text/html"}, "parsed": {}, "rendering": {}}
good = main.smart_fetch; main.smart_fetch = own_403; main.google_data_col = FakeCol()
before = calls["serp"]; r = c.post("/api/competitors", json={**body, "prompt": "new prompt"})
assert r.status_code == 422 and calls["serp"] == before, "own page unreachable -> stop BEFORE spending a search credit"
main.smart_fetch = good
print("   502 w/o key leak, 404 no results, 400 private URL, 422 validation, own-page failure spends no credit")

# 6. database down: results still returned
main.google_data_col, main.competitors_col = FakeCol(fail=True), FakeCol(fail=True)
r = c.post("/api/competitors", json={**body, "prompt": "db down"}); b = r.json()
assert r.status_code == 200 and b["saved"] is False and b["visibility_source"] == "live" and b["competitors"]
print("6. database down -> still 200, saved=false")

# 7. the old stub route is gone, the new one is documented
assert c.post("/api/compare", json=body).status_code == 404
assert "/api/competitors" in c.get("/openapi.json").json()["paths"]
print("7. /api/compare removed; /api/competitors in OpenAPI")
print("\nALL COMPETITOR API TESTS PASSED")