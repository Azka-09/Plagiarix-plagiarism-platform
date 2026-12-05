"""Builds comparison corpora (prior submissions + active reference datasets) from the database."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.analysis.semantic import TextItem
from app.models import CodeSubmission, DatasetSource, Document
from app.tools.code_tools import CodeItem

MAX_DOCUMENTS = 2000
MAX_CODE_FILES = 3000


def _label(filename: str, submission_id: int | None, dataset: DatasetSource | None) -> str:
    if dataset is not None:
        return f"{filename} · Dataset: {dataset.name}"
    return f"{filename} · Submission #{submission_id}"


def _active_filter(model):
    return or_(model.dataset_source_id.is_(None), DatasetSource.is_active.is_(True))


def load_document_corpus(db: Session, exclude: set) -> list[TextItem]:
    rows = db.scalars(
        select(Document)
        .outerjoin(DatasetSource, Document.dataset_source_id == DatasetSource.id)
        .where(_active_filter(Document), Document.id.not_in(exclude or {-1}))
        .options(joinedload(Document.dataset_source))
        .order_by(Document.id.desc())
        .limit(MAX_DOCUMENTS)
    ).all()
    return [
        TextItem(
            id=d.id,
            label=_label(d.filename, d.submission_id, d.dataset_source),
            text=d.text,
            language=d.detected_language or "und",
            language_reliability=(d.language_details or {}).get("reliability", "medium"),
        )
        for d in rows
    ]


def load_code_corpus(db: Session, exclude: set) -> list[CodeItem]:
    rows = db.scalars(
        select(CodeSubmission)
        .outerjoin(DatasetSource, CodeSubmission.dataset_source_id == DatasetSource.id)
        .where(_active_filter(CodeSubmission), CodeSubmission.id.not_in(exclude or {-1}))
        .options(joinedload(CodeSubmission.dataset_source))
        .order_by(CodeSubmission.id.desc())
        .limit(MAX_CODE_FILES)
    ).all()
    return [
        CodeItem(
            id=c.id,
            label=_label(c.filename, c.submission_id, c.dataset_source),
            source=c.source_code,
            language=c.language,
        )
        for c in rows
    ]
