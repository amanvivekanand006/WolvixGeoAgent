# import asyncio, json
# from crawler.parser import parse_page
# from competitor.analyzer import select_competitors, compare_sites, content_gaps, analyze_competitors
# from audit.auditor import run_onpage_audit

# OWN = """<html><head><title>Acme CRM</title></head><body><h1>Acme CRM</h1>
# <p>We empower businesses to unlock synergy and supercharge their growth with our robust, cutting-edge platform today.</p>
# <h2>Features</h2><p>Acme tracks contacts and deals in one place for your team.</p>
# <h2>Integrations</h2><p>Connect Acme to the tools your team already uses every single day.</p></body></html>"""

# def rival(name, extra_headings="", qa=None, g2=True):
#     qa_html = "".join(f"<h3>{q}</h3><p>{a}</p>" for q, a in (qa or []))
#     return f"""<html><head><title>{name} CRM</title>
# <script type="application/ld+json">{{"@type":"Organization"}}</script></head><body><h1>{name}</h1>
# <p>{name} is a CRM that tracks leads and deals for small sales teams of two to twenty people.</p>
# <p>Setup takes about ten minutes. Teams use it to follow up on every open deal and send reminders.</p>
# <h2>Pricing</h2><p>{name} has a free plan for up to 5 users. The Pro plan costs $15 per user per month.</p>
# <h2>Security and compliance</h2><p>Data is encrypted at rest and in transit across all plans.</p>
# <h2>Integrations</h2><p>Connects with Gmail and Slack.</p>{extra_headings}
# {"<h2>Reviews</h2><p>Rated 4.8/5 on G2 from 500 reviews. Trusted by 2,000+ teams.</p><a href='https://www.g2.com/products/x'>G2</a>" if g2 else ""}
# <h2>FAQ</h2>{qa_html}</body></html>"""

# QA_A = [("Is RivalA free?", "Yes. RivalA has a free plan for up to 5 users."),
#         ("Does RivalA have an API?", "Yes, a REST API is included on every plan."),
#         ("How long does setup take?", "Setup takes about ten minutes for most teams."),
#         ("Can I import data from Excel?", "Yes, upload a CSV or Excel file and map the columns.")]
# QA_B = [("Is RivalB free?", "Yes, RivalB has a free tier with limited deals."),
#         ("Does RivalB have an API?", "Yes, there is a documented REST API."),
#         ("Who is RivalB for?", "Small sales teams of two to twenty people.")]
# PAGES = {
#   "rival-a.com": parse_page(rival("RivalA", qa=QA_A)),
#   "rival-b.com": parse_page(rival("RivalB", extra_headings="<h2>Customer stories</h2><p>See how teams grow with RivalB every month.</p>", qa=QA_B)),
# }
# OWN_P = parse_page(OWN)

# # ================= 1. selecting competitors =================
# R = lambda pos, url, title="t": {"position": pos, "url": url, "title": title, "snippet": ""}
# results = [R(1, "https://www.reddit.com/r/crm/comments/1"), R(2, "https://rival-a.com/crm"), R(3, "https://www.rival-a.com/pricing"),
#   R(4, "https://www.g2.com/categories/crm"), R(5, "https://blog.acme.com/post"), R(6, "https://rival-b.com/"), R(7, "https://rival-c.com/"),
#   R(8, "https://rival-d.com/guide.pdf"), R(9, "https://www.youtube.com/watch?v=1"), R(10, "https://rival-e.com/"), R(11, "https://en.wikipedia.org/wiki/CRM")]
# comps, third = select_competitors(results, "acme.com", 3)
# print("1. competitors:", [(c["position"], c["domain"]) for c in comps])
# print("   third party :", [(t["domain"], t["category"]) for t in third])
# assert [c["domain"] for c in comps] == ["rival-a.com", "rival-b.com", "rival-c.com"]
# assert {t["category"] for t in third} == {"community", "reviews", "video", "reference"}
# assert all("acme.com" not in c["domain"] for c in comps), "own subdomain must be excluded"
# assert select_competitors(results, "acme.com", 1)[0][0]["domain"] == "rival-a.com"
# assert select_competitors([], "acme.com")[0] == [] and select_competitors(None, "acme.com") == ([], [])
# assert select_competitors([R(1, "not a url ::")], "acme.com")[0] == []

