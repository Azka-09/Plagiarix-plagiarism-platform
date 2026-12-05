import pytest

from app.analysis.language import detect_language, normalize_for_matching
from tests.conftest import fixture_text

CASES = [
    ("documents/en_original.txt", "en", "high"),
    ("documents/ur_translation.txt", "ur", "high"),
    ("documents/ar_translation.txt", "ar", "high"),
    ("documents/ps_translation.txt", "ps", "high"),
    ("documents/pa_gurmukhi_translation.txt", "pa", "high"),
    ("documents/pa_shahmukhi_translation.txt", "pa", "low"),
    ("documents/skr_translation.txt", "skr", "low"),
    ("documents/bal_translation.txt", "bal", "low"),
]


@pytest.mark.parametrize("path,code,reliability", CASES)
def test_fixture_languages(path, code, reliability):
    """Fixtures are short author-written samples; passing here is not a general accuracy claim."""
    result = detect_language(fixture_text(path))
    assert result.code == code
    assert result.reliability == reliability


def test_short_text_is_undetermined():
    assert detect_language("hi").code == "und"


def test_user_hint_overrides_but_records_detection():
    result = detect_language(fixture_text("documents/ur_translation.txt"), hint="skr")
    assert result.code == "skr" and result.reliability == "user_provided"
    assert result.candidates["detected"] == "ur"


def test_low_resource_languages_flag_model_support():
    assert detect_language(fixture_text("documents/bal_translation.txt")).model_support == "unsupported_related"


def test_arabic_normalisation_unifies_letter_variants():
    assert normalize_for_matching("كتاب يَ") == normalize_for_matching("کتاب ی")
