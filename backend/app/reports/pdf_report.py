"""PDF report generation with ReportLab.

Arabic-script text is shaped with ``arabic_reshaper`` + ``python-bidi`` and drawn with a font
that has Arabic glyphs. Gurmukhi needs a Gurmukhi font; when none is found the passage is
replaced with a note rather than rendered as empty boxes.
"""

import logging
import os
import re
from datetime import UTC, datetime
from pathlib import Path

# escape() only encodes output markup; no XML is parsed.
from xml.sax.saxutils import escape  # nosec B406

from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

EMERALD = colors.HexColor("#047857")
NAVY = colors.HexColor("#102A43")
GOLD = colors.HexColor("#D6B56D")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#E2E8F0")
SOFT = colors.HexColor("#F1F5F4")

_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_GURMUKHI_RE = re.compile(r"[\u0A00-\u0A7F]")

_BODY_FONTS = [
    os.environ.get("REPORT_FONT_PATH", ""),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/tahoma.ttf",
]
_BOLD_FONTS = [
    os.environ.get("REPORT_BOLD_FONT_PATH", ""),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/tahomabd.ttf",
]
_GURMUKHI_FONTS = [
    os.environ.get("REPORT_GURMUKHI_FONT_PATH", ""),
    "/usr/share/fonts/truetype/noto/NotoSansGurmukhi-Regular.ttf",
    "C:/Windows/Fonts/raavi.ttf",
]


def _register(name: str, candidates: list[str]) -> str | None:
    if name in pdfmetrics.getRegisteredFontNames():
        return name
    for path in candidates:
        if path and Path(path).exists():
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                return name
            except Exception as exc:  # unreadable font file: try the next candidate
                logging.getLogger(__name__).debug("Font %s unusable: %s", path, exc)
    return None


class _Fonts:
    def __init__(self) -> None:
        self.body = _register("ReportBody", _BODY_FONTS) or "Helvetica"
        self.bold = _register("ReportBold", _BOLD_FONTS) or "Helvetica-Bold"
        self.gurmukhi = _register("ReportGurmukhi", _GURMUKHI_FONTS)
        self.unicode = self.body != "Helvetica"


def _shape(text: str, fonts: _Fonts) -> str:
    """Return markup-safe text, shaping Arabic script and guarding unsupported scripts."""
    if _GURMUKHI_RE.search(text):
        if fonts.gurmukhi:
            return f'<font name="{fonts.gurmukhi}">{escape(text)}</font>'
        return "<i>[Gurmukhi text cannot be rendered in this PDF; see the web view.]</i>"
    if _ARABIC_RE.search(text):
        if not fonts.unicode:
            return "<i>[Arabic-script text cannot be rendered without a Unicode font; see the web view.]</i>"
        try:
            import arabic_reshaper
            from bidi import get_display

            text = get_display(arabic_reshaper.reshape(text))
        except ImportError:
            pass
    return escape(text)


def _styles(fonts: _Fonts) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "t", parent=base["Title"], fontName=fonts.bold, textColor=NAVY, fontSize=20, leading=24, alignment=0
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName=fonts.bold, textColor=EMERALD, fontSize=13, spaceBefore=10
        ),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontName=fonts.bold, textColor=NAVY, fontSize=11),
        "body": ParagraphStyle("b", parent=base["BodyText"], fontName=fonts.body, fontSize=9.5, leading=13),
        "small": ParagraphStyle(
            "s", parent=base["BodyText"], fontName=fonts.body, fontSize=8, leading=10.5, textColor=MUTED
        ),
        "cell": ParagraphStyle("c", parent=base["BodyText"], fontName=fonts.body, fontSize=8.5, leading=11),
    }


def _fmt(value, suffix: str = "%") -> str:
    return "n/a" if value is None else f"{value:.1f}{suffix}"


def _date(value: str | None) -> str:
    if not value:
        return "-"
    try:
        return datetime.fromisoformat(value).astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        return value


def _table(rows: list[list], widths: list[float], header: bool = True) -> Table:
    table = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    table.setStyle(TableStyle(style))
    return table