# # ================= 2. feature comparison =================
# loaded = [{"domain": d, "checks": run_onpage_audit(p)} for d, p in PAGES.items()]
# own_checks = run_onpage_audit(OWN_P)
# matrix, gaps, adv = compare_sites(own_checks, loaded)
# by_id = {g["id"]: g for g in gaps}
# print("2. gaps:", [(g["id"], g["your_status"], len(g["competitors_ahead"])) for g in gaps])
# for needed in ("definition", "faq", "pricing", "reviews"):
#     assert needed in by_id, f"missing gap: {needed}"
# assert len(by_id["faq"]["competitors_ahead"]) == 2 and by_id["faq"]["your_status"] == "fail"
# how = by_id["pricing"]["competitors_ahead"][0]["how"]; print("   pricing 'how':", how)
# assert how == "prices: $15 per user; free option: RivalA has a free plan for up to 5 users.", how
# assert "RivalA is a CRM" in by_id["definition"]["competitors_ahead"][0]["how"]
# assert by_id["faq"]["recommendation"] and "_rank" not in by_id["faq"]
# assert [m["id"] for m in matrix][0] == "definition" and matrix[0]["competitors"].keys() == PAGES.keys()
# # reverse roles: a strong page vs a weak competitor -> advantages, no gaps in those areas
# m2, g2, a2 = compare_sites(loaded[0]["checks"], [{"domain": "weak.com", "checks": own_checks}])
# print("   advantages when you are the strong one:", [a["id"] for a in a2])
# assert {"definition", "faq", "pricing"} <= {a["id"] for a in a2} and not [g for g in g2 if g["id"] in ("faq", "pricing")]

# # ================= 3. content gaps =================
# cg = content_gaps(OWN_P, "acme.com", [{"domain": d, "parsed": p} for d, p in PAGES.items()])
# topics = [t["topic"] for t in cg["topics"]]; questions = {q["question"]: q["seen_on"] for q in cg["questions"]}
# print("3. topic gaps:", topics); print("   question gaps:", questions)
# assert "Security and compliance" in topics and cg["topics"][0]["seen_on"] == ["rival-a.com", "rival-b.com"]
# assert "Customer stories" not in topics, "seen on only 1 of 2 competitors"
# assert "Integrations" not in topics, "you already have this heading"
# assert not {"Pricing", "Reviews", "FAQ", "Does RivalA have an API?"} & set(topics), "covered by feature checks / question list"
# assert not any("FAQ" == t for t in topics) or True
# free_q = [q for q in questions if "free" in q.lower()][0]; api_q = [q for q in questions if "api" in q.lower()][0]
# assert sorted(questions[free_q]) == ["rival-a.com", "rival-b.com"], "brand names must not stop 'Is RivalA free?' matching 'Is RivalB free?'"
# assert sorted(questions[api_q]) == ["rival-a.com", "rival-b.com"]
# assert any("setup" in q.lower() for q in questions) and any("excel" in q.lower() for q in questions)
# # a question you already answer is not reported
# own_with_faq = parse_page(OWN.replace("</body>", "<h2>FAQ</h2><h3>Is Acme free?</h3><p>Yes, Acme has a free plan for small teams.</p></body>"))
# cg2 = content_gaps(own_with_faq, "acme.com", [{"domain": d, "parsed": p} for d, p in PAGES.items()])
# assert not [q for q in cg2["questions"] if "free" in q["question"].lower()], "already-answered question reported as a gap"
# # single competitor: one domain is enough
# cg3 = content_gaps(OWN_P, "acme.com", [{"domain": "rival-b.com", "parsed": PAGES["rival-b.com"]}])
# assert any(t["topic"] == "Customer stories" for t in cg3["topics"])
# print("   own-answered question skipped; single competitor needs only 1 domain: ok")

# # ================= 4. orchestrator =================
# BASE = {"organic_results": results, "position": 5, "matched_result": {"position": 5, "url": "https://blog.acme.com/post"}}
# state = {"inflight": 0, "peak": 0, "loads": [], "judge_calls": []}

# async def load_page(url):
#     state["inflight"] += 1; state["peak"] = max(state["peak"], state["inflight"]); state["loads"].append(url)
#     await asyncio.sleep(0.02)
#     state["inflight"] -= 1
#     for d, p in PAGES.items():
#         if d in url: return {"page": {"url": url, "status_code": 200}, "parsed": p, "rendering": {"used_browser": d == "rival-b.com"}}
#     return {"error": "Website returned HTTP 403. The page may not exist, or the site may block automated requests."}

