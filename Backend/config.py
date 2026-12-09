import os
from dotenv import load_dotenv

load_dotenv()

# Mongo: accepts the new name or your existing lowercase `mongo_db` variable
MONGO_URI = os.getenv("MONGO_URI") or os.getenv("mongo_db")
DB_NAME = os.getenv("DB_NAME", "Geo_DB")

# Search provider (SerpAPI). Put this in .env, never in code.
SERPAPI_KEY = os.getenv("SERPAPI_KEY")

# Frontend origins allowed to call this API (comma separated)
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173,https://wolvix-geo-agent.vercel.app").split(",")
    if o.strip()
]

# Set ALLOW_PRIVATE_URLS=true in .env ONLY on your dev machine to audit localhost sites
ALLOW_PRIVATE_URLS = os.getenv("ALLOW_PRIVATE_URLS", "false").lower() == "true"

# --- AI judge (OpenAI API) ---
# Needs API credit on platform.openai.com (a ChatGPT subscription is billed separately).
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
# gpt-6-luna = cheapest, gpt-6.1-terra = balanced (default), gpt-6.2-sol = strongest of the three
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "gpt-6.1-terra")
JUDGE_EFFORT = os.getenv("JUDGE_EFFORT", "low")          # low | medium | high  ("none" is rejected by Sol)
JUDGE_MAX_PAGE_CHARS = int(os.getenv("JUDGE_MAX_PAGE_CHARS", "14000"))

# --- background report jobs ---
MAX_CONCURRENT_JOBS = int(os.getenv("MAX_CONCURRENT_JOBS", "2"))     # analyses running at once
MAX_QUEUED_JOBS = int(os.getenv("MAX_QUEUED_JOBS", "20"))            # waiting analyses before returning 429
JOB_TIMEOUT_SECONDS = int(os.getenv("JOB_TIMEOUT_SECONDS", "300"))
JOB_TTL_SECONDS = int(os.getenv("JOB_TTL_SECONDS", "3600"))          # finished jobs stay in memory this long

# --- AI answer check (OpenAI web search) ---
# The model that answers your prompts WITH web search. It is a proxy for "an AI search product", not ChatGPT itself.
# gpt-6.1-terra is cheap; gpt-6.2-sol / gpt-6.2-astra behave more like a flagship assistant but cost more.
ANSWER_MODEL = os.getenv("ANSWER_MODEL", "gpt-6.1-terra")
ANSWER_EFFORT = os.getenv("ANSWER_EFFORT", "low")                    # low | medium | high
ANSWER_CONTEXT_SIZE = os.getenv("ANSWER_CONTEXT_SIZE", "medium")     # web search context: low | medium | high
ANSWER_CONCURRENCY = int(os.getenv("ANSWER_CONCURRENCY", "4"))       # simultaneous web-search calls
SEARCH_CALL_USD = float(os.getenv("SEARCH_CALL_USD", "0.01"))        # $10 per 1,000 search calls (OpenAI pricing)