def _score_chart(files: list[dict], font: str) -> Drawing | None:
    labels, semantic, cross, code = [], [], [], []
    for f in files:
        if f["status"] != "complete":
            continue
        labels.append(f["label"][:28])
        semantic.append(f.get("semantic_score") or 0)
        cross.append(f.get("cross_lingual_score") or 0)
        code.append(f.get("code_score") or 0)
    if not labels:
        return None
    height = 40 + 26 * len(labels)
    drawing = Drawing(170 * mm, height + 20)
    chart = HorizontalBarChart()
    chart.x, chart.y, chart.width, chart.height = 55 * mm, 15, 105 * mm, height - 10
    chart.data = [semantic, cross, code]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontName = font
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.valueMin, chart.valueAxis.valueMax, chart.valueAxis.valueStep = 0, 100, 20
    chart.valueAxis.labels.fontSize = 7
    for i, color in enumerate((EMERALD, GOLD, NAVY)):
        chart.bars[i].fillColor = color
        chart.bars[i].strokeColor = None
    drawing.add(chart)
    for i, (name, color) in enumerate((("Semantic", EMERALD), ("Cross-lingual", GOLD), ("Code", NAVY))):
        drawing.add(String(55 * mm + i * 30 * mm, height + 8, f"■ {name}", fontName=font, fontSize=7, fillColor=color))
    return drawing


def build_report(path: Path, submission: dict, report: dict, agent_summary: list[dict]) -> int:
    fonts = _Fonts()
    st = _styles(fonts)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Analysis report – {submission['title']}",
    )
    story: list = []
    P = lambda text, style="body": Paragraph(text, st[style])  # noqa: E731

    story += [
        P("Integrity Analysis Report", "title"),
        P(f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M UTC}", "small"),
        Spacer(1, 6),
    ]

    info = [
        ["Submission", P(_shape(submission["title"], fonts), "cell")],
        ["Submission ID", str(submission["id"])],
        ["Owner", P(_shape(submission["owner"], fonts), "cell")],
        ["Analysis type", submission["analysis_type"].replace("_", " ").title()],
        ["Status", submission["status"].title()],
        ["Analysis date", _date(submission.get("completed_at"))],
        ["Processing time", _fmt(submission.get("processing_seconds"), " s")],
        ["Embedding engine", report.get("engine") or "-"],
        ["Overall highest similarity", _fmt(report.get("overall_score"))],
    ]
    story.append(_table(info, [55 * mm, 119 * mm], header=False))

    story += [P("Summary", "h2"), P(_shape(report["summary"], fonts))]
    if report.get("summary_source") == "llm":
        story.append(
            P("Summary wording generated by a language model from computed scores; scores are deterministic.", "small")
        )

    chart = _score_chart(report["files"], fonts.body)
    if chart:
        story += [P("Similarity by file", "h2"), chart]

    rows = [["File", "Type", "Language", "Semantic", "Cross-lingual", "Code", "AI-writing"]]
    for f in report["files"]:
        ai = (f.get("ai") or {}).get("verdict")
        rows.append(
            [
                P(_shape(f["label"], fonts), "cell"),
                f["kind"],
                f.get("language") or "-",
                _fmt(f.get("semantic_score")),
                _fmt(f.get("cross_lingual_score")),
                _fmt(f.get("code_score")),
                (ai or "-").replace("_", " "),
            ]
        )
    story += [P("File overview", "h2"), _table(rows, [40 * mm, 19 * mm, 18 * mm, 19 * mm, 23 * mm, 16 * mm, 39 * mm])]

    for f in report["files"]:
        story += _file_section(f, st, fonts)

    story += [P("Agent execution", "h2")]
    rows = [["Agent", "Status", "Tasks", "Duration"]]
    for a in agent_summary:
        rows.append(
            [
                a["agent"],
                a["status"],
                str(a["tasks"]),
                _fmt(a["duration_ms"] / 1000 if a["duration_ms"] else None, " s"),
            ]
        )
    story.append(_table(rows, [50 * mm, 40 * mm, 40 * mm, 44 * mm]))

    story += [P("Limitations and interpretation", "h2")]
    notes = report.get("limitations", []) + [
        "Similarity scores show overlap with other texts; they are not a finding of misconduct.",
        "Thresholds are configurable and were not calibrated on a validated institutional dataset.",
    ]
    for note in dict.fromkeys(notes):
        story.append(P(f"• {_shape(note, fonts)}", "small"))

    doc.build(story)
    return path.stat().st_size


