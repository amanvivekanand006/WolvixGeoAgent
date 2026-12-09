import asyncio, httpx, json
from audit.ai_checks import *
from audit.auditor import run_full_audit
from crawler.site_files import collect_site_data, analyze_sitemap
from crawler.parser import parse_page

URL = "http://93.184.216.34/"

def site(robots_status=200, robots="", probe_bots=None, baseline=200, xrt=None, sitemap=None, llms=None):
    return {
      "robots": {"status": robots_status, "error": None, "text": robots, "sitemaps": []},
      "probe": {"baseline": {"status": baseline, "x_robots_tag": xrt, "error": None},
                "bots": {k: {"status": v} for k, v in (probe_bots or {"OAI-SearchBot":200,"ClaudeBot":200,"PerplexityBot":200}).items()}},
      "sitemap": sitemap or {"kind": None, "tried": []},
      "llms": llms or {"status": 404, "text": "", "content_type": ""},
    }
def show(label, c): print(f"{label:<34} {c['status']:<8} {c['message'][:95]}")

# ---- robots / AI crawlers
show("no robots.txt (404)",       check_ai_crawler_access(site(404), URL))
show("allow all",                 check_ai_crawler_access(site(robots="User-agent: *\nDisallow:\n"), URL))
show("block training only",       check_ai_crawler_access(site(robots="User-agent: GPTBot\nDisallow: /\nUser-agent: ClaudeBot\nDisallow: /\n"), URL))
c = check_ai_crawler_access(site(robots="User-agent: *\nDisallow: /\n"), URL); show("block everything (*)", c)
assert c["status"] == "fail" and "OAI-SearchBot" in c["message"] and "blanket" in c["recommendation"]
c = check_ai_crawler_access(site(robots="User-agent: OAI-SearchBot\nDisallow: /\n"), URL); show("block OAI-SearchBot only", c)
assert c["status"] == "fail" and "ClaudeBot" not in c["message"]
show("block ChatGPT-User only",   check_ai_crawler_access(site(robots="User-agent: ChatGPT-User\nDisallow: /\n"), URL))
c = check_ai_crawler_access(site(robots="User-agent: *\nDisallow: /pricing\n"), "http://93.184.216.34/pricing"); show("audited page blocked", c)
assert c["status"] == "fail"
show("robots.txt 403",            check_ai_crawler_access(site(403), URL))
show("robots.txt 500",            check_ai_crawler_access(site(500), URL))
show("robots fetch error",        check_ai_crawler_access({"robots": {"status": None, "error": "ConnectError"}}, URL))
show("collector failed entirely", check_ai_crawler_access({"error": "TimeoutError"}, URL))

# ---- probe
show("probe ok",                  check_bot_probe(site()))
c = check_bot_probe(site(probe_bots={"OAI-SearchBot":403,"ClaudeBot":403,"PerplexityBot":200})); show("probe: 2 refused", c)
assert c["status"] == "warning" and "heuristic" in c["recommendation"]
show("probe: baseline failed",    check_bot_probe(site(baseline=500)))

# ---- indexing directives
def idx(meta=None, xrt=None): return check_indexing_directives({"meta": {"robots": meta} if meta else {}}, site(xrt=xrt))
show("clean",                     idx())
show("meta noindex",              idx("noindex, nofollow"))
show("header noindex",            idx(xrt="noindex"))
show("header 'googlebot: noindex'", idx(xrt="googlebot: noindex"))
show("max-snippet:0",             idx("max-snippet:0, index"))
show("max-snippet:-1 (fine)",     idx("max-snippet:-1, max-image-preview:large"))
show("nosnippet",                 idx(xrt="nosnippet"))
assert idx("noindex")["status"]=="fail" and idx("max-snippet: -1")["status"]=="pass" and idx(xrt="googlebot: noindex")["status"]=="fail"

# ---- JS rendering
show("server-rendered",           check_js_rendering({"used_browser": False, "initial_text_length": 5000, "rendered_text_length": 5000}))
c = check_js_rendering({"used_browser": True, "initial_text_length": 12, "rendered_text_length": 4800}); show("client-rendered SPA", c)
assert c["status"] == "fail"
show("empty even rendered",       check_js_rendering({"used_browser": True, "initial_text_length": 0, "rendered_text_length": 40}))

