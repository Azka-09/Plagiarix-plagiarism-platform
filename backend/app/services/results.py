"""Assemble analysis results from the database into the shape used by the API and PDF report."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Report, SimilarityResult, Submission
from app.services.analysis_runner import agent_statuses


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def submission_summary(s: Submission) -> dict:
    return {
        "id": s.id,
        "title": s.title,
        "owner_id": s.owner_id,
        "owner": s.owner.full_name if s.owner else "",
        "analysis_type": s.analysis_type,
        "language_hint": s.language_hint,
        "status": s.status,
        "error_message": s.error_message,
        "overall_score": s.overall_score,
        "created_at": _iso(s.created_at),
        "started_at": _iso(s.started_at),
        "completed_at": _iso(s.completed_at),
        "processing_seconds": s.processing_seconds,
        "followup_rounds": s.followup_rounds,
        "run_id": s.run_id,
        "files": [
            {
                "id": d.id,
                "kind": "document",
                "filename": d.filename,
                "size_bytes": d.size_bytes,
                "language": d.detected_language,
                "word_count": d.word_count,
            }
            for d in s.documents
        ]
        + [
            {
                "id": c.id,
                "kind": "code",
                "filename": c.filename,
                "size_bytes": c.size_bytes,
                "language": c.language,
                "line_count": c.line_count,
            }
            for c in s.code_files
        ],
    }


def _document_file(r: SimilarityResult, include_text: bool, docs: dict) -> dict:
    d = r.details or {}
    doc = docs.get(r.document_id)
    matches = [
        {
            "id": m.id,
            "match_type": m.match_type,
            "similarity": m.similarity,
            "source_id": m.source_document_id,
            "source_label": m.source_label,
            "query_text": m.query_text,
            "source_text": m.source_text,
            "query_language": m.query_language,
            "source_language": m.source_language,
            "query_span": m.query_span,
            "source_span": m.source_span,
            "reliability": (m.evidence or {}).get("reliability"),
            "lexical_overlap": (m.evidence or {}).get("lexical_overlap"),
            "explanation": (m.evidence or {}).get("explanation"),
        }
        for m in sorted(r.matches, key=lambda m: (m.query_span or [0])[0])
    ]
    analysis = {
        k: d.get(k)
        for k in (
            "engine",
            "engine_kind",
            "threshold",
            "passage_count",
            "word_count",
            "cross_lingual_status",
            "sources",
            "limitations",
            "max_similarity",
        )
    }
    analysis.update(matches=matches, semantic_score=r.semantic_score, cross_lingual_score=r.cross_lingual_score)
    language = d.get("language") or {}
    return {
        "kind": "document",
        "id": r.document_id,
        "result_id": r.id,
        "label": doc.filename if doc else "document",
        "status": r.status,
        "error": d.get("error"),
        "language": language.get("code"),
        "language_details": language,
        "semantic_score": r.semantic_score,
        "cross_lingual_score": r.cross_lingual_score,
        "max_similarity": r.max_similarity,
        "ai": d.get("ai"),
        "cross_lingual": d.get("cross_lingual"),
        "analysis": analysis if r.status == "complete" else None,
        "text": doc.text if include_text and doc else None,
    }


def _code_file(r: SimilarityResult, include_text: bool, code: dict) -> dict:
    d = r.details or {}
    row = code.get(r.code_submission_id)
    sources = []
    for m in sorted(r.matches, key=lambda m: -m.similarity):
        ev = m.evidence or {}
        sources.append(
            {
                **ev,
                "source_id": m.source_code_id,
                "source_label": m.source_label,
                "source_language": m.source_language,
                "match_id": m.id,
            }
        )
    similarity = {
        k: d.get(k)
        for k in ("language", "parser", "code_score", "best_source", "flagged_sources", "corpus_size", "threshold")
    }
    similarity["sources"] = sources
    return {
        "kind": "code",
        "id": r.code_submission_id,
        "result_id": r.id,
        "label": row.filename if row else "code",
        "status": r.status,
        "error": d.get("error"),
        "language": d.get("language") or (row.language if row else None),
        "code_score": r.code_score,
        "similarity": similarity if r.status == "complete" else None,
        "ast": d.get("ast"),
        "text": row.source_code if include_text and row else None,
    }


def build_results(db: Session, submission: Submission, include_text: bool = True) -> dict:
    results = db.scalars(
        select(SimilarityResult)
        .where(SimilarityResult.submission_id == submission.id)
        .options(selectinload(SimilarityResult.matches))
        .order_by(SimilarityResult.id)
    ).all()
    docs = {d.id: d for d in submission.documents}
    code = {c.id: c for c in submission.code_files}
    files = [
        _document_file(r, include_text, docs) if r.result_type == "document" else _code_file(r, include_text, code)
        for r in results
    ]
    summary = submission.summary or {}
    report = db.scalar(select(Report).where(Report.submission_id == submission.id).order_by(Report.id.desc()))
    return {
        "submission": submission_summary(submission),
        "report": {
            "overall_score": submission.overall_score,
            "files": files,
            "summary": summary.get("summary") or "",
            "summary_source": summary.get("summary_source"),
            "limitations": summary.get("limitations") or [],
            "validation": summary.get("validation") or {},
            "engine": summary.get("engine"),
            "plan": summary.get("plan"),
            "errors": summary.get("errors") or [],
            "followup_rounds": submission.followup_rounds,
        },
        "agents": agent_statuses(db, submission.id, submission.run_id),
        "report_id": report.id if report else None,
    }