# def judge_result(verdict, include_page, clarity=70, cost=0.004):
#     r = {"ok": True, "errors": [], "page": {"clarity_score": clarity} if include_page else None,
#          "prompts": [{"prompt": "p", "answers_prompt": verdict, "answer_from_page": "ans", "evidence_quote": "q", "evidence_verified": verdict == "yes", "missing_facts": ["x"]}],
#          "usage": {"input_tokens": 1000, "output_tokens": 200, "estimated_cost_usd": cost}}
#     return r
# async def judge_fn(parsed, url, prompts, include_page=True):
#     state["judge_calls"].append((url, include_page))
#     verdict = "yes" if "rival-a" in url else "partial"
#     return judge_result(verdict, include_page, clarity=90 if "rival-a" in url else 55)

# own = {"url": "https://acme.com/", "parsed": OWN_P, "rendering": {"used_browser": False}}
# res = asyncio.run(analyze_competitors(own, BASE, "best free crm", load_page, judge_fn, 3, "prompt"))
# print("4. competitors:", [(c["domain"], c["loaded"]) for c in res["competitors"]], "| max parallel loads:", state["peak"])
# assert [(c["domain"], c["loaded"]) for c in res["competitors"]] == [("rival-a.com", True), ("rival-b.com", True), ("rival-c.com", False), ("rival-e.com", False)]
# assert state["peak"] <= 2, "too many pages loaded at once"
# c = {x["domain"]: x for x in res["competitors"]}
# assert c["rival-c.com"]["loaded"] is False and "403" in c["rival-c.com"]["error"] and "parsed" not in c["rival-a.com"] and "checks" not in c["rival-a.com"]
# assert c["rival-a.com"]["faq_questions"] == 4 and c["rival-b.com"]["needs_javascript"] is True and c["rival-a.com"]["onpage_score"] > res["you"]["onpage_score"]
# assert list(res["comparison"]["matrix"][0]["competitors"]) == ["rival-a.com", "rival-b.com"], "failed competitor must not be compared"
# assert len(state["judge_calls"]) == 3 and all(inc is False for _u, inc in state["judge_calls"]), "prompt mode: 1 call per page, no clarity call"
# a = res["answerability"]; assert a["available"] and a["you"]["answers_prompt"] == "partial" and a["competitors"]["rival-a.com"]["answers_prompt"] == "yes"
# assert res["judge"]["usage"]["estimated_cost_usd"] == 0.012 and res["judge"]["usage"]["input_tokens"] == 3000
# assert res["you"]["google_ranking_url"] == "https://blog.acme.com/post" and res["you"]["google_position"] == 5
# print("   takeaways:"); [print("    -", t) for t in res["takeaways"]]
# tk = " ".join(res["takeaways"])
# assert "1 of 2 competitors answer this prompt directly; your page only partly answers it." in tk
# assert "Competitors lead you on" in tk and "reddit" not in tk.lower() and "community" in tk and "not the page you submitted" in tk
# json.dumps(res)   # must be JSON serialisable

# # full mode adds clarity, off mode makes no LLM calls
# state["judge_calls"].clear()
# res = asyncio.run(analyze_competitors(own, BASE, "p", load_page, judge_fn, 3, "full"))
# assert all(inc for _u, inc in state["judge_calls"]) and res["you"]["ai_clarity_score"] == 55 and {x["domain"]: x.get("ai_clarity_score") for x in res["competitors"]}["rival-a.com"] == 90
# state["judge_calls"].clear()
# res = asyncio.run(analyze_competitors(own, BASE, "p", load_page, judge_fn, 3, "off"))
# assert state["judge_calls"] == [] and res["answerability"]["available"] is False and res["judge"]["usage"] is None
# print("   full mode -> clarity scores; off mode -> zero LLM calls: ok")

# # judge crashing must not break the comparison
# async def bad_judge(*a, **k): raise RuntimeError("boom")
# res = asyncio.run(analyze_competitors(own, BASE, "p", load_page, bad_judge, 3, "prompt"))
# assert res["answerability"]["available"] is False and res["answerability"]["errors"] and res["comparison"]["gaps"]
# print("   judge crash -> comparison still returned, error recorded")

