"""LangGraph workflow wiring the four agents.

START -> supervisor -> {document_agent | code_agent | integrity_agent | finalize}
specialists and integrity return to the supervisor; finalize -> generate_report -> END.
"""

from functools import lru_cache

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.agents.base import SYSTEM, agent_node
from app.agents.code_agent import code_agent_node
from app.agents.context import RunContext, get_ctx
from app.agents.document_agent import document_agent_node
from app.agents.integrity_agent import integrity_agent_node
from app.agents.state import AnalysisState
from app.agents.supervisor_agent import route_from_supervisor, supervisor_node

RECURSION_LIMIT = 50


@agent_node(SYSTEM, "Save results to database")
def finalize_node(state: AnalysisState, config: RunnableConfig) -> dict:
    ctx = get_ctx(config)
    report = state.get("report_data")
    files = (report or {}).get("files", [])
    succeeded = any(f["status"] == "complete" for f in files)
    status = "completed" if report and succeeded else "failed"
    final = {**state, "status": status}
    if ctx.persist:
        ctx.persist(final)
    return {"status": status, "_log_message": f"Results saved ({status})."}


@agent_node(SYSTEM, "Generate PDF report")
def report_node(state: AnalysisState, config: RunnableConfig) -> dict:
    ctx = get_ctx(config)
    if state.get("status") != "completed":
        return {"report": None, "_log_message": "Report skipped (analysis did not complete)."}
    if not ctx.make_report:
        return {"report": None, "_log_message": "Report generation not configured."}
    return {"report": ctx.make_report(state), "_log_message": "PDF report generated."}


@lru_cache
def build_graph():
    graph = StateGraph(AnalysisState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("document_agent", document_agent_node)
    graph.add_node("code_agent", code_agent_node)
    graph.add_node("integrity_agent", integrity_agent_node)
    graph.add_node("finalize", finalize_node)
    graph.add_node("generate_report", report_node)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        ["document_agent", "code_agent", "integrity_agent", "finalize"],
    )
    for node in ("document_agent", "code_agent", "integrity_agent"):
        graph.add_edge(node, "supervisor")
    graph.add_edge("finalize", "generate_report")
    graph.add_edge("generate_report", END)
    return graph.compile()


def run_workflow(initial: AnalysisState, ctx: RunContext) -> AnalysisState:
    return build_graph().invoke(initial, config={"configurable": {"ctx": ctx}, "recursion_limit": RECURSION_LIMIT})
