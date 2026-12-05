from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.analysis.extraction import ExtractionError
from app.analysis.language import LANGUAGES
from app.api.deps import UNPROCESSABLE, get_current_user, get_submission_for_user, is_staff
from app.core.config import get_settings
from app.core.rate_limit import client_key, limiter
from app.database.session import get_db
from app.models import Submission, SubmissionStatus, User
from app.schemas import AnalysisTypeName
from app.services import audit, ingest, storage
from app.services.analysis_runner import runner
from app.services.results import submission_summary

router = APIRouter(prefix="/api/submissions", tags=["submissions"])


async def read_uploads(files: list[UploadFile], max_bytes: int) -> list[tuple[str, bytes]]:
    out = []
    for f in files:
        data = await f.read(max_bytes + 1)  # read one byte past the limit to detect oversize files
        out.append((f.filename or "upload", data))
    return out


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload(
    request: Request,
    files: list[UploadFile] = File(...),
    title: str = Form("", max_length=255),
    analysis_type: AnalysisTypeName = Form("document"),
    language_hint: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    limiter.check(client_key(request, f"upload:{user.id}"), settings.upload_rate_limit_per_minute)
    if language_hint in ("", "auto"):
        language_hint = None
    if language_hint and language_hint not in LANGUAGES:
        raise HTTPException(UNPROCESSABLE, f"Unsupported language '{language_hint}'.")

    raw = await read_uploads(files, settings.max_upload_bytes)
    try:
        extracted = ingest.validate_batch(raw, analysis_type)
    except ExtractionError as exc:
        raise HTTPException(UNPROCESSABLE, str(exc)) from None

    submission = Submission(
        owner_id=user.id,
        title=title.strip() or extracted[0][0].filename,
        analysis_type=analysis_type,
        language_hint=language_hint,
        status=SubmissionStatus.UPLOADED,
    )
    db.add(submission)
    db.flush()
    result = ingest.store_batch(db, extracted, user.id, submission=submission, language_hint=language_hint)
    db.commit()
    db.refresh(submission)
    audit.record(
        db,
        "submission.upload",
        user.id,
        "submission",
        submission.id,
        request,
        {"files": len(extracted), "analysis_type": analysis_type},
    )
    return {"submission": submission_summary(submission), "warnings": result.warnings}


@router.get("")
def list_submissions(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    q: str | None = Query(None, max_length=100),
    status_filter: str | None = Query(None, alias="status"),
    analysis_type: str | None = None,
    scope: str = Query("mine", pattern="^(mine|all)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Submission)
    if scope == "mine" or not is_staff(user):
        query = query.where(Submission.owner_id == user.id)
    if q:
        query = query.where(
            or_(
                Submission.title.ilike(f"%{q}%"),
                Submission.documents.any(filename=q),
                Submission.code_files.any(filename=q),
            )
        )
    if status_filter:
        query = query.where(Submission.status == status_filter)
    if analysis_type:
        query = query.where(Submission.analysis_type == analysis_type)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.options(
            selectinload(Submission.documents),
            selectinload(Submission.code_files),
            selectinload(Submission.owner),
            selectinload(Submission.reports),
        )
        .order_by(Submission.created_at.desc(), Submission.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = []
    for s in rows:
        item = submission_summary(s)
        item["report_id"] = s.reports[0].id if s.reports else None
        items.append(item)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{submission_id}")
def get_submission(submission_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return submission_summary(get_submission_for_user(submission_id, user, db))


@router.delete("/{submission_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_submission(
    submission_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    submission = get_submission_for_user(submission_id, user, db)
    if submission.owner_id != user.id and user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the owner or an administrator can delete this submission.")
    if runner.is_active(submission_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Cannot delete a submission while it is being analysed.")
    paths = [d.stored_path for d in submission.documents] + [c.stored_path for c in submission.code_files]
    report_files = [r.file_path for r in submission.reports]
    db.delete(submission)
    db.commit()
    for path in paths:
        storage.delete(path)
    for name in report_files:
        (get_settings().report_directory / name).unlink(missing_ok=True)
    audit.record(db, "submission.delete", user.id, "submission", submission_id, request)