# # backfill: rival-c is blocked, so the spare rival-e is used and you still get 3 comparisons
# PAGES["rival-e.com"] = parse_page(rival("RivalE", qa=[("Is RivalE free?", "Yes, RivalE has a free plan for small teams.")]))
# state["loads"].clear(); state["judge_calls"].clear()
# res = asyncio.run(analyze_competitors(own, BASE, "p", load_page, judge_fn, 3, "prompt"))
# got = [(c["domain"], c["loaded"]) for c in res["competitors"]]; print("   backfill:", got)
# assert got == [("rival-a.com", True), ("rival-b.com", True), ("rival-c.com", False), ("rival-e.com", True)]
# assert sum(1 for _d, ok in got if ok) == 3 and len(state["judge_calls"]) == 4, "3 competitors + you judged; the failed one is not"
# assert list(res["comparison"]["matrix"][0]["competitors"]) == ["rival-a.com", "rival-b.com", "rival-e.com"]
# # when everything is healthy, no spare is touched
# state["loads"].clear(); res = asyncio.run(analyze_competitors(own, {**BASE, "organic_results": [R(1,"https://rival-a.com/"),R(2,"https://rival-b.com/"),R(3,"https://rival-e.com/"),R(4,"https://rival-c.com/")]}, "p", load_page, judge_fn, 3, "prompt"))
# assert len(state["loads"]) == 3 and "rival-c.com" not in " ".join(state["loads"]), "spares must not be loaded needlessly"
# del PAGES["rival-e.com"]
# print("   healthy run loads exactly 3 pages; blocked one is replaced by a spare")

# # nothing to compare: only third-party sites rank
# only_third = {"organic_results": [R(1, "https://www.reddit.com/r/x"), R(2, "https://www.g2.com/x")], "position": None, "matched_result": None}
# res = asyncio.run(analyze_competitors(own, only_third, "p", load_page, judge_fn, 3, "prompt"))
# assert res["competitors"] == [] and len(res["third_party_sources"]) == 2 and "None of the competitor pages could be loaded" in res["takeaways"][0]
# # every competitor fails to load
# dead = lambda url: asyncio.sleep(0, result={"error": "x"})
# res = asyncio.run(analyze_competitors(own, BASE, "p", dead, judge_fn, 3, "prompt"))
# assert all(not c["loaded"] for c in res["competitors"]) and res["comparison"]["gaps"] == [] and res["content_gaps"] == {"topics": [], "questions": []}
# print("5. no usable competitors -> clear message, no crash")
# print("\nALL COMPETITOR LOGIC TESTS PASSED")















































































import asyncio, json
from crawler.parser import parse_page
from competitor.analyzer import select_competitors, compare_sites, content_gaps, analyze_competitors
from audit.auditor import run_onpage_audit

OWN = """<html><head><title>Acme CRM</title></head><body><h1>Acme CRM</h1>
<p>We empower businesses to unlock synergy and supercharge their growth with our robust, cutting-edge platform today.</p>
<h2>Features</h2><p>Acme tracks contacts and deals in one place for your team.</p>
<h2>Integrations</h2><p>Connect Acme to the tools your team already uses every single day.</p></body></html>"""

def rival(name, extra_headings="", qa=None, g2=True):
    qa_html = "".join(f"<h3>{q}</h3><p>{a}</p>" for q, a in (qa or []))
    return f"""<html><head><title>{name} CRM</title>
<script type="application/ld+json">{{"@type":"Organization"}}</script></head><body><h1>{name}</h1>
<p>{name} is a CRM that tracks leads and deals for small sales teams of two to twenty people.</p>
<p>Setup takes about ten minutes. Teams use it to follow up on every open deal and send reminders.</p>
<h2>Pricing</h2><p>{name} has a free plan for up to 5 users. The Pro plan costs $15 per user per month.</p>
<h2>Security and compliance</h2><p>Data is encrypted at rest and in transit across all plans.</p>
<h2>Integrations</h2><p>Connects with Gmail and Slack.</p>{extra_headings}
{"<h2>Reviews</h2><p>Rated 4.8/5 on G2 from 500 reviews. Trusted by 2,000+ teams.</p><a href='https://www.g2.com/products/x'>G2</a>" if g2 else ""}
<h2>FAQ</h2>{qa_html}</body></html>"""

QA_A = [("Is RivalA free?", "Yes. RivalA has a free plan for up to 5 users."),
        ("Does RivalA have an API?", "Yes, a REST API is included on every plan."),
        ("How long does setup take?", "Setup takes about ten minutes for most teams."),
        ("Can I import data from Excel?", "Yes, upload a CSV or Excel file and map the columns.")]
