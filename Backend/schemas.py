from typing import Annotated, Literal

from pydantic import BaseModel, Field, HttpUrl, StringConstraints, field_validator

Prompt = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class AuditRequest(BaseModel):
    url: HttpUrl


class VisibilityRequest(BaseModel):
    url: HttpUrl
    prompt: Prompt

    model_config = {"json_schema_extra": {"examples": [
        {"url": "https://example.com", "prompt": "best free crm for small teams"}
    ]}}


class UrlAndPrompts(BaseModel):
    url: HttpUrl
    prompts: list[Prompt] = Field(min_length=1, max_length=5)

    @field_validator("prompts")
    @classmethod
    def drop_duplicates(cls, value):
        seen, unique = set(), []
        for p in value:
            if p.lower() not in seen:
                seen.add(p.lower())
                unique.append(p)
        return unique


BrandName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]


class AnswerOptions(BaseModel):
    """Shared by every request that asks an AI search system your prompts."""
    country: str = Field(default="US", pattern=r"^[A-Za-z]{2}$")   # AI answers differ by country
    brand_names: list[BrandName] = Field(default_factory=list, max_length=5)   # extra names to look for in answers

    @field_validator("country")
    @classmethod
    def upper(cls, value):
        return value.upper()


class AnalyzeRequest(UrlAndPrompts):
    ai_judge: bool = True   # set false to skip the LLM step (faster, free)

    model_config = {"json_schema_extra": {"examples": [
        {"url": "https://example.com",
         "prompts": ["best free crm for small teams", "is example.com free"],
         "ai_judge": True}
    ]}}


class JudgeRequest(UrlAndPrompts):
    pass


class CompetitorRequest(BaseModel):
    url: HttpUrl
    prompt: Prompt
    max_competitors: int = Field(default=3, ge=1, le=5)
    # off = no LLM; prompt = does each page answer the prompt; full = also a clarity score per page
    judge_mode: Literal["off", "prompt", "full"] = "prompt"
    refresh: bool = False   # true = ignore Google results saved in the last 24 hours

    model_config = {"json_schema_extra": {"examples": [
        {"url": "https://example.com", "prompt": "best free crm for small teams",
         "max_competitors": 3, "judge_mode": "prompt", "refresh": False}
    ]}}


class ReportRequest(UrlAndPrompts, AnswerOptions):
    ai_judge: bool = True                                   # LLM review of the page and of each prompt
    competitor_prompts: int = Field(default=1, ge=0, le=3)  # compare competitors for the first N prompts (0 = skip)
    llm_summary: bool = True                                # LLM-written summary; false = rules-based summary
    ai_answers: int = Field(default=2, ge=0, le=5)          # ask an AI search system the first N prompts (0 = skip)
    ai_answer_runs: int = Field(default=2, ge=1, le=3)      # samples per prompt: answers vary run to run

    model_config = {"json_schema_extra": {"examples": [
        {"url": "https://example.com",
         "prompts": ["best free crm for small teams", "is example.com free"],
         "ai_judge": True, "competitor_prompts": 1, "llm_summary": True,
         "ai_answers": 2, "ai_answer_runs": 2, "country": "US", "brand_names": []}
    ]}}


class AIAnswersRequest(AnswerOptions):
    url: HttpUrl
    prompts: list[Prompt] = Field(min_length=1, max_length=3)
    runs: int = Field(default=2, ge=1, le=3)

    model_config = {"json_schema_extra": {"examples": [
        {"url": "https://example.com", "prompts": ["best free crm for small teams"], "runs": 2, "country": "US"}
    ]}}