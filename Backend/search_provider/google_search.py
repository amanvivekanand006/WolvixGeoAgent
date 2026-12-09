import os
from urllib.parse import urlparse

import httpx

import config



SERPAPI_URL = "https://serpapi.com/search.json"


def normalize_domain(url: str) -> str:
    """Extract and normalize a website's hostname."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    hostname = urlparse(url).hostname

    if not hostname:
        raise ValueError("Invalid website URL.")

    hostname = hostname.lower().rstrip(".")

    if hostname.startswith("www."):
        hostname = hostname[4:]

    return hostname


def domain_matches(target_domain: str, result_url: str) -> bool:
    """Check whether a result belongs to the target domain."""
    try:
        result_domain = normalize_domain(result_url)
    except ValueError:
        return False

    return (
        result_domain == target_domain
        or result_domain.endswith("." + target_domain)
    )


async def check_google_visibility(
    website_url: str,
    search_query: str,
):
    check_api_key = config.SERPAPI_KEY

    if not check_api_key:
        raise RuntimeError(
            "SERPAPI_KEY is missing from environment variables."
        )

    target_domain = normalize_domain(website_url)

    params = {
        "engine": "google",
        "q": search_query,
        "api_key": check_api_key,
        "num": 10,
        "hl": "en",
        "gl": "in",
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            SERPAPI_URL,
            params=params,
        )
        response.raise_for_status()
        data = response.json()

    if data.get("error"):
        raise RuntimeError(data["error"])

    organic_results = data.get("organic_results", [])[:10]

    results = []
    matched_result = None

    for index, result in enumerate(organic_results, start=1):
        item = {
            "position": result.get("position", index),
            "title": result.get("title"),
            "url": result.get("link"),
            "snippet": result.get("snippet"),
        }

        results.append(item)

        result_url = result.get("link", "")

        if (
            matched_result is None
            and result_url
            and domain_matches(target_domain, result_url)
        ):
            matched_result = item

    return {
        "website": website_url,
        "search_query": search_query,
        "target_domain": target_domain,
        "found_in_top_10": matched_result is not None,
        "position": (
            matched_result["position"]
            if matched_result
            else None
        ),
        "matched_result": matched_result,
        "results_checked": len(results),
        "organic_results": results,
    }