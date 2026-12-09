import os

import config
from langchain_openai import ChatOpenAI


def get_agent_llm() -> ChatOpenAI:
    """Create the OpenAI chat model used for planning and final synthesis.

    Set OPENAI_AGENT_MODEL in .env to a model enabled for your API key.
    This is deliberately separate from JUDGE_MODEL and ANSWER_MODEL.
    """
    if not config.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is missing. Add it to your Backend/.env file.")

    model_name = os.getenv("OPENAI_AGENT_MODEL", "gpt-4.1-mini")
    return ChatOpenAI(
        model=model_name,
        api_key=config.OPENAI_API_KEY,
        temperature=0,
        timeout=90,
        max_retries=2,
    )
