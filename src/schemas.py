from typing import Literal
from pydantic import BaseModel, Field

class IntakeResult(BaseModel):
    role: str
    location: str
    seniority: str | None = None
    work_mode: str | None = None
    currency: str | None = None
    is_clear: bool = Field(description="False if role or location is ambiguous")
    clarifying_questions: list[str] = Field(
        default_factory=list,
        description="1 to 3 targeted questions if is_clear is False"
    )

class SearchPlan(BaseModel):
    title_variants: list[str]
    location: str
    country_code: str = Field(description="2-letter Adzuna country code e.g. 'in', 'us', 'gb'")
    max_days_old: int = 30
    target_postings: int = 40

class Insight(BaseModel):
    finding: str
    confidence: Literal["High", "Medium", "Low"]
    supporting_postings: int

class MarketBrief(BaseModel):
    summary: str = Field(description="2-3 sentences on the market")
    insights: list[Insight]
    recommended_title: str
    recommended_salary_band: str
    top_skills: list[str]
    hiring_outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str
    run_notes: str