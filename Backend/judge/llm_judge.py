import asyncio
import logging
import re
from typing import Literal

import openai
from pydantic import BaseModel, Field, ValidationError

import config
from audit.checks import _result
from judge.prompts import PAGE_SYSTEM, PROMPTS_SYSTEM, render_page

log = logging.getLogger("geo.judge")

MIN_PAGE_CHARS = 200
# Ceiling only: you pay for tokens actually produced. Reasoning tokens count against it, and if it is
# hit the request is billed but returns nothing usable, so keep it generous (OpenAI suggests >= 25k).
MAX_OUTPUT_TOKENS = 25_000

# $ per million tokens (input, output), from OpenAI's model catalog, Nov 2026.
PRICES = {
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6.1-terra": (1.00, 5.00),
    "gpt-6.2-sol": (2.00, 10.00),
    "gpt-6.2-astra": (8.00, 40.00),
}


def estimate_cost(model: str, tokens_in: int, tokens_out: int):
    """Estimated USD for one call, or None for a model whose price we do not know."""
    if model not in PRICES:
        return None
    pin, pout = PRICES[model]
    return round(tokens_in / 1e6 * pin + tokens_out / 1e6 * pout, 4)


# =====================================================================
# Output schemas (the API constrains the model's reply to these)
# =====================================================================

Problem = Literal["vague", "jargon", "marketing", "missing_subject", "too_long", "ambiguous_reference"]


class UnclearSentence(BaseModel):
    sentence: str = Field(description="Copied exactly from the page")
    problem: Problem
    rewrite: str


class PageJudgement(BaseModel):
    clarity_score: int = Field(description="0-100 per the rubric")
    what_it_is: str
    key_facts: list[str]
    unclear_sentences: list[UnclearSentence]
    faq_quality: Literal["none", "weak", "good"]
    faq_notes: str
    summary: str


class PromptResult(BaseModel):
    prompt: str
    answers_prompt: Literal["yes", "partial", "no"]
    answer_from_page: str
    evidence_quote: str = Field(description="Copied exactly from the page, or empty")
    missing_facts: list[str]
    recommended_addition: str


class PromptJudgement(BaseModel):
    results: list[PromptResult]


# =====================================================================
# OpenAI client + one structured call
# =====================================================================

class JudgeNotConfigured(Exception):
    pass


class JudgeRefused(Exception):
    pass


class JudgeIncomplete(Exception):
    pass


_client = None


def get_client():
    global _client
    if _client is None:
        if not config.OPENAI_API_KEY:
            raise JudgeNotConfigured("OPENAI_API_KEY is not set.")
        _client = openai.AsyncOpenAI(api_key=config.OPENAI_API_KEY, timeout=90.0, max_retries=2)
    return _client


async def _structured_call(system: str, user: str, schema):
    """
    One schema-constrained call through the Responses API. Returns (parsed_output, usage).

    Facts this relies on (OpenAI docs, Nov 2026):
      - structured output: responses.parse(text_format=PydanticModel) -> strict JSON schema
      - reasoning.effort "low" is accepted by every GPT-6 model ("none" is rejected by Sol)
      - reasoning tokens count toward max_output_tokens
      - store=False so the audited page is not retained in your OpenAI account
    """
    client = get_client()
    base = dict(
        model=config.JUDGE_MODEL,
        instructions=system,
        input=user,
        text_format=schema,
        store=False,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )
    try:
        try:
            response = await client.responses.parse(**base, reasoning={"effort": config.JUDGE_EFFORT})
        except openai.BadRequestError as exc:
            # e.g. an effort value this model does not accept: retry once with the model's defaults
            log.warning("Reasoning setting rejected (%s); retrying with defaults", getattr(exc, "message", exc))
            response = await client.responses.parse(**base)
    except ValidationError as exc:
        # parse() raises this when the output was cut off mid-JSON
        raise JudgeIncomplete() from exc

    for item in response.output or []:
        for part in getattr(item, "content", None) or []:
            if getattr(part, "type", None) == "refusal":
                raise JudgeRefused()
    if response.status == "incomplete":
        raise JudgeIncomplete()
    if response.output_parsed is None:
        raise ValueError("Model returned no parseable output")

    usage = response.usage
    details = getattr(usage, "output_tokens_details", None)
    return response.output_parsed, {
        "input": getattr(usage, "input_tokens", 0) or 0,
        "output": getattr(usage, "output_tokens", 0) or 0,
        "reasoning": getattr(details, "reasoning_tokens", 0) or 0,
    }


# =====================================================================
# Verification: never trust a quote the model cannot show on the page
# =====================================================================

_CHAR_MAP = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "\u00a0": " "})


