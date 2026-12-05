import pymupdf

from app.reports.pdf_report import build_report


def test_pdf_report_renders_multilingual_content(tmp_path):
    path = tmp_path / "r.pdf"
    submission = {
        "id": 1,
        "title": "Test",
        "owner": "Student",
        "analysis_type": "cross_lingual",
        "status": "completed",
        "completed_at": "2026-01-01T10:00:00+00:00",
        "processing_seconds": 1.2,
    }
    match = {
        "match_type": "cross_lingual",
        "similarity": 0.88,
        "reliability": "high",
        "source_label": "en.txt",
        "query_text": "مصنوعی ذہانت جدید تعلیم کو بہتر بناتی ہے۔",
        "source_text": "AI improves education.",
        "explanation": "Meaning matches.",
    }
    report = {
        "overall_score": 88.0,
        "summary": "Summary text.",
        "engine": "test",
        "limitations": ["Example limitation."],
        "files": [
            {
                "kind": "document",
                "label": "ur.txt",
                "status": "complete",
                "language": "ur",
                "language_details": {
                    "name": "Urdu",
                    "confidence": 0.8,
                    "reliability": "high",
                    "model_support": "supported",
                },
                "semantic_score": 0.0,
                "cross_lingual_score": 88.0,
                "ai": None,
                "analysis": {
                    "cross_lingual_status": "available",
                    "threshold": 0.75,
                    "matches": [match],
                    "sources": [
                        {
                            "label": "en.txt",
                            "language": "en",
                            "document_similarity": 0.9,
                            "coverage": 88.0,
                            "match_types": ["cross_lingual"],
                        }
                    ],
                },
            }
        ],
    }
    size = build_report(
        path, submission, report, [{"agent": "supervisor", "status": "completed", "tasks": 0, "duration_ms": 5}]
    )
    assert size > 1000
    text = "".join(page.get_text() for page in pymupdf.open(path))
    assert "Integrity Analysis Report" in text and "Limitations" in text
    assert "not a finding of misconduct" in text
