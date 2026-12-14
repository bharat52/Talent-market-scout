from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from src.state import AgentState
from src.nodes import (
    intake_node, clarify_node, plan_search_node,
    fetch_postings_node, broaden_search_node, analyse_node, write_brief_node
)

def route_after_intake(state: AgentState) -> str:
    return "plan_search" if state.get("is_clear") else "clarify"

def route_after_fetch(state: AgentState) -> str:
    min_postings = 10
    if len(state.get("postings", [])) < min_postings and state.get("retry_count", 0) < 2:
        return "broaden_search"
    return "analyse"

def build_graph():
    builder = StateGraph(AgentState)
    builder.add_node("intake", intake_node)
    builder.add_node("clarify", clarify_node)
    builder.add_node("plan_search", plan_search_node)
    builder.add_node("fetch_postings", fetch_postings_node)
    builder.add_node("broaden_search", broaden_search_node)
    builder.add_node("analyse", analyse_node)
    builder.add_node("write_brief", write_brief_node)

    builder.add_edge(START, "intake")
    builder.add_conditional_edges("intake", route_after_intake, {
        "clarify": "clarify",
        "plan_search": "plan_search",
    })
    builder.add_edge("clarify", "plan_search")
    builder.add_edge("plan_search", "fetch_postings")
    builder.add_conditional_edges("fetch_postings", route_after_fetch, {
        "broaden_search": "broaden_search",
        "analyse": "analyse",
    })
    builder.add_edge("broaden_search", "fetch_postings")
    builder.add_edge("analyse", "write_brief")
    builder.add_edge("write_brief", END)

    return builder.compile(checkpointer=InMemorySaver())