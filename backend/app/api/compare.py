from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.analysis.code_parsing import parse_code
from app.analysis.code_similarity import compare_code, compatible
from app.analysis.embeddings import EmbeddingCache, model_manager
from app.analysis.semantic import TextItem, compare_pair
from app.api.analysis import _can_see_code, _can_see_document
from app.api.deps import UNPROCESSABLE, get_current_user, is_staff
from app.core.config import get_settings
from app.database.session import get_db
from app.models import CodeSubmission, DatasetSource, Document, Submission, User
from app.schemas import CompareRequest
from app.services.settings_service import get_runtime_settings

router = APIRouter(prefix="/api/compare", tags=["compare"])


def _not_found(kind: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{kind} not found.")


def _label(filename: str, submission_id: int | None, dataset: DatasetSource | None) -> str:
    return f"{filename} · Dataset: {dataset.name}" if dataset else f"{filename} · Submission #{submission_id}"


@router.get("/candidates")
def candidates(
    kind: str = Query("document", pattern="^(document|code)$"),
    q: str | None = Query(None, max_length=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = Document if kind == "document" else CodeSubmission
    query = (
        select(model)
        .outerjoin(Submission, model.submission_id == Submission.id)
        .options(joinedload(model.dataset_source))
    )
    if not is_staff(user):
        query = query.where(or_(Submission.owner_id == user.id, model.dataset_source_id.is_not(None)))
    if q:
        query = query.where(model.filename.ilike(f"%{q}%"))
    rows = db.scalars(query.order_by(model.id.desc()).limit(200)).all()
    return [
        {
            "id": r.id,
            "label": _label(r.filename, r.submission_id, r.dataset_source),
            "language": r.detected_language if kind == "document" else r.language,
        }
        for r in rows
    ]


def _text_item(doc: Document) -> TextItem:
    details = doc.language_details or {}
    return TextItem(
        id=doc.id,
        label=_label(doc.filename, doc.submission_id, doc.dataset_source),
        text=doc.text,
        language=doc.detected_language or "und",
        language_reliability=details.get("reliability", "medium"),
    )


@router.post("/documents")
def compare_documents(body: CompareRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    left, right = db.get(Document, body.left_id), db.get(Document, body.right_id)
    if not left or not _can_see_document(db, user, left.id):
        raise _not_found("Left document")
    if not right or not _can_see_document(db, user, right.id):
        raise _not_found("Right document")
    engine = model_manager.get_engine()
    runtime = get_runtime_settings(db)
    threshold = runtime["semantic_threshold"] if engine.kind == "transformer" else runtime["lexical_threshold"]
    result = compare_pair(
        _text_item(left),
        _text_item(right),
        engine,
        threshold=threshold,
        encoder=EmbeddingCache(get_settings().cache_directory).encode,
    )
    result["left"]["id"], result["right"]["id"] = left.id, right.id
    return result


@router.post("/code")
def compare_code_files(body: CompareRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    left, right = db.get(CodeSubmission, body.left_id), db.get(CodeSubmission, body.right_id)
    if not left or not _can_see_code(db, user, left.id):
        raise _not_found("Left code file")
    if not right or not _can_see_code(db, user, right.id):
        raise _not_found("Right code file")
    if not compatible(left.language, right.language):
        raise HTTPException(
            UNPROCESSABLE, f"Cannot compare {left.language} with {right.language}; languages must match."
        )
    pa, pb = parse_code(left.source_code, left.language), parse_code(right.source_code, right.language)
    result = compare_code(pa, pb).to_dict()
    result.update(
        threshold=get_runtime_settings(db)["code_threshold"] * 100,
        left={
            "id": left.id,
            "label": _label(left.filename, left.submission_id, left.dataset_source),
            "language": left.language,
            "parser": pa.parser,
            "source": left.source_code,
            "functions": [f.__dict__ | {"tokens": None, "node_types": None} for f in pa.functions],
        },
        right={
            "id": right.id,
            "label": _label(right.filename, right.submission_id, right.dataset_source),
            "language": right.language,
            "parser": pb.parser,
            "source": right.source_code,
            "functions": [f.__dict__ | {"tokens": None, "node_types": None} for f in pb.functions],
        },
    )
    return result
