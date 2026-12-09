import re

# =====================================================================
# Shared helpers
# =====================================================================

def _result(id, name, status, message, recommendation=None, evidence=None):
    """
    Same shape your API already returns (name/status/message/recommendation),
    plus two additive keys: `id` (stable, used by scoring) and `evidence`.
    status is one of: "pass" | "warning" | "fail"
    """
    return {
        "id": id,
        "name": name,
        "status": status,
        "message": message,
        "recommendation": recommendation,
        "evidence": evidence,
    }


def _words(text: str) -> int:
    return len(text.split())


def _snippet(text: str, match: re.Match, radius: int = 70) -> str:
    start = max(match.start() - radius, 0)
    end = min(match.end() + radius, len(text))
    return text[start:end].strip()


def _blocks(parsed):
    """Ordered list of visible text blocks (headings excluded)."""
    blocks = []
    for section in parsed.get("sections", []):
        blocks.extend(section.get("content", []))
    if not blocks and parsed.get("body_text"):
        blocks = [parsed["body_text"]]
    return blocks


def _sentences(parsed):
    sentences = []
    for block in _blocks(parsed):
        for s in re.split(r"(?<=[.!?])\s+", block):
            s = s.strip()
            if _words(s) >= 3:
                sentences.append(s)
    return sentences


# =====================================================================
# Original checks (same messages as before)
# =====================================================================

def check_title(parsed):
    if not parsed.get("title"):
        return _result("title", "Page Title", "fail",
                       "Page does not have a title.",
                       "Add a descriptive title to the page.")
    return _result("title", "Page Title", "pass", "Page has a title.",
                   evidence=parsed["title"])


def check_meta_description(parsed):
    if not parsed.get("meta_description"):
        return _result("meta_description", "Meta Description", "fail",
                       "Page does not have a meta description.",
                       "Add a concise meta description that summarizes the page.")
    return _result("meta_description", "Meta Description", "pass",
                   "Page has a meta description.",
                   evidence=parsed["meta_description"])


def check_h1(parsed):
    headings = parsed.get("h1", [])
    if not headings:
        return _result("h1", "H1 Heading", "fail",
                       "Page does not have an H1 heading.",
                       "Add a clear H1 heading describing the main topic.")
    if len(headings) > 1:
        return _result("h1", "H1 Heading", "warning",
                       "Page has multiple H1 headings.",
                       "Review the H1 headings and ensure the page has a clear main heading.",
                       evidence=headings[:5])
    return _result("h1", "H1 Heading", "pass", "Page has one H1 heading.",
                   evidence=headings[0])


def check_canonical(parsed):
    if not parsed.get("canonical"):
        return _result("canonical", "Canonical URL", "warning",
                       "Page does not specify a canonical URL.",
                       "Add a canonical link if this page has a preferred URL.")
    return _result("canonical", "Canonical URL", "pass",
                   "Page specifies a canonical URL.",
                   evidence=parsed["canonical"])


def check_json_ld(parsed):
    types = parsed.get("schema_types")
    if types is None:  # old parser fallback
        types = ["(unknown)"] if parsed.get("json_ld") else []

    if not types:
        return _result("json_ld", "Structured Data", "warning",
                       "No JSON-LD structured data was detected.",
                       "Add Schema.org JSON-LD: Organization (or Product/SoftwareApplication) "
                       "on the homepage, FAQPage on FAQ content.")
    return _result("json_ld", "Structured Data", "pass",
                   "JSON-LD structured data was detected.",
                   evidence=f"Types found: {', '.join(types)}")


def check_content(parsed):
    length = parsed.get("body_text_length", 0)
    if length == 0:
        return _result("content", "Page Content", "fail",
                       "No body text was extracted from the page.",
                       "Check whether the page content is rendered correctly and contains readable text.")
    if length < 200:
        return _result("content", "Page Content", "warning",
                       "Very little body text was extracted from the page.",
                       "Verify that important page content is available in the rendered HTML.")
    return _result("content", "Page Content", "pass",
                   "Page contains readable text.",
                   evidence=f"{length} characters")


