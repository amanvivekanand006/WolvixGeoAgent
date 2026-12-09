import asyncio, json, openai
try:
    import httpx2 as H
except ImportError:
    import httpx as H
import config
from judge import llm_judge as J
from answers import engine as E

config.OPENAI_API_KEY = "x"

def response(searches=(), text="", cites=(), open_urls=(), status="completed", tokens=(9000, 500)):
    out = []
    for q, sources in searches:
        out.append({"type": "web_search_call", "id": "ws_1", "status": "completed",
                    "action": {"type": "search", "query": q, "sources": [{"type": "url", "url": u} for u in sources]}})
    for u in open_urls:
        out.append({"type": "web_search_call", "id": "ws_o", "status": "completed", "action": {"type": "open_page", "url": u}})
    out.append({"type": "message", "id": "m", "status": "completed", "role": "assistant", "content": [{"type": "output_text", "text": text,
                "annotations": [{"type": "url_citation", "start_index": s, "end_index": s + 8, "url": u, "title": t} for u, t, s in cites]}]})
    return {"id": "r", "object": "response", "created_at": 1, "status": status, "incomplete_details": None, "model": "gpt-6.1-terra", "output": out,
            "usage": {"input_tokens": tokens[0], "output_tokens": tokens[1], "total_tokens": sum(tokens), "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}},
            "parallel_tool_calls": True, "tool_choice": "required", "tools": []}
ok = lambda body: H.Response(200, json=body)
err = lambda status, msg, code=None, typ="invalid_request_error": H.Response(status, json={"error": {"message": msg, "type": typ, "param": None, "code": code}})

def client_for(handler):
    return openai.AsyncOpenAI(api_key="x", max_retries=0, http_client=H.AsyncClient(transport=H.MockTransport(handler)))

# ================= 1. reading a real SDK response =================
ACME = "https://www.acme.com/pricing?utm_source=openai"
body = response(searches=[("best free crm small teams", ["https://www.g2.com/categories/crm", "https://acme.com/", "https://rival-a.com/crm"]), ("acme crm free plan", ["https://acme.com/pricing"])],
                open_urls=["https://rival-a.com/crm"],
                text="RivalA is great. Acme has a free plan. G2 lists both. RivalA again.",
                cites=[("https://rival-a.com/crm?utm_source=openai", "RivalA CRM", 0), (ACME, "Acme pricing", 20), ("https://www.g2.com/categories/crm?utm_source=openai", "G2", 45), ("https://rival-a.com/crm#faq", "RivalA", 60)])
async def one(handler=lambda r: ok(body)):
    calls = []
    def h(request): calls.append(json.loads(request.content)); return handler(request)
    J._client = client_for(h)
    return await E._ask_once("best free crm for small teams", "IN"), calls
run, calls = asyncio.run(one())
print("1. citations:", [(c["domain"], c["category"]) for c in run["citations"]])
assert [c["domain"] for c in run["citations"]] == ["rival-a.com", "acme.com", "g2.com"], "order of appearance; utm params and #fragment stripped so duplicates merge"
assert run["citations"][1]["url"] == "https://www.acme.com/pricing" and run["citations"][2]["category"] == "reviews" and run["citations"][0]["category"] is None
assert run["queries"] == ["best free crm small teams", "acme crm free plan"] and run["search_calls"] == 2, "only search actions are counted (open_page is not billed)"
assert sorted(run["consulted_urls"]) == sorted(["https://www.g2.com/categories/crm", "https://acme.com/", "https://rival-a.com/crm", "https://acme.com/pricing"]), run["consulted_urls"]
assert run["text"].startswith("RivalA is great") and run["incomplete"] is False and run["usage"] == {"input": 9000, "output": 500}
b = calls[0]
assert b["tool_choice"] == "required" and b["store"] is False and b["model"] == "gpt-6.1-terra" and b["include"] == ["web_search_call.action.sources"]
assert b["tools"] == [{"type": "web_search", "search_context_size": "medium", "user_location": {"type": "approximate", "country": "IN"}}], b["tools"]
assert b["reasoning"] == {"effort": "low"} and b["input"] == "best free crm for small teams" and "instructions" not in b, "the prompt goes in untouched, as a real user would type it"
print("   request: web_search forced, location=IN, sources included, store=false, prompt unmodified")

# plain-dict responses parse the same way
from types import SimpleNamespace
assert E.parse_response(body)["citations"][0]["domain"] == "rival-a.com" and E.parse_response({"output": []})["citations"] == []
assert E.clean_url("https://www.g2.com/p?utm_source=openai&ref=1&utm_medium=x#frag") == "https://www.g2.com/p?ref=1"

# ================= 2. cited / read / mentioned / absent =================
def mk(cites=(), consulted=(), text=""):
    return {"citations": [{"url": u, "domain": E._domain(u), "title": "", "category": None} for u in cites], "consulted_urls": list(consulted), "text": text}
names = ["Acme", "acme.com"]
j = E.judge_run(mk(["https://rival.com/a", "https://blog.acme.com/post"], ["https://acme.com/"], "Try Acme."), "acme.com", names)
assert j["outcome"] == "cited" and j["cited_rank"] == 2 and j["consulted"] and j["mentioned"], "subdomains count as the site"
assert E.judge_run(mk(["https://rival.com/"], ["https://www.acme.com/pricing"], "Try Rival."), "acme.com", names)["outcome"] == "read_not_cited"
j = E.judge_run(mk(["https://rival.com/"], [], "Acme is also popular."), "acme.com", names); assert j["outcome"] == "mentioned_only" and j["mention_names"] == ["Acme"]
assert E.judge_run(mk(["https://rival.com/"], ["https://other.com"], "Nothing relevant."), "acme.com", names)["outcome"] == "absent"
for fake in ("https://acme.com.evil.io/x", "https://notacme.com/", "https://acme.co/"):
    assert E.judge_run(mk([fake], [fake]), "acme.com", names)["outcome"] == "absent", f"lookalike counted as you: {fake}"
print("2. outcomes: cited (subdomain ok) / read_not_cited / mentioned_only / absent; lookalike domains rejected")

# ================= 3. brand names and mentions =================
from crawler.parser import parse_page
page = parse_page('<html><head><title>Acme CRM | Sales software for teams</title><meta property="og:site_name" content="Acme Inc"></head><body><p>x</p></body></html>')
bn = E.derive_brand_names("acme.com", page, ["  MyBrand "])
print("3. brands:", bn); assert bn[0] == "MyBrand" and "Acme CRM" in bn and "Acme Inc" in bn and "acme" in bn and "acme.com" in bn
assert E.derive_brand_names("rival-a.com", None)[:3] == ["rival-a", "rival a", "rival-a.com"]
assert "home" not in E.derive_brand_names("home.com", None) and E.derive_brand_names("ab.io", None) == ["ab.io"], "too-short and generic names dropped"
assert E.find_mentions("I like ACME and Acmeville.", ["Acme"]) == ["Acme"] and E.find_mentions("Acmeville only", ["Acme"]) == [], "whole words only"
assert E.find_mentions("see acme.com/pricing", ["acme.com"]) == ["acme.com"]

# ================= 4. several prompts x several samples =================
SCRIPT = {   # (prompt, nth call for that prompt) -> response body
  ("best free crm", 0): response([("q1", ["https://acme.com/"])], "Acme is free. RivalA too.", [("https://acme.com/", "Acme", 0), ("https://rival-a.com/", "R", 20)]),
  ("best free crm", 1): response([("q2", ["https://acme.com/pricing", "https://g2.com/x"])], "RivalA wins; see G2.", [("https://rival-a.com/", "R", 0), ("https://www.g2.com/x", "G2", 20)]),
  ("best free crm", 2): response([("q1", ["https://rival-a.com/"])], "RivalA.", [("https://rival-a.com/", "R", 0)]),
  ("acme pricing", 0): response([("q3", ["https://reddit.com/r/crm"])], "Redditors say Acme costs $12.", [("https://www.reddit.com/r/crm", "Reddit", 0)]),
  ("acme pricing", 1): response([("q3", ["https://reddit.com/r/crm"])], "People discuss pricing.", [("https://www.reddit.com/r/crm", "Reddit", 0)]),
  ("acme pricing", 2): response([("q4", [])], "Nothing found.", []),
}
state = {"count": {}, "inflight": 0, "peak": 0, "entity": 0}
def script_handler(request):
    b = json.loads(request.content)
    if "tools" not in b:                         # the entity (no-search) call
        state["entity"] += 1
        return ok({"id": "r", "object": "response", "created_at": 1, "status": "completed", "model": "m", "incomplete_details": None,
                   "output": [{"type": "message", "id": "m", "status": "completed", "role": "assistant", "content": [{"type": "output_text", "text": json.dumps({"recognized": "partly", "description": "A CRM, I think."}), "annotations": []}]}],
                   "usage": {"input_tokens": 200, "output_tokens": 40, "total_tokens": 240, "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}, "parallel_tool_calls": True, "tool_choice": "auto", "tools": []})
    p = b["input"]; n = state["count"].get(p, 0); state["count"][p] = n + 1
    return ok(SCRIPT[(p, n)])
config.ANSWER_CONCURRENCY = 2
J._client = client_for(script_handler)
res = asyncio.run(E.run_answer_checks(["best free crm", "acme pricing"], 3, "US", "acme.com", page))
p1, p2 = res["prompts"]
print("4. prompt 1:", {k: p1[k] for k in ("runs_ok", "outcome_counts", "cited_rate", "consulted_rate", "mentioned_rate", "best_cited_rank")})
print("   prompt 2:", {k: p2[k] for k in ("runs_ok", "outcome_counts", "cited_rate", "consulted_rate", "mentioned_rate")})
assert p1["runs_ok"] == 3 and p1["outcome_counts"] == {"cited": 1, "read_not_cited": 1, "mentioned_only": 0, "absent": 1}
assert p1["cited_rate"] == 0.33 and p1["consulted_rate"] == 0.67 and p1["mentioned_rate"] == 0.33 and p1["best_cited_rank"] == 1
assert [(t["domain"], t["runs"], t["is_you"]) for t in p1["top_cited"]][:2] == [("rival-a.com", 3, False), ("acme.com", 1, True)], p1["top_cited"] and p1["search_queries"] == ["q1", "q2"]
assert p2["outcome_counts"] == {"cited": 0, "read_not_cited": 0, "mentioned_only": 1, "absent": 2} and p2["top_cited"][0] == {"domain": "reddit.com", "runs": 2, "category": "community", "is_you": False}
assert p2["mentioned_rate"] == 0.33 and p2["sample_answer"].startswith("Redditors")
assert res["ok"] and not res["errors"] and res["entity"]["recognized"] == "partly" and state["entity"] == 1
u = res["usage"]; print("   usage:", u)
assert u["search_calls"] == 6 and u["input_tokens"] == 6 * 9000 + 200 and u["estimated_cost_usd"] == round((6 * 9000 + 200) / 1e6 * 1 + (6 * 500 + 40) / 1e6 * 5 + 6 * 0.01, 4)
assert res["country"] == "US" and len(res["caveats"]) == 3 and res["brands"][0] == "acme"
print("   rates per prompt, ranked top-cited domains with categories, search queries, cost incl. $0.01 per search")

# concurrency is capped
state.update(count={}, inflight=0, peak=0)
async def slow_check():
    async def slow(prompt, country):
        state["inflight"] += 1; state["peak"] = max(state["peak"], state["inflight"]); await asyncio.sleep(0.03); state["inflight"] -= 1
        r = E.parse_response(response([("q", [])], "x", [])); r["usage"] = {"input": 1, "output": 1}; return r
    old = E._ask_once; E._ask_once = slow
    try: return await E.run_answer_checks(["a", "b", "c"], 3, "US", "acme.com", None, entity_check=False)
    finally: E._ask_once = old
asyncio.run(slow_check()); print("   9 samples with a limit of 2 -> peak in flight:", state["peak"]); assert state["peak"] == 2

# ================= 5. failures =================
def flaky(request):
    b = json.loads(request.content)
    if "tools" not in b: return err(429, "slow", "rate_limit_exceeded", "requests")
    n = state["count"].get(b["input"], 0); state["count"][b["input"]] = n + 1
    return err(429, "slow", "rate_limit_exceeded", "requests") if n == 1 else ok(SCRIPT[("best free crm", 0)])
state["count"] = {}; J._client = client_for(flaky)
res = asyncio.run(E.run_answer_checks(["best free crm"], 3, "US", "acme.com", page))
p = res["prompts"][0]; print("5. one sample rate-limited ->", p["runs_ok"], "of 3 ok |", p["errors"], "| entity:", res["entity"])
assert res["ok"] and p["runs_ok"] == 2 and p["cited_rate"] == 1.0 and p["errors"] == ["The AI answer check is rate limited right now. Try again shortly."] and res["entity"] is None

for status, code, expect in [(429, "insufficient_quota", "no remaining API credit"), (401, "invalid_api_key", "OPENAI_API_KEY was rejected"), (403, None, "not allowed to use 'gpt-6.1-terra' with web search"), (404, "model_not_found", "ANSWER_MODEL")]:
    J._client = client_for(lambda r, s=status, c=code: err(s, "x", c, "insufficient_quota" if c == "insufficient_quota" else "x"))
    res = asyncio.run(E.run_answer_checks(["p"], 2, "US", "acme.com", None, entity_check=False))
    assert not res["ok"] and expect in res["errors"][0] and res["prompts"][0]["runs_ok"] == 0 and "error" in res["prompts"][0], (status, res["errors"])
    print(f"   HTTP {status} -> {res['errors'][0][:75]}")
J._client = None; config.OPENAI_API_KEY = None
res = asyncio.run(E.run_answer_checks(["p"], 1, "US", "acme.com", None, entity_check=False)); assert res["not_configured"] and res["errors"] == ["OPENAI_API_KEY is not set."]
config.OPENAI_API_KEY = "x"

# reasoning rejected -> retried without it; web search stays forced
seen = []
def reject_reasoning(request):
    b = json.loads(request.content); seen.append(b)
    return err(400, "Unsupported value: reasoning.effort") if "reasoning" in b else ok(SCRIPT[("best free crm", 0)])
J._client = client_for(reject_reasoning)
run = asyncio.run(E._ask_once("best free crm", "US")); assert len(seen) == 2 and "reasoning" not in seen[1] and seen[1]["tool_choice"] == "required" and run["citations"]
# a cut-off answer is still usable but flagged
J._client = client_for(lambda r: ok(response([("q", [])], "Partial an", [("https://acme.com/", "A", 0)], status="incomplete")))
run = asyncio.run(E._ask_once("p", "US")); assert run["incomplete"] is True and run["citations"][0]["domain"] == "acme.com"
print("   reasoning rejected -> retried, search still forced; cut-off answer flagged but kept")

# unknown model: cost is unknown, not invented
config.ANSWER_MODEL = "some-new-model"; J._client = client_for(lambda r: ok(SCRIPT[("best free crm", 0)]))
res = asyncio.run(E.run_answer_checks(["best free crm"], 1, "US", "acme.com", None, entity_check=False)); config.ANSWER_MODEL = "gpt-6.1-terra"
assert res["usage"]["estimated_cost_usd"] is None and res["usage"]["search_calls"] == 1
print("   unknown model -> cost reported as unknown (None), never guessed")
print("\nALL ANSWER ENGINE TESTS PASSED")