import io

import pytest

from app.analysis.extraction import ExtractionError, decode_text, extract, sanitize_filename


def test_utf8_text_extraction():
    item = extract("essay.txt", b"Hello   world.\r\n\r\n\r\nSecond line")
    assert item.kind == "document" and item.text == "Hello world.\n\nSecond line"
    assert len(item.content_hash) == 64


def test_legacy_urdu_encoding_is_decoded():
    text, encoding = decode_text("مصنوعی ذہانت".encode("cp1256", errors="ignore"))
    assert encoding in ("cp1256", "utf-8") and text


def test_bom_utf16():
    text, encoding = decode_text("سلام".encode("utf-16"))
    assert text == "سلام" and encoding == "utf-16"


@pytest.mark.parametrize(
    "name,data,message",
    [
        ("empty.txt", b"", "empty"),
        ("virus.exe", b"MZ", "Unsupported"),
        ("fake.pdf", b"not a pdf", "does not look like"),
        ("blank.txt", b"   \n  ", "No readable text"),
    ],
)
def test_rejections(name, data, message):
    with pytest.raises(ExtractionError, match=message):
        extract(name, data)


def test_size_limit():
    with pytest.raises(ExtractionError, match="exceeds"):
        extract("big.txt", b"a" * 2048, max_bytes=1024)


def test_docx_extraction():
    import docx

    document = docx.Document()
    document.add_paragraph("Adaptive learning helps students.")
    document.add_table(rows=1, cols=2).rows[0].cells[0].text = "cell text"
    buffer = io.BytesIO()
    document.save(buffer)
    item = extract("work.docx", buffer.getvalue())
    assert "Adaptive learning" in item.text and "cell text" in item.text


def test_pdf_extraction():
    import pymupdf

    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Semantic plagiarism detection test.")
    item = extract("paper.pdf", pdf.tobytes())
    assert "Semantic plagiarism" in item.text


def test_code_file_keeps_layout():
    item = extract("main.py", b"def f():\n    return 1\n")
    assert item.kind == "code" and item.code_language == "python" and "    return" in item.text


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\x\\essay.txt", "essay.txt"),
        ("my essay (final).txt", "my essay _final_.txt"),
        ("...", "upload"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected
