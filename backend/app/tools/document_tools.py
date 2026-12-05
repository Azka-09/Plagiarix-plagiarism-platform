"""Tools for the Document Intelligence Agent."""

from pathlib import Path

import numpy as np
from scipy import sparse

from app.agents.context import RunContext
from app.analysis.embeddings import cosine_matrix, mean_vector, stack
from app.analysis.extraction import extract
from app.analysis.language import detect_language
from app.analysis.preprocessing import chunk_passages
from app.analysis.semantic import TextItem, analyze_document, encode_item
from app.tools.registry import Tool

MAX_CANDIDATES = 50


def _extract(ctx: RunContext, item: TextItem, stored_path: str | None = None) -> dict:
    if not item.text.strip() and stored_path and Path(stored_path).exists():
        item.text = extract(item.label, Path(stored_path).read_bytes()).text
    if not item.text.strip():
        raise ValueError("Document has no extractable text.")
    words = len(item.text.split())
    return {"words": words, "_summary": f"{words} words available for analysis"}


def _detect_language(ctx: RunContext, item: TextItem, hint: str | None = None) -> dict:
    result = detect_language(item.text, hint)
    item.language, item.language_reliability = result.code, result.reliability
    data = result.to_dict()
    data["_summary"] = f"{result.name} (confidence {result.confidence:.2f}, reliability {result.reliability})"
    return data


def _preprocess(ctx: RunContext, item: TextItem) -> dict:
    item.passages = chunk_passages(item.text)
    return {"passages": len(item.passages), "_summary": f"{len(item.passages)} passages"}


def _embed(ctx: RunContext, item: TextItem) -> dict:
    encode_item(item, ctx.engine, ctx.encoder)
    return {"engine": ctx.engine.name, "_summary": f"{item.vectors.shape[0]} vectors via {ctx.engine.name}"}


def top_candidates(query_vec, candidate_vecs, n: int) -> list[int]:
    """Indices of the ``n`` most similar documents; uses FAISS for dense vectors when available."""
    if candidate_vecs.shape[0] <= n:
        return list(range(candidate_vecs.shape[0]))
    if not sparse.issparse(candidate_vecs):
        try:
            import faiss

            index = faiss.IndexFlatIP(candidate_vecs.shape[1])
            index.add(np.ascontiguousarray(candidate_vecs, dtype=np.float32))
            _, ids = index.search(np.ascontiguousarray(query_vec, dtype=np.float32), n)
            return [int(i) for i in ids[0] if i >= 0]
        except ImportError:
            pass
    sims = cosine_matrix(query_vec, candidate_vecs)[0]
    return [int(i) for i in np.argsort(-sims)[:n]]


def _retrieve(ctx: RunContext, item: TextItem, exclude: set, deep: bool = False) -> dict:
    corpus = [c for c in ctx.document_corpus(exclude) if c.text.strip()]
    for doc in corpus:
        encode_item(doc, ctx.engine, ctx.encoder)
    corpus = [c for c in corpus if c.passages]
    if not corpus:
        return {"candidates": [], "corpus_size": 0, "_summary": "No comparison documents in corpus"}
    if deep:
        chosen = corpus
    else:
        means = stack([mean_vector(c.vectors) for c in corpus])
        chosen = [corpus[i] for i in top_candidates(mean_vector(item.vectors), means, MAX_CANDIDATES)]
    return {
        "candidates": chosen,
        "corpus_size": len(corpus),
        "_summary": f"{len(chosen)} of {len(corpus)} corpus documents selected" + (" (exhaustive)" if deep else ""),
    }


def _semantic(ctx: RunContext, item: TextItem, candidates: list, cross_lingual: bool, top_k: int) -> dict:
    analysis = analyze_document(
        item,
        candidates,
        ctx.engine,
        threshold=ctx.semantic_threshold,
        top_k=top_k,
        encoder=ctx.encoder,
        cross_lingual_requested=cross_lingual,
    )
    data = analysis.to_dict()
    data["_summary"] = (
        f"semantic {analysis.semantic_score:.1f}%, {len(analysis.matches)} matching passages, "
        f"max similarity {analysis.max_similarity:.2f}"
    )
    return data


def _cross_lingual(ctx: RunContext, item: TextItem, analysis: dict) -> dict:
    cross = [m for m in analysis["matches"] if m["match_type"] == "cross_lingual"]
    pairs: dict[str, dict] = {}
    for m in cross:
        key = f"{m['query_language']}->{m['source_language']}"
        entry = pairs.setdefault(key, {"pair": key, "matches": 0, "max_similarity": 0.0, "reliability": set()})
        entry["matches"] += 1
        entry["max_similarity"] = max(entry["max_similarity"], m["similarity"])
        entry["reliability"].add(m["reliability"])
    summary = [{**p, "reliability": sorted(p["reliability"])} for p in pairs.values()]
    status = analysis["cross_lingual_status"]
    note = {
        "unavailable": "Cross-lingual comparison unavailable: the active engine is not multilingual.",
        "no_cross_language_sources": "No documents in other languages were available to compare.",
        "available": f"{len(cross)} cross-lingual passage match(es).",
    }[status]
    return {"status": status, "score": analysis["cross_lingual_score"], "pairs": summary, "_summary": note}


document_extraction_tool = Tool("document_extraction_tool", "Load extracted document text", _extract)
language_detection_tool = Tool("language_detection_tool", "Identify document language", _detect_language)
text_preprocessing_tool = Tool("text_preprocessing_tool", "Segment text into passages", _preprocess)
embedding_generation_tool = Tool("embedding_generation_tool", "Generate passage embeddings", _embed)
document_retrieval_tool = Tool("document_retrieval_tool", "Retrieve candidate source documents", _retrieve)
semantic_similarity_tool = Tool("semantic_similarity_tool", "Passage/document similarity", _semantic)
cross_lingual_comparison_tool = Tool(
    "cross_lingual_comparison_tool", "Summarise cross-language matches", _cross_lingual
)
