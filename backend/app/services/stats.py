"""Aggregate statistics for the user dashboard and admin analytics. All values come from the DB."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import (
    AgentLog,
    AuditLog,
    CodeSubmission,
    DatasetSource,
    Document,
    Report,
    SimilarityResult,
    Submission,
    User,
)

SCORE_BUCKETS = [(0, 20), (20, 40), (40, 60), (60, 80), (80, 101)]


def _scoped(query, owner_id: int | None, model=Submission):
    return query.where(Submission.owner_id == owner_id) if owner_id is not None else query


def dashboard(db: Session, owner_id: int | None) -> dict:
    """``owner_id=None`` means institution-wide statistics (teachers/admins)."""
    sub_q = _scoped(select(func.count(Submission.id)), owner_id)
    docs = db.scalar(_scoped(select(func.count(Document.id)).join(Submission), owner_id))
    code = db.scalar(_scoped(select(func.count(CodeSubmission.id)).join(Submission), owner_id))
    completed = db.scalar(sub_q.where(Submission.status == "completed"))
    failed = db.scalar(sub_q.where(Submission.status == "failed"))
    avg_time = db.scalar(
        _scoped(select(func.avg(Submission.processing_seconds)), owner_id).where(Submission.status == "completed")
    )

    recent = db.scalars(_scoped(select(Submission), owner_id).order_by(Submission.id.desc()).limit(6)).all()

    since = datetime.now(UTC) - timedelta(days=13)
    day = func.date(Submission.created_at)
    per_day = dict(
        db.execute(
            _scoped(select(day, func.count(Submission.id)), owner_id)
            .where(Submission.created_at >= since)
            .group_by(day)
        ).all()
    )
    timeline = []
    for i in range(14):
        d = (since + timedelta(days=i)).date()
        timeline.append({"date": d.isoformat(), "submissions": per_day.get(d, per_day.get(d.isoformat(), 0))})

    buckets = []
    for lo, hi in SCORE_BUCKETS:
        count = db.scalar(
            _scoped(select(func.count(Submission.id)), owner_id).where(
                Submission.overall_score >= lo, Submission.overall_score < hi
            )
        )
        buckets.append({"range": f"{lo}-{min(hi, 100)}%", "count": count})

    type_rows = db.execute(
        _scoped(select(Submission.analysis_type, func.count(Submission.id)), owner_id).group_by(
            Submission.analysis_type
        )
    ).all()

    agent_q = (
        select(
            AgentLog.agent,
            func.sum(case((AgentLog.status == "completed", 1), else_=0)),
            func.sum(case((AgentLog.status == "failed", 1), else_=0)),
            func.avg(AgentLog.duration_ms),
        )
        .where(~AgentLog.task.contains(":"))
        .group_by(AgentLog.agent)
    )
    if owner_id is not None:
        agent_q = agent_q.join(Submission, AgentLog.submission_id == Submission.id).where(
            Submission.owner_id == owner_id
        )
    agents = [
        {"agent": a, "completed": int(c or 0), "failed": int(f or 0), "avg_ms": round(float(m or 0))}
        for a, c, f, m in db.execute(agent_q).all()
    ]

    activity_q = select(AgentLog, Submission.title).join(Submission, AgentLog.submission_id == Submission.id)
    if owner_id is not None:
        activity_q = activity_q.where(Submission.owner_id == owner_id)
    activity = [
        {
            "id": log.id,
            "agent": log.agent,
            "task": log.task,
            "status": log.status,
            "submission_id": log.submission_id,
            "title": title,
            "created_at": log.created_at.isoformat(),
        }
        for log, title in db.execute(
            activity_q.where(~AgentLog.task.contains(":")).order_by(AgentLog.id.desc()).limit(8)
        ).all()
    ]

    return {
        "totals": {
            "submissions": db.scalar(sub_q) or 0,
            "documents": docs or 0,
            "code_files": code or 0,
            "completed": completed or 0,
            "failed": failed or 0,
            "avg_processing_seconds": round(float(avg_time), 2) if avg_time else None,
        },
        "recent_submissions": [
            {
                "id": s.id,
                "title": s.title,
                "status": s.status,
                "analysis_type": s.analysis_type,
                "overall_score": s.overall_score,
                "created_at": s.created_at.isoformat(),
            }
            for s in recent
        ],
        "timeline": timeline,
        "score_distribution": buckets,
        "analysis_types": [{"type": t, "count": c} for t, c in type_rows],
        "agent_activity": agents,
        "recent_activity": activity,
    }


def admin_statistics(db: Session) -> dict:
    roles = dict(db.execute(select(User.role, func.count(User.id)).group_by(User.role)).all())
    languages = db.execute(
        select(Document.detected_language, func.count(Document.id))
        .where(Document.submission_id.is_not(None))
        .group_by(Document.detected_language)
    ).all()
    code_languages = db.execute(
        select(CodeSubmission.language, func.count(CodeSubmission.id))
        .where(CodeSubmission.submission_id.is_not(None))
        .group_by(CodeSubmission.language)
    ).all()
    ai = db.execute(
        select(SimilarityResult.ai_verdict, func.count(SimilarityResult.id))
        .where(SimilarityResult.ai_verdict.is_not(None))
        .group_by(SimilarityResult.ai_verdict)
    ).all()
    averages = db.execute(
        select(
            func.avg(SimilarityResult.semantic_score),
            func.avg(SimilarityResult.cross_lingual_score),
            func.avg(SimilarityResult.code_score),
        )
    ).one()
    return {
        "users": {"total": sum(roles.values()), "by_role": roles},
        "documents_by_language": [{"language": lang or "und", "count": c} for lang, c in languages],
        "code_by_language": [{"language": lang, "count": c} for lang, c in code_languages],
        "ai_verdicts": [{"verdict": v, "count": c} for v, c in ai],
        "average_scores": {
            "semantic": _round(averages[0]),
            "cross_lingual": _round(averages[1]),
            "code": _round(averages[2]),
        },
        "reports": db.scalar(select(func.count(Report.id))) or 0,
        "datasets": db.scalar(select(func.count(DatasetSource.id))) or 0,
        "reference_documents": db.scalar(select(func.count(Document.id)).where(Document.dataset_source_id.is_not(None)))
        or 0,
        "reference_code_files": db.scalar(
            select(func.count(CodeSubmission.id)).where(CodeSubmission.dataset_source_id.is_not(None))
        )
        or 0,
        "audit_events_24h": db.scalar(
            select(func.count(AuditLog.id)).where(AuditLog.created_at >= datetime.now(UTC) - timedelta(days=1))
        )
        or 0,
    }


def _round(value) -> float | None:
    return round(float(value), 2) if value is not None else None