def _norm(text: str) -> str:
    return " ".join(text.translate(_CHAR_MAP).split()).casefold()


def _quote_in_page(quote: str, page_norm: str) -> bool:
    """True if the quote appears on the page. 'A ... B' style quotes need every part to appear."""
    parts = [p.strip(" .\"'") for p in re.split(r"\.\.\.|…", _norm(quote))]
    parts = [p for p in parts if len(p) >= 8]
    return bool(parts) and all(p in page_norm for p in parts)


def _clean_page(result: PageJudgement, page_norm: str) -> dict:
    verified, dropped = [], 0
    for item in result.unclear_sentences:
        if _quote_in_page(item.sentence, page_norm):
            verified.append(item.model_dump())
        else:
            dropped += 1
    return {
        "clarity_score": max(0, min(100, result.clarity_score)),
        "what_it_is": result.what_it_is.strip(),
        "key_facts": [f.strip()[:200] for f in result.key_facts if f.strip()][:6],
        "unclear_sentences": verified[:6],
        "unverified_sentences_dropped": dropped,
        "faq_quality": result.faq_quality,
        "faq_notes": result.faq_notes.strip(),
        "summary": result.summary.strip(),
    }


def _clean_prompts(result: PromptJudgement, prompts: list, page_norm: str) -> list:
    returned = result.results
    if len(returned) == len(prompts):
        pairs = list(zip(prompts, returned))
    else:  # fall back to matching by text
        by_text = {_norm(r.prompt): r for r in returned}
        pairs = [(p, by_text.get(_norm(p))) for p in prompts]

    cleaned = []
    for prompt, r in pairs:
        if r is None:
            cleaned.append({"prompt": prompt, "answers_prompt": None,
                            "error": "The judge returned no result for this prompt."})
            continue

        verdict, quote, verified, note = r.answers_prompt, r.evidence_quote.strip(), False, None
        if quote:
            verified = _quote_in_page(quote, page_norm)
            if not verified:
                quote = ""
                note = "The judge's supporting quote was not found on the page, so it was discarded."
        # a "yes" must be backed by text the page really contains
        if verdict == "yes" and not verified:
            verdict = "partial"
            note = note or "Downgraded from yes: no verifiable supporting sentence."

        cleaned.append({
            "prompt": prompt,
            "answers_prompt": verdict,
            "answer_from_page": r.answer_from_page.strip(),
            "evidence_quote": quote,
            "evidence_verified": verified,
            "missing_facts": [m.strip() for m in r.missing_facts if m.strip()][:5],
            "recommended_addition": r.recommended_addition.strip(),
            "note": note,
        })
    return cleaned


# =====================================================================
# Public entry point
# =====================================================================

def _describe(exc: Exception) -> str:
    """Safe, user-facing message. Details go to the server log only."""
    if isinstance(exc, JudgeNotConfigured):
        return str(exc)
    if isinstance(exc, JudgeRefused):
        return "The AI judge declined to evaluate this page."
    if isinstance(exc, JudgeIncomplete):
        return "The AI judge's answer was cut off before it finished. Try again."
    if isinstance(exc, openai.AuthenticationError):
        return "OPENAI_API_KEY was rejected by the API."
    if isinstance(exc, openai.PermissionDeniedError):
        return f"This OpenAI account is not allowed to use the model '{config.JUDGE_MODEL}'."
    if isinstance(exc, openai.NotFoundError):
        return f"The model '{config.JUDGE_MODEL}' was not found for this API key. Check JUDGE_MODEL."
    if isinstance(exc, openai.RateLimitError):
        # OpenAI uses HTTP 429 both for "too fast" and for "out of credit"
        if getattr(exc, "code", None) == "insufficient_quota":
            return "OpenAI reports no remaining API credit for this key. Check billing on platform.openai.com."
        return "The AI judge is rate limited right now. Try again shortly."
    if isinstance(exc, (openai.APITimeoutError, openai.APIConnectionError)):
        return "Could not reach the AI judge in time."
    log.error("AI judge call failed", exc_info=exc)
    return "The AI judge failed to produce a result."


