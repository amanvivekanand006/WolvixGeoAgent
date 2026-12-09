import re


def parse_robots(text: str) -> dict:
    """
    Parse robots.txt into {"groups": {user_agent: [(is_allow, pattern), ...]}, "sitemaps": [...]}.

    Written by hand instead of urllib.robotparser because the standard-library
    parser ignores the * and $ wildcards, which real robots.txt files use.
    """
    groups: dict[str, list] = {}
    sitemaps: list[str] = []
    current: list[str] = []
    seen_rule = False

    for raw in (text or "").lstrip("\ufeff").splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        field, value = line.split(":", 1)
        field, value = field.strip().lower(), value.strip()

        if field == "user-agent":
            if seen_rule:            # a user-agent line after rules starts a new group
                current, seen_rule = [], False
            ua = value.lower()
            current.append(ua)
            groups.setdefault(ua, [])
        elif field in ("allow", "disallow"):
            seen_rule = True
            for ua in current:
                groups[ua].append((field == "allow", value))
        elif field == "sitemap" and value:
            sitemaps.append(value)

    return {"groups": groups, "sitemaps": sitemaps}


def _compile(pattern: str) -> re.Pattern:
    anchored = pattern.endswith("$")
    if anchored:
        pattern = pattern[:-1]
    body = "".join(".*" if ch == "*" else re.escape(ch) for ch in pattern)
    return re.compile("^" + body + ("$" if anchored else ""))


def is_allowed(rules: list, path: str) -> bool:
    """RFC 9309: the longest matching rule wins; on a tie, Allow wins."""
    best = None  # (pattern_length, allow)
    for allow, pattern in rules:
        if not pattern:              # "Disallow:" with nothing = allow everything
            continue
        if _compile(pattern).match(path):
            candidate = (len(pattern), allow)
            if best is None or candidate[0] > best[0] or (candidate[0] == best[0] and allow):
                best = candidate
    return True if best is None else best[1]


def bot_access(parsed: dict, token: str, paths: list) -> dict:
    """
    Can crawler `token` fetch each path?
    A group naming the bot wins; otherwise the `*` group applies; otherwise everything is allowed.
    """
    groups = parsed["groups"]
    if token.lower() in groups:
        rules, source = groups[token.lower()], "specific"
    elif "*" in groups:
        rules, source = groups["*"], "wildcard"
    else:
        rules, source = [], "none"

    blocked = [p for p in paths if not is_allowed(rules, p)]
    return {
        "allowed": not blocked,
        "source": source,
        "blocked_paths": blocked,
        "disallow_rules": [pat for allow, pat in rules if not allow and pat][:5],
    }