QA_B = [("Is RivalB free?", "Yes, RivalB has a free tier with limited deals."),
        ("Does RivalB have an API?", "Yes, there is a documented REST API."),
        ("Who is RivalB for?", "Small sales teams of two to twenty people.")]
PAGES = {
  "rival-a.com": parse_page(rival("RivalA", qa=QA_A)),
  "rival-b.com": parse_page(rival("RivalB", extra_headings="<h2>Customer stories</h2><p>See how teams grow with RivalB every month.</p>", qa=QA_B)),
}
OWN_P = parse_page(OWN)

# ================= 1. selecting competitors =================
R = lambda pos, url, title="t": {"position": pos, "url": url, "title": title, "snippet": ""}
results = [R(1, "https://www.reddit.com/r/crm/comments/1"), R(2, "https://rival-a.com/crm"), R(3, "https://www.rival-a.com/pricing"),
  R(4, "https://www.g2.com/categories/crm"), R(5, "https://blog.acme.com/post"), R(6, "https://rival-b.com/"), R(7, "https://rival-c.com/"),
  R(8, "https://rival-d.com/guide.pdf"), R(9, "https://www.youtube.com/watch?v=1"), R(10, "https://rival-e.com/"), R(11, "https://en.wikipedia.org/wiki/CRM")]
comps, third = select_competitors(results, "acme.com", 3)
print("1. competitors:", [(c["position"], c["domain"]) for c in comps])
print("   third party :", [(t["domain"], t["category"]) for t in third])
assert [c["domain"] for c in comps] == ["rival-a.com", "rival-b.com", "rival-c.com"]
assert {t["category"] for t in third} == {"community", "reviews", "video", "reference"}
assert all("acme.com" not in c["domain"] for c in comps), "own subdomain must be excluded"
assert select_competitors(results, "acme.com", 1)[0][0]["domain"] == "rival-a.com"
assert select_competitors([], "acme.com")[0] == [] and select_competitors(None, "acme.com") == ([], [])
assert select_competitors([R(1, "not a url ::")], "acme.com")[0] == []

# ================= 2. feature comparison =================
loaded = [{"domain": d, "checks": run_onpage_audit(p)} for d, p in PAGES.items()]
own_checks = run_onpage_audit(OWN_P)
matrix, gaps, adv = compare_sites(own_checks, loaded)
by_id = {g["id"]: g for g in gaps}
print("2. gaps:", [(g["id"], g["your_status"], len(g["competitors_ahead"])) for g in gaps])
for needed in ("definition", "faq", "pricing", "reviews"):
    assert needed in by_id, f"missing gap: {needed}"
assert len(by_id["faq"]["competitors_ahead"]) == 2 and by_id["faq"]["your_status"] == "fail"
how = by_id["pricing"]["competitors_ahead"][0]["how"]; print("   pricing 'how':", how)
assert how == "prices: $15 per user; free option: RivalA has a free plan for up to 5 users.", how
assert "RivalA is a CRM" in by_id["definition"]["competitors_ahead"][0]["how"]
assert by_id["faq"]["recommendation"] and "_rank" not in by_id["faq"]
assert [m["id"] for m in matrix][0] == "definition" and matrix[0]["competitors"].keys() == PAGES.keys()
# reverse roles: a strong page vs a weak competitor -> advantages, no gaps in those areas
m2, g2, a2 = compare_sites(loaded[0]["checks"], [{"domain": "weak.com", "checks": own_checks}])
print("   advantages when you are the strong one:", [a["id"] for a in a2])
assert {"definition", "faq", "pricing"} <= {a["id"] for a in a2} and not [g for g in g2 if g["id"] in ("faq", "pricing")]