# ---- sitemap
xml = '<?xml version="1.0"?><urlset xmlns="x"><url><loc>http://www.93.184.216.34</loc></url><url><loc>http://93.184.216.34/pricing/</loc><lastmod>2026-01-01</lastmod></url></urlset>'
a = analyze_sitemap(xml, "http://93.184.216.34/pricing"); print("   analyze:", a); assert a["contains_page"] and a["url_count"] == 2
assert analyze_sitemap(xml, "http://93.184.216.34/other")["contains_page"] is False
assert analyze_sitemap('<sitemapindex><sitemap><loc>https://a/1.xml</loc></sitemap></sitemapindex>', URL)["kind"] == "index"
assert analyze_sitemap("<html>spa fallback</html>", URL)["kind"] is None
assert analyze_sitemap(xml, URL, truncated=True)["contains_page"] is None
show("sitemap none",              check_sitemap(site()))
show("sitemap ok",                check_sitemap(site(sitemap={**a, "declared_in_robots": True, "url": "u"})))
show("sitemap lacks page",        check_sitemap(site(sitemap={**analyze_sitemap(xml, "http://93.184.216.34/other"), "declared_in_robots": True, "url": "u"})))

# ---- llms.txt
show("llms missing",              check_llms_txt(site()))
show("llms valid",                check_llms_txt(site(llms={"status":200,"text":"# Acme\n> x\n- [Docs](https://a.com/docs)","content_type":"text/plain"})))
show("llms is SPA html fallback", check_llms_txt(site(llms={"status":200,"text":"<!doctype html><html>","content_type":"text/html"})))
assert check_llms_txt(site())["status"] == "info"

# ---- scoring ignores info
full = run_full_audit(parse_page("<html><body><h1>x</h1></body></html>"), site=site(), rendering={"used_browser": False,"initial_text_length":300,"rendered_text_length":300}, page_url=URL)
print("   full audit:", full["summary"]["overall_score"], full["summary"]["counts"], "| checks:", len(full["checks"]))
assert full["summary"]["counts"]["info"] == 1

# ================= collector with a fake network =================
def handler(request: httpx.Request):
    url, ua = str(request.url), request.headers.get("user-agent", "")
    if url.endswith("/robots.txt"):
        return httpx.Response(200, text="User-agent: GPTBot\nDisallow: /\nSitemap: http://93.184.216.34/sitemap.xml", headers={"content-type": "text/plain"})
    if url.endswith("/llms.txt"):   return httpx.Response(404)
    if url.endswith("/sitemap.xml"): return httpx.Response(200, text=xml)
    if "ClaudeBot" in ua:           return httpx.Response(403)
    return httpx.Response(200, text="<html></html>", headers={"x-robots-tag": "noindex"})

site_data = asyncio.run(collect_site_data("http://93.184.216.34/pricing", transport=httpx.MockTransport(handler)))
print("collector:", {k: (v.get("status") if k in ("robots","llms") else None) for k, v in site_data.items() if isinstance(v, dict)})
print("   probe:", site_data["probe"]["baseline"]["status"], {k: v["status"] for k, v in site_data["probe"]["bots"].items()}, "| x-robots-tag:", site_data["probe"]["baseline"]["x_robots_tag"])
print("   sitemap:", {k: site_data["sitemap"][k] for k in ("url","kind","url_count","contains_page","declared_in_robots")})
assert site_data["sitemap"]["contains_page"] is True and site_data["robots"]["sitemaps"] == ["http://93.184.216.34/sitemap.xml"]
assert site_data["probe"]["bots"]["ClaudeBot"]["status"] == 403 and site_data["probe"]["bots"]["PerplexityBot"]["status"] == 200

# redirect into a private network must be refused (SSRF), not followed
def evil(request):
    if str(request.url).endswith("/robots.txt"):
        return httpx.Response(301, headers={"location": "http://169.254.169.254/latest/meta-data"})
    return httpx.Response(200, text="<html></html>")
evil_data = asyncio.run(collect_site_data("http://93.184.216.34/", transport=httpx.MockTransport(evil)))
print("redirect to private IP -> robots:", evil_data["robots"]["status"], evil_data["robots"]["error"])
assert evil_data["robots"]["status"] is None and evil_data["robots"]["error"] == "UnsafeURLError"

# ---- one failing request must not break the rest
def flaky(request):
    if str(request.url).endswith("/robots.txt"): raise httpx.ConnectTimeout("slow")
    return handler(request)
fl = asyncio.run(collect_site_data("http://93.184.216.34/", transport=httpx.MockTransport(flaky)))
assert fl["robots"]["error"] == "ConnectTimeout" and fl["probe"]["baseline"]["status"] == 200
print("partial failure keeps other results: ok")
print("\nALL AI-READINESS TESTS PASSED")