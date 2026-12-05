"""Uploaded-file storage confined to the configured upload directory."""

import contextlib
import uuid
from pathlib import Path

from app.core.config import get_settings


class StorageError(ValueError):
    pass


def _base() -> Path:
    return get_settings().upload_directory


def resolve(stored_path: str) -> Path:
    """Resolve a stored relative path, refusing anything that escapes the upload directory."""
    base = _base()
    path = (base / stored_path).resolve()
    if not path.is_relative_to(base):
        raise StorageError("Invalid storage path.")
    return path


def save(owner_id: int, extension: str, data: bytes) -> str:
    relative = f"{int(owner_id)}/{uuid.uuid4().hex}{extension}"
    path = resolve(relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return relative


def delete(stored_path: str) -> None:
    with contextlib.suppress(StorageError):
        resolve(stored_path).unlink(missing_ok=True)
