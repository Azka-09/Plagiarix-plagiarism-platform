"""Runs the LangGraph workflow in a background thread and persists everything it produces."""

import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from sqlalchemy import delete, func, select, update

from app.agents.context import RunContext
from app.agents.graph import run_workflow
from app.agents.llm import build_llm
from app.analysis.embeddings import EmbeddingCache, model_manager
from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models import (
    AgentLog,
    CodeSubmission,
    Document,
    Report,
    SimilarityMatch,
    SimilarityResult,
    Submission,
    SubmissionStatus,
)
from app.reports.pdf_report import build_report
from app.services import corpus
from app.services.settings_service import get_runtime_settings

log = logging.getLogger(__name__)

AGENTS = ["supervisor", "document", "code", "integrity"]


def _now() -> datetime:
    return datetime.now(UTC)


def _write_log(
    submission_id: int,
    run_id: str,
    agent: str,
    task: str,
    status: str,
    message: str | None,
    details: dict | None,
    duration_ms: int | None,
) -> None:
    with SessionLocal() as db:
        db.add(
            AgentLog(
                submission_id=submission_id,
                run_id=run_id,
                agent=agent,
                task=task[:255],
                status=status,
                message=message,
                details=details,
                duration_ms=duration_ms,
            )
        )
        db.commit()


def agent_statuses(db, submission_id: int, run_id: str | None) -> list[dict]:
    """Current status per agent, derived from the run's log rows (never simulated)."""
    rows = (
        db.scalars(
            select(AgentLog)
            .where(AgentLog.submission_id == submission_id, AgentLog.run_id == (run_id or ""))
            .order_by(AgentLog.id)
        ).all()
        if run_id
        else []
    )
    result = []
    for agent in AGENTS:
        agent_rows = [r for r in rows if r.agent == agent]
        top = [r for r in agent_rows if ":" not in r.task]  # node-level rows, not tool rows
        status, task = "pending", None
        if top:
            status = top[-1].status
            task = top[-1].message or top[-1].task
        tool_rows = [r for r in agent_rows if ":" in r.task]
        if status == "running" and tool_rows:
            task = f"{tool_rows[-1].task} — {tool_rows[-1].message or tool_rows[-1].status}"
        result.append(
            {
                "agent": agent,
                "status": status,
                "current_task": task,
                "tasks": len(tool_rows),
                "duration_ms": sum(r.duration_ms or 0 for r in top if r.status == "completed"),
            }
        )
    return result


