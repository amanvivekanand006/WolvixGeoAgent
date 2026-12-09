from . fetch import fetch_page
from . browser_fetcher import fetch_rendered_page
from . parser import parse_page


MIN_TEXT_LENGTH = 200


async def smart_fetch(url: str):
    """
    Fetch website using HTTP first.

    If the initial HTML contains very little visible
    text, fall back to browser rendering.
    """

    # --------------------------------
    # STEP 1: NORMAL HTTP REQUEST
    # --------------------------------

    initial_page = await fetch_page(url)

    initial_parsed = parse_page(
        initial_page["html"]
    )

    initial_text_length = initial_parsed[
        "body_text_length"
    ]


    # --------------------------------
    # STEP 2: CHECK CONTENT
    # --------------------------------
    
    print("[SMART FETCH] Initial text length:", initial_text_length)

    needs_browser = (
        200 <= initial_page["status_code"] < 300
        and initial_text_length < MIN_TEXT_LENGTH
    )

    print("[SMART FETCH] Needs browser:", needs_browser)
    # --------------------------------
    # NORMAL HTML WEBSITE
    # --------------------------------

    if not needs_browser:

        return {
            "page": initial_page,
            "parsed": initial_parsed,
            "rendering": {
                "used_browser": False,
                "initial_text_length":
                    initial_text_length,
                "rendered_text_length":
                    initial_text_length,
            }
        }


    # --------------------------------
    # STEP 3: JAVASCRIPT FALLBACK
    # --------------------------------

    rendered_page = await fetch_rendered_page(
        url
    )

    rendered_parsed = parse_page(
        rendered_page["html"]
    )


    return {
        "page": rendered_page,
        "parsed": rendered_parsed,
        "rendering": {
            "used_browser": True,
            "initial_text_length":
                initial_text_length,
            "rendered_text_length":
                rendered_parsed[
                    "body_text_length"
                ],
        }
    }