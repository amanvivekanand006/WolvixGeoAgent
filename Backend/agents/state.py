from operator import add, or_
from typing import Annotated, Any, TypedDict


class GEOState(TypedDict, total=False):
    # User input
    url: str
    prompts: list[str]
    goal: str
    country: str
    brand_names: list[str]
    ai_answer_runs: int
    competitor_prompts: int
    max_competitors: int

    # Planner output
    selected_agents: list[str]
    planning_reason: str

    # Shared crawl context (created once and reused)
    page_result: dict[str, Any]
    site_data: dict[str, Any]

    # Parallel specialist outputs. Each specialist writes a unique key.
    agent_results: Annotated[dict[str, Any], or_]
    execution_log: Annotated[list[dict[str, Any]], add]

    # Supervisor and final output
    supervisor_review: dict[str, Any]
    final_report: dict[str, Any]
