# GEO Auditor API

Tells a website owner why their site may not appear in AI-generated answers, and what to fix.

## Setup
```
python -m venv env
env\Scripts\activate            # Windows   (Linux/Mac: source env/bin/activate)
pip install -r requirements.txt
playwright install chromium     # browser used for JavaScript-heavy sites
copy .env.example .env          # then fill in the keys
uvicorn main:app --port 8000    # on Windows, avoid --reload: it can break Playwright
```
Interactive docs: http://localhost:8000/docs

## Endpoints
| Route | What it does |
|---|---|
| `POST /api/reports` | **Main entry.** Starts the full analysis in the background, returns `job_id` (HTTP 202) |
| `GET /api/reports/{job_id}` | Progress by stage, then the finished report |
| `POST /api/analyze` | Quick synchronous audit: page checks, AI-crawler access, Google rank, AI review |
| `POST /api/ai-answers` | Asks an AI with web search your prompts (several samples each): does it cite, read or mention you, and who does it cite instead |
| `POST /api/competitors` | Who outranks you for a prompt and what their pages have that yours lack |
| `POST /api/audit` | Crawl and parse one page |
| `POST /api/ai-readiness` | robots.txt, firewall probe, JavaScript dependence, sitemap |
| `POST /api/ai-judge` | LLM review: is the page clear to an AI, does it answer your prompts |
| `POST /api/visibility` | Is the domain in Google's top 10 for a prompt |
| `GET /api/analyses/{id}` | A saved `/api/analyze` result |

## The report (`POST /api/reports`)
Body: `{"url": "...", "prompts": ["..."], "ai_judge": true, "competitor_prompts": 1, "llm_summary": true,
"ai_answers": 2, "ai_answer_runs": 2, "country": "US", "brand_names": []}`

Stages run in a fixed order: load page, then (robots.txt + sitemap, Google, AI review, AI answers) in parallel, then scoring,
competitors for the first N prompts, and the report. Only a page that cannot be loaded stops the report; any other
failure becomes an entry in `meta.warnings`. The report contains `headline`, `summary`, `action_plan`, ranked
`causes` (each with why it matters, the finding and a fix) and `details` for every agent.

## The AI answer check
For each prompt (the first `ai_answers` of them) an OpenAI model with web search answers the prompt exactly as a user
would type it, `ai_answer_runs` times. For each sample the report records whether your site was **cited**, only
**read** (retrieved but not cited), only **mentioned** by name, or **absent**, plus who was cited instead and which
searches the AI ran. The difference matters: "never retrieved" is a ranking/access problem, "read but not cited" is a
content problem. Limits: it is one vendor's model, answers vary between runs (so results are rates), and results
depend on `country`. Cost is about $0.01 per search plus tokens: see `meta.usage` in the report.

## Tests
No network or API keys needed:
```
python test_robots.py && python test_ai.py && python test_judge.py && python test_competitor.py
python test_competitor_api.py && python test_report.py && python test_pipeline.py
python test_jobs.py && python test_reports_api.py && python test_answers.py
```

## Before real users
- Rotate any key that has ever been shared or committed.
- Jobs are kept in memory: run ONE server process, or move them to a queue (Redis) first.
- There is no authentication or per-user rate limiting yet. Anyone who can reach the API can spend your
  OpenAI and SerpAPI credit.