# =====================================================================
# NEW 1: "What is it?" definition sentence
# =====================================================================

# "Acme is a CRM for ...", "Acme CRM helps teams ...": a named subject + verb + description
_BRAND_DEF = re.compile(
    r"^(?!(?:We|Our|You|Your|It|This|These|The)\b)"
    r"[A-Z][\w.&'\-]*(?: [A-Z0-9][\w.&'\-]*){0,3} "
    r"(?:is|are|helps|lets|allows|provides|offers|enables|makes|builds|automates) "
    r".{15,220}$"
)
# "We help ...", "Our platform is ...": describes the product but never names it
_PRONOUN_DEF = re.compile(
    r"^(?:We|Our [\w\- ]{2,30}) (?:is|are|help|helps|let|lets|provide|provides|offer|offers|enable|enables|build|builds) .{15,220}$"
)


def check_definition(parsed):
    name = "Clear 'What Is It' Sentence"
    early = _sentences(parsed)[:10]

    for s in early:
        if _words(s) <= 40 and _BRAND_DEF.match(s):
            return _result("definition", name, "pass",
                           "Page opens with a plain sentence that names the product and says what it does.",
                           evidence=s)

    for s in early:
        if _words(s) <= 40 and _PRONOUN_DEF.match(s):
            return _result("definition", name, "warning",
                           "Description exists but uses 'we/our' instead of the product name.",
                           "Rewrite as '<Brand> is a <category> that <does what> for <whom>.' "
                           "An AI quoting 'we help teams...' loses who 'we' is.",
                           evidence=s)

    meta = parsed.get("meta_description") or ""
    if _BRAND_DEF.match(meta.strip()):
        return _result("definition", name, "warning",
                       "A good definition exists only in the meta description, not in the visible page text.",
                       "Repeat that sentence in the first paragraph of the page.",
                       evidence=meta[:200])

    return _result("definition", name, "fail",
                   "No plain 'X is a Y that does Z' sentence found near the top of the page.",
                   "Open the page with: '<Brand> is a <category> that <does what> for <whom>.' "
                   "LLMs often lift this sentence verbatim when asked 'what is <Brand>?'")


# =====================================================================
# NEW 2: FAQ
# =====================================================================

_FAQ_HEADING = re.compile(r"\b(faqs?|frequently asked|common questions|questions)\b", re.I)


def _is_question(text) -> bool:
    return bool(text) and len(text) < 200 and text.strip().endswith("?")


def _extract_qa(parsed):
    """Return list of (question, answer_first_block) pairs."""
    pairs = []

    for d in parsed.get("details_faq", []):
        pairs.append((d["question"], d["answer"]))

    for section in parsed.get("sections", []):
        content = section.get("content", [])
        heading = section.get("heading")

        # Question as a heading (h2/h3/h4) with the answer below it
        if _is_question(heading) and content:
            pairs.append((heading, content[0]))

        # Question as a text block (<dt>, bold <p>) followed by an answer block
        for i in range(len(content) - 1):
            if _is_question(content[i]) and not _is_question(content[i + 1]):
                pairs.append((content[i], content[i + 1]))

    seen, unique = set(), []
    for q, a in pairs:
        key = q.lower().strip()
        if key not in seen:
            seen.add(key)
            unique.append((q, a))
    return unique


