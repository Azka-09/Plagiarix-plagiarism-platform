import pytest

from app.analysis.code_parsing import parse_code
from app.analysis.code_similarity import compare_code, compatible
from tests.conftest import fixture_text


def parsed(name, language):
    return parse_code(fixture_text(f"code/{name}"), language)


def test_python_renaming_and_formatting_detected():
    result = compare_code(parsed("python_original.py", "python"), parsed("python_renamed.py", "python"))
    assert result.score > 85
    assert result.token_similarity > 0.9
    assert any(f["renamed"] for f in result.function_matches)


def test_python_reordered_functions_detected():
    result = compare_code(parsed("python_original.py", "python"), parsed("python_reordered.py", "python"))
    assert result.score > 70 and result.statement_overlap > 0.9


def test_python_unrelated_low():
    result = compare_code(parsed("python_original.py", "python"), parsed("python_unrelated.py", "python"))
    assert result.score < 25 and not result.function_matches


@pytest.mark.parametrize(
    "original,modified,unrelated,language",
    [
        ("java_original.java", "java_modified.java", "java_unrelated.java", "java"),
        ("c_original.c", "c_modified.c", "c_unrelated.c", "c"),
        ("js_original.js", "js_modified.js", "js_unrelated.js", "javascript"),
    ],
)
def test_tree_sitter_languages(original, modified, unrelated, language):
    a = parsed(original, language)
    if a.parser != "tree-sitter":
        pytest.skip("Tree-sitter grammar not available offline")
    assert compare_code(a, parsed(modified, language)).score > 75
    assert compare_code(a, parsed(unrelated, language)).score < 30


def test_python_ast_normalises_identifiers():
    a = parse_code("def f(a, b):\n    return a + b\n", "python")
    b = parse_code("def add(x, y):\n    # comment\n    return x+y\n", "python")
    assert a.token_values == b.token_values
    assert a.statements[0][0] == b.statements[0][0]


def test_syntax_error_falls_back_to_tokens():
    result = parse_code("def broken(:\n  pass", "python")
    assert result.parser == "pygments" and result.errors


def test_uploaded_code_is_never_executed(tmp_path):
    marker = tmp_path / "pwned"
    source = f"import os\nos.system('touch {marker}')\nopen('{marker}', 'w').write('x')\n"
    parse_code(source, "python")
    assert not marker.exists()


def test_language_compatibility():
    assert compatible("c", "cpp") and compatible("javascript", "typescript")
    assert not compatible("python", "java")
