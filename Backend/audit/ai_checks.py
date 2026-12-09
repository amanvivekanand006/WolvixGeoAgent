import re
from urllib.parse import urlparse

from audit.checks import _result
from crawler.robots import bot_access, parse_robots

# =====================================================================
# Crawler registry (names and roles checked against each vendor's own
# documentation, Nov 2026). Roles matter:
#   search   -> decides whether you can be CITED in AI answers
#   user     -> fetches a page when a person asks about it
#   training -> collects data for future models (blocking is a business choice)
# =====================================================================
BOTS = [
    ("OAI-SearchBot",      "OpenAI",       "search"),
    ("Claude-SearchBot",   "Anthropic",    "search"),
    ("PerplexityBot",      "Perplexity",   "search"),
    ("Googlebot",          "Google",       "search"),    # also governs AI Overviews / AI Mode
    ("bingbot",            "Microsoft",    "search"),
    ("ChatGPT-User",       "OpenAI",       "user"),
    ("Claude-User",        "Anthropic",    "user"),
    ("Perplexity-User",    "Perplexity",   "user"),
    ("GPTBot",             "OpenAI",       "training"),
    ("ClaudeBot",          "Anthropic",    "training"),
    ("Google-Extended",    "Google",       "training"),  # token only: Gemini training/grounding, not Search
    ("Applebot-Extended",  "Apple",        "training"),
    ("CCBot",              "Common Crawl", "training"),
    ("Meta-ExternalAgent", "Meta",         "training"),
]


def _page_paths(page_url: str) -> list:
    u = urlparse(page_url)
    page_path = (u.path or "/") + (("?" + u.query) if u.query else "")
    return ["/"] if page_path == "/" else ["/", page_path]


# =====================================================================
# 1. robots.txt vs AI crawlers
# =====================================================================

def check_ai_crawler_access(site, page_url):
    name = "AI Crawler Access (robots.txt)"
    robots = (site or {}).get("robots")

    if not robots or robots.get("error") or robots.get("status") is None:
        return _result("ai_crawlers", name, "warning",
                       "Could not fetch robots.txt, so crawler access is unknown.",
                       "Make sure https://<your-domain>/robots.txt loads publicly.")

    status = robots["status"]
    if status in (401, 403, 429) or status >= 500:
        return _result("ai_crawlers", name, "warning",
                       f"robots.txt returned HTTP {status}.",
                       "Serve robots.txt with HTTP 200 to everyone. A firewall or CDN rule that blocks "
                       "bots can also hide robots.txt, and crawlers that cannot read it may skip your site.",
                       evidence={"status": status})

    if status >= 400:  # 404 etc.: no file means no restrictions
        return _result("ai_crawlers", name, "pass",
                       "No robots.txt found, so no crawler is restricted.",
                       "Optional: add a robots.txt that points to your sitemap (Sitemap: https://.../sitemap.xml).")

    rules = parse_robots(robots.get("text", ""))
    paths = _page_paths(page_url)

    by_role = {"search": {}, "user": {}, "training": {}}
    blocked = {"search": [], "user": [], "training": []}
    wildcard_blocked = False
    for token, _operator, role in BOTS:
        access = bot_access(rules, token, paths)
        by_role[role][token] = "allowed" if access["allowed"] else "blocked"
        if not access["allowed"]:
            blocked[role].append(token)
            wildcard_blocked |= access["source"] == "wildcard"

    evidence = {**by_role, "page_paths_checked": paths}

    if blocked["search"]:
        examples = "\n".join(f"User-agent: {t}\nAllow: /" for t in blocked["search"][:3])
        cause = ("A blanket 'User-agent: *' with 'Disallow: /' blocks every crawler that has no group of its own. "
                 if wildcard_blocked else "")
        return _result(
            "ai_crawlers", name, "fail",
            f"robots.txt blocks AI search crawlers: {', '.join(blocked['search'])}. "
            "Blocked crawlers cannot index or cite this page.",
            cause + "Remove the Disallow rule, or add explicit groups, for example:\n" + examples +
            "\nOpenAI says robots.txt changes take about 24 hours to take effect.",
            evidence=evidence)

    if blocked["user"]:
        return _result(
            "ai_crawlers", name, "warning",
            f"robots.txt blocks crawlers that fetch pages when users ask about them: {', '.join(blocked['user'])}.",
            "Allow these if you want AI assistants to read your page when someone asks about you. "
            "Note that some of them (ChatGPT-User, Perplexity-User) may not follow robots.txt anyway.",
            evidence=evidence)

    note = None
    message = "AI search and user-fetch crawlers are allowed."
    if blocked["training"]:
        message += (f" Training crawlers blocked: {', '.join(blocked['training'])}. "
                    "That is a legitimate choice and does not stop AI search products from citing you.")
    return _result("ai_crawlers", name, "pass", message, note, evidence=evidence)


