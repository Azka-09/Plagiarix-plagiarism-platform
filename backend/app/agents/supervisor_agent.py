"""Supervisor Agent: plans the workflow and routes work between the specialist agents.

Routing is deterministic (based on submission contents and evidence state). The optional LLM
only writes a human-readable plan rationale; it never decides scores or skips required stages.
"""

from langchain_core.runnables import RunnableConfig

from app.agents.base import CODE, DOCUMENT, INTEGRITY, SUPERVISOR, agent_node
from app.agents.context import get_ctx
from app.agents.state import AnalysisState

MAX_STEPS = 16
ROUTES = {"document": "document_agent", "code": "code_agent", "integrity": "integrity_agent", "finalize": "finalize"}


def plan_stages(state: AnalysisState) -> list[str]:
    stages = []
    if state.get("documents") and state["analysis_type"] in ("document", "cross_lingual", "combined"):
        stages.append(DOCUMENT)
    if state.get("code_files") and state["analysis_type"] in ("code", "combined"):
        stages.append(CODE)
    return stages


def decide_next(state: AnalysisState) -> str:
    if state.get("steps", 0) >= MAX_STEPS:
        return "finalize"
    followups = state.get("followups") or []
    if followups:
        return followups[0]["stage"]
    pending = state.get("pending_stages") or []
    if pending:
        return pending[0]
    if state.get("integrity_done") or INTEGRITY in state.get("completed_stages", []):
        return "finalize"
    if not state.get("completed_stages"):
        return "finalize"  # nothing was analysable
    return "integrity"


@agent_node(SUPERVISOR, "Plan and route analysis")
def supervisor_node(state: AnalysisState, config: RunnableConfig) -> dict:
    ctx = get_ctx(config)
    update: dict = {"steps": state.get("steps", 0) + 1}

    if "plan" not in state:
        stages = plan_stages(state)
        docs, code = len(state.get("documents", [])), len(state.get("code_files", []))
        plan = (
            f"{docs} document(s), {code} code file(s); analysis type '{state['analysis_type']}'. "
            f"Stages: {', '.join(stages) or 'none'} -> integrity -> report."
        )
        if ctx.llm:
            rationale = ctx.llm.plan(state["analysis_type"], docs, code, stages)
            if rationale:
                plan += f" Rationale: {rationale}"
        for agent in (DOCUMENT, CODE):
            if agent not in stages:
                ctx.log(agent, "Not required for this submission", "skipped")
        if not stages:
            update["errors"] = [*state.get("errors", []), "No analysable files for the selected analysis type."]
        update.update(
            plan=plan,
            pending_stages=stages,
            completed_stages=[],
            followups=[],
            followup_history=[],
            followup_rounds=0,
            integrity_done=False,
            status="running",
        )
        state = {**state, **update}

    route = decide_next(state)
    if state.get("steps", 0) >= MAX_STEPS:
        update["errors"] = [*state.get("errors", []), "Step limit reached; finalising with available evidence."]
    update["next"] = route
    reason = "follow-up requested" if state.get("followups") else "next required stage"
    update["_log_message"] = (
        f"Routing to {ROUTES[route]} ({reason})." if route != "finalize" else "All stages finished; finalising."
    )
    return update


def route_from_supervisor(state: AnalysisState) -> str:
    return ROUTES[state.get("next", "finalize")]
