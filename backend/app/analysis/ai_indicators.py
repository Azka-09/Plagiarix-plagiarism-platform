"""Heuristic AI-writing indicators.

These signals are NOT proof of authorship. Thresholds are hand-set and uncalibrated; no
accuracy figure is claimed. The output is one of three verdicts with the signals behind it.
"""

import math
import re
import statistics
from collections import Counter
from dataclasses import asdict, dataclass, field

from app.analysis.preprocessing import split_sentences

INDICATORS_DETECTED = "indicators_detected"
NO_STRONG_INDICATORS = "no_strong_indicators"
INCONCLUSIVE = "inconclusive"

MIN_WORDS = 150

# Stock phrases over-represented in assistant-style English prose.
_EN_STOCK_PHRASES = [
    "it is important to note",
    "in conclusion",
    "delve into",
    "plays a crucial role",
    "in today's",
    "furthermore",
    "moreover",
    "additionally",
    "overall,",
    "a testament to",
    "it is worth noting",
    "in summary",
    "navigate the",
    "landscape of",
    "pivotal role",
    "multifaceted",
    "foster",
    "seamlessly",
    "ever-evolving",
    "harness the power",
]

LIMITATIONS = [
    "AI-writing detection is unreliable; these are statistical indicators, not proof.",
    "Thresholds are heuristic and have not been calibrated on a validated dataset.",
    "Formal, edited or non-native human writing can trigger indicators (false positives).",
    "Edited or paraphrased AI text may show no indicators (false negatives).",
    "Phrase-based and perplexity signals are English-only; other languages rely on fewer signals.",
]


@dataclass
class AIIndicatorResult:
    verdict: str
    signals: list[dict] = field(default_factory=list)
    triggered: int = 0
    evaluated: int = 0
    word_count: int = 0
    language: str = "und"
    limitations: list[str] = field(default_factory=lambda: list(LIMITATIONS))
    reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class PerplexityScorer:
    """Optional English perplexity from a small causal LM (e.g. GPT-2)."""

    def __init__(self, model_name: str, revision: str | None = None):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._torch = torch
        # Revision is configurable via MODEL_REVISION; unpinned only when the operator leaves it empty.
        self.tokenizer = AutoTokenizer.from_pretrained(model_name, revision=revision)
        self.model = AutoModelForCausalLM.from_pretrained(model_name, revision=revision).eval()

    def perplexity(self, text: str) -> float:
        enc = self.tokenizer(text[:4000], return_tensors="pt", truncation=True, max_length=512)
        with self._torch.no_grad():
            loss = self.model(**enc, labels=enc["input_ids"]).loss
        return float(math.exp(loss.item()))


def _signal(name: str, value: float, threshold: str, triggered: bool, description: str) -> dict:
    return {
        "name": name,
        "value": round(value, 4),
        "threshold": threshold,
        "triggered": triggered,
        "description": description,
    }


def analyze_ai_indicators(text: str, language: str = "und", perplexity_scorer=None) -> AIIndicatorResult:
    words = re.findall(r"\w+", text.lower(), flags=re.UNICODE)
    result = AIIndicatorResult(verdict=INCONCLUSIVE, word_count=len(words), language=language)
    if len(words) < MIN_WORDS:
        result.reason = f"Text has {len(words)} words; at least {MIN_WORDS} are needed for any indication."
        return result

    sentences = [s for s, _, _ in split_sentences(text)]
    lengths = [len(s.split()) for s in sentences if s.split()]
    signals: list[dict] = []

    if len(lengths) >= 5:
        mean = statistics.mean(lengths)
        cv = statistics.pstdev(lengths) / mean if mean else 0.0
        signals.append(
            _signal(
                "sentence_length_burstiness",
                cv,
                "< 0.35",
                cv < 0.35,
                "Low variation in sentence length (uniform rhythm) is more common in generated text.",
            )
        )

    window = words[:1000]
    ttr = len(set(window)) / len(window)
    signals.append(
        _signal(
            "lexical_diversity",
            ttr,
            "< 0.40",
            ttr < 0.40,
            "Type-token ratio over the first 1000 words; low diversity can indicate templated text.",
        )
    )

    trigrams = Counter(zip(words, words[1:], words[2:], strict=False))
    repeated = sum(c for c in trigrams.values() if c > 1) / max(sum(trigrams.values()), 1)
    signals.append(
        _signal(
            "phrase_repetition",
            repeated,
            "> 0.12",
            repeated > 0.12,
            "Share of word trigrams that recur within the document.",
        )
    )

    if language == "en":
        lowered = text.lower()
        hits = sum(lowered.count(p) for p in _EN_STOCK_PHRASES)
        rate = hits / (len(words) / 100)
        signals.append(
            _signal(
                "stock_phrase_rate",
                rate,
                "> 0.8 per 100 words",
                rate > 0.8,
                "Frequency of phrases typical of assistant-style prose.",
            )
        )
        if perplexity_scorer is not None:
            ppl = perplexity_scorer.perplexity(text)
            signals.append(
                _signal(
                    "language_model_perplexity",
                    ppl,
                    "< 25",
                    ppl < 25,
                    "Very predictable text (low perplexity under a small language model).",
                )
            )

    triggered = sum(1 for s in signals if s["triggered"])
    result.signals, result.triggered, result.evaluated = signals, triggered, len(signals)
    if len(signals) < 3:
        result.reason = "Too few signals could be evaluated for this text."
    elif triggered >= max(2, math.ceil(len(signals) / 2)):
        result.verdict = INDICATORS_DETECTED
        result.reason = f"{triggered} of {len(signals)} heuristic signals were triggered."
    elif triggered == 0:
        result.verdict = NO_STRONG_INDICATORS
        result.reason = "None of the heuristic signals were triggered."
    else:
        result.reason = f"Mixed evidence: {triggered} of {len(signals)} signals triggered."
    return result
