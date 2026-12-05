"""Validate, extract and store uploaded files as Document / CodeSubmission rows."""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.extraction import ExtractionError, extract
from app.analysis.language import detect_language
from app.core.config import get_settings
from app.models import CodeSubmission, Document, Submission
from app.services import storage


@dataclass
class IngestResult:
    documents: list[Document] = field(default_factory=list)
    code_files: list[CodeSubmission] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate_batch(files: list[tuple[str, bytes]], analysis_type: str | None = None) -> list:
    """Extract every file first so a bad file rejects the whole batch before anything is stored."""
    settings = get_settings()
    if not files:
        raise ExtractionError("No files were uploaded.")
    if len(files) > settings.max_files_per_upload:
        raise ExtractionError(f"At most {settings.max_files_per_upload} files can be uploaded at once.")

    extracted, seen = [], {}
    errors = []
    for name, data in files:
        try:
            item = extract(name, data, settings.max_upload_bytes)
        except ExtractionError as exc:
            errors.append(str(exc))
            continue
        if item.content_hash in seen:
            errors.append(f"'{item.filename}' is a duplicate of '{seen[item.content_hash]}' in this upload.")
            continue
        seen[item.content_hash] = item.filename
        extracted.append((item, data))
    if errors:
        raise ExtractionError(" ".join(errors))

    kinds = {item.kind for item, _ in extracted}
    if analysis_type in ("document", "cross_lingual") and kinds != {"document"}:
        raise ExtractionError(
            "Document analyses accept PDF, DOCX and TXT files only. Use 'combined' for mixed uploads."
        )
    if analysis_type == "code" and kinds != {"code"}:
        raise ExtractionError("Code analysis accepts source-code files only. Use 'combined' for mixed uploads.")
    return extracted


def store_batch(
    db: Session,
    extracted: list,
    owner_id: int,
    submission: Submission | None = None,
    dataset_source_id: int | None = None,
    language_hint: str | None = None,
) -> IngestResult:
    result = IngestResult()
    for item, data in extracted:
        duplicate = _existing_duplicate(db, item, owner_id)
        if duplicate:
            result.warnings.append(f"'{item.filename}' was uploaded before ({duplicate}); it will match that copy.")
        stored = storage.save(owner_id, item.extension, data)
        common = dict(
            submission_id=submission.id if submission else None,
            dataset_source_id=dataset_source_id,
            filename=item.filename,
            stored_path=stored,
            content_hash=item.content_hash,
            extension=item.extension,
            size_bytes=item.size_bytes,
        )
        if item.kind == "document":
            lang = detect_language(item.text, language_hint)
            row = Document(
                **common,
                text=item.text,
                word_count=len(item.text.split()),
                detected_language=lang.code,
                language_confidence=lang.confidence,
                language_details=lang.to_dict(),
            )
            result.documents.append(row)
        else:
            row = CodeSubmission(
                **common, language=item.code_language, source_code=item.text, line_count=item.text.count("\n") + 1
            )
            result.code_files.append(row)
        db.add(row)
    return result


def _existing_duplicate(db: Session, item, owner_id: int) -> str | None:
    model = Document if item.kind == "document" else CodeSubmission
    row = db.scalar(
        select(model)
        .join(Submission, model.submission_id == Submission.id)
        .where(model.content_hash == item.content_hash, Submission.owner_id == owner_id)
        .limit(1)
    )
    return f"submission #{row.submission_id}" if row else None
