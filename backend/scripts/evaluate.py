"""Evaluate detection on the labelled fixture pairs and write a Markdown + JSON report.

Usage:
    python -m scripts.evaluate                      # uses EMBEDDING_BACKEND / MODEL_NAME from .env
    python -m scripts.evaluate --engine lexical     # force the lexical fallback

Results describe these small synthetic fixtures only; they are not general accuracy claims.
"""

import argparse
import json
import time
from collections import defaultdict
from datetime import UTC, datetime

import pandas as pd

from app.analysis.code_parsing import detect_code_language, parse_code
from app.analysis.code_similarity import compare_code
from app.analysis.embeddings import LexicalEngine, TransformerEngine
from app.analysis.evaluation import Metrics
from app.analysis.language import detect_language
from app.analysis.semantic import TextItem, compare_pair
from app.core.config import PROJECT_ROOT, get_settings

DATA = PROJECT_ROOT / "data" / "test_datasets"
DOC_POSITIVE_COVERAGE = 50.0  # % of words matched for a pair to count as plagiarised


def load_engine(kind: str):
    settings = get_settings()
    if kind == "lexical":
        return LexicalEngine(settings.lexical_threshold)
    return TransformerEngine(settings.model_name, settings.semantic_threshold, settings.model_revision)


def evaluate(engine) -> dict:
    spec = json.loads((DATA / "pairs.json").read_text(encoding="utf-8"))
    overall, by_category, by_language = Metrics(), defaultdict(Metrics), defaultdict(Metrics)
    rows, timings = [], []

    def text_item(name: str, i: int) -> TextItem:
        text = (DATA / "documents" / name).read_text(encoding="utf-8")
        lang = detect_language(text)
        return TextItem(i, name, text, lang.code, lang.reliability)

    for pair in spec["document_pairs"]:
        a, b = text_item(pair["a"], 1), text_item(pair["b"], 2)
        start = time.perf_counter()
        result = compare_pair(a, b, engine)
        timings.append(time.perf_counter() - start)
        coverage = max(result["semantic_score"], result["cross_lingual_score"] or 0)
        predicted = coverage >= DOC_POSITIVE_COVERAGE
        overall.add(pair["label"], predicted)
        by_category[pair["category"]].add(pair["label"], predicted)
        by_language[f"{a.language}-{b.language}"].add(pair["label"], predicted)
        rows.append(
            {
                **pair,
                "languages": f"{a.language}-{b.language}",
                "coverage": coverage,
                "predicted": int(predicted),
                "cross_lingual_status": result["cross_lingual_status"],
            }
        )

    code_metrics, code_rows = Metrics(), []
    threshold = get_settings().code_threshold * 100
    for pair in spec["code_pairs"]:
        pa, pb = (
            parse_code((DATA / "code" / n).read_text(encoding="utf-8"), detect_code_language(n, ""))
            for n in (pair["a"], pair["b"])
        )
        start = time.perf_counter()
        score = compare_code(pa, pb).score
        timings.append(time.perf_counter() - start)
        predicted = score >= threshold
        code_metrics.add(pair["label"], predicted)
        code_rows.append({**pair, "score": score, "predicted": int(predicted), "parser": pa.parser})

    lang_correct = {
        name: detect_language((DATA / "documents" / name).read_text(encoding="utf-8")).code == expected
        for name, expected in spec["language_samples"].items()
    }
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "engine": engine.name,
        "engine_kind": engine.kind,
        "document_threshold": engine.threshold,
        "document_positive_coverage": DOC_POSITIVE_COVERAGE,
        "code_threshold": threshold,
        "documents": {
            "overall": overall.summary(),
            "by_category": {k: v.summary() for k, v in by_category.items()},
            "by_language_pair": {k: v.summary() for k, v in by_language.items()},
            "pairs": rows,
        },
        "code": {"overall": code_metrics.summary(), "pairs": code_rows},
        "language_identification": {
            "correct": sum(lang_correct.values()),
            "total": len(lang_correct),
            "samples": lang_correct,
        },
        "mean_pair_seconds": round(sum(timings) / len(timings), 4),
    }


def to_markdown(r: dict) -> str:
    def table(metrics: dict[str, dict]) -> list[str]:
        out = ["| Group | n | Precision | Recall | F1 | FPR |", "|---|---|---|---|---|---|"]
        for name, m in metrics.items():
            out.append(
                f"| {name} | {m['n']} | {m['precision']} | {m['recall']} | {m['f1']} | {m['false_positive_rate']} |"
            )
        return out

    lid = r["language_identification"]
    lines = [
        f"# Evaluation results – {r['engine']}",
        "",
        f"Generated {r['generated_at']}. Engine kind: **{r['engine_kind']}**; "
        f"passage threshold {r['document_threshold']}; "
        f"a document pair is predicted positive when ≥{r['document_positive_coverage']}% of words match; "
        f"code threshold {r['code_threshold']}%.",
        "",
        "> These numbers come from a handful of short synthetic fixtures written for this project. They show that the "
        "pipeline behaves as designed; they are **not** estimates of real-world accuracy.",
        "",
        "## Documents",
        "",
        *table({"overall": r["documents"]["overall"], **r["documents"]["by_category"]}),
        "",
        "### By language pair",
        "",
        *table(r["documents"]["by_language_pair"]),
        "",
        "## Code",
        "",
        *table({"overall": r["code"]["overall"]}),
        "",
        "| Pair | Label | Score | Parser |",
        "|---|---|---|---|",
        *[f"| {p['a']} ↔ {p['b']} | {p['label']} | {p['score']:.1f} | {p['parser']} |" for p in r["code"]["pairs"]],
        "",
        "## Language identification",
        "",
        f"{lid['correct']}/{lid['total']} fixture samples correct "
        "(the detector's heuristics were developed alongside these samples, so this is an optimistic figure).",
        "",
        f"## Processing time\n\nMean {r['mean_pair_seconds']} s per pair comparison.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["lexical", "transformer"], default=None)
    args = parser.parse_args()
    kind = args.engine or ("lexical" if get_settings().embedding_backend == "lexical" else "transformer")
    result = evaluate(load_engine(kind))
    stem = DATA / f"evaluation_{result['engine_kind']}"
    stem.with_suffix(".json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    stem.with_suffix(".md").write_text(to_markdown(result), encoding="utf-8")
    pairs = pd.concat(
        [
            pd.DataFrame(result["documents"]["pairs"]).assign(kind="document"),
            pd.DataFrame(result["code"]["pairs"]).assign(kind="code"),
        ],
        ignore_index=True,
    )
    pairs.to_csv(stem.with_suffix(".csv"), index=False)
    print(to_markdown(result))


if __name__ == "__main__":
    main()
