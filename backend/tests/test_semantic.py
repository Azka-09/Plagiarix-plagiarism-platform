from app.analysis.embeddings import EmbeddingCache, LexicalEngine
from app.analysis.preprocessing import chunk_passages
from app.analysis.semantic import TextItem, analyze_document, compare_pair
from tests.conftest import ConceptEncoder, fixture_text

lexical = LexicalEngine(0.55)


def item(id_, path, language):
    return TextItem(id=id_, label=path, text=fixture_text(f"documents/{path}"), language=language)


def test_passage_spans_point_into_text():
    text = fixture_text("documents/ai_style_sample.txt")
    for p in chunk_passages(text):
        assert text[p.start : p.end] == p.text


def test_copied_text_detected_as_exact():
    result = analyze_document(item(1, "en_copied.txt", "en"), [item(2, "en_original.txt", "en")], lexical)
    assert result.semantic_score > 80
    assert {m.match_type for m in result.matches} == {"exact"}
    assert result.sources[0]["source_id"] == 2


def test_unrelated_text_not_matched():
    result = analyze_document(item(1, "en_unrelated.txt", "en"), [item(2, "en_original.txt", "en")], lexical)
    assert result.semantic_score == 0 and not result.matches


def test_lexical_engine_reports_cross_lingual_unavailable():
    result = analyze_document(item(1, "ur_translation.txt", "ur"), [item(2, "en_original.txt", "en")], lexical)
    assert result.cross_lingual_score is None
    assert result.cross_lingual_status == "unavailable"
    assert any("cross-lingual detection is unavailable" in lim for lim in result.limitations)


def test_cross_lingual_match_with_multilingual_encoder():
    result = analyze_document(item(1, "ur_translation.txt", "ur"), [item(2, "en_original.txt", "en")], ConceptEncoder())
    assert result.cross_lingual_status == "available"
    assert result.cross_lingual_score > 50
    match = result.matches[0]
    assert match.match_type == "cross_lingual" and match.query_language == "ur" and match.source_language == "en"
    assert "Urdu" in match.explanation


def test_cross_lingual_unrelated_not_matched():
    result = analyze_document(item(1, "ur_unrelated.txt", "ur"), [item(2, "en_original.txt", "en")], ConceptEncoder())
    assert result.cross_lingual_score == 0


def test_low_resource_language_marks_reliability_low():
    query = TextItem(1, "bal", fixture_text("documents/ur_translation.txt"), language="bal", language_reliability="low")
    result = analyze_document(query, [item(2, "en_original.txt", "en")], ConceptEncoder())
    assert all(m.reliability == "low" for m in result.matches)
    assert any("Balochi" in lim for lim in result.limitations)


def test_no_corpus_gives_zero_with_limitation():
    result = analyze_document(item(1, "en_original.txt", "en"), [], lexical)
    assert result.semantic_score == 0 and "No comparison documents" in result.limitations[-1]


def test_compare_pair_returns_aligned_spans():
    result = compare_pair(item(1, "en_copied.txt", "en"), item(2, "en_original.txt", "en"), lexical)
    m = result["matches"][0]
    assert result["left"]["text"][m["query_span"][0] : m["query_span"][1]] == m["query_text"]
    assert result["right"]["text"][m["source_span"][0] : m["source_span"][1]] == m["source_text"]


def test_embedding_cache_round_trip(tmp_path):
    cache = EmbeddingCache(tmp_path)
    first = cache.encode(lexical, ["some text here"])
    second = cache.encode(lexical, ["some text here"])
    assert (first != second).nnz == 0
    assert len(list(tmp_path.iterdir())) == 1