def check_faq(parsed):
    name = "FAQ Section"
    pairs = _extract_qa(parsed)
    has_schema = "FAQPage" in parsed.get("schema_types", [])
    has_heading = any(_FAQ_HEADING.search(h["text"]) for h in parsed.get("headings", []))

    direct = [(q, a) for q, a in pairs if 4 <= _words(a) <= 100]
    direct_ratio = len(direct) / len(pairs) if pairs else 0
    sample = [q for q, _ in pairs[:5]]

    if len(pairs) >= 3 and direct_ratio >= 0.6:
        return _result(
            "faq", name, "pass",
            f"Found {len(pairs)} questions with direct answers.",
            None if has_schema else
            "Optional: add FAQPage JSON-LD so the same Q&A is machine-readable.",
            evidence={"questions": sample, "faq_schema": has_schema})

    if pairs:
        problems = []
        if len(pairs) < 3:
            problems.append(f"only {len(pairs)} question(s)")
        if direct_ratio < 0.6:
            problems.append("many answers are very short or very long")
        return _result(
            "faq", name, "warning",
            "FAQ exists but is weak: " + " and ".join(problems) + ".",
            "Cover 5-10 real questions customers ask (what it is, cost, free plan, "
            "integrations, alternatives). Answer each in 1-3 plain sentences that "
            "start with the answer.",
            evidence={"questions": sample, "faq_schema": has_schema})

    if has_heading or has_schema:
        return _result(
            "faq", name, "warning",
            "An FAQ heading or schema exists, but no question-and-answer pairs were detected in the visible text.",
            "Write each question as a heading ending with '?' and put a direct answer "
            "right below it. If answers load only after a click or via JavaScript, "
            "make sure they are in the HTML.",
            evidence={"faq_heading": has_heading, "faq_schema": has_schema})

    return _result(
        "faq", name, "fail",
        "No FAQ section detected.",
        "Add an FAQ answering what people ask AI assistants about you: what it is, "
        "pricing, free plan, who it is for, how it differs from alternatives.")


# =====================================================================
# NEW 3: Pricing and free version
# =====================================================================

_PRICE_HEADING = re.compile(r"\b(pricing|prices?|plans?|cost|subscription)\b", re.I)
_PRICE = re.compile(
    r"(?:[$€£₹]|\b(?:usd|inr|eur|gbp|rs\.?)\s?)\s?\d[\d,]*(?:\.\d+)?"
    r"(?:\s?(?:/|per)\s?(?:mo|month|yr|year|user|seat|member))?"
    r"|\b\d[\d,]*(?:\.\d+)?\s?(?:usd|inr|eur|gbp)\b",
    re.I,
)
_FREE = re.compile(
    r"\b(?:free plan|free tier|free forever|forever free|free version|free trial|free account|"
    r"freemium|no credit card(?: required)?|(?:try|start|get started|sign up)(?: \w+)? for free|"
    r"free to (?:use|start|try)|open[- ]source)\b"
    r"|[$₹€£]\s?0(?!\d|\.\d|,\d)",
    re.I,
)
_NO_FREE = re.compile(r"\b(?:no free (?:plan|tier|version)|not free|does not (?:have|offer) a free)\b", re.I)


def check_pricing(parsed):
    name = "Pricing & Free Version"
    text = parsed.get("body_text", "")

    pricing_sections = [s for s in parsed.get("sections", [])
                        if s.get("heading") and _PRICE_HEADING.search(s["heading"])]
    prices = list(_PRICE.finditer(text))
    free = _FREE.search(text)
    no_free = _NO_FREE.search(text)
    pricing_link = any(re.search(r"pric|plans", l["href"], re.I) or
                       re.fullmatch(r"(?i)\s*(pricing|plans?)\s*", l["text"])
                       for l in parsed.get("links", []))
    has_offer = bool({"Offer", "AggregateOffer"} & set(parsed.get("schema_types", [])))

    has_pricing = bool(prices) or bool(pricing_sections)
    free_statement = free or no_free
    evidence = {
        "pricing_section": [s["heading"] for s in pricing_sections][:3],
        "price_examples": [m.group(0).strip() for m in prices[:4]],
        "free_statement": next((x for x in _sentences(parsed) if _FREE.search(x) or _NO_FREE.search(x)),
                               _snippet(text, free_statement) if free_statement else None),
        "offer_schema": has_offer,
    }

    if has_pricing and free_statement:
        return _result("pricing", name, "pass",
                       "Pricing is visible and the page states whether a free option exists.",
                       evidence=evidence)

    if has_pricing:
        return _result("pricing", name, "warning",
                       "Pricing is shown, but nothing states whether a free plan or trial exists.",
                       "Add one explicit sentence, e.g. '<Brand> has a free plan that includes X' "
                       "or '<Brand> has no free plan; a 14-day free trial is available.' "
                       "AI answers 'is <Brand> free?' from exactly this kind of sentence.",
                       evidence=evidence)

    if free_statement:
        return _result("pricing", name, "warning",
                       "A free option is mentioned, but no actual prices or plans are shown.",
                       "Add a pricing section with plan names, price, billing period and what each includes.",
                       evidence=evidence)

    if pricing_link:
        return _result("pricing", name, "warning",
                       "Pricing is not on this page (a link to a pricing page exists).",
                       "Run the audit on the pricing page too, and add a one-line pricing summary "
                       "(starting price, free plan yes/no) to this page.",
                       evidence=evidence)

    return _result("pricing", name, "fail",
                   "No pricing information detected." +
                   (" Offer schema exists but nothing is visible on the page." if has_offer else ""),
                   "Add a pricing section: plan names, prices, billing period, and a plain "
                   "statement about any free tier or trial. If pricing is custom, say that "
                   "explicitly instead of 'contact us'.",
                   evidence=evidence)