class AnalysisRunner:
    def __init__(self, max_workers: int = 2):
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="analysis")
        self._lock = threading.Lock()
        self._active: set[int] = set()

    def is_active(self, submission_id: int) -> bool:
        return submission_id in self._active

    def start(self, submission_id: int, synchronous: bool = False) -> str:
        run_id = str(uuid.uuid4())
        with self._lock:
            if submission_id in self._active:
                raise RuntimeError("Analysis already running for this submission.")
            self._active.add(submission_id)
        with SessionLocal() as db:
            db.execute(
                update(Submission)
                .where(Submission.id == submission_id)
                .values(
                    status=SubmissionStatus.QUEUED,
                    run_id=run_id,
                    error_message=None,
                    started_at=None,
                    completed_at=None,
                )
            )
            db.commit()
        if synchronous:
            self._run(submission_id, run_id)
        else:
            self._executor.submit(self._run, submission_id, run_id)
        return run_id

    def _run(self, submission_id: int, run_id: str) -> None:
        settings = get_settings()
        started = time.perf_counter()
        sink = lambda *args: _write_log(submission_id, run_id, *args)  # noqa: E731
        try:
            with SessionLocal() as db:
                submission = db.get(Submission, submission_id)
                submission.status = SubmissionStatus.RUNNING
                submission.started_at = _now()
                db.commit()
                runtime = get_runtime_settings(db)
                initial = {
                    "submission_id": submission_id,
                    "analysis_type": submission.analysis_type,
                    "documents": [
                        {
                            "id": d.id,
                            "label": d.filename,
                            "text": d.text,
                            "language_hint": submission.language_hint,
                            "stored_path": None,
                        }
                        for d in submission.documents
                    ],
                    "code_files": [
                        {"id": c.id, "label": c.filename, "source": c.source_code, "language": c.language}
                        for c in submission.code_files
                    ],
                }

            sink("system", "Load embedding engine", "running", None, None, None)
            engine = model_manager.get_engine()
            sink(
                "system",
                "Load embedding engine",
                "completed",
                f"{engine.name}" + (f" — {model_manager.fallback_reason}" if model_manager.fallback_reason else ""),
                model_manager.status(),
                None,
            )

            cache = EmbeddingCache(settings.cache_directory)

            def documents(exclude: set):
                with SessionLocal() as db:
                    return corpus.load_document_corpus(db, exclude)

            def code_files(exclude: set):
                with SessionLocal() as db:
                    return corpus.load_code_corpus(db, exclude)

            ctx = RunContext(
                submission_id=submission_id,
                run_id=run_id,
                analysis_type=initial["analysis_type"],
                engine=engine,
                log_sink=sink,
                document_corpus=documents,
                code_corpus=code_files,
                encoder=cache.encode,
                llm=build_llm(settings),
                semantic_threshold=runtime["semantic_threshold"]
                if engine.kind == "transformer"
                else runtime["lexical_threshold"],
                code_threshold=runtime["code_threshold"] * 100,
                top_k=runtime["retrieval_top_k"],
                max_followup_rounds=runtime["max_followup_rounds"],
                perplexity_scorer=model_manager.get_perplexity_scorer(),
            )
            ctx.persist = lambda state: persist_results(state, run_id, time.perf_counter() - started)
            ctx.make_report = lambda state: generate_report(submission_id, run_id)

            timer = threading.Timer(settings.analysis_timeout_seconds, ctx.cancelled.set)
            timer.start()
            try:
                final = run_workflow(initial, ctx)
            finally:
                timer.cancel()
            if final.get("status") != "completed":
                _mark_failed(submission_id, "; ".join(final.get("errors", [])) or "Analysis did not complete.")
        except Exception as exc:
            log.exception("Analysis %s failed", submission_id)
            sink("system", "Analysis workflow", "failed", f"{type(exc).__name__}: {exc}", None, None)
            _mark_failed(submission_id, str(exc)[:500])
        finally:
            with self._lock:
                self._active.discard(submission_id)


def _mark_failed(submission_id: int, message: str) -> None:
    with SessionLocal() as db:
        db.execute(
            update(Submission)
            .where(Submission.id == submission_id)
            .values(status=SubmissionStatus.FAILED, error_message=message, completed_at=_now())
        )
        db.commit()


def _excerpt(text: str, lines: list[int], context: int = 0) -> str:
    rows = text.splitlines()
    start, end = max(lines[0] - 1 - context, 0), min(lines[1] + context, len(rows))
    return "\n".join(rows[start:end])[:4000]


def persist_results(state: dict, run_id: str, elapsed: float) -> None:
    report = state.get("report_data") or {}
    submission_id = state["submission_id"]
    with SessionLocal() as db:
        db.execute(delete(SimilarityResult).where(SimilarityResult.submission_id == submission_id))
        code_sources = {c["id"]: c["source"] for c in state.get("code_files", [])}

        for f in report.get("files", []):
            if f["kind"] == "document":
                _persist_document(db, submission_id, f, report.get("engine"))
            else:
                _persist_code(db, submission_id, f, code_sources.get(f["id"], ""))

        submission = db.get(Submission, submission_id)
        submission.status = state["status"]
        submission.overall_score = report.get("overall_score")
        submission.completed_at = _now()
        submission.processing_seconds = round(elapsed, 2)
        submission.followup_rounds = state.get("followup_rounds", 0)
        submission.summary = {
            k: report.get(k)
            for k in ("summary", "summary_source", "limitations", "validation", "engine", "overall_score")
        }
        submission.summary["plan"] = state.get("plan")
        submission.summary["errors"] = state.get("errors", [])
        if state["status"] != "completed":
            submission.error_message = "; ".join(state.get("errors", [])) or "No file could be analysed."
        db.commit()