async def run_judge(parsed: dict, page_url: str, prompts: list, include_page: bool = True) -> dict:
    """
    Never raises. Returns:
      {ok, errors, not_configured, model, page, prompts, usage}
    `page` or `prompts` is None if that half failed or was skipped; ok is True if at least one half worked.
    include_page=False skips the clarity call (used for competitor pages, to halve the cost).
    """
    out = {"ok": False, "errors": [], "not_configured": False, "model": config.JUDGE_MODEL,
           "page": None, "prompts": None, "usage": None}

    text, truncated = render_page(parsed, page_url, config.JUDGE_MAX_PAGE_CHARS)
    if len(parsed.get("body_text", "")) < MIN_PAGE_CHARS:
        out["errors"].append("The page has too little text for the AI judge to evaluate.")
        return out

    page_norm = _norm(text)
    page_user = f"<page>\n{text}\n</page>\n\nEvaluate this page."
    prompts_user = (f"<page>\n{text}\n</page>\n\n<prompts>\n" +
                    "\n".join(f"{i}. {p}" for i, p in enumerate(prompts, 1)) + "\n</prompts>")

    tasks, tags = [], []
    if include_page:
        tasks.append(_structured_call(PAGE_SYSTEM, page_user, PageJudgement))
        tags.append("page")
    if prompts:
        tasks.append(_structured_call(PROMPTS_SYSTEM, prompts_user, PromptJudgement))
        tags.append("prompts")
    results = await asyncio.gather(*tasks, return_exceptions=True)

    tokens_in = tokens_out = tokens_reasoning = 0
    for tag, res in zip(tags, results):
        if isinstance(res, Exception):
            out["errors"].append(_describe(res))
            out["not_configured"] |= isinstance(res, JudgeNotConfigured)
            continue
        parsed_out, usage = res
        tokens_in += usage["input"]
        tokens_out += usage["output"]
        tokens_reasoning += usage["reasoning"]
        if tag == "page":
            out["page"] = _clean_page(parsed_out, page_norm)
            out["page"]["page_truncated"] = truncated
        else:
            out["prompts"] = _clean_prompts(parsed_out, prompts, page_norm)

    out["errors"] = list(dict.fromkeys(out["errors"]))  # de-duplicate
    out["ok"] = out["page"] is not None or out["prompts"] is not None
    cost = None
    if config.JUDGE_MODEL in PRICES:
        pin, pout = PRICES[config.JUDGE_MODEL]
        cost = round(tokens_in / 1e6 * pin + tokens_out / 1e6 * pout, 4)
    out["usage"] = {"input_tokens": tokens_in, "output_tokens": tokens_out,
                    "reasoning_tokens": tokens_reasoning, "estimated_cost_usd": cost}
    return out


# =====================================================================
# Convert judge output into the same check format as everything else
# =====================================================================

def judge_to_checks(judge) -> list:
    if judge is None:       # judge turned off for this request
        return []

    checks = []
    page = judge.get("page")
    if page:
        score = page["clarity_score"]
        status = "pass" if score >= 75 else "warning" if score >= 50 else "fail"
        flagged = len(page["unclear_sentences"])
        rec = None
        if status != "pass":
            rec = ("Rewrite the flagged sentences so each names its subject and states a concrete fact "
                   "(what, for whom, how much, limits). Suggested rewrites are in the evidence.")
        checks.append(_result(
            "llm_clarity", "Clarity for AI (AI judge)", status,
            f"Clarity score {score}/100. {page['summary']}", rec,
            evidence={k: page[k] for k in ("clarity_score", "what_it_is", "key_facts", "unclear_sentences",
                                           "faq_quality", "faq_notes", "page_truncated")}))
        if flagged == 0 and status != "pass":
            checks[-1]["evidence"]["note"] = "No individual sentence could be verified, so none are listed."

    results = judge.get("prompts")
    if results:
        weight_each = round(20 / len(results), 2)   # all prompts together carry the same weight
        for i, r in enumerate(results, 1):
            name = f'Answers the prompt: "{r["prompt"][:70]}"'
            if r["answers_prompt"] is None:
                c = _result(f"prompt_answer_{i}", name, "info", r["error"])
            else:
                status = {"yes": "pass", "partial": "warning", "no": "fail"}[r["answers_prompt"]]
                msg = {"yes": "The page directly answers this prompt.",
                       "partial": "The page only partly answers this prompt.",
                       "no": "The page does not answer this prompt."}[r["answers_prompt"]]
                rec = None
                if status != "pass":
                    parts = []
                    if r["missing_facts"]:
                        parts.append("State on the page: " + "; ".join(r["missing_facts"]) + ".")
                    if r["recommended_addition"]:
                        parts.append("Suggested text to add: " + r["recommended_addition"])
                    rec = " ".join(parts) or "Add a section that answers this directly."
                c = _result(f"prompt_answer_{i}", name, status, msg, rec,
                            evidence={k: r[k] for k in ("answer_from_page", "evidence_quote", "evidence_verified",
                                                        "missing_facts", "recommended_addition", "note")})
                c["weight"] = weight_each
            checks.append(c)

    if judge["errors"]:
        checks.append(_result("ai_judge", "AI judge", "info", " ".join(judge["errors"])))
    return checks