# =====================================================================
# 2. Firewall / CDN probe
# =====================================================================

_BLOCK_CODES = {401, 403, 406, 429, 451, 503}


def check_bot_probe(site):
    name = "Firewall / CDN Bot Blocking"
    probe = (site or {}).get("probe")
    if not probe:
        return _result("bot_probe", name, "warning", "The firewall probe could not run.", None)

    baseline = probe["baseline"]["status"]
    bots = {k: v["status"] for k, v in probe["bots"].items()}
    evidence = {"browser_status": baseline, "ai_user_agent_status": bots}

    if baseline is None or baseline >= 400:
        return _result("bot_probe", name, "warning",
                       "Could not compare responses: the page did not load normally for a plain request.",
                       None, evidence=evidence)

    refused = {k: v for k, v in bots.items() if v in _BLOCK_CODES}
    if refused:
        listed = ", ".join(f"{k} (HTTP {v})" for k, v in refused.items())
        return _result(
            "bot_probe", name, "warning",
            f"The page loads for browsers but was refused for requests using these crawler "
            f"user agents: {listed}. A firewall or CDN may be blocking AI crawlers even if robots.txt allows them.",
            "Check your CDN/WAF bot settings (for example Cloudflare's 'Block AI bots' and bot-fight options, "
            "or AWS WAF bot control) and allow verified AI search crawlers. "
            "This is a heuristic: our test request comes from a normal server, not the real crawler's "
            "IP range, so a site that verifies crawler IPs can refuse it even when real crawlers get through.",
            evidence=evidence)

    return _result("bot_probe", name, "pass",
                   "The page loads normally when requested with AI crawler user agents.",
                   evidence=evidence)


# =====================================================================
# 3. noindex / nosnippet (meta tag and X-Robots-Tag header)
# =====================================================================

_VALUE_DIRECTIVES = ("max-snippet", "max-image-preview", "max-video-preview", "unavailable_after")


def _robot_tokens(value) -> set:
    tokens = set()
    for part in (value or "").lower().split(","):
        part = part.strip()
        if ":" in part:
            head, _, rest = part.partition(":")
            if head.strip() not in _VALUE_DIRECTIVES:   # "googlebot: noindex" -> bot prefix
                part = rest.strip()
        if part:
            tokens.add(part.replace(" ", ""))
    return tokens


def check_indexing_directives(parsed, site):
    name = "Indexing & Snippet Directives"
    meta = (parsed.get("meta") or {}).get("robots")
    header = ((site or {}).get("probe") or {}).get("baseline", {}).get("x_robots_tag")
    tokens = _robot_tokens(meta) | _robot_tokens(header)
    evidence = {"meta_robots": meta, "x_robots_tag": header}

    if tokens & {"noindex", "none"}:
        return _result("indexing_directives", name, "fail",
                       "This page tells crawlers not to index it (noindex).",
                       "Remove 'noindex' from the robots meta tag or the X-Robots-Tag header if the page "
                       "should appear in search and AI answers.",
                       evidence=evidence)

    limits = tokens & {"nosnippet", "max-snippet:0", "noai", "noimageai"}
    if limits:
        return _result("indexing_directives", name, "warning",
                       f"The page restricts how its text can be used ({', '.join(sorted(limits))}). "
                       "Search and AI features may not quote it.",
                       "Remove these directives unless you intentionally want to prevent quoting.",
                       evidence=evidence)

    return _result("indexing_directives", name, "pass",
                   "No noindex or snippet-blocking directives found.", evidence=evidence)


# =====================================================================
# 4. JavaScript dependence
# =====================================================================

