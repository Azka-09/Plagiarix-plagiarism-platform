"""Document- and passage-level semantic similarity, including cross-lingual matching.

All scores are computed deterministically from embeddings; nothing here involves an LLM.
"""

from dataclasses import dataclass, field

import numpy as np

from app.analysis.embeddings import EmbeddingEngine, cosine_matrix, mean_vector, stack
from app.analysis.language import LANGUAGES, MODEL_LANGUAGE_SUPPORT, normalize_for_matching
from app.analysis.preprocessing import Passage, chunk_passages, jaccard, word_shingles

EXACT_OVERLAP = 0.5  # word-trigram Jaccard at or above which a match is treated as copied text


@dataclass
class TextItem:
    """A document participating in a comparison (the query or a corpus entry)."""

    id: int | str
    label: str
    text: str
    language: str = "und"
    language_reliability: str = "medium"
    passages: list[Passage] = field(default_factory=list)
    vectors: object = None

    def ensure_passages(self) -> None:
        if not self.passages:
            self.passages = chunk_passages(self.text)


@dataclass
class PassageMatch:
    query_index: int
    source_id: int | str
    source_label: str
    source_index: int
    similarity: float
    lexical_overlap: float
    match_type: str  # exact | paraphrase | cross_lingual
    query_text: str
    source_text: str
    query_span: tuple[int, int]
    source_span: tuple[int, int]
    query_language: str
    source_language: str
    reliability: str
    explanation: str

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class DocumentAnalysis:
    engine: str
    engine_kind: str
    threshold: float
    passage_count: int
    word_count: int
    semantic_score: float  # % of words in passages matched within the same language
    cross_lingual_score: float | None  # % of words matched in another language; None = unavailable
    max_similarity: float
    matches: list[PassageMatch]
    sources: list[dict]
    limitations: list[str]
    cross_lingual_status: str  # available | unavailable | no_cross_language_sources

    def to_dict(self) -> dict:
        data = self.__dict__.copy()
        data["matches"] = [m.to_dict() for m in self.matches]
        return data


def encode_item(item: TextItem, engine: EmbeddingEngine, encoder=None) -> None:
    """Populate passages and vectors. ``encoder`` may be a cache-aware callable."""
    item.ensure_passages()
    if item.vectors is None:
        texts = [p.text for p in item.passages]
        item.vectors = encoder(engine, texts) if encoder else engine.encode(texts)


def _lexical_overlap(a: str, b: str) -> float:
    return jaccard(word_shingles(normalize_for_matching(a)), word_shingles(normalize_for_matching(b)))


def _reliability(lang_a: str, lang_b: str, rel_a: str, rel_b: str) -> str:
    if "unsupported_related" in (MODEL_LANGUAGE_SUPPORT.get(lang_a), MODEL_LANGUAGE_SUPPORT.get(lang_b)):
        return "low"
    if "low" in (rel_a, rel_b) or "und" in (lang_a, lang_b):
        return "low"
    return "medium" if "medium" in (rel_a, rel_b) else "high"


def _explain(match_type: str, sim: float, overlap: float, engine: EmbeddingEngine, qa: str, sa: str) -> str:
    measure = "semantic cosine" if engine.kind == "transformer" else "character n-gram cosine"
    if match_type == "exact":
        return f"Near-verbatim text: {overlap:.0%} of 3-word phrases are shared ({measure} {sim:.2f})."
    if match_type == "cross_lingual":
        return (
            f"Meaning matches a {LANGUAGES.get(sa, {}).get('name', sa)} passage although this passage is in "
            f"{LANGUAGES.get(qa, {}).get('name', qa)} ({measure} {sim:.2f}); wording is not shared."
        )
    return (
        f"Wording differs ({overlap:.0%} shared 3-word phrases) but the {measure} is {sim:.2f}, "
        "indicating the same meaning expressed differently."
    )


def _classify(overlap: float, lang_q: str, lang_s: str, engine: EmbeddingEngine) -> str | None:
    if overlap >= EXACT_OVERLAP:
        return "exact"
    cross = lang_q != lang_s and "und" not in (lang_q, lang_s)
    if cross:
        return "cross_lingual" if engine.cross_lingual else None
    return "paraphrase"


