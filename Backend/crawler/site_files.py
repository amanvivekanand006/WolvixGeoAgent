import asyncio
import re
import zlib
from urllib.parse import urlparse

import httpx

from crawler.robots import parse_robots
from crawler.url_safety import assert_public_url

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# User-agent strings used by the firewall probe. Matching what a real crawler
# sends is the point: bot-protection rules usually key on the user agent.
BOT_UAS = {
    "OAI-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.4; +https://openai.com/searchbot",
    "ClaudeBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
    "PerplexityBot": "Mozilla/5.0 (compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)",
}

ROBOTS_MAX_BYTES = 500_000       # Google's own limit for robots.txt
SITEMAP_MAX_BYTES = 2_000_000
LLMS_MAX_BYTES = 100_000
OVERALL_TIMEOUT = 25


async def _guard(request: httpx.Request):
    """Runs on every request, including each redirect hop: never follow a redirect into a private network."""
    await assert_public_url(str(request.url))


async def _fetch(client, url, max_bytes, ua=None) -> dict:
    """GET up to max_bytes. Never raises."""
    try:
        headers = {"User-Agent": ua} if ua else None
        async with client.stream("GET", url, headers=headers) as r:
            chunks, size, truncated = [], 0, False
            async for chunk in r.aiter_bytes():
                size += len(chunk)
                if size > max_bytes:
                    truncated = True
                    break
                chunks.append(chunk)
            return {
                "url": url, "final_url": str(r.url), "status": r.status_code,
                "content_type": r.headers.get("content-type", ""),
                "x_robots_tag": r.headers.get("x-robots-tag"),
                "body": b"".join(chunks), "truncated": truncated, "error": None,
            }
    except Exception as exc:
        return {"url": url, "status": None, "body": b"", "truncated": False,
                "content_type": "", "x_robots_tag": None, "error": type(exc).__name__}


async def _status_only(client, url, ua) -> dict:
    """Status code and headers only: we never download the body."""
    try:
        async with client.stream("GET", url, headers={"User-Agent": ua}) as r:
            return {"status": r.status_code, "x_robots_tag": r.headers.get("x-robots-tag"), "error": None}
    except Exception as exc:
        return {"status": None, "x_robots_tag": None, "error": type(exc).__name__}


def _decode(body: bytes) -> str:
    return body.decode("utf-8", errors="replace")


# ---------------- sitemap ----------------

def _norm(u: str) -> str:
    p = urlparse(u.strip())
    host = (p.hostname or "").lower().removeprefix("www.")
    return host + (p.path.rstrip("/") or "") + (("?" + p.query) if p.query else "")


def analyze_sitemap(text: str, page_url: str, truncated: bool = False) -> dict:
    head = text[:5000].lower()
    kind = "index" if "<sitemapindex" in head else ("urlset" if "<urlset" in text.lower() else None)
    locs = re.findall(r"<loc>\s*(?:<!\[CDATA\[)?\s*(.*?)\s*(?:\]\]>)?\s*</loc>", text, re.S | re.I)
    result = {
        "kind": kind,
        "url_count": len(locs) if kind == "urlset" else 0,
        "child_sitemaps": len(locs) if kind == "index" else 0,
        "lastmod_count": len(re.findall(r"<lastmod>", text, re.I)),
        "contains_page": None,
        "truncated": truncated,
    }
    if kind == "urlset" and not truncated:
        result["contains_page"] = _norm(page_url) in {_norm(l) for l in locs}
    return result


async def _collect_sitemap(client, origin, robots_sitemaps, page_url) -> dict:
    candidates = []
    for u in robots_sitemaps[:2] + [origin + "/sitemap.xml"]:
        if u not in candidates:
            candidates.append(u)

    tried = []
    for url in candidates:
        r = await _fetch(client, url, SITEMAP_MAX_BYTES)
        tried.append({"url": url, "status": r["status"], "error": r["error"]})
        if r["status"] != 200:
            continue
        body = r["body"]
        if body[:2] == b"\x1f\x8b":  # .xml.gz
            try:
                body = zlib.decompressobj(31).decompress(body, SITEMAP_MAX_BYTES)
            except zlib.error:
                continue
        info = analyze_sitemap(_decode(body), page_url, r["truncated"])
        if info["kind"]:
            return {"url": url, "status": 200, "error": None, "tried": tried,
                    "declared_in_robots": url in robots_sitemaps, **info}
    return {"url": None, "status": None, "kind": None, "tried": tried, "error": None,
            "declared_in_robots": bool(robots_sitemaps)}


# ---------------- main entry ----------------

async def _collect(page_url: str, transport=None) -> dict:
    parsed = urlparse(page_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(8.0),
        follow_redirects=True,
        max_redirects=3,
        headers={"User-Agent": BROWSER_UA, "Accept": "*/*"},
        event_hooks={"request": [_guard]},
        transport=transport,
    ) as client:

        async def probe():
            names = list(BOT_UAS)
            results = await asyncio.gather(
                _status_only(client, page_url, BROWSER_UA),
                *[_status_only(client, page_url, BOT_UAS[n]) for n in names],
            )
            return {"url": page_url, "baseline": results[0], "bots": dict(zip(names, results[1:]))}

        robots_r, llms_r, probe_r = await asyncio.gather(
            _fetch(client, origin + "/robots.txt", ROBOTS_MAX_BYTES),
            _fetch(client, origin + "/llms.txt", LLMS_MAX_BYTES),
            probe(),
        )

        robots_text = _decode(robots_r["body"]) if robots_r["status"] == 200 else ""
        sitemaps = parse_robots(robots_text)["sitemaps"]
        sitemap = await _collect_sitemap(client, origin, sitemaps, page_url)

    llms_text = _decode(llms_r["body"])[:20_000] if llms_r["status"] == 200 else ""
    return {
        "origin": origin,
        "robots": {"url": robots_r["url"], "status": robots_r["status"], "error": robots_r["error"],
                   "text": robots_text, "sitemaps": sitemaps},
        "llms": {"url": llms_r["url"], "status": llms_r["status"], "error": llms_r["error"],
                 "content_type": llms_r["content_type"], "text": llms_text},
        "sitemap": sitemap,
        "probe": probe_r,
    }


async def collect_site_data(page_url: str, transport=None) -> dict:
    """Fetch robots.txt, llms.txt, sitemap and run the bot probe. Never raises."""
    try:
        return await asyncio.wait_for(_collect(page_url, transport), timeout=OVERALL_TIMEOUT)
    except Exception as exc:
        return {"error": type(exc).__name__}