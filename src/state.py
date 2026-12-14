from typing import TypedDict, Any

class AgentState(TypedDict):
    raw_request: str
    role: str
    location: str
    details: dict[str, Any]
    is_clear: bool
    clarifying_questions: list[str]
    user_answers: str
    search_plan: dict[str, Any]
    postings: list[dict[str, Any]]
    retry_count: int
    analysis: dict[str, Any]
    final_brief: dict[str, Any]
    final_markdown: str