"""Text extraction for uploaded documents and source files. Never executes content."""

import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass
from pathlib import PurePath

DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".txt"}
CODE_EXTENSIONS = {
    ".py": "python",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".ts": "typescript",
    ".go": "go",
}
SUPPORTED_EXTENSIONS = DOCUMENT_EXTENSIONS | set(CODE_EXTENSIONS)

# Leading bytes for formats we accept; used to reject renamed binaries.
_MAGIC = {".pdf": b"%PDF", ".docx": b"PK\x03\x04"}


class ExtractionError(ValueError):
    """Raised with a user-facing message when a file cannot be processed."""


@dataclass(frozen=True)
class ExtractedFile:
    filename: str
    extension: str
    kind: str  # document | code
    text: str
    content_hash: str
    size_bytes: int
    code_language: str | None = None
    encoding: str | None = None


def sanitize_filename(filename: str) -> str:
    name = PurePath(filename.replace("\\", "/")).name
    name = unicodedata.normalize("NFKC", name)
    name = re.sub(r"[^\w.\- ]", "_", name, flags=re.UNICODE).strip(" .")
    return name[:180] or "upload"


def file_extension(filename: str) -> str:
    return PurePath(filename).suffix.lower()


def classify_extension(extension: str) -> str:
    if extension in DOCUMENT_EXTENSIONS:
        return "document"
    if extension in CODE_EXTENSIONS:
        return "code"
    raise ExtractionError(
        f"Unsupported file type '{extension or 'none'}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
    )


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode_text(data: bytes) -> tuple[str, str]:
    """Decode bytes trying BOM-aware UTF variants first, then common legacy encodings."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8"), "utf-8-sig"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16"), "utf-16"
    for encoding in ("utf-8", "cp1256", "cp1252"):
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        if "\x00" in text:
            raise ExtractionError("File appears to be binary, not text.")
        return text, encoding
    return data.decode("latin-1"), "latin-1"


def _extract_pdf(data: bytes) -> str:
    import pymupdf

    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise ExtractionError("Password-protected PDFs are not supported.")
            return "\n\n".join(page.get_text("text") for page in pdf)
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError("The PDF could not be read; it may be corrupted.") from exc


def _extract_docx(data: bytes) -> str:
    import docx

    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError("The DOCX file could not be read; it may be corrupted.") from exc
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract(filename: str, data: bytes, max_bytes: int | None = None) -> ExtractedFile:
    safe_name = sanitize_filename(filename)
    extension = file_extension(safe_name)
    kind = classify_extension(extension)

    if not data:
        raise ExtractionError(f"'{safe_name}' is empty.")
    if max_bytes and len(data) > max_bytes:
        raise ExtractionError(f"'{safe_name}' exceeds the {max_bytes // (1024 * 1024)} MB upload limit.")
    magic = _MAGIC.get(extension)
    if magic and not data.startswith(magic):
        raise ExtractionError(f"'{safe_name}' does not look like a valid {extension} file.")

    encoding = None
    if extension == ".pdf":
        text = _extract_pdf(data)
    elif extension == ".docx":
        text = _extract_docx(data)
    else:
        text, encoding = decode_text(data)

    text = unicodedata.normalize("NFC", text)
    text = text if kind == "code" else normalize_whitespace(text)
    if not text.strip():
        hint = " (scanned PDFs need OCR, which is not supported)" if extension == ".pdf" else ""
        raise ExtractionError(f"No readable text found in '{safe_name}'{hint}.")

    return ExtractedFile(
        filename=safe_name,
        extension=extension,
        kind=kind,
        text=text,
        content_hash=sha256(data),
        size_bytes=len(data),
        code_language=CODE_EXTENSIONS.get(extension),
        encoding=encoding,
    )
