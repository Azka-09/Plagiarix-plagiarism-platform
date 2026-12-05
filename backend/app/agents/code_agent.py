"""Code Intelligence Agent: parsing, AST summaries, normalisation and structural similarity."""

from langchain_core.runnables import RunnableConfig

from app.agents.base import CODE, agent_node
from app.agents.context import RunContext, get_ctx
from app.agents.state import AnalysisState
from app.tools.code_tools import (
    CodeItem,
    ast_generation_tool,
    code_language_detection_tool,
    code_normalisation_tool,
    code_parser_tool,
    code_similarity_tool,
    structural_comparison_tool,
)
from app.tools.registry import ToolError, run_tool


def analyse_code(ctx: RunContext, code: dict, deep: bool = False) -> dict:
    item = CodeItem(id=code["id"], label=code["label"], source=code["source"], language=code.get("language"))
    subject = code["label"]
    run_tool(ctx, CODE, code_language_detection_tool, subject, item=item)
    parse = run_tool(ctx, CODE, code_parser_tool, subject, item=item)
    ast_info = run_tool(ctx, CODE, ast_generation_tool, subject, item=item)
    normal = run_tool(ctx, CODE, code_normalisation_tool, subject, item=item)
    structural = run_tool(ctx, CODE, structural_comparison_tool, subject, item=item, exclude={code["id"]}, deep=deep)
    similarity = run_tool(ctx, CODE, code_similarity_tool, subject, item=item, structural=structural)
    for payload in (parse, ast_info, normal, similarity):
        payload.pop("_summary", None)
    return {
        "parse": parse,
        "ast": ast_info,
        "normalisation": normal,
        "similarity": similarity,
        "prefiltered_out": structural["prefiltered_out"],
        "deep": deep,
        "error": None,
    }


@agent_node(CODE, "Structural code similarity analysis")
def code_agent_node(state: AnalysisState, config: RunnableConfig) -> dict:
    ctx = get_ctx(config)
    followups = [f for f in state.get("followups", []) if f["stage"] == CODE]
    modes = {str(f["file_id"]): f["mode"] for f in followups}
    targets = [c for c in state["code_files"] if not followups or str(c["id"]) in modes]

    results = dict(state.get("code_results", {}))
    failures = 0
    for code in targets:
        try:
            results[str(code["id"])] = analyse_code(ctx, code, deep=modes.get(str(code["id"])) == "deep")
        except ToolError as exc:
            failures += 1
            results[str(code["id"])] = {"error": str(exc)}

    return {
        "code_results": results,
        "pending_stages": [s for s in state.get("pending_stages", []) if s != CODE],
        "completed_stages": sorted({*state.get("completed_stages", []), CODE}),
        "followups": [f for f in state.get("followups", []) if f["stage"] != CODE],
        "_log_message": f"Analysed {len(targets) - failures}/{len(targets)} code file(s)"
        + (" (follow-up)" if followups else ""),
    }