# ================= 3. content gaps =================
cg = content_gaps(OWN_P, "acme.com", [{"domain": d, "parsed": p} for d, p in PAGES.items()])
topics = [t["topic"] for t in cg["topics"]]; questions = {q["question"]: q["seen_on"] for q in cg["questions"]}
print("3. topic gaps:", topics); print("   question gaps:", questions)
assert "Security and compliance" in topics and cg["topics"][0]["seen_on"] == ["rival-a.com", "rival-b.com"]
assert "Customer stories" not in topics, "seen on only 1 of 2 competitors"
assert "Integrations" not in topics, "you already have this heading"
assert not {"Pricing", "Reviews", "FAQ", "Does RivalA have an API?"} & set(topics), "covered by feature checks / question list"
assert "FAQ" not in topics, "the FAQ heading is covered by the feature comparison"
free_q = [q for q in questions if "free" in q.lower()][0]; api_q = [q for q in questions if "api" in q.lower()][0]
assert sorted(questions[free_q]) == ["rival-a.com", "rival-b.com"], "brand names must not stop 'Is RivalA free?' matching 'Is RivalB free?'"
assert sorted(questions[api_q]) == ["rival-a.com", "rival-b.com"]
assert any("setup" in q.lower() for q in questions) and any("excel" in q.lower() for q in questions)
# a question you already answer is not reported
own_with_faq = parse_page(OWN.replace("</body>", "<h2>FAQ</h2><h3>Is Acme free?</h3><p>Yes, Acme has a free plan for small teams.</p></body>"))
cg2 = content_gaps(own_with_faq, "acme.com", [{"domain": d, "parsed": p} for d, p in PAGES.items()])
assert not [q for q in cg2["questions"] if "free" in q["question"].lower()], "already-answered question reported as a gap"
# single competitor: one domain is enough
cg3 = content_gaps(OWN_P, "acme.com", [{"domain": "rival-b.com", "parsed": PAGES["rival-b.com"]}])
assert any(t["topic"] == "Customer stories" for t in cg3["topics"])
print("   own-answered question skipped; single competitor needs only 1 domain: ok")

# ================= 4. orchestrator =================
BASE = {"organic_results": results, "position": 5, "matched_result": {"position": 5, "url": "https://blog.acme.com/post"}}
state = {"inflight": 0, "peak": 0, "loads": [], "judge_calls": []}

async def load_page(url):
    state["inflight"] += 1; state["peak"] = max(state["peak"], state["inflight"]); state["loads"].append(url)
    await asyncio.sleep(0.02)
    state["inflight"] -= 1
    for d, p in PAGES.items():
        if d in url: return {"page": {"url": url, "status_code": 200}, "parsed": p, "rendering": {"used_browser": d == "rival-b.com"}}
    return {"error": "Website returned HTTP 403. The page may not exist, or the site may block automated requests."}

def judge_result(verdict, include_page, clarity=70, cost=0.004):
    r = {"ok": True, "errors": [], "page": {"clarity_score": clarity} if include_page else None,
         "prompts": [{"prompt": "p", "answers_prompt": verdict, "answer_from_page": "ans", "evidence_quote": "q", "evidence_verified": verdict == "yes", "missing_facts": ["x"]}],
         "usage": {"input_tokens": 1000, "output_tokens": 200, "estimated_cost_usd": cost}}
    return r
async def judge_fn(parsed, url, prompts, include_page=True):
    state["judge_calls"].append((url, include_page))
    verdict = "yes" if "rival-a" in url else "partial"
    return judge_result(verdict, include_page, clarity=90 if "rival-a" in url else 55)

own = {"url": "https://acme.com/", "parsed": OWN_P, "rendering": {"used_browser": False}}
res = asyncio.run(analyze_competitors(own, BASE, "best free crm", load_page, judge_fn, 3, "prompt"))
print("4. competitors:", [(c["domain"], c["loaded"]) for c in res["competitors"]], "| max parallel loads:", state["peak"])
assert [(c["domain"], c["loaded"]) for c in res["competitors"]] == [("rival-a.com", True), ("rival-b.com", True), ("rival-c.com", False), ("rival-e.com", False)]
assert state["peak"] <= 2, "too many pages loaded at once"
c = {x["domain"]: x for x in res["competitors"]}
assert c["rival-c.com"]["loaded"] is False and "403" in c["rival-c.com"]["error"] and "parsed" not in c["rival-a.com"] and "checks" not in c["rival-a.com"]
assert c["rival-a.com"]["faq_questions"] == 4 and c["rival-b.com"]["needs_javascript"] is True and c["rival-a.com"]["onpage_score"] > res["you"]["onpage_score"]
assert list(res["comparison"]["matrix"][0]["competitors"]) == ["rival-a.com", "rival-b.com"], "failed competitor must not be compared"
assert len(state["judge_calls"]) == 3 and all(inc is False for _u, inc in state["judge_calls"]), "prompt mode: 1 call per page, no clarity call"
a = res["answerability"]; assert a["available"] and a["you"]["answers_prompt"] == "partial" and a["competitors"]["rival-a.com"]["answers_prompt"] == "yes"
assert res["judge"]["usage"]["estimated_cost_usd"] == 0.012 and res["judge"]["usage"]["input_tokens"] == 3000
assert res["you"]["google_ranking_url"] == "https://blog.acme.com/post" and res["you"]["google_position"] == 5
print("   takeaways:"); [print("    -", t) for t in res["takeaways"]]
tk = " ".join(res["takeaways"])
assert "1 of 2 competitors answer this prompt directly; your page only partly answers it." in tk
assert "Competitors lead you on" in tk and "reddit" not in tk.lower() and "community" in tk and "not the page you submitted" in tk
json.dumps(res)   # must be JSON serialisable