# =====================================================================
# NEW 4: Customer reviews / social proof
# =====================================================================

_REVIEW_HEADING = re.compile(
    r"\b(reviews?|testimonials?|what (?:our )?(?:customers|users|clients)|customers? (?:say|love)|"
    r"loved by|trusted by|case stud(?:y|ies)|success stor)", re.I)
_RATING = re.compile(r"\b[1-5](?:\.\d)?\s?(?:/|out of)\s?5\b|\b[1-5](?:\.\d)?\s?(?:stars?|★)", re.I)
_THIRD_PARTY = re.compile(
    r"\b(?:g2|capterra|trustpilot|product hunt|gartner peer insights|getapp|software advice|google reviews)\b", re.I)
_THIRD_PARTY_DOMAIN = re.compile(
    r"(g2\.com|capterra\.com|trustpilot\.com|producthunt\.com|gartner\.com|getapp\.com|softwareadvice\.com)", re.I)
_CUSTOMER_COUNT = re.compile(
    r"\b\d[\d,]*\+?\s+(?:reviews|ratings|customers|users|teams|companies|businesses|brands)\b", re.I)


def check_reviews(parsed):
    name = "Customer Reviews & Social Proof"
    text = parsed.get("body_text", "")
    types = set(parsed.get("schema_types", []))

    schema = bool(types & {"Review", "AggregateRating", "Rating"})
    heading = any(_REVIEW_HEADING.search(h["text"]) for h in parsed.get("headings", []))
    rating = _RATING.search(text)
    third_party = bool(_THIRD_PARTY.search(text)) or any(
        _THIRD_PARTY_DOMAIN.search(l["href"]) for l in parsed.get("links", []))
    count = _CUSTOMER_COUNT.search(text)

    signals = {
        "review_schema": schema,
        "review_section": heading,
        "rating_shown": bool(rating),
        "third_party_platform": third_party,
        "customer_count": bool(count),
    }
    strong = schema or third_party or bool(rating)
    total = sum(signals.values())

    if strong and total >= 3:
        return _result("reviews", name, "pass",
                       "Reviews or ratings are present, with outside validation.",
                       evidence=signals)

    if total >= 1:
        missing = []
        if not third_party:
            missing.append("links or mentions of third-party review sites (G2, Capterra, Trustpilot)")
        if not schema:
            missing.append("Review/AggregateRating JSON-LD")
        if not rating:
            missing.append("a visible rating like '4.7/5 from 230 reviews'")
        return _result("reviews", name, "warning",
                       "Some social proof exists, but it is mostly self-reported.",
                       "Add: " + "; ".join(missing) + ". Name each reviewer with company and role. "
                       "AI systems trust third-party validation more than testimonials you wrote yourself.",
                       evidence=signals)

    return _result("reviews", name, "fail",
                   "No reviews, ratings or testimonials detected.",
                   "Add real, attributed customer reviews, an aggregate rating, and links to "
                   "independent review sites.",
                   evidence=signals)


