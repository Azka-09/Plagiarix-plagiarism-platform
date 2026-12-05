"""Embedding engines behind a shared, load-once model manager.

* ``TransformerEngine`` – multilingual Sentence-Transformers model; supports cross-lingual matching.
* ``LexicalEngine`` – character n-gram hashing; used when no model is available. It detects
  copied and lightly edited text but NOT paraphrases across languages, so it reports
  ``cross_lingual = False`` and callers must mark cross-lingual analysis as unavailable.
"""

import hashlib
import logging
import threading
from pathlib import Path
from typing import Protocol

import numpy as np
from scipy import sparse

from app.analysis.language import normalize_for_matching

log = logging.getLogger(__name__)


class EmbeddingEngine(Protocol):
    name: str
    kind: str
    cross_lingual: bool
    threshold: float

    def encode(self, texts: list[str]): ...


class TransformerEngine:
    kind = "transformer"
    cross_lingual = True

    def __init__(self, model_name: str, threshold: float, revision: str | None = None):
        from sentence_transformers import SentenceTransformer

        self.name = model_name
        self.threshold = threshold
        self._model = SentenceTransformer(model_name, revision=revision)
        self._lock = threading.Lock()

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 1), dtype=np.float32)
        with self._lock:
            vectors = self._model.encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vectors, dtype=np.float32)


class LexicalEngine:
    kind = "lexical"
    cross_lingual = False
    name = "lexical-char-ngram-fallback"

    def __init__(self, threshold: float):
        from sklearn.feature_extraction.text import HashingVectorizer

        self.threshold = threshold
        self._vectorizer = HashingVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            n_features=2**18,
            alternate_sign=False,
            norm="l2",
        )

    def encode(self, texts: list[str]) -> sparse.csr_matrix:
        return self._vectorizer.transform([normalize_for_matching(t) for t in texts]).astype(np.float32)


def cosine_matrix(a, b) -> np.ndarray:
    """Cosine similarity of row-normalised matrices (dense or sparse)."""
    if a.shape[0] == 0 or b.shape[0] == 0:
        return np.zeros((a.shape[0], b.shape[0]), dtype=np.float32)
    product = a @ b.T
    if sparse.issparse(product):
        product = product.toarray()
    return np.clip(np.asarray(product, dtype=np.float32), -1.0, 1.0)


def mean_vector(matrix):
    if matrix.shape[0] == 0:
        return matrix
    vec = np.asarray(matrix.mean(axis=0)).reshape(1, -1).astype(np.float32)
    norm = np.linalg.norm(vec)
    vec = vec / norm if norm else vec
    return sparse.csr_matrix(vec) if sparse.issparse(matrix) else vec


def stack(matrices: list):
    if not matrices:
        return None
    if sparse.issparse(matrices[0]):
        return sparse.vstack(matrices).tocsr()
    return np.vstack(matrices)


class EmbeddingCache:
    """Disk cache keyed by engine name and passage texts, so corpus documents are embedded once."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, engine: EmbeddingEngine, texts: list[str]) -> Path:
        digest = hashlib.sha256(("\x1f".join([engine.name, *texts])).encode("utf-8")).hexdigest()
        return self.directory / f"{digest}.npz"

    def encode(self, engine: EmbeddingEngine, texts: list[str]):
        path = self._path(engine, texts)
        if path.exists():
            try:
                return _load(path)
            except Exception:  # corrupt cache entries are recomputed
                path.unlink(missing_ok=True)
        vectors = engine.encode(texts)
        _save(path, vectors)
        return vectors


def _save(path: Path, vectors) -> None:
    if sparse.issparse(vectors):
        sparse.save_npz(path, vectors)
    else:
        np.savez_compressed(path, dense=vectors)


def _load(path: Path):
    with np.load(path, allow_pickle=False) as data:
        if "dense" in data.files:
            return data["dense"]
    return sparse.load_npz(path).tocsr()


class ModelManager:
    """Loads the embedding engine once per process and remembers why a fallback was used."""

    def __init__(self) -> None:
        self._engine: EmbeddingEngine | None = None
        self._fallback_reason: str | None = None
        self._lock = threading.Lock()
        self._perplexity = None
        self._perplexity_loaded = False

    def get_engine(self) -> EmbeddingEngine:
        if self._engine is None:
            with self._lock:
                if self._engine is None:
                    self._engine = self._load_engine()
        return self._engine

    def _load_engine(self) -> EmbeddingEngine:
        from app.core.config import get_settings

        settings = get_settings()
        if settings.embedding_backend == "lexical":
            self._fallback_reason = "Lexical engine selected in configuration."
            return LexicalEngine(settings.lexical_threshold)
        try:
            engine = TransformerEngine(settings.model_name, settings.semantic_threshold, settings.model_revision)
            log.info("Loaded embedding model %s", settings.model_name)
            return engine
        except Exception as exc:
            if settings.embedding_backend == "transformer":
                raise
            self._fallback_reason = (
                f"Could not load '{settings.model_name}' ({type(exc).__name__}). "
                "Using the lexical fallback: paraphrase and cross-lingual detection are unavailable."
            )
            log.warning(self._fallback_reason)
            return LexicalEngine(settings.lexical_threshold)

    def set_engine(self, engine: EmbeddingEngine | None, fallback_reason: str | None = None) -> None:
        with self._lock:
            self._engine = engine
            self._fallback_reason = fallback_reason

    @property
    def fallback_reason(self) -> str | None:
        return self._fallback_reason

    def status(self) -> dict:
        engine = self._engine
        return {
            "loaded": engine is not None,
            "engine": engine.name if engine else None,
            "kind": engine.kind if engine else None,
            "cross_lingual": engine.cross_lingual if engine else None,
            "threshold": engine.threshold if engine else None,
            "fallback_reason": self._fallback_reason,
        }

    def get_perplexity_scorer(self):
        """Optional causal LM for an English-only perplexity signal; ``None`` when unavailable."""
        from app.core.config import get_settings

        if self._perplexity_loaded:
            return self._perplexity
        with self._lock:
            if not self._perplexity_loaded:
                name = get_settings().ai_perplexity_model
                if name:
                    try:
                        from app.analysis.ai_indicators import PerplexityScorer

                        self._perplexity = PerplexityScorer(name)
                    except Exception as exc:
                        log.warning("Perplexity model unavailable: %s", exc)
                self._perplexity_loaded = True
        return self._perplexity


model_manager = ModelManager()