# full mode adds clarity, off mode makes no LLM calls
state["judge_calls"].clear()
res = asyncio.run(analyze_competitors(own, BASE, "p", load_page, judge_fn, 3, "full"))
assert all(inc for _u, inc in state["judge_calls"]) and res["you"]["ai_clarity_score"] == 55 and {x["domain"]: x.get("ai_clarity_score") for x in res["competitors"]}["rival-a.com"] == 90
state["judge_calls"].clear()
res = asyncio.run(analyze_competitors(own, BASE, "p", load_page, judge_fn, 3, "off"))
assert state["judge_calls"] == [] and res["answerability"]["available"] is False and res["judge"]["usage"] is None
print("   full mode -> clarity scores; off mode -> zero LLM calls: ok")

# judge crashing must not break the comparison
async def bad_judge(*a, **k): raise RuntimeError("boom")
res = asyncio.run(analyze_competitors(own, BASE, "p", load_page, bad_judge, 3, "prompt"))
assert res["answerability"]["available"] is False and res["answerability"]["errors"] and res["comparison"]["gaps"]
print("   judge crash -> comparison still returned, error recorded")

# backfill: rival-c is blocked, so the spare rival-e is used and you still get 3 comparisons
PAGES["rival-e.com"] = parse_page(rival("RivalE", qa=[("Is RivalE free?", "Yes, RivalE has a free plan for small teams.")]))
state["loads"].clear(); state["judge_calls"].clear()
res = asyncio.run(analyze_competitors(own, BASE, "p", load_page, judge_fn, 3, "prompt"))
got = [(c["domain"], c["loaded"]) for c in res["competitors"]]; print("   backfill:", got)
assert got == [("rival-a.com", True), ("rival-b.com", True), ("rival-c.com", False), ("rival-e.com", True)]
assert sum(1 for _d, ok in got if ok) == 3 and len(state["judge_calls"]) == 4, "3 competitors + you judged; the failed one is not"
assert list(res["comparison"]["matrix"][0]["competitors"]) == ["rival-a.com", "rival-b.com", "rival-e.com"]
# when everything is healthy, no spare is touched
state["loads"].clear(); res = asyncio.run(analyze_competitors(own, {**BASE, "organic_results": [R(1,"https://rival-a.com/"),R(2,"https://rival-b.com/"),R(3,"https://rival-e.com/"),R(4,"https://rival-c.com/")]}, "p", load_page, judge_fn, 3, "prompt"))
assert len(state["loads"]) == 3 and "rival-c.com" not in " ".join(state["loads"]), "spares must not be loaded needlessly"
del PAGES["rival-e.com"]
print("   healthy run loads exactly 3 pages; blocked one is replaced by a spare")

# nothing to compare: only third-party sites rank
only_third = {"organic_results": [R(1, "https://www.reddit.com/r/x"), R(2, "https://www.g2.com/x")], "position": None, "matched_result": None}
res = asyncio.run(analyze_competitors(own, only_third, "p", load_page, judge_fn, 3, "prompt"))
assert res["competitors"] == [] and len(res["third_party_sources"]) == 2 and "None of the competitor pages could be loaded" in res["takeaways"][0]
# every competitor fails to load
dead = lambda url: asyncio.sleep(0, result={"error": "x"})
res = asyncio.run(analyze_competitors(own, BASE, "p", dead, judge_fn, 3, "prompt"))
assert all(not c["loaded"] for c in res["competitors"]) and res["comparison"]["gaps"] == [] and res["content_gaps"] == {"topics": [], "questions": []}
print("5. no usable competitors -> clear message, no crash")
print("\nALL COMPETITOR LOGIC TESTS PASSED")