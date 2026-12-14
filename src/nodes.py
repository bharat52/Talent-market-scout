import json
import time
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langgraph.types import interrupt
from src.state import AgentState
from src.schemas import IntakeResult, SearchPlan, MarketBrief
from src.tools import search_adzuna_jobs

load_dotenv()

llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0, max_retries=3)

def invoke_with_retry(runnable, prompt, retries=3, delay=10):
    for attempt in range(retries):
        try:
            return runnable.invoke(prompt)
        except Exception as e:
            if attempt == retries - 1:
                raise e
            time.sleep(delay * (attempt + 1))

def intake_node(state: AgentState) -> dict:
    structured_llm = llm.with_structured_output(IntakeResult)
    res = invoke_with_retry(
        structured_llm,
        f"Parse this hiring request: '{state['raw_request']}'. "
        "Mark is_clear=False if the role (e.g. 'Engineer') or location (e.g. 'Texas') is vague, "
        "and provide 1-3 short clarifying questions."
    )
    return {
        "role": res.role,
        "location": res.location,
        "details": {"seniority": res.seniority, "work_mode": res.work_mode, "currency": res.currency},
        "is_clear": res.is_clear,
        "clarifying_questions": res.clarifying_questions,
        "retry_count": 0,
        "postings": [],
    }

def clarify_node(state: AgentState) -> dict:
    answers = interrupt({"questions": state["clarifying_questions"]})
    return {"user_answers": str(answers)}

def plan_search_node(state: AgentState) -> dict:
    structured_llm = llm.with_structured_output(SearchPlan)
    prompt = (
        f"Create a job search plan for role='{state['role']}', location='{state['location']}', "
        f"details={state['details']}, user_clarifications='{state.get('user_answers', '')}'."
    )
    plan = invoke_with_retry(structured_llm, prompt)
    return {"search_plan": plan.model_dump()}

def fetch_postings_node(state: AgentState) -> dict:
    plan = state["search_plan"]
    llm_with_tools = llm.bind_tools([search_adzuna_jobs])
    ai_msg = invoke_with_retry(
        llm_with_tools,
        f"Call search_adzuna_jobs for these variants: {plan['title_variants'][:3]} "
        f"in '{plan['location']}' (country='{plan['country_code']}', max_days_old={plan['max_days_old']})."
    )

    existing = {p["id"]: p for p in state.get("postings", []) if "id" in p}
    for call in getattr(ai_msg, "tool_calls", []) or []:
        jobs = search_adzuna_jobs.invoke(call["args"])
        for job in jobs:
            if "error" not in job and job.get("id"):
                existing[job["id"]] = job

    return {"postings": list(existing.values())}

def broaden_search_node(state: AgentState) -> dict:
    plan = dict(state["search_plan"])
    plan["max_days_old"] = min(plan.get("max_days_old", 30) + 30, 90)
    plan["title_variants"] = plan["title_variants"] + [state["role"]]
    return {"search_plan": plan, "retry_count": state.get("retry_count", 0) + 1}

def analyse_node(state: AgentState) -> dict:
    postings = state.get("postings", [])
    if not postings:
        return {"analysis": {"total_postings": 0, "batches": []}}

    batch_size = 10
    batch_summaries = []

    for i in range(0, len(postings), batch_size):
        batch = [
            {
                "title": p.get("title", ""),
                "company": p.get("company", ""),
                "salary_min": p.get("salary_min"),
                "salary_max": p.get("salary_max"),
                "created": p.get("created", ""),
                "description": (p.get("description") or "")[:200],
            }
            for p in postings[i : i + batch_size]
        ]
        prompt = (
            "Analyse these job postings and return brief, compact JSON with: "
            "1) demand_volume (count, recency, top_employers), "
            "2) compensation (normalized annual salary median, p25, p75, % disclosing pay), "
            "3) skills (top skills counted once per posting, merging variants like Postgres/PostgreSQL).\n"
            f"Postings: {json.dumps(batch)}"
        )
        res = invoke_with_retry(llm, prompt)
        batch_summaries.append(res.content[:1500])

        if i + batch_size < len(postings):
            time.sleep(8)

    return {"analysis": {"total_postings": len(postings), "batches": batch_summaries}}

def write_brief_node(state: AgentState) -> dict:
    structured_llm = llm.with_structured_output(MarketBrief)
    prompt = (
        f"Generate a structured MarketBrief for {state['role']} in {state['location']}.\n"
        f"Questions asked: {state.get('clarifying_questions')}\n"
        f"User answers: {state.get('user_answers')}\n"
        f"Retries used: {state.get('retry_count')}\n"
        f"Analysis data: {json.dumps(state['analysis'])}"
    )
    brief = invoke_with_retry(structured_llm, prompt)
    md = (
        f"# Talent Market Brief: {brief.recommended_title} ({state['location']})\n\n"
        f"## Summary\n{brief.summary}\n\n"
        f"## Hiring Outlook: {brief.hiring_outlook}\n{brief.outlook_reason}\n\n"
        f"## Recommendations\n- **Title:** {brief.recommended_title}\n"
        f"- **Salary Band:** {brief.recommended_salary_band}\n"
        f"- **Top Skills:** {', '.join(brief.top_skills)}\n\n"
        f"## Insights\n"
        + "\n".join(f"- [{i.confidence} | n={i.supporting_postings}] {i.finding}" for i in brief.insights)
        + f"\n\n## Run Notes\n{brief.run_notes}\n"
    )
    return {"final_brief": brief.model_dump(), "final_markdown": md}