from bs4 import BeautifulSoup
import json

# Tags whose text is never visible content
NOISE_TAGS = ["script", "style", "noscript", "svg", "template", "iframe"]

HEADING_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6"]

# Block-level tags we treat as "a unit of text"
TEXT_BLOCK_TAGS = ["p", "li", "blockquote", "dt", "dd", "td", "th", "summary", "figcaption"]

MAX_LINKS = 300


def _clean(text: str) -> str:
    return " ".join(text.split())


def _collect_schema_types(node, found: set):
    """Walk JSON-LD (including @graph) and collect every @type."""
    if isinstance(node, dict):
        t = node.get("@type")
        if isinstance(t, str):
            found.add(t)
        elif isinstance(t, list):
            found.update(x for x in t if isinstance(x, str))
        for value in node.values():
            _collect_schema_types(value, found)
    elif isinstance(node, list):
        for item in node:
            _collect_schema_types(item, found)


def _build_sections(body):
    """
    Walk the page in document order and group text under the
    heading it belongs to.

    Result: [{"heading": "Pricing", "level": 2, "content": ["Free plan ...", ...]}]

    Text before the first heading goes in a section with heading=None.
    This is what lets checks answer "does the FAQ section actually
    contain answers?" instead of only "does the word FAQ exist?".
    """
    selector = HEADING_TAGS + TEXT_BLOCK_TAGS
    sections = [{"heading": None, "level": 0, "content": []}]

    for el in body.find_all(selector):
        # Skip containers: only keep the innermost block so text is not duplicated
        # (e.g. <li><p>text</p></li> -> keep the <p>, skip the <li>)
        if el.name not in HEADING_TAGS and el.find(TEXT_BLOCK_TAGS + HEADING_TAGS):
            continue

        text = _clean(el.get_text(" ", strip=True))
        if not text:
            continue

        if el.name in HEADING_TAGS:
            sections.append({
                "heading": text,
                "level": int(el.name[1]),
                "content": [],
            })
        else:
            sections[-1]["content"].append(text)

    # drop the empty leading section
    if not sections[0]["content"]:
        sections = sections[1:]

    return sections


def parse_page(html: str):
    """
    Parse raw HTML and extract everything the GEO audit checks need.

    Backward compatible: all original keys are still returned.
    """

    soup = BeautifulSoup(html, "lxml")

    # ---------------------------------
    # 1. JSON-LD must be read BEFORE we strip <script> tags
    # ---------------------------------
    json_ld = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            json_ld.append(json.loads(script.string or script.get_text()))
        except (json.JSONDecodeError, TypeError):
            continue

    schema_types = set()
    _collect_schema_types(json_ld, schema_types)

    # ---------------------------------
    # 2. TITLE / META
    # ---------------------------------
    title = soup.title.get_text(strip=True) if soup.title else None

    meta_description = None
    description_tag = soup.find("meta", attrs={"name": "description"})
    if description_tag:
        meta_description = description_tag.get("content")

    canonical = None
    canonical_tag = soup.find("link", attrs={"rel": "canonical"})
    if canonical_tag:
        canonical = canonical_tag.get("href")

    # Selected meta tags useful for GEO (robots, OG, freshness)
    wanted_meta = {
        "robots", "og:title", "og:description", "og:type", "og:site_name",
        "article:published_time", "article:modified_time", "og:updated_time",
    }
    meta = {}
    for tag in soup.find_all("meta"):
        key = tag.get("name") or tag.get("property")
        if key and key.lower() in wanted_meta and tag.get("content"):
            meta[key.lower()] = tag.get("content")

    lang = soup.html.get("lang") if soup.html else None

    # ---------------------------------
    # 3. LINKS (collected before noise removal; <a> is not noise)
    # ---------------------------------
    links = []
    for a in soup.find_all("a", href=True):
        links.append({
            "href": a["href"],
            "text": _clean(a.get_text(" ", strip=True))[:100],
        })
        if len(links) >= MAX_LINKS:
            break

    # ---------------------------------
    # 4. <details>/<summary> FAQ pairs (common accordion pattern)
    # ---------------------------------
    details_faq = []
    for d in soup.find_all("details"):
        summary = d.find("summary")
        if not summary:
            continue
        question = _clean(summary.get_text(" ", strip=True))
        summary.extract()
        answer = _clean(d.get_text(" ", strip=True))
        if question:
            details_faq.append({"question": question, "answer": answer})

    # ---------------------------------
    # 5. REMOVE NOISE, then extract visible content
    # ---------------------------------
    for tag in soup(NOISE_TAGS):
        tag.decompose()

    body = soup.body or soup

    headings = [
        {"level": int(h.name[1]), "text": _clean(h.get_text(" ", strip=True))}
        for h in body.find_all(HEADING_TAGS)
        if _clean(h.get_text(" ", strip=True))
    ]

    h1 = [h["text"] for h in headings if h["level"] == 1]
    h2 = [h["text"] for h in headings if h["level"] == 2]

    sections = _build_sections(body)

    body_text = _clean(body.get_text(" ", strip=True))

    return {
        # --- original keys (unchanged names) ---
        "title": title,
        "meta_description": meta_description,
        "h1": h1,
        "h2": h2,
        "canonical": canonical,
        "json_ld": json_ld,
        "body_text": body_text,
        "body_text_length": len(body_text),

        # --- new keys ---
        "lang": lang,
        "meta": meta,
        "schema_types": sorted(schema_types),
        "headings": headings,          # all h1-h6 in order
        "sections": sections,          # text grouped under each heading
        "details_faq": details_faq,    # <details><summary> Q&A pairs
        "links": links,
    }