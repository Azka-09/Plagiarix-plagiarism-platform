"""Structural code similarity: winnowed token fingerprints, AST n-grams, statement multisets,
function pairing and matched regions. Scores are deterministic."""

from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from app.analysis.code_parsing import ParsedCode

WEIGHTS = {"token": 0.4, "structure": 0.4, "statement": 0.2}  # nosec B105
COMPATIBLE = {"c": "c-family", "cpp": "c-family", "javascript": "js", "typescript": "js"}
KGRAM, WINDOW, AST_GRAM = 5, 4, 5
MIN_REGION_TOKENS = 12
MAX_TOKENS_FOR_ALIGNMENT = 8000


@dataclass
class CodeComparison:
    score: float  # 0-100
    token_similarity: float
    token_containment: float
    structural_similarity: float | None
    statement_overlap: float | None
    function_matches: list[dict] = field(default_factory=list)
    regions: list[dict] = field(default_factory=list)
    explanation: str = ""
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def compatible(lang_a: str, lang_b: str) -> bool:
    return COMPATIBLE.get(lang_a, lang_a) == COMPATIBLE.get(lang_b, lang_b)


def winnow(tokens: list[str], k: int = KGRAM, window: int = WINDOW) -> set[int]:
    """MOSS-style winnowing: keep the minimum k-gram hash in each sliding window."""
    if len(tokens) < k:
        return {hash(tuple(tokens))} if tokens else set()
    hashes = [hash(tuple(tokens[i : i + k])) for i in range(len(tokens) - k + 1)]
    if len(hashes) <= window:
        return {min(hashes)}
    return {min(hashes[i : i + window]) for i in range(len(hashes) - window + 1)}


def dice(a: set | Counter, b: set | Counter) -> float:
    if isinstance(a, Counter):
        inter, total = sum((a & b).values()), sum(a.values()) + sum(b.values())
    else:
        inter, total = len(a & b), len(a) + len(b)
    return 2 * inter / total if total else 0.0


def containment(a: set, b: set) -> float:
    smaller = min(len(a), len(b))
    return len(a & b) / smaller if smaller else 0.0


def ngrams(seq: list[str], n: int) -> Counter:
    if len(seq) < n:
        return Counter([tuple(seq)]) if seq else Counter()
    return Counter(tuple(seq[i : i + n]) for i in range(len(seq) - n + 1))


def _function_matches(a: ParsedCode, b: ParsedCode, threshold: float = 0.7) -> list[dict]:
    results = []
    for fa in a.functions:
        if len(fa.tokens) < 8:
            continue
        best, best_ratio = None, 0.0
        for fb in b.functions:
            if len(fb.tokens) < 8:
                continue
            ratio = SequenceMatcher(None, fa.tokens, fb.tokens, autojunk=False).ratio()
            if ratio > best_ratio:
                best, best_ratio = fb, ratio
        if best is not None and best_ratio >= threshold:
            structure = dice(ngrams(fa.node_types, 3), ngrams(best.node_types, 3)) if fa.node_types else None
            results.append(
                {
                    "query_function": fa.name,
                    "query_lines": [fa.start_line, fa.end_line],
                    "source_function": best.name,
                    "source_lines": [best.start_line, best.end_line],
                    "token_similarity": round(best_ratio, 4),
                    "structural_similarity": round(structure, 4) if structure is not None else None,
                    "renamed": fa.name != best.name,
                }
            )
    return sorted(results, key=lambda r: -r["token_similarity"])


def _regions(a: ParsedCode, b: ParsedCode) -> list[dict]:
    ta, tb = a.token_values[:MAX_TOKENS_FOR_ALIGNMENT], b.token_values[:MAX_TOKENS_FOR_ALIGNMENT]
    matcher = SequenceMatcher(None, ta, tb, autojunk=False)
    regions = []
    for block in matcher.get_matching_blocks():
        if block.size < MIN_REGION_TOKENS:
            continue
        qa = a.tokens[block.a : block.a + block.size]
        sb = b.tokens[block.b : block.b + block.size]
        regions.append(
            {
                "query_lines": [qa[0].line, qa[-1].line],
                "source_lines": [sb[0].line, sb[-1].line],
                "tokens": block.size,
            }
        )
    return regions


def compare_code(a: ParsedCode, b: ParsedCode) -> CodeComparison:
    fa, fb = winnow(a.token_values), winnow(b.token_values)
    token_sim, token_cont = dice(fa, fb), containment(fa, fb)

    notes: list[str] = []
    structural = None
    if a.node_types and b.node_types and a.parser == b.parser:
        structural = dice(ngrams(a.node_types, AST_GRAM), ngrams(b.node_types, AST_GRAM))
    else:
        notes.append("Structural (AST) comparison unavailable for this pair; token comparison only.")

    statement = None
    if a.statements and b.statements:
        statement = dice(Counter(h for h, _ in a.statements), Counter(h for h, _ in b.statements))

    parts = {"token": token_sim, "structure": structural, "statement": statement}
    used = {k: v for k, v in parts.items() if v is not None}
    weight = sum(WEIGHTS[k] for k in used)
    score = 100 * sum(WEIGHTS[k] * v for k, v in used.items()) / weight

    functions = _function_matches(a, b)
    regions = _regions(a, b)
    notes.extend(a.errors + b.errors)
    return CodeComparison(
        score=round(score, 2),
        token_similarity=round(token_sim, 4),
        token_containment=round(token_cont, 4),
        structural_similarity=round(structural, 4) if structural is not None else None,
        statement_overlap=round(statement, 4) if statement is not None else None,
        function_matches=functions,
        regions=regions,
        explanation=_explain(token_sim, token_cont, structural, statement, functions, regions),
        notes=notes,
    )


def _explain(token_sim, token_cont, structural, statement, functions, regions) -> str:
    parts = [
        f"Normalised token fingerprints overlap {token_sim:.0%} (containment {token_cont:.0%}); "
        "identifiers, literals, comments and whitespace are ignored, so renaming and reformatting do not hide copying."
    ]
    if structural is not None:
        parts.append(f"AST node-pattern similarity is {structural:.0%}.")
    if statement is not None:
        parts.append(f"{statement:.0%} of normalised statements are shared regardless of order.")
    renamed = [f for f in functions if f["renamed"]]
    if functions:
        parts.append(
            f"{len(functions)} function(s) closely match"
            + (f", {len(renamed)} under a different name." if renamed else ".")
        )
    if regions:
        parts.append(f"{len(regions)} contiguous matching region(s) found.")
    return " ".join(parts)
