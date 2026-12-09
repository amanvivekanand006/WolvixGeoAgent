import asyncio
from playwright.async_api import async_playwright


async def main():
    print("Starting Playwright...")

    async with async_playwright() as p:
        print("Playwright started")

        browser = await p.chromium.launch(
            headless=True
        )

        print("Chromium launched")

        page = await browser.new_page()

        response = await page.goto(
            "https://www.wolvixstudio.in/",
            wait_until="domcontentloaded",
            timeout=30000,
        )

        print("Page loaded")
        print("Status:", response.status if response else None)
        print("Title:", await page.title())

        html = await page.content()

        print("HTML length:", len(html))

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())