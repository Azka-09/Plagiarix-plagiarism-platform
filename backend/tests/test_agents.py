"""LangGraph workflow tests using in-memory corpora (no database)."""

from app.agents.context import RunContext
from app.agents.graph import run_workflow
from app.analysis.embeddings import LexicalEngine
from app.analysis.semantic import TextItem
from app.tools.code_tools import CodeItem
from tests.conftest import ConceptEncoder, fixture_text


def make_ctx(docs=(), code=(), engine=None, **kwargs):
    logs = []
    ctx = RunContext(
        submission_id=1,
        run_id="test",
        analysis_type=kwargs.pop("analysis_type", "combined"),
        engine=engine or LexicalEngine(0.55),
        log_sink=lambda *a: logs.append(a),
        document_corpus=lambda ex: [d for d in docs if d.id not in ex],
        code_corpus=lambda ex: [c for c in code if c.id not in ex],
        **kwargs,
    )
    return ctx, logs


def agents_run(logs):
    return [a for a, task, status, *_ in logs if status == "running" and ":" not in task]


def doc(id_, path):
    return {"id": id_, "label": path, "text": fixture_text(f"documents/{path}")}


def code(id_, path, language):
    return {"id": id_, "label": path, "source": fixture_text(f"code/{path}"), "language": language}


def test_document_only_routing():
    corpus = [TextItem(9, "orig", fixture_text("documents/en_original.txt"), "en")]
    ctx, logs = make_ctx(docs=corpus, analysis_type="document")
    state = run_workflow(
        {"submission_id": 1, "analysis_type": "document", "documents": [doc(1, "en_copied.txt")], "code_files": []}, ctx
    )
    assert state["status"] == "completed"
    assert agents_run(logs) == ["supervisor", "document", "supervisor", "integrity", "supervisor", "system", "system"]
    assert ("code", "Not required for this submission", "skipped", None, None, None) in logs
    assert state["report_data"]["files"][0]["semantic_score"] > 80


def test_code_only_routing():
    corpus = [CodeItem(9, "orig.py", fixture_text("code/python_original.py"), "python")]
    ctx, logs = make_ctx(code=corpus, analysis_type="code")
    state = run_workflow(
        {
            "submission_id": 1,
            "analysis_type": "code",
            "documents": [],
            "code_files": [code(1, "python_renamed.py", "python")],
        },
        ctx,
    )
    assert "document" not in agents_run(logs) and "code" in agents_run(logs)
    assert state["report_data"]["files"][0]["code_score"] > 85


def test_combined_routes_to_both_specialists():
    ctx, logs = make_ctx(analysis_type="combined")
    state = run_workflow(
        {
            "submission_id": 1,
            "analysis_type": "combined",
            "documents": [doc(1, "en_original.txt")],
            "code_files": [code(2, "python_original.py", "python")],
        },
        ctx,
    )
    ran = agents_run(logs)
    assert ran.index("document") < ran.index("code") < ran.index("integrity")
    assert state["status"] == "completed"


def test_cross_lingual_workflow_with_multilingual_encoder():
    corpus = [TextItem(9, "english", fixture_text("documents/en_original.txt"), "en")]
    ctx, _ = make_ctx(docs=corpus, engine=ConceptEncoder(), analysis_type="cross_lingual", semantic_threshold=0.6)
    state = run_workflow(
        {
            "submission_id": 1,
            "analysis_type": "cross_lingual",
            "documents": [doc(1, "ur_translation.txt")],
            "code_files": [],
        },
        ctx,
    )
    file = state["report_data"]["files"][0]
    assert file["language"] == "ur" and file["cross_lingual_score"] > 50
    assert file["cross_lingual"]["pairs"][0]["pair"] == "ur->en"


def test_borderline_evidence_triggers_bounded_followup():
    corpus = [TextItem(9, "orig", fixture_text("documents/en_paraphrased.txt"), "en")]
    # Threshold just above the observed max similarity forces the "borderline" path.
    ctx, logs = make_ctx(docs=corpus, analysis_type="document", semantic_threshold=0.99, max_followup_rounds=1)
    from app.tools import integrity_tools

    original = integrity_tools.BORDERLINE_SEMANTIC
    integrity_tools.BORDERLINE_SEMANTIC = 1.0
    try:
        state = run_workflow(
            {
                "submission_id": 1,
                "analysis_type": "document",
                "documents": [doc(1, "en_original.txt")],
                "code_files": [],
            },
            ctx,
        )
    finally:
        integrity_tools.BORDERLINE_SEMANTIC = original
    assert state["followup_rounds"] == 1
    assert agents_run(logs).count("document") == 2
    assert state["status"] == "completed"
    assert len(state["followup_history"]) == 1  # the same follow-up is never requested twice
    assert any("follow-up task(s) requested" in (msg or "") for _, _, _, msg, *_ in logs)


def test_tool_failure_is_isolated_per_file():
    def broken_corpus(_):
        raise RuntimeError("corpus offline")

    ctx, logs = make_ctx(analysis_type="combined")
    ctx.document_corpus = broken_corpus
    state = run_workflow(
        {
            "submission_id": 1,
            "analysis_type": "combined",
            "documents": [doc(1, "en_original.txt")],
            "code_files": [code(2, "python_original.py", "python")],
        },
        ctx,
    )
    files = {f["kind"]: f for f in state["report_data"]["files"]}
    assert files["document"]["status"] == "failed" and "corpus offline" in files["document"]["error"]
    assert files["code"]["status"] == "complete"
    assert state["status"] == "completed"
    assert state["followup_rounds"] <= ctx.max_followup_rounds


def test_nothing_analysable_fails_cleanly():
    ctx, _ = make_ctx(analysis_type="code")
    state = run_workflow(
        {"submission_id": 1, "analysis_type": "code", "documents": [doc(1, "en_original.txt")], "code_files": []}, ctx
    )
    assert state["status"] == "failed"
    assert any("No analysable files" in e for e in state["errors"])


def test_evidence_validation_removes_unverifiable_matches():
    from app.tools.integrity_tools import _validate

    ctx, _ = make_ctx()
    state = {
        "documents": [{"id": 1, "text": "real text here"}],
        "document_results": {
            "1": {
                "analysis": {
                    "threshold": 0.5,
                    "max_similarity": 0.9,
                    "semantic_score": 50,
                    "cross_lingual_score": None,
                    "matches": [{"query_text": "real text"}, {"query_text": "invented passage"}],
                }
            }
        },
    }
    result = _validate(ctx, state)
    assert len(state["document_results"]["1"]["analysis"]["matches"]) == 1
    assert any("failed text verification" in i["issue"] for i in result["issues"])
