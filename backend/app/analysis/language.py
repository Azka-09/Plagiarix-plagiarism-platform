"""Script- and marker-based language identification for the project's target languages.

Arabic-script languages share most letters, so detection relies on distinctive letters and
function words. Punjabi (Shahmukhi), Saraiki and Balochi are close to Urdu in writing and are
reported with LOW reliability: the result is a best guess, not a certainty.
"""

import re
import unicodedata
from dataclasses import asdict, dataclass, field

LANGUAGES: dict[str, dict] = {
    "en": {"name": "English", "script": "Latin"},
    "ur": {"name": "Urdu", "script": "Arabic (Nastaliq)"},
    "ps": {"name": "Pashto", "script": "Arabic"},
    "pa": {"name": "Punjabi", "script": "Gurmukhi / Shahmukhi"},
    "bal": {"name": "Balochi", "script": "Arabic"},
    "skr": {"name": "Saraiki", "script": "Arabic"},
    "ar": {"name": "Arabic", "script": "Arabic"},
}

# Coverage of the default embedding model (LaBSE, 109 training languages).
# Balochi and Saraiki are NOT LaBSE training languages; their vectors rely on overlap with
# Urdu/Punjabi/Persian and must be treated as low-confidence.
MODEL_LANGUAGE_SUPPORT: dict[str, str] = {
    "en": "supported",
    "ur": "supported",
    "ar": "supported",
    "pa": "supported",
    "ps": "supported",
    "skr": "unsupported_related",
    "bal": "unsupported_related",
}

_ARABIC_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))
_GURMUKHI = (0x0A00, 0x0A7F)

_DISTINCT_LETTERS = {
    "ps": set("ټډړښږځڅګۍېڼ"),
    "skr": set("ٻڄݙڳݨ"),
    "ar": set("ةىك"),  # teh marbuta, alef maksura, Arabic kaf
    "ur": set("ٹڈڑںےھ"),  # shared by Urdu, Shahmukhi, Saraiki, Balochi
}

_FUNCTION_WORDS = {
    "ur": {"کا", "کی", "کے", "کو", "میں", "ہے", "ہیں", "اور", "سے", "نے", "یہ", "کہ"},
    "pa": {"دا", "دی", "دے", "نوں", "وچ", "اے", "تے", "ہن", "ایہہ", "توں"},
    "skr": {"کوں", "دا", "دی", "دے", "وچ", "ہِن", "ہن", "اِچ", "تے", "ہے"},
    "bal": {"انت", "اِنت", "گوں", "پہ", "ءِ", "ءَ", "بیت", "کنت", "منی", "اے"},
    "ps": {"د", "په", "او", "چې", "دی", "دا", "کې", "ته", "سره", "شوی"},
    "ar": {"في", "من", "على", "إلى", "الذي", "التي", "هذا", "هذه", "أن", "عن"},
}

_EN_STOPWORDS = {
    "the",
    "of",
    "and",
    "to",
    "in",
    "is",
    "that",
    "it",
    "for",
    "on",
    "with",
    "as",
    "are",
    "this",
    "be",
    "by",
    "an",
    "was",
    "can",
    "from",
    "or",
    "which",
    "has",
    "have",
    "not",
}

_ARABIC_DIACRITICS = re.compile(r"[ً-ٰٟۖ-ۭـ]")
_WORD_RE = re.compile(r"[\w؀-ۿݐ-ݿ]+", re.UNICODE)


@dataclass
class LanguageResult:
    code: str
    name: str
    confidence: float
    reliability: str  # high | medium | low
    script: str
    model_support: str
    notes: list[str] = field(default_factory=list)
    candidates: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _script_counts(text: str) -> dict[str, int]:
    counts = {"latin": 0, "arabic": 0, "gurmukhi": 0, "other": 0}
    for ch in text:
        if not ch.isalpha():
            continue
        cp = ord(ch)
        if any(lo <= cp <= hi for lo, hi in _ARABIC_RANGES):
            counts["arabic"] += 1
        elif _GURMUKHI[0] <= cp <= _GURMUKHI[1]:
            counts["gurmukhi"] += 1
        elif ch.isascii() or unicodedata.name(ch, "").startswith("LATIN"):
            counts["latin"] += 1
        else:
            counts["other"] += 1
    return counts


