from crawler.robots import parse_robots, bot_access, is_allowed

def acc(txt, bot, paths=("/",)):
    return bot_access(parse_robots(txt), bot, list(paths))

# 1. specific group beats wildcard
t = "User-agent: *\nDisallow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n"
assert acc(t, "OAI-SearchBot")["allowed"] and not acc(t, "GPTBot")["allowed"]
assert acc(t, "GPTBot")["source"] == "wildcard"

# 2. training blocked, search allowed
t = "User-agent: GPTBot\nDisallow: /\n"
assert not acc(t, "GPTBot")["allowed"] and acc(t, "OAI-SearchBot")["allowed"]

# 3. multiple UAs share one group
t = "User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n"
assert not acc(t, "GPTBot")["allowed"] and not acc(t, "ClaudeBot")["allowed"] and acc(t, "PerplexityBot")["allowed"]

# 4. new group after rules
t = "User-agent: GPTBot\nDisallow: /\nUser-agent: ClaudeBot\nDisallow: /private\n"
assert not acc(t, "GPTBot")["allowed"] and acc(t, "ClaudeBot")["allowed"]
assert not acc(t, "ClaudeBot", ["/private/x"])["allowed"]

# 5. longest match wins, Allow wins ties
t = "User-agent: *\nDisallow: /blog\nAllow: /blog/public\n"
assert not acc(t, "x", ["/blog/secret"])["allowed"] and acc(t, "x", ["/blog/public/post"])["allowed"]
t = "User-agent: *\nDisallow: /a\nAllow: /a\n"
assert acc(t, "x", ["/a"])["allowed"]

# 6. wildcards and $
t = "User-agent: *\nDisallow: /*.pdf$\nDisallow: /*?session=\n"
assert not acc(t, "x", ["/files/a.pdf"])["allowed"] and acc(t, "x", ["/files/a.pdf.html"])["allowed"]
assert not acc(t, "x", ["/p?session=1"])["allowed"] and acc(t, "x", ["/p"])["allowed"]

# 7. empty Disallow = allow all; comments; case; BOM
t = "\ufeffUSER-AGENT: GPTBot # training\nDisallow:\n"
assert acc(t, "gptbot")["allowed"]

# 8. page path blocked while "/" is allowed
t = "User-agent: *\nDisallow: /pricing\n"
r = acc(t, "OAI-SearchBot", ["/", "/pricing"])
assert not r["allowed"] and r["blocked_paths"] == ["/pricing"]

# 9. sitemap lines + garbage input
assert parse_robots("Sitemap: https://a.com/s.xml\nUser-agent: *\nDisallow:")["sitemaps"] == ["https://a.com/s.xml"]
assert parse_robots("<html><body>not robots</body></html>")["groups"] == {}
assert acc("", "GPTBot")["allowed"] and acc("Disallow: /", "GPTBot")["allowed"]  # rule before any UA is ignored
print("robots parser: all 9 groups passed")