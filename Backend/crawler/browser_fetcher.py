from playwright.async_api import async_playwright
import asyncio

async def fetch_rendered_page(url: str):
    """
    Fetch a page using a real browser.

    This is used as a fallback for JavaScript-heavy
    websites such as React applications.
    """
    loop = asyncio.get_running_loop()

    print("[PLAYWRIGHT] Event loop:", type(loop).__name__)
    print(
        "[PLAYWRIGHT] Event loop policy:",
        type(asyncio.get_event_loop_policy()).__name__
    )

    async with async_playwright() as p:

        browser = await p.chromium.launch(
            headless=True
        )

        page = await browser.new_page()

        try:
            response = await page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=30000,
            )

            # Give client-side frameworks such as React
            # a short opportunity to render.
            try:
                await page.wait_for_load_state(
                    "networkidle",
                    timeout=5000,
                )
            except Exception:
                # Some websites continuously make requests,
                # so networkidle may never occur.
                pass

            html = await page.content()

            status_code = (
                response.status
                if response
                else None
            )

            return {
                "url": page.url,
                "status_code": status_code,
                "html": html,
                "rendered": True,
            }

        finally:
            await browser.close()