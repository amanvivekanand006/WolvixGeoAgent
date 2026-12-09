from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, StringConstraints
from typing import Annotated

Prompt = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
AgentName = Literal["audit", "readiness", "visibility", "judge", "answers", "competitors"]


class GEOAgentRequest(BaseModel):
    url: HttpUrl
    prompts: list[Prompt] = Field(min_length=1, max_length=5)
    goal: str = Field(
        default="Run a comprehensive GEO analysis and recommend the highest-impact improvements.",
        min_length=5,
        max_length=1000,
    )
    country: str = Field(default="US", pattern=r"^[A-Za-z]{2}$")
    brand_names: list[str] = Field(default_factory=list, max_length=5)
    ai_answer_runs: int = Field(default=1, ge=1, le=3)
    competitor_prompts: int = Field(default=1, ge=0, le=3)
    max_competitors: int = Field(default=3, ge=1, le=5)



class GEOPlan(BaseModel):
    selected_agents: list[AgentName] = Field(min_length=1)
    reason: str = Field(description="Brief explanation for the selected capabilities")


class GEORecommendation(BaseModel):
    title: str
    priority: Literal["critical", "high", "medium", "low"]
    why_it_matters: str
    evidence: list[str] = Field(default_factory=list)
    suggested_action: str


class GEOReport(BaseModel):
    overall_assessment: str
    strengths: list[str] = Field(default_factory=list)
    critical_issues: list[str] = Field(default_factory=list)
    recommendations: list[GEORecommendation] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
