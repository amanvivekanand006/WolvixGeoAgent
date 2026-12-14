# Wolvix GEO Agent

An AI-powered **Generative Engine Optimization (GEO)** platform that
helps businesses understand how their websites appear in AI-powered
search and discovery experiences.

Wolvix GEO Agent analyzes a submitted website, evaluates its GEO and
AI-search readiness, checks visibility for relevant queries, studies
competitors, and brings the findings together into a structured report
with practical recommendations.

> **Live demo:** [View Wolvix GEO Agent](https://geo.wolvixstudio.in/)\

Replace `YOUR_FRONTEND_LIVE_DEMO_URL` with the deployed frontend URL
before publishing. The backend link is the API service, not necessarily
the user-facing web app.

## Features

-   **Website audit:** Reviews website and on-page elements to identify
    issues that may affect discoverability.
-   **AI readiness analysis:** Evaluates whether website content and
    structure are prepared to be understood by AI-powered search
    experiences.
-   **AI visibility checks:** Checks whether a business appears for
    relevant prompts and search queries.
-   **AI-powered evaluation:** Uses an LLM-based judge to assess
    website-related evidence and produce structured findings.
-   **AI answer checks:** Runs checks related to how AI-generated
    answers represent or relate to a business.
-   **Competitor analysis:** Examines competitors identified through
    visibility research and provides comparative insights.
-   **GEO strategy report:** Combines the analysis into a structured
    report with findings and actionable recommendations.

## Specialized agents

The application uses specialized agents coordinated through a LangGraph
workflow.

  -----------------------------------------------------------------------
  Agent                               Responsibility
  ----------------------------------- -----------------------------------
  **Website Audit Agent**             Runs website and on-page audit
                                      checks.

  **AI Readiness Agent**              Evaluates website readiness for
                                      AI-powered discovery.

  **AI Visibility Agent**             Checks visibility for relevant
                                      prompts and queries.

  **AI Judge Agent**                  Uses LLM-based evaluation and
                                      converts the results into
                                      structured checks.

  **AI Answers Agent**                Runs answer-related checks to
                                      assess how AI-generated responses
                                      relate to the business.

  **Competitor Analysis Agent**       Analyzes competitors surfaced
                                      through visibility research.

  **Strategy Agent**                  Synthesizes available evidence into
                                      a structured GEO report and
                                      recommendations.
  -----------------------------------------------------------------------

## How it works

1.  A user submits a website for analysis through the frontend.
2.  The planner selects the specialist capabilities needed for the
    request.
3.  The crawler collects website content using HTTP fetching and
    browser-based rendering when required.
4.  Selected specialist agents run their analysis. The specialist checks
    are coordinated in parallel where the workflow allows.
5.  The supervisor reviews execution results and checks for missing
    specialist outputs.
6.  Competitor analysis runs when selected by the workflow.
7.  The strategy step combines the available evidence into the final GEO
    report.

The workflow is orchestrated with **LangGraph**. The final report is
based on the evidence collected during the run; results can vary
depending on the website, selected checks, and available data.

## Project structure

The repository contains the backend application and the frontend
application.

``` text
WolvixGeoAgent/
├── Backend files and modules
└── frontend/
    └── my-app/
        ├── src/
        ├── public/
        ├── package.json
        └── ...
```

The frontend project is located at **`frontend/my-app`**. This is a
high-level illustration; adjust the tree to match the exact folders and
files in your repository.

## Technology stack

### Backend

-   **Python**
-   **FastAPI** -- API framework
-   **LangGraph** -- agent workflow orchestration
-   **OpenAI** -- LLM-powered planning, evaluation, and report
    generation
-   **MongoDB / PyMongo** -- data storage
-   **Playwright** -- browser-based website rendering and crawling
-   **BeautifulSoup and lxml** -- HTML parsing
-   **HTTPX** -- asynchronous HTTP requests
-   **Pydantic** -- request and data validation

### Frontend

-   **React**
-   **JavaScript**
-   **Vite** -- frontend development and build tooling

Add any additional frontend libraries used by
`frontend/my-app/package.json` to this section.

## Running locally

### 1. Clone the repository

``` bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd WolvixGeoAgent
```

### 2. Set up the backend

Open the backend project directory (the directory containing the backend
`requirements.txt` and application entry point).

Create and activate a virtual environment:

``` bash
python -m venv venv
```

Windows:

``` powershell
venv\Scripts\activate
```

macOS / Linux:

``` bash
source venv/bin/activate
```

Install backend dependencies:

``` bash
pip install -r requirements.txt
```

Install the Playwright Chromium browser:

``` bash
python -m playwright install chromium
```

Create a `.env` file in the backend directory and configure the
environment variables required by your application. For example:

``` env
OPENAI_API_KEY=your_openai_api_key
MONGODB_URI=your_mongodb_connection_string
```

Use the exact variable names expected by your configuration files. Do
not commit `.env` or expose API keys in the repository.

Start the API (run this from the backend directory):

``` bash
uvicorn main:app --reload
```

The API should be available at `http://127.0.0.1:8000`.

Interactive API documentation: `http://127.0.0.1:8000/docs`

### 3. Set up the frontend

Open a second terminal:

``` bash
cd frontend/my-app
npm install
npm run dev
```

Vite will print the local frontend URL in the terminal (commonly
`http://localhost:5173`).

Configure the frontend API base URL to point to your local FastAPI
server. Use the environment-variable name expected by the frontend code.

## Deployment

The backend is deployed on Render:

-   **Backend service:** https://wolvixgeoagent.onrender.com
-   **API documentation:** https://wolvixgeoagent.onrender.com/docs

Add the frontend live URL to the Live Demo section once confirmed.

For production, configure the required environment variables in the
hosting provider, ensure the Playwright Chromium browser is installed
during the build, and set the frontend API base URL to the deployed
backend.

## Configuration and security

-   Keep API keys, database credentials, and other secrets in
    environment variables.
-   Do not commit `.env`, virtual environments, or generated secrets.
-   Restrict CORS to trusted frontend origins in production.
-   Avoid exposing internal error details or credentials in API
    responses and logs.

## Current scope and limitations

GEO and AI-visibility checks depend on the prompts, sources, website
accessibility, and data available at analysis time. A report is an
analysis aid, not a guarantee that a business will appear in a
particular AI answer or receive more customers or rankings.

## Future improvements

Potential areas for further development include:

-   More AI search platforms and query coverage.
-   Historical visibility tracking and report comparisons.
-   Scheduled recurring website analysis.
-   Expanded competitor benchmarking.
-   More detailed dashboards and export options.

## Contributing

Contributions, suggestions, and feedback are welcome. If you find an
issue or have an idea to improve Wolvix GEO Agent, please open an issue
or submit a pull request.

## Author

**Wolvix GEO Agent**\
Built to help businesses understand and improve their visibility in the
evolving world of AI-powered search.
