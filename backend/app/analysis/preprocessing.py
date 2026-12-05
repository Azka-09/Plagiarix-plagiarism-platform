"""Sentence segmentation and passage chunking with character spans into the original text."""

import re
from dataclasses import dataclass

# Sentence terminators: Latin, Arabic question mark, Urdu full stop, Devanagari/Gurmukhi danda.
_SENTENCE_END = re.compile(r"(?<=[.!?؟۔।॥])\s+|\n{2,}")


@dataclass(frozen=True)
class Passage:
    index: int
    text: str
    start: int
    end: int

    @property
    def word_count(self) -> int:
        return len(self.text.split())


def split_sentences(text: str) -> list[tuple[str, int, int]]:
    sentences, cursor = [], 0
    for match in _SENTENCE_END.finditer(text):
        _append(sentences, text, cursor, match.start())
        cursor = match.end()
    _append(sentences, text, cursor, len(text))
    return sentences


def _append(out: list, text: str, start: int, end: int) -> None:
    piece = text[start:end]
    stripped = piece.strip()
    if stripped:
        offset = start + piece.index(stripped)
        out.append((stripped, offset, offset + len(stripped)))


def chunk_passages(text: str, target_words: int = 40, max_words: int = 80) -> list[Passage]:
    """Group consecutive sentences into passages of roughly ``target_words`` words.

    Long sentences are split on word boundaries so a single run-on sentence cannot
    dominate a comparison.
    """
    passages: list[Passage] = []
    buffer: list[tuple[str, int, int]] = []
    words = 0

    def flush() -> None:
        nonlocal buffer, words
        if buffer:
            start, end = buffer[0][1], buffer[-1][2]
            passages.append(Passage(len(passages), text[start:end], start, end))
        buffer, words = [], 0

    for sentence, start, end in split_sentences(text):
        count = len(sentence.split())
        if count > max_words:
            flush()
            for piece in _split_long(sentence, start, max_words):
                buffer = [piece]
                flush()
            continue
        buffer.append((sentence, start, end))
        words += count
        if words >= target_words:
            flush()
    flush()
    return passages


def _split_long(sentence: str, offset: int, max_words: int):
    tokens = list(re.finditer(r"\S+", sentence))
    for i in range(0, len(tokens), max_words):
        group = tokens[i : i + max_words]
        start = offset + group[0].start()
        end = offset + group[-1].end()
        yield (sentence[group[0].start() : group[-1].end()], start, end)


def word_shingles(text: str, size: int = 3) -> set[tuple[str, ...]]:
    tokens = text.split()
    if len(tokens) < size:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + size]) for i in range(len(tokens) - size + 1)}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)