def _persist_document(db, submission_id: int, f: dict, engine: str | None) -> None:
    analysis = f.get("analysis") or {}
    details = {k: v for k, v in analysis.items() if k != "matches"}
    details.update(
        language=f.get("language_details"), cross_lingual=f.get("cross_lingual"), ai=f.get("ai"), error=f.get("error")
    )
    result = SimilarityResult(
        submission_id=submission_id,
        document_id=f["id"],
        result_type="document",
        status=f["status"],
        semantic_score=f.get("semantic_score"),
        cross_lingual_score=f.get("cross_lingual_score"),
        max_similarity=f.get("max_similarity"),
        ai_verdict=(f.get("ai") or {}).get("verdict"),
        engine=engine,
        details=details,
    )
    db.add(result)
    db.flush()
    for m in analysis.get("matches", []):
        db.add(
            SimilarityMatch(
                result_id=result.id,
                match_type=m["match_type"],
                similarity=m["similarity"],
                source_document_id=m["source_id"] if isinstance(m["source_id"], int) else None,
                source_label=m["source_label"][:255],
                query_text=m["query_text"],
                source_text=m["source_text"],
                query_language=m["query_language"],
                source_language=m["source_language"],
                query_span=list(m["query_span"]),
                source_span=list(m["source_span"]),
                evidence={
                    "lexical_overlap": m["lexical_overlap"],
                    "reliability": m["reliability"],
                    "explanation": m["explanation"],
                },
            )
        )
    lang = f.get("language_details") or {}
    if lang:
        db.execute(
            update(Document)
            .where(Document.id == f["id"])
            .values(
                detected_language=lang.get("code"), language_confidence=lang.get("confidence"), language_details=lang
            )
        )


def _persist_code(db, submission_id: int, f: dict, query_source: str) -> None:
    sim = f.get("similarity") or {}
    details = {k: v for k, v in sim.items() if k != "sources"}
    details.update(ast=f.get("ast"), error=f.get("error"))
    result = SimilarityResult(
        submission_id=submission_id,
        code_submission_id=f["id"],
        result_type="code",
        status=f["status"],
        code_score=f.get("code_score"),
        max_similarity=(f.get("code_score") or 0) / 100 if f.get("code_score") is not None else None,
        engine=sim.get("parser"),
        details=details,
    )
    db.add(result)
    db.flush()
    for src in sim.get("sources", []):
        source_row = db.get(CodeSubmission, src["source_id"]) if isinstance(src["source_id"], int) else None
        first = src["regions"][0] if src["regions"] else None
        db.add(
            SimilarityMatch(
                result_id=result.id,
                match_type="code_structural",
                similarity=src["score"] / 100,
                source_code_id=source_row.id if source_row else None,
                source_label=src["source_label"][:255],
                query_text=_excerpt(query_source, first["query_lines"]) if first else "",
                source_text=_excerpt(source_row.source_code, first["source_lines"]) if first and source_row else "",
                query_language=f.get("language"),
                source_language=src.get("source_language"),
                query_span=first["query_lines"] if first else None,
                source_span=first["source_lines"] if first else None,
                evidence={
                    k: src[k]
                    for k in (
                        "score",
                        "token_similarity",
                        "token_containment",
                        "structural_similarity",
                        "statement_overlap",
                        "function_matches",
                        "regions",
                        "explanation",
                        "notes",
                    )
                },
            )
        )


def generate_report(submission_id: int, run_id: str) -> dict:
    from app.services.results import build_results

    settings = get_settings()
    with SessionLocal() as db:
        submission = db.get(Submission, submission_id)
        data = build_results(db, submission, include_text=False)
        path = settings.report_directory / f"submission-{submission_id}-{run_id[:8]}.pdf"
        size = build_report(path, data["submission"], data["report"], data["agents"])
        for old in db.scalars(select(Report).where(Report.submission_id == submission_id)):
            if old.file_path != path.name:
                (settings.report_directory / old.file_path).unlink(missing_ok=True)
            db.delete(old)
        db.flush()
        report = Report(
            submission_id=submission_id,
            run_id=run_id,
            file_path=path.name,
            file_size=size,
            summary={"overall_score": submission.overall_score},
        )
        db.add(report)
        db.commit()
        return {"id": report.id, "file": path.name, "size": size}


def recover_interrupted() -> int:
    """Mark analyses left running by a previous process as failed."""
    with SessionLocal() as db:
        count = db.scalar(
            select(func.count())
            .select_from(Submission)
            .where(Submission.status.in_([SubmissionStatus.QUEUED, SubmissionStatus.RUNNING]))
        )
        db.execute(
            update(Submission)
            .where(Submission.status.in_([SubmissionStatus.QUEUED, SubmissionStatus.RUNNING]))
            .values(status=SubmissionStatus.FAILED, error_message="Interrupted by a server restart; please retry.")
        )
        db.commit()
        return count or 0


runner = AnalysisRunner()
