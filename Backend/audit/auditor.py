from audit.ai_checks import (
    check_ai_crawler_access, check_bot_probe, check_indexing_directives,
    check_js_rendering, check_sitemap, check_llms_txt,
)
from audit.checks import (
    check_title, check_meta_description, check_h1, check_canonical,
    check_json_ld, check_content, check_definition, check_faq,
    check_pricing, check_reviews, check_marketing_speak, check_readability,
)
from audit.scoring import score_audit


def run_onpage_audit(parsed):
    """Checks that need only the parsed page."""
    return [
        check_title(parsed),
        check_meta_description(parsed),
        check_h1(parsed),
        check_canonical(parsed),
        check_json_ld(parsed),
        check_content(parsed),
        check_definition(parsed),
        check_faq(parsed),
        check_pricing(parsed),
        check_reviews(parsed),
        check_marketing_speak(parsed),
        check_readability(parsed),
    ]


def run_ai_readiness(parsed, site, rendering, page_url):
    """Checks about whether AI crawlers can reach and read the page."""
    return [
        check_ai_crawler_access(site, page_url),
        check_bot_probe(site),
        check_indexing_directives(parsed, site),
        check_js_rendering(rendering, parsed),
        check_sitemap(site),
        check_llms_txt(site),
    ]


def run_audit(parsed, site=None, rendering=None, page_url=None, extra_checks=None):
    """
    Returns the list of checks. With only `parsed` it behaves exactly as before.
    Pass site/rendering/page_url to include the AI-readiness checks too.
    """
    checks = run_onpage_audit(parsed)
    if site is not None or rendering is not None:
        checks += run_ai_readiness(parsed, site, rendering, page_url or "/")
    if extra_checks:                      # e.g. results of the AI judge
        checks += extra_checks
    return checks


def run_full_audit(parsed, site=None, rendering=None, page_url=None, extra_checks=None):
    """Checks + overall score + top fixes. Use this for the product UI."""
    checks = run_audit(parsed, site, rendering, page_url, extra_checks)
    return {"summary": score_audit(checks), "checks": checks}