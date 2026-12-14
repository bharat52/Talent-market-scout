import uuid
from dotenv import load_dotenv
from langgraph.types import Command
from src.graph import build_graph

load_dotenv()

def run_agent(raw_request: str):
    graph = build_graph()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    result = graph.invoke({"raw_request": raw_request}, config=config)

    # Handle human-in-the-loop pause
    if "__interrupt__" in result:
        questions = result["__interrupt__"][0].value["questions"]
        print("\nAgent needs clarification:")
        for idx, q in enumerate(questions, 1):
            print(f"  {idx}. {q}")
        user_input = input("\nYour answers: ")
        result = graph.invoke(Command(resume=user_input), config=config)

    print("\n" + result["final_markdown"])
    return result

if __name__ == "__main__":
    req = input("Enter hiring request (e.g., 'Data Analyst, Bangalore' or 'Engineer, Texas'): ")
    run_agent(req)