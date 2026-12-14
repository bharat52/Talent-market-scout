import json
import uuid
import streamlit as st
from dotenv import load_dotenv
from langgraph.types import Command
from src.graph import build_graph

load_dotenv()

st.set_page_config(page_title="Talent Market Scout", layout="wide")

if "graph" not in st.session_state:
    st.session_state.graph = build_graph()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = None
if "questions" not in st.session_state:
    st.session_state.questions = None
if "result" not in st.session_state:
    st.session_state.result = None

st.title("Talent Market Scout")
st.caption("Evidence-backed hiring market briefs powered by LangGraph")

with st.form("request_form"):
    raw_request = st.text_input(
        "Hiring Request",
        placeholder="e.g., Data Analyst, Bangalore or Engineer, Texas",
    )
    submitted = st.form_submit_button("Run Market Scout", type="primary")

if submitted and raw_request.strip():
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.questions = None
    st.session_state.result = None
    config = {"configurable": {"thread_id": st.session_state.thread_id}}

    with st.spinner("Running agent (intake → search → analyse)..."):
        output = st.session_state.graph.invoke(
            {"raw_request": raw_request.strip()}, config=config
        )

    if "__interrupt__" in output:
        st.session_state.questions = output["__interrupt__"][0].value["questions"]
    else:
        st.session_state.result = output

if st.session_state.questions:
    st.warning("Agent paused — clarification needed before searching.")
    for idx, q in enumerate(st.session_state.questions, 1):
        st.markdown(f"**{idx}.** {q}")

    with st.form("clarify_form"):
        answers = st.text_area(
            "Your Answers",
            placeholder="e.g., Software Engineer, Austin, mid-level",
        )
        resumed = st.form_submit_button("Resume Agent", type="primary")

    if resumed and answers.strip():
        config = {"configurable": {"thread_id": st.session_state.thread_id}}
        with st.spinner("Resuming graph and generating market brief..."):
            output = st.session_state.graph.invoke(
                Command(resume=answers.strip()), config=config
            )
        st.session_state.questions = None
        st.session_state.result = output
        st.rerun()

if st.session_state.result:
    brief = st.session_state.result["final_brief"]
    markdown_text = st.session_state.result["final_markdown"]
    postings_count = len(st.session_state.result.get("postings", []))

    st.divider()
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Hiring Outlook", brief["hiring_outlook"])
    col2.metric("Recommended Title", brief["recommended_title"])
    col3.metric("Salary Band", brief["recommended_salary_band"])
    col4.metric("Postings Analysed", postings_count)

    st.info(f"**Outlook Reason:** {brief['outlook_reason']}")

    st.subheader("Executive Summary")
    st.write(brief["summary"])

    st.subheader("Top Skills")
    st.write(", ".join(brief["top_skills"]))

    st.subheader("Evidence-Backed Insights")
    for item in brief["insights"]:
        st.markdown(
            f"- **[{item['confidence']} | n={item['supporting_postings']}]** {item['finding']}"
        )

    st.subheader("Run Notes")
    st.caption(brief["run_notes"])

    dl1, dl2 = st.columns(2)
    dl1.download_button(
        "Download JSON",
        data=json.dumps(brief, indent=2),
        file_name="market_brief.json",
        mime="application/json",
    )
    dl2.download_button(
        "Download Markdown",
        data=markdown_text,
        file_name="market_brief.md",
        mime="text/markdown",
    )