def check_js_rendering(rendering, parsed=None):
    name = "Content Visible Without JavaScript"
    if not rendering:
        return _result("js_rendering", name, "warning", "Rendering information is not available.", None)

    initial = rendering.get("initial_text_length", 0)
    rendered = rendering.get("rendered_text_length", 0)
    evidence = {"raw_html_text_chars": initial, "after_javascript_chars": rendered,
                "browser_needed": rendering.get("used_browser")}

    if not rendering.get("used_browser"):
        return _result("js_rendering", name, "pass",
                       f"The page text is in the raw HTML ({initial} characters), so crawlers that do not run JavaScript can read it.",
                       evidence=evidence)

    if rendered < 200:
        return _result("js_rendering", name, "warning",
                       "The page has almost no text even after JavaScript ran. It may be empty, behind a login or "
                       "bot check, or failing to load.",
                       "Open the page in a private window and confirm the content loads for a first-time visitor.",
                       evidence=evidence)

    return _result(
        "js_rendering", name, "fail",
        f"The raw HTML contains only {initial} characters of text, but {rendered} appear after JavaScript runs. "
        "Independent tests found most AI crawlers (ChatGPT, Claude, Perplexity) read only the raw HTML, "
        "so they likely see an almost empty page. Googlebot does run JavaScript, so Google results can look fine.",
        "Render on the server: SSR or static generation (Next.js, Nuxt, Astro, SvelteKit) or a pre-rendering "
        "service. Test with `curl -s <url>`: if your text is not in the output, most AI crawlers cannot see it.",
        evidence=evidence)


# =====================================================================
# 5. Sitemap
# =====================================================================

def check_sitemap(site):
    name = "XML Sitemap"
    sm = (site or {}).get("sitemap")
    if not sm:
        return _result("sitemap", name, "warning", "Sitemap information is not available.", None)

    if not sm.get("kind"):
        return _result("sitemap", name, "warning",
                       "No valid XML sitemap found (checked robots.txt and /sitemap.xml).",
                       "Publish a sitemap.xml listing your important pages and reference it in robots.txt "
                       "with 'Sitemap: https://<your-domain>/sitemap.xml'. It helps crawlers discover pages.",
                       evidence={"tried": sm.get("tried")})

    evidence = {k: sm.get(k) for k in
                ("url", "kind", "url_count", "child_sitemaps", "lastmod_count", "contains_page", "declared_in_robots")}

    if sm["kind"] == "urlset" and sm.get("contains_page") is False:
        return _result("sitemap", name, "warning",
                       "A sitemap exists, but this page is not listed in it.",
                       "Add this URL to the sitemap so crawlers find it.", evidence=evidence)

    optional = []
    if sm["kind"] == "urlset" and sm["lastmod_count"] == 0:
        optional.append("add <lastmod> dates so crawlers can tell which pages changed")
    if not sm.get("declared_in_robots"):
        optional.append("reference the sitemap in robots.txt")
    rec = ("Optional: " + "; ".join(optional) + ".") if optional else None

    size = (f"{sm['url_count']} URLs" if sm["kind"] == "urlset" else f"{sm['child_sitemaps']} child sitemaps")
    return _result("sitemap", name, "pass", f"Valid sitemap found ({size}).", rec, evidence=evidence)


# =====================================================================
# 6. llms.txt (informational only)
# =====================================================================

def check_llms_txt(site):
    name = "llms.txt (informational)"
    llms = (site or {}).get("llms")
    if not llms:
        return _result("llms_txt", name, "info", "llms.txt could not be checked.")

    text = (llms.get("text") or "").strip()
    looks_html = "html" in (llms.get("content_type") or "").lower() or text.lower().startswith(("<!doctype", "<html"))
    present = llms.get("status") == 200 and text and not looks_html

    if not present:
        return _result("llms_txt", name, "info",
                       "No llms.txt file. This is not a problem: Google says it does not use the file, and "
                       "studies show AI search crawlers almost never request it.",
                       "Optional: worth adding only if you run developer docs or an API, where coding agents do read it.")

    valid = text.startswith("# ") and re.search(r"\[[^\]]+\]\([^)]+\)", text)
    if valid:
        return _result("llms_txt", name, "info",
                       "llms.txt is present and well-formed. It is harmless, but there is no evidence it changes "
                       "AI search citations.")
    return _result("llms_txt", name, "info",
                   "llms.txt exists but does not follow the expected format (a '# Title' line followed by links).",
                   "Optional: see llmstxt.org for the format.")