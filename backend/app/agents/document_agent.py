"""Document Intelligence Agent: language, passages, embeddings, retrieval, semantic and
cross-lingual similarity for each document in the submission."""

from langchain_core.runnables import RunnableConfig

from app.agents.base import DOCUMENT, agent_node
from app.agents.context import RunContext, get_ctx
from app.agents.state import AnalysisState
from app.analysis.semantic import TextItem
from app.tools.document_tools import (
    cross_lingual_comparison_tool,
    document_extraction_tool,
    document_retrieval_tool,
    embedding_generation_tool,
    language_detection_tool,
    semantic_similarity_tool,
    text_preprocessing_tool,
)
from app.tools.registry import ToolError, run_tool


def analyse_document(ctx: RunContext, doc: dict, analysis_type: str, deep: bool = False) -> dict:
    item = TextItem(id=doc["id"], label=doc["label"], text=doc.get("text", ""))
    subject = doc["label"]
    run_tool(ctx, DOCUMENT, document_extraction_tool, subject, item=item, stored_path=doc.get("stored_path"))
    language = run_tool(ctx, DOCUMENT, language_detection_tool, subject, item=item, hint=doc.get("language_hint"))
    run_tool(ctx, DOCUMENT, text_preprocessing_tool, subject, item=item)
    run_tool(ctx, DOCUMENT, embedding_generation_tool, subject, item=item)
    retrieval = run_tool(ctx, DOCUMENT, document_retrieval_tool, subject, item=item, exclude={doc["id"]}, deep=deep)
    top_k = ctx.top_k * (2 if deep else 1)
    analysis = run_tool(
        ctx,
        DOCUMENT,
        semantic_similarity_tool,
        subject,
        item=item,
        candidates=retrieval["candidates"],
        cross_lingual=analysis_type in ("cross_lingual", "combined", "document"),
        top_k=top_k,
    )
    cross = run_tool(ctx, DOCUMENT, cross_lingual_comparison_tool, subject, item=item, analysis=analysis)
    for payload in (language, analysis, cross):
        payload.pop("_summary", None)
    return {
        "language": language,
        "analysis": analysis,
        "cross_lingual": cross,
        "retrieval": {
            "corpus_size": retrieval["corpus_size"],
            "candidates": len(retrieval["candidates"]),
            "deep": deep,
        },
        "error": None,
    }


@agent_node(DOCUMENT, "Semantic and cross-lingual document analysis")
def document_agent_node(state: AnalysisState, config: RunnableConfig) -> dict:
    ctx = get_ctx(config)
    followups = [f for f in state.get("followups", []) if f["stage"] == DOCUMENT]
    modes = {str(f["file_id"]): f["mode"] for f in followups}
    targets = [d for d in state["documents"] if not followups or str(d["id"]) in modes]

    results = dict(state.get("document_results", {}))
    failures = 0
    for doc in targets:
        try:
            results[str(doc["id"])] = analyse_document(
                ctx, doc, state["analysis_type"], deep=modes.get(str(doc["id"])) == "deep"
            )
        except ToolError as exc:
            failures += 1
            results[str(doc["id"])] = {"error": str(exc)}

    return {
        "document_results": results,
        "pending_stages": [s for s in state.get("pending_stages", []) if s != DOCUMENT],
        "completed_stages": sorted({*state.get("completed_stages", []), DOCUMENT}),
        "followups": [f for f in state.get("followups", []) if f["stage"] != DOCUMENT],
        "_log_message": f"Analysed {len(targets) - failures}/{len(targets)} document(s)"
        + (" (follow-up)" if followups else ""),
    }
