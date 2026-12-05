import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_submission_for_user, is_staff
from app.database.session import SessionLocal, get_db
from app.models import AgentLog, CodeSubmission, Document, Submission, SubmissionStatus, User
from app.schemas import StartAnalysisRequest
from app.services import audit
from app.services.analysis_runner import agent_statuses, runner
from app.services.results import build_results

router = APIRouter(prefix="/api/analysis", tags=["analysis"])

TERMINAL = {SubmissionStatus.COMPLETED, SubmissionStatus.FAILED}


def _start(submission: Submission, user: User, request: Request, db: Session, action: str) -> dict:
    if submission.owner_id != user.id and not is_staff(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed to analyse this submission.")
    if submission.status in (SubmissionStatus.QUEUED, SubmissionStatus.RUNNING) or runner.is_active(submission.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Analysis is already in progress.")
    run_id = runner.start(submission.id)
    audit.record(db, action, user.id, "submission", submission.id, request)
    return {"submission_id": submission.id, "run_id": run_id, "status": SubmissionStatus.QUEUED}


@router.post("/start", status_code=status.HTTP_202_ACCEPTED)
def start(
    body: StartAnalysisRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    submission = get_submission_for_user(body.submission_id, user, db)
    if submission.status != SubmissionStatus.UPLOADED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Analysis already started; use retry to run it again.")
    return _start(submission, user, request, db, "analysis.start")


@router.post("/{submission_id}/retry", status_code=status.HTTP_202_ACCEPTED)
def retry(submission_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    submission = get_submission_for_user(submission_id, user, db)
    return _start(submission, user, request, db, "analysis.retry")


def status_payload(db: Session, submission: Submission) -> dict:
    logs = db.scalars(
        select(AgentLog)
        .where(AgentLog.submission_id == submission.id, AgentLog.run_id == (submission.run_id or ""))
        .order_by(AgentLog.id.desc())
        .limit(40)
    ).all()
    return {
        "submission_id": submission.id,
        "status": submission.status,
        "error_message": submission.error_message,
        "run_id": submission.run_id,
        "started_at": submission.started_at.isoformat() if submission.started_at else None,
        "completed_at": submission.completed_at.isoformat() if submission.completed_at else None,
        "agents": agent_statuses(db, submission.id, submission.run_id),
        "events": [
            {
                "id": r.id,
                "agent": r.agent,
                "task": r.task,
                "status": r.status,
                "message": r.message,
                "duration_ms": r.duration_ms,
                "created_at": r.created_at.isoformat(),
            }
            for r in reversed(logs)
        ],
    }


@router.get("/{submission_id}/status")
def get_status(submission_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return status_payload(db, get_submission_for_user(submission_id, user, db))


@router.get("/{submission_id}/events")
async def stream_events(
    submission_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Server-Sent Events: pushes the status payload whenever new agent log rows appear."""
    get_submission_for_user(submission_id, user, db)

    def snapshot() -> tuple[dict, int]:
        with SessionLocal() as session:
            submission = session.get(Submission, submission_id)
            payload = status_payload(session, submission)
            last = payload["events"][-1]["id"] if payload["events"] else 0
            return payload, last

    async def generator():
        last_seen, last_status, idle = -1, None, 0
        while not await request.is_disconnected():
            payload, last = await asyncio.to_thread(snapshot)
            if last != last_seen or payload["status"] != last_status:
                last_seen, last_status, idle = last, payload["status"], 0
                yield f"event: status\ndata: {json.dumps(payload)}\n\n"
                if payload["status"] in TERMINAL:
                    yield "event: done\ndata: {}\n\n"
                    return
            else:
                idle += 1
                if idle % 15 == 0:
                    yield ": keep-alive\n\n"
            await asyncio.sleep(0.75)

    return StreamingResponse(
        generator(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


def _can_see_document(db: Session, user: User, document_id: int | None) -> bool:
    if is_staff(user):
        return True
    if document_id is None:
        return False
    doc = db.get(Document, document_id)
    if doc is None:
        return False
    return doc.dataset_source_id is not None or (doc.submission is not None and doc.submission.owner_id == user.id)


def _can_see_code(db: Session, user: User, code_id: int | None) -> bool:
    if is_staff(user):
        return True
    if code_id is None:
        return False
    row = db.get(CodeSubmission, code_id)
    if row is None:
        return False
    return row.dataset_source_id is not None or (row.submission is not None and row.submission.owner_id == user.id)


REDACTED = "[Source text hidden: it belongs to another user's private submission.]"


def redact_for_viewer(db: Session, user: User, data: dict) -> dict:
    """Students see that a match exists, but not the text of other students' submissions."""
    if is_staff(user):
        return data
    for f in data["report"]["files"]:
        if f["kind"] == "document" and f.get("analysis"):
            for m in f["analysis"]["matches"]:
                if not _can_see_document(db, user, m["source_id"]):
                    m["source_text"], m["source_label"], m["source_id"] = REDACTED, "Another submission", None
            for s in f["analysis"]["sources"] or []:
                if not _can_see_document(db, user, s["source_id"]):
                    s["label"], s["source_id"] = "Another submission", None
        if f["kind"] == "code" and f.get("similarity"):
            for s in f["similarity"]["sources"]:
                if not _can_see_code(db, user, s["source_id"]):
                    s["source_label"], s["source_id"] = "Another submission", None
                    if f["similarity"].get("best_source"):
                        f["similarity"]["best_source"] = "Another submission"
    return data


@router.get("/{submission_id}/results")
def results(submission_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    submission = get_submission_for_user(submission_id, user, db)
    if submission.status not in TERMINAL:
        raise HTTPException(status.HTTP_409_CONFLICT, "Analysis has not finished yet.")
    return redact_for_viewer(db, user, build_results(db, submission))


@router.get("/{submission_id}/logs")
def logs(submission_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    submission = get_submission_for_user(submission_id, user, db)
    rows = db.scalars(select(AgentLog).where(AgentLog.submission_id == submission.id).order_by(AgentLog.id)).all()
    return [
        {
            "id": r.id,
            "run_id": r.run_id,
            "agent": r.agent,
            "task": r.task,
            "status": r.status,
            "message": r.message,
            "duration_ms": r.duration_ms,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