def _result(code: str, confidence: float, reliability: str, notes=None, candidates=None):
    meta = LANGUAGES.get(code, {"name": "Other / unknown", "script": "unknown"})
    return LanguageResult(
        code=code,
        name=meta["name"],
        confidence=round(confidence, 3),
        reliability=reliability,
        script=meta["script"],
        model_support=MODEL_LANGUAGE_SUPPORT.get(code, "unknown"),
        notes=notes or [],
        candidates=candidates or {},
    )


def _detect_arabic_script(text: str) -> LanguageResult:
    letters = [ch for ch in text if ch.isalpha()]
    total = max(len(letters), 1)
    words = _WORD_RE.findall(text)
    word_total = max(len(words), 1)

    scores: dict[str, float] = {}
    for lang in ("ur", "pa", "skr", "bal", "ps", "ar"):
        fw_hits = sum(1 for w in words if w in _FUNCTION_WORDS[lang]) / word_total
        scores[lang] = fw_hits * 4.0

    letter_rate = {k: sum(1 for c in letters if c in v) / total for k, v in _DISTINCT_LETTERS.items()}
    scores["ps"] += letter_rate["ps"] * 40
    scores["skr"] += letter_rate["skr"] * 60
    article_rate = sum(1 for w in words if w.startswith("ال") and len(w) > 3) / word_total
    scores["ar"] += letter_rate["ar"] * 25 + article_rate * 4 - letter_rate["ur"] * 25 - letter_rate["ps"] * 25
    for lang in ("ur", "pa", "skr", "bal"):
        scores[lang] += letter_rate["ur"] * 10
    if "ءِ" in text or "ءَ" in text:
        scores["bal"] += 0.6

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best, best_score = ranked[0]
    runner_up = ranked[1][1]
    if best_score <= 0:
        return _result("ur", 0.3, "low", ["Arabic script detected but no distinctive markers."])

    margin = (best_score - runner_up) / (best_score + 1e-9)
    confidence = min(0.95, 0.5 + margin * 0.5)
    candidates = {k: round(v, 3) for k, v in ranked}
    notes: list[str] = []

    if best in ("pa", "skr", "bal"):
        reliability = "low"
        confidence = min(confidence, 0.7)
        notes.append(
            f"{LANGUAGES[best]['name']} in Arabic script is close to Urdu; "
            "identification is heuristic and should be confirmed by a reader."
        )
    elif best == "ps" and letter_rate["ps"] > 0.01 or best in ("ur", "ar") and margin > 0.3:
        reliability = "high"
    else:
        reliability = "medium"
    return _result(best, confidence, reliability, notes, candidates)


def detect_language(text: str, hint: str | None = None) -> LanguageResult:
    sample = text[:20000]
    counts = _script_counts(sample)
    alpha = sum(counts.values())

    if alpha < 10:
        result = _result("und", 0.0, "low", ["Too little text to identify the language."])
    else:
        dominant = max(counts, key=counts.get)
        share = counts[dominant] / alpha
        if dominant == "gurmukhi":
            result = _result("pa", min(0.99, share), "high", ["Gurmukhi script."])
        elif dominant == "arabic":
            result = _arabic_or_mixed(sample, share)
        elif dominant == "latin":
            words = [w.lower() for w in re.findall(r"[A-Za-z']+", sample)]
            ratio = sum(1 for w in words if w in _EN_STOPWORDS) / max(len(words), 1)
            if ratio >= 0.12:
                result = _result("en", min(0.98, 0.6 + ratio), "high")
            else:
                result = _result(
                    "other",
                    0.4,
                    "low",
                    ["Latin script without English markers (possibly romanised Urdu or another language)."],
                )
        else:
            result = _result("other", 0.5, "low", ["Script is outside the supported languages."])

    if hint and hint in LANGUAGES and hint != result.code:
        result.notes.append(f"User indicated '{LANGUAGES[hint]['name']}'; detector suggested '{result.name}'.")
        detected = result.code
        result = _result(hint, 1.0, "user_provided", result.notes, {"detected": detected})
    return result


def _arabic_or_mixed(sample: str, share: float) -> LanguageResult:
    result = _detect_arabic_script(sample)
    if share < 0.7:
        result.notes.append("Document mixes scripts; language reflects the majority script.")
        result.reliability = "low" if result.reliability != "high" else "medium"
    return result


def normalize_for_matching(text: str) -> str:
    """Aggressive normalisation for lexical comparison only (embeddings get the original text)."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = _ARABIC_DIACRITICS.sub("", text)
    text = text.translate(str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ة": "ہ", "أ": "ا", "إ": "ا", "آ": "ا"}))
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()