def analyze_document(
    query: TextItem,
    corpus: list[TextItem],
    engine: EmbeddingEngine,
    threshold: float | None = None,
    top_k: int = 8,
    encoder=None,
    cross_lingual_requested: bool = True,
) -> DocumentAnalysis:
    threshold = engine.threshold if threshold is None else threshold
    encode_item(query, engine, encoder)
    corpus = [c for c in corpus if c.text.strip()]
    for item in corpus:
        encode_item(item, engine, encoder)

    limitations: list[str] = []
    if engine.kind == "lexical":
        limitations.append(
            "Lexical fallback engine in use: detects copied or lightly edited text only. "
            "Paraphrase detection is weak and cross-lingual detection is unavailable."
        )
    if MODEL_LANGUAGE_SUPPORT.get(query.language) == "unsupported_related":
        limitations.append(
            f"{LANGUAGES[query.language]['name']} is not a training language of the embedding model; "
            "semantic scores are low-confidence."
        )
    if query.language_reliability == "low":
        limitations.append("Language identification is low-confidence for this document.")

    words = [p.word_count for p in query.passages]
    total_words = max(sum(words), 1)
    cross_sources = any(c.language != query.language for c in corpus)
    if not engine.cross_lingual:
        cross_status = "unavailable"
    elif not cross_sources:
        cross_status = "no_cross_language_sources"
    else:
        cross_status = "available"

    if not corpus or not query.passages:
        return DocumentAnalysis(
            engine.name,
            engine.kind,
            threshold,
            len(query.passages),
            sum(words),
            0.0,
            None if cross_status == "unavailable" else 0.0,
            0.0,
            [],
            [],
            limitations + (["No comparison documents were available."] if not corpus else []),
            cross_status,
        )

    owners: list[tuple[int, int]] = []
    for ci, item in enumerate(corpus):
        owners.extend((ci, pi) for pi in range(len(item.passages)))
    matrix = stack([c.vectors for c in corpus])
    sims = cosine_matrix(query.vectors, matrix)

    matches: list[PassageMatch] = []
    same_words = cross_words = 0
    k = min(top_k, sims.shape[1])
    for qi, passage in enumerate(query.passages):
        row = sims[qi]
        candidates = np.argpartition(-row, k - 1)[:k] if k < len(row) else np.arange(len(row))
        best_by_kind: dict[str, PassageMatch] = {}
        for col in sorted(candidates, key=lambda c: -row[c]):
            sim = float(row[col])
            if sim < threshold:
                break
            ci, pi = owners[col]
            src = corpus[ci]
            src_passage = src.passages[pi]
            overlap = _lexical_overlap(passage.text, src_passage.text)
            match_type = _classify(overlap, query.language, src.language, engine)
            if match_type is None:
                continue
            bucket = "cross" if match_type == "cross_lingual" else "same"
            if bucket in best_by_kind:
                continue
            best_by_kind[bucket] = PassageMatch(
                query_index=qi,
                source_id=src.id,
                source_label=src.label,
                source_index=pi,
                similarity=round(sim, 4),
                lexical_overlap=round(overlap, 4),
                match_type=match_type,
                query_text=passage.text,
                source_text=src_passage.text,
                query_span=(passage.start, passage.end),
                source_span=(src_passage.start, src_passage.end),
                query_language=query.language,
                source_language=src.language,
                reliability=_reliability(
                    query.language, src.language, query.language_reliability, src.language_reliability
                ),
                explanation=_explain(match_type, sim, overlap, engine, query.language, src.language),
            )
        if "same" in best_by_kind:
            same_words += passage.word_count
        if "cross" in best_by_kind:
            cross_words += passage.word_count
        matches.extend(best_by_kind.values())

    sources = _summarise_sources(query, corpus, matches, total_words)
    cross_score = None if cross_status == "unavailable" else round(100 * cross_words / total_words, 2)
    return DocumentAnalysis(
        engine=engine.name,
        engine_kind=engine.kind,
        threshold=threshold,
        passage_count=len(query.passages),
        word_count=sum(words),
        semantic_score=round(100 * same_words / total_words, 2),
        cross_lingual_score=cross_score,
        max_similarity=round(float(sims.max()), 4),
        matches=matches,
        sources=sources,
        limitations=limitations,
        cross_lingual_status=cross_status,
    )


def _summarise_sources(query: TextItem, corpus: list[TextItem], matches, total_words: int) -> list[dict]:
    query_mean = mean_vector(query.vectors)
    summaries = []
    for item in corpus:
        item_matches = [m for m in matches if m.source_id == item.id]
        matched_words = sum(query.passages[i].word_count for i in {m.query_index for m in item_matches})
        doc_sim = float(cosine_matrix(query_mean, mean_vector(item.vectors))[0, 0])
        if not item_matches and doc_sim < 0.5:
            continue
        summaries.append(
            {
                "source_id": item.id,
                "label": item.label,
                "language": item.language,
                "document_similarity": round(doc_sim, 4),
                "matched_passages": len(item_matches),
                "coverage": round(100 * matched_words / total_words, 2),
                "match_types": sorted({m.match_type for m in item_matches}),
            }
        )
    summaries.sort(key=lambda s: (s["coverage"], s["document_similarity"]), reverse=True)
    return summaries[:10]


def compare_pair(
    a: TextItem, b: TextItem, engine: EmbeddingEngine, threshold: float | None = None, encoder=None
) -> dict:
    """Side-by-side alignment of two documents for the comparison view."""
    analysis = analyze_document(a, [b], engine, threshold=threshold, top_k=3, encoder=encoder)
    return {
        "engine": analysis.engine,
        "engine_kind": analysis.engine_kind,
        "threshold": analysis.threshold,
        "semantic_score": analysis.semantic_score,
        "cross_lingual_score": analysis.cross_lingual_score,
        "cross_lingual_status": analysis.cross_lingual_status,
        "document_similarity": analysis.sources[0]["document_similarity"] if analysis.sources else None,
        "limitations": analysis.limitations,
        "left": {
            "label": a.label,
            "language": a.language,
            "text": a.text,
            "passages": [p.__dict__ for p in a.passages],
        },
        "right": {
            "label": b.label,
            "language": b.language,
            "text": b.text,
            "passages": [p.__dict__ for p in b.passages],
        },
        "matches": [m.to_dict() for m in analysis.matches],
    }
