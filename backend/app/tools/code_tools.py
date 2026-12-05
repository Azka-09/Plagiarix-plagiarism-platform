"""Tools for the Code Intelligence Agent."""

from collections import Counter
from dataclasses import dataclass

from app.agents.context import RunContext
from app.analysis.code_parsing import ParsedCode, detect_code_language, parse_code
from app.analysis.code_similarity import compare_code, compatible, containment, winnow
from app.tools.registry import Tool

PREFILTER_CONTAINMENT = 0.1
MAX_SOURCES = 10


@dataclass
class CodeItem:
    id: int | str
    label: str
    source: str
    language: str | None = None
    parsed: ParsedCode | None = None

    def ensure_parsed(self) -> ParsedCode:
        if self.parsed is None:
            self.parsed = parse_code(self.source, self.language or "text")
        return self.parsed


def _detect(ctx: RunContext, item: CodeItem) -> dict:
    item.language = item.language or detect_code_language(item.label, item.source)
    if not item.language:
        raise ValueError("Programming language could not be identified.")
    return {"language": item.language, "_summary": item.language}


def _parse(ctx: RunContext, item: CodeItem) -> dict:
    parsed = item.ensure_parsed()
    return {
        "parser": parsed.parser,
        "errors": parsed.errors,
        "_summary": f"{parsed.parser}, {len(parsed.tokens)} tokens, {parsed.line_count} lines",
    }


def _ast(ctx: RunContext, item: CodeItem) -> dict:
    parsed = item.ensure_parsed()
    top = Counter(parsed.node_types).most_common(8)
    return {
        "available": bool(parsed.node_types),
        "node_count": len(parsed.node_types),
        "top_node_types": top,
        "functions": [{"name": f.name, "lines": [f.start_line, f.end_line]} for f in parsed.functions],
        "_summary": (
            f"{len(parsed.node_types)} AST nodes, {len(parsed.functions)} functions"
            if parsed.node_types
            else "AST unavailable; token stream only"
        ),
    }


def _normalise(ctx: RunContext, item: CodeItem) -> dict:
    tokens = item.ensure_parsed().token_values
    renamed = sum(1 for t in tokens if t == "ID")
    return {
        "token_count": len(tokens),
        "identifiers_normalised": renamed,
        "preview": " ".join(tokens[:40]),
        "_summary": f"{renamed} identifiers and all literals/comments normalised",
    }


def _structural(ctx: RunContext, item: CodeItem, exclude: set, deep: bool = False) -> dict:
    parsed = item.ensure_parsed()
    query_prints = winnow(parsed.token_values)
    corpus = [c for c in ctx.code_corpus(exclude) if c.language and compatible(item.language, c.language)]
    comparisons, skipped = [], 0
    for src in corpus:
        ctx.check_cancelled()
        src_parsed = src.ensure_parsed()
        if not deep and containment(query_prints, winnow(src_parsed.token_values)) < PREFILTER_CONTAINMENT:
            skipped += 1
            continue
        result = compare_code(parsed, src_parsed).to_dict()
        result.update(source_id=src.id, source_label=src.label, source_language=src.language)
        comparisons.append(result)
    comparisons.sort(key=lambda r: -r["score"])
    return {
        "comparisons": comparisons[:MAX_SOURCES],
        "corpus_size": len(corpus),
        "prefiltered_out": skipped,
        "_summary": f"compared against {len(comparisons)} of {len(corpus)} {item.language} files",
    }


def _similarity(ctx: RunContext, item: CodeItem, structural: dict) -> dict:
    comparisons = structural["comparisons"]
    best = comparisons[0] if comparisons else None
    flagged = [c for c in comparisons if c["score"] >= ctx.code_threshold]
    return {
        "language": item.language,
        "parser": item.parsed.parser if item.parsed else None,
        "code_score": best["score"] if best else 0.0,
        "best_source": best["source_label"] if best else None,
        "flagged_sources": len(flagged),
        "sources": comparisons,
        "corpus_size": structural["corpus_size"],
        "threshold": ctx.code_threshold,
        "_summary": (
            f"best match {best['score']:.1f}% with {best['source_label']}" if best else "no comparable code found"
        ),
    }


code_language_detection_tool = Tool("code_language_detection_tool", "Identify programming language", _detect)
code_parser_tool = Tool("code_parser_tool", "Parse source code (never executed)", _parse)
ast_generation_tool = Tool("ast_generation_tool", "Summarise the AST", _ast)
code_normalisation_tool = Tool("code_normalisation_tool", "Normalise identifiers and literals", _normalise)
structural_comparison_tool = Tool("structural_comparison_tool", "Compare code structures", _structural)
code_similarity_tool = Tool("code_similarity_tool", "Aggregate code similarity", _similarity)
