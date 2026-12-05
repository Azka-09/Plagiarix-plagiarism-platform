from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import can_view_owner, get_current_user, is_staff
from app.core.config import get_settings
from app.database.session import get_db
from app.models import Report, Submission, User
from app.services import audit

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _serialize(r: Report) -> dict:
    return {
        "id": r.id,
        "submission_id": r.submission_id,
        "title": r.submission.title,
        "owner": r.submission.owner.full_name,
        "analysis_type": r.submission.analysis_type,
        "overall_score": r.submission.overall_score,
        "file_size": r.file_size,
        "created_at": r.created_at.isoformat(),
    }


def _get(report_id: int, user: User, db: Session) -> Report:
    report = db.get(Report, report_id)
    if report is None or not can_view_owner(user, report.submission.owner_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found.")
    return report


@router.get("")
def list_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Report).join(Submission)
    if not is_staff(user):
        query = query.where(Submission.owner_id == user.id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.options(joinedload(Report.submission).joinedload(Submission.owner))
        .order_by(Report.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {"items": [_serialize(r) for r in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/{report_id}")
def get_report(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize(_get(report_id, user, db))


@router.get("/{report_id}/download")
def download(report_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    report = _get(report_id, user, db)
    directory = get_settings().report_directory
    path = (directory / report.file_path).resolve()
    if not path.is_relative_to(directory) or not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report file is missing; re-run the analysis to regenerate it.")
    audit.record(db, "report.download", user.id, "report", report.id, request)
    return FileResponse(path, media_type="application/pdf", filename=f"report-submission-{report.submission_id}.pdf")
