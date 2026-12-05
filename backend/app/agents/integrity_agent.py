"""Integrity and Reporting Agent: AI-writing indicators, evidence validation, bounded
follow-up requests and final report data."""

from langchain_core.runnables import RunnableConfig

from app.agents.base import INTEGRITY, agent_node
from app.agents.context import get_ctx
from app.agents.state import AnalysisState
from app.tools.integrity_tools import (
    ai_content_analysis_tool,
    evidence_validation_tool,
    further_investigation_tool,
    report_generation_tool,
)
from app.tools.registry import ToolError, run_tool


@agent_node(INTEGRITY, "Validate evidence and prepare report")
def integrity_agent_node(state: AnalysisState, config: RunnableConfig) -> dict:
    ctx = get_ctx(config)
    ai_results = dict(state.get("ai_results", {}))
    for doc in state.get("documents", []):
        key = str(doc["id"])
        result = state.get("document_results", {}).get(key) or {}
        if key in ai_results or result.get("error") or not result:
            continue
        try:
            ai_results[key] = run_tool(
                ctx,
                INTEGRITY,
                ai_content_analysis_tool,
                doc["label"],
                text=doc["text"],
                language=result["language"]["code"],
            )
            ai_results[key].pop("_summary", None)
        except ToolError as exc:
            ai_results[key] = {"verdict": "inconclusive", "reason": str(exc), "signals": []}

    working = {**state, "ai_results": ai_results}
    validation = run_tool(ctx, INTEGRITY, evidence_validation_tool, "submission", state=working)
    validation.pop("_summary", None)
    working["validation"] = validation

    if validation["requests"]:
        rounds = state.get("followup_rounds", 0)
        further = run_tool(
            ctx, INTEGRITY, further_investigation_tool, "submission", requests=validation["requests"], rounds=rounds
        )
        if further["followups"]:
            return {
                "ai_results": ai_results,
                "validation": validation,
                "document_results": working.get("document_results", {}),
                "followups": further["followups"],
                "followup_history": [*state.get("followup_history", []), *further["followups"]],
                "followup_rounds": rounds + 1,
                "_log_message": f"Requested {len(further['followups'])} follow-up analysis task(s).",
            }

    report = run_tool(ctx, INTEGRITY, report_generation_tool, "submission", state=working)
    report.pop("_summary", None)
    return {
        "ai_results": ai_results,
        "validation": validation,
        "document_results": working.get("document_results", {}),
        "report_data": report,
        "integrity_done": True,
        "completed_stages": sorted({*state.get("completed_stages", []), INTEGRITY}),
        "_log_message": "Evidence validated; report data prepared.",
    }
