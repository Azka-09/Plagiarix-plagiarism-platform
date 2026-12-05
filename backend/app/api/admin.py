from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.analysis.embeddings import model_manager
from app.analysis.extraction import ExtractionError
from app.api.deps import UNPROCESSABLE, require_roles
from app.api.submissions import read_uploads
from app.core.config import get_settings
from app.database.session import get_db
from app.models import AgentLog, AuditLog, DatasetSource, Role, Submission, User
from app.schemas import DatasetUpdate, RuntimeSettings, UserOut, UserUpdate
from app.services import audit, ingest, stats, storage
from app.services.settings_service import get_runtime_settings, save_runtime_settings

router = APIRouter(prefix="/api/admin", tags=["admin"])
admin_only = require_roles(Role.ADMIN)
staff = require_roles(Role.ADMIN, Role.TEACHER)


def _page(query, db: Session, page: int, page_size: int):
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    return total, db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()


@router.get("/dashboard")
def admin_dashboard(user: User = Depends(staff), db: Session = Depends(get_db)):
    return {
        "dashboard": stats.dashboard(db, None),
        "statistics": stats.admin_statistics(db),
        "engine": model_manager.status(),
    }


@router.get("/statistics")
def statistics(user: User = Depends(staff), db: Session = Depends(get_db)):
    return stats.admin_statistics(db)


@router.get("/users")
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = Query(None, max_length=100),
    role: str | None = None,
    user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    query = select(User)
    if q:
        query = query.where(or_(User.email.ilike(f"%{q}%"), User.full_name.ilike(f"%{q}%")))
    if role:
        query = query.where(User.role == role)
    total, rows = _page(query.order_by(User.id), db, page, page_size)
    counts = dict(
        db.execute(
            select(Submission.owner_id, func.count(Submission.id))
            .where(Submission.owner_id.in_([u.id for u in rows] or [-1]))
            .group_by(Submission.owner_id)
        ).all()
    )
    items = [UserOut.model_validate(u).model_dump(mode="json") | {"submissions": counts.get(u.id, 0)} for u in rows]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int, body: UserUpdate, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)
):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    if target.id == user.id and (body.role not in (None, Role.ADMIN) or body.is_active is False):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot remove your own admin access.")
    changes = body.model_dump(exclude_none=True)
    for key, value in changes.items():
        setattr(target, key, value)
    db.commit()
    audit.record(db, "user.update", user.id, "user", target.id, request, changes)
    return target


@router.get("/agents")
def agent_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    agent: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    submission_id: int | None = None,
    user: User = Depends(staff),
    db: Session = Depends(get_db),
):
    query = select(AgentLog)
    if agent:
        query = query.where(AgentLog.agent == agent)
    if status_filter:
        query = query.where(AgentLog.status == status_filter)
    if submission_id:
        query = query.where(AgentLog.submission_id == submission_id)
    total, rows = _page(query.order_by(AgentLog.id.desc()), db, page, page_size)
    items = [
        {
            "id": r.id,
            "submission_id": r.submission_id,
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
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/audit")
def audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    action: str | None = None,
    user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    query = select(AuditLog)
    if action:
        query = query.where(AuditLog.action.ilike(f"%{action}%"))
    total, rows = _page(query.order_by(AuditLog.id.desc()), db, page, page_size)
    items = [
        {
            "id": r.id,
            "user_id": r.user_id,
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "ip_address": r.ip_address,
            "details": r.details,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def _dataset(d: DatasetSource) -> dict:
    return {
        "id": d.id,
        "name": d.name,
        "description": d.description,
        "source_type": d.source_type,
        "is_active": d.is_active,
        "created_at": d.created_at.isoformat(),
        "items": [
            {
                "id": x.id,
                "filename": x.filename,
                "size_bytes": x.size_bytes,
                "language": getattr(x, "detected_language", None) or getattr(x, "language", None),
            }
            for x in (d.documents + d.code_files)
        ],
    }


@router.get("/datasets")
def list_datasets(user: User = Depends(staff), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(DatasetSource)
        .options(selectinload(DatasetSource.documents), selectinload(DatasetSource.code_files))
        .order_by(DatasetSource.id.desc())
    ).all()
    return [_dataset(d) for d in rows]


@router.post("/datasets", status_code=status.HTTP_201_CREATED)
async def create_dataset(
    request: Request,
    name: str = Form(..., min_length=2, max_length=200),
    description: str = Form("", max_length=2000),
    source_type: str = Form(..., pattern="^(document|code)$"),
    files: list[UploadFile] = File(...),
    user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    raw = await read_uploads(files, get_settings().max_upload_bytes)
    try:
        extracted = ingest.validate_batch(raw, "document" if source_type == "document" else "code")
    except ExtractionError as exc:
        raise HTTPException(UNPROCESSABLE, str(exc)) from None
    dataset = DatasetSource(
        name=name.strip(), description=description.strip() or None, source_type=source_type, created_by=user.id
    )
    db.add(dataset)
    db.flush()
    ingest.store_batch(db, extracted, user.id, dataset_source_id=dataset.id)
    db.commit()
    db.refresh(dataset)
    audit.record(db, "dataset.create", user.id, "dataset", dataset.id, request, {"files": len(extracted)})
    return _dataset(dataset)


@router.patch("/datasets/{dataset_id}")
def update_dataset(
    dataset_id: int,
    body: DatasetUpdate,
    request: Request,
    user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    dataset = db.get(DatasetSource, dataset_id)
    if dataset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found.")
    changes = body.model_dump(exclude_none=True)
    for key, value in changes.items():
        setattr(dataset, key, value)
    db.commit()
    audit.record(db, "dataset.update", user.id, "dataset", dataset.id, request, changes)
    return _dataset(dataset)


@router.delete("/datasets/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: int, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    dataset = db.get(DatasetSource, dataset_id)
    if dataset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found.")
    paths = [x.stored_path for x in dataset.documents + dataset.code_files]
    db.delete(dataset)
    db.commit()
    for path in paths:
        storage.delete(path)
    audit.record(db, "dataset.delete", user.id, "dataset", dataset_id, request)


@router.get("/settings")
def get_system_settings(user: User = Depends(staff), db: Session = Depends(get_db)):
    settings = get_settings()
    return {
        "runtime": get_runtime_settings(db),
        "environment": {
            "model_name": settings.model_name,
            "embedding_backend": settings.embedding_backend,
            "llm_enabled": settings.llm_enabled,
            "openai_model": settings.openai_model if settings.llm_enabled else None,
            "max_upload_mb": settings.max_upload_mb,
            "max_files_per_upload": settings.max_files_per_upload,
            "analysis_timeout_seconds": settings.analysis_timeout_seconds,
            "ai_perplexity_model": settings.ai_perplexity_model,
        },
        "engine": model_manager.status(),
    }


@router.put("/settings")
def update_system_settings(
    body: RuntimeSettings, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)
):
    values = save_runtime_settings(db, body.model_dump(), user.id)
    audit.record(db, "settings.update", user.id, "settings", None, request, body.model_dump())
    return {"runtime": values}