# =====================================================================
# NEW 5: Marketing speak
# =====================================================================

_FLUFF_TERMS = [
    r"revolution(?:ary|ize|ise)", r"cutting[- ]edge", r"best[- ]in[- ]class", r"world[- ]class",
    r"game[- ]chang(?:er|ing)", r"seamless(?:ly)?", r"next[- ]gen(?:eration)?", r"supercharge[ds]?",
    r"turbocharge[ds]?", r"unlock(?:s|ed|ing)?", r"leverag(?:e|es|ed|ing)", r"synerg(?:y|ies)",
    r"empower(?:s|ed|ing)?", r"state[- ]of[- ]the[- ]art", r"innovative", r"robust", r"holistic",
    r"effortless(?:ly)?", r"unparalleled", r"industry[- ]leading", r"powerful", r"ultimate",
    r"blazing[- ]fast", r"one[- ]stop", r"transform(?:s|ing)? your", r"to the next level",
]
_FLUFF = re.compile(r"\b(?:" + "|".join(_FLUFF_TERMS) + r")\b", re.I)


def check_marketing_speak(parsed):
    name = "Plain, Factual Language"
    text = parsed.get("body_text", "")
    total_words = _words(text)

    if total_words < 80:
        return _result("marketing", name, "warning",
                       "Too little text to judge tone.",
                       "Add more factual content (what it does, for whom, how much, limits).")

    matches = [m.group(0).lower() for m in _FLUFF.finditer(text)]
    density = len(matches) / total_words * 100
    counts = {}
    for m in matches:
        counts[m] = counts.get(m, 0) + 1
    top = sorted(counts.items(), key=lambda x: -x[1])[:5]

    examples = [s for s in _sentences(parsed) if _FLUFF.search(s)][:3]
    evidence = {"fluff_per_100_words": round(density, 2), "top_terms": top, "example_sentences": examples}

    if density < 0.5:
        return _result("marketing", name, "pass",
                       "Language is mostly plain and factual.", evidence=evidence)

    fix = ("Replace adjectives with facts: what it does, for whom, numbers, limits. "
           "Example: 'seamless integration' becomes 'integrates with Slack and HubSpot via OAuth'.")
    if density < 1.5:
        return _result("marketing", name, "warning",
                       "Some promotional wording that gives an AI nothing to quote.",
                       fix, evidence=evidence)
    return _result("marketing", name, "fail",
                   "Heavy marketing language. AI systems skip claims they cannot verify.",
                   fix, evidence=evidence)


# =====================================================================
# NEW 6: Sentence clarity (cheap rule-based check; deeper judging comes with the LLM agent)
# =====================================================================

def check_readability(parsed):
    name = "Sentence Clarity"
    sentences = _sentences(parsed)

    if len(sentences) < 5:
        return _result("readability", name, "warning",
                       "Too few full sentences to judge. Pages built from fragments give AI little to quote.",
                       "Add short explanatory sentences under each heading.")

    lengths = [_words(s) for s in sentences]
    avg = sum(lengths) / len(lengths)
    long_share = sum(1 for n in lengths if n > 35) / len(lengths)
    longest = sorted(sentences, key=_words, reverse=True)[:2]
    evidence = {"sentences": len(sentences), "avg_words": round(avg, 1),
                "share_over_35_words": round(long_share, 2), "longest": longest}

    if avg <= 22 and long_share <= 0.10:
        return _result("readability", name, "pass",
                       "Sentences are short enough to be quoted cleanly.", evidence=evidence)

    fix = ("Split long sentences. Aim for one idea per sentence, about 15-20 words, "
           "with the subject named explicitly.")
    if avg > 30 or long_share > 0.25:
        return _result("readability", name, "fail",
                       "Many sentences are too long and dense.", fix, evidence=evidence)
    return _result("readability", name, "warning",
                   "Some sentences are long and hard to extract.", fix, evidence=evidence)