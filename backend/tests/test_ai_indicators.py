from app.analysis.ai_indicators import INCONCLUSIVE, INDICATORS_DETECTED, NO_STRONG_INDICATORS, analyze_ai_indicators
from tests.conftest import fixture_text


def test_short_text_inconclusive():
    result = analyze_ai_indicators("Too short to judge.", "en")
    assert result.verdict == INCONCLUSIVE and "150" in result.reason


def test_assistant_style_fixture_triggers_indicators():
    result = analyze_ai_indicators(fixture_text("documents/ai_style_sample.txt"), "en")
    assert result.verdict == INDICATORS_DETECTED


def test_informal_fixture_does_not_trigger():
    result = analyze_ai_indicators(fixture_text("documents/human_style_sample.txt"), "en")
    assert result.verdict in (NO_STRONG_INDICATORS, INCONCLUSIVE)
    assert result.verdict != INDICATORS_DETECTED


def test_result_never_contains_probability_and_always_has_limitations():
    result = analyze_ai_indicators(fixture_text("documents/ai_style_sample.txt"), "en").to_dict()
    assert "probability" not in result and "confidence" not in result
    assert any("not proof" in lim for lim in result["limitations"])


def test_non_english_uses_fewer_signals():
    text = (fixture_text("documents/ur_translation.txt") + " ") * 4
    result = analyze_ai_indicators(text, "ur")
    assert all(s["name"] != "stock_phrase_rate" for s in result.signals)
