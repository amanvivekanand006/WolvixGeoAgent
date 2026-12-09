import httpx


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,"
        "application/xml;q=0.9,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


async def fetch_page(url: str):
    async with httpx.AsyncClient(
        timeout=10.0,
        follow_redirects=True,
        headers=DEFAULT_HEADERS,
    ) as client:

        response = await client.get(url)

        # response.raise_for_status()

        return {
            "url": str(response.url),
            "status_code": response.status_code,
            "html": response.text,
            "content_type": response.headers.get("content-type", "" ),
        }