def _file_section(f: dict, st, fonts: _Fonts) -> list:
    P = lambda text, style="body": Paragraph(text, st[style])  # noqa: E731
    out = [P(f"{_shape(f['label'], fonts)}", "h2")]
    if f["status"] != "complete":
        return out + [P(f"Analysis failed: {_shape(f.get('error') or 'unknown error', fonts)}")]

    if f["kind"] == "document":
        lang = f.get("language_details") or {}
        out.append(
            P(
                f"Language: {lang.get('name', f.get('language'))} — confidence {lang.get('confidence', 0):.2f}, "
                f"reliability {lang.get('reliability', '-')}, model support {lang.get('model_support', '-')}.",
                "small",
            )
        )
        analysis = f["analysis"]
        out.append(
            P(
                f"Semantic similarity {_fmt(f['semantic_score'])}; cross-lingual {_fmt(f['cross_lingual_score'])} "
                f"({analysis['cross_lingual_status'].replace('_', ' ')}); threshold {analysis['threshold']:.2f}."
            )
        )
        if analysis["sources"]:
            rows = [["Source", "Language", "Doc similarity", "Coverage", "Match types"]]
            for s in analysis["sources"][:6]:
                rows.append(
                    [
                        P(_shape(s["label"], fonts), "cell"),
                        s["language"],
                        f"{s['document_similarity']:.2f}",
                        _fmt(s["coverage"]),
                        ", ".join(s["match_types"]) or "-",
                    ]
                )
            out += [P("Comparison sources", "h3"), _table(rows, [62 * mm, 18 * mm, 26 * mm, 22 * mm, 46 * mm])]
        if analysis["matches"]:
            out.append(P("Matching passages", "h3"))
            for m in analysis["matches"][:12]:
                block = [
                    P(
                        f"<b>{m['match_type'].replace('_', ' ').title()}</b> · similarity {m['similarity']:.2f} · "
                        f"reliability {m['reliability']} · {_shape(m['source_label'], fonts)}",
                        "small",
                    ),
                    _table(
                        [
                            [
                                P(_shape(m["query_text"][:600], fonts), "cell"),
                                P(_shape(m["source_text"][:600], fonts), "cell"),
                            ]
                        ],
                        [87 * mm, 87 * mm],
                        header=False,
                    ),
                    P(_shape(m["explanation"], fonts), "small"),
                    Spacer(1, 4),
                ]
                out.append(KeepTogether(block))
        ai = f.get("ai")
        if ai:
            out += [
                P("AI-writing indicators", "h3"),
                P(f"Result: <b>{ai['verdict'].replace('_', ' ')}</b>. {_shape(ai.get('reason', ''), fonts)}"),
            ]
            if ai.get("signals"):
                rows = [["Signal", "Value", "Threshold", "Triggered"]]
                rows += [
                    [
                        s["name"].replace("_", " "),
                        f"{s['value']:.3f}",
                        s["threshold"],
                        "yes" if s["triggered"] else "no",
                    ]
                    for s in ai["signals"]
                ]
                out.append(_table(rows, [64 * mm, 30 * mm, 50 * mm, 30 * mm]))
    else:
        sim = f["similarity"]
        out.append(
            P(
                f"Language: {sim['language']} · parser {sim.get('parser')} · best match {_fmt(sim['code_score'])} "
                f"(threshold {sim['threshold']:.0f}%) · {sim['corpus_size']} comparable files."
            )
        )
        for src in sim["sources"][:5]:
            rows = [
                ["Measure", "Value"],
                ["Token fingerprint similarity", f"{src['token_similarity']:.2f}"],
                ["Token containment", f"{src['token_containment']:.2f}"],
                [
                    "AST structural similarity",
                    "n/a" if src["structural_similarity"] is None else f"{src['structural_similarity']:.2f}",
                ],
                [
                    "Statement overlap (order-insensitive)",
                    "n/a" if src["statement_overlap"] is None else f"{src['statement_overlap']:.2f}",
                ],
            ]
            block = [
                P(f"{_shape(src['source_label'], fonts)} — {_fmt(src['score'])}", "h3"),
                _table(rows, [90 * mm, 84 * mm]),
                P(_shape(src["explanation"], fonts), "small"),
            ]
            if src["function_matches"]:
                fr = [["Function", "Lines", "Matched function", "Lines", "Similarity"]]
                fr += [
                    [
                        m["query_function"],
                        f"{m['query_lines'][0]}-{m['query_lines'][1]}",
                        m["source_function"],
                        f"{m['source_lines'][0]}-{m['source_lines'][1]}",
                        f"{m['token_similarity']:.2f}",
                    ]
                    for m in src["function_matches"][:8]
                ]
                block.append(_table(fr, [44 * mm, 22 * mm, 44 * mm, 22 * mm, 42 * mm]))
            out.append(KeepTogether(block))
    return out
