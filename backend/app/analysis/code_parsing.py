"""Parse source code into normalised token streams, AST node sequences, functions and statements.

Code is only parsed, never executed. Python uses the standard-library ``ast``/``tokenize``;
other languages use Tree-sitter, with a Pygments lexer as a last-resort tokenizer.
"""

import ast
import builtins
import hashlib
import io
import keyword
import logging
import tokenize
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

TREE_SITTER_LANGS = {"java", "c", "cpp", "javascript", "typescript", "go"}

_FUNCTION_NODES = {
    "function_definition",
    "method_declaration",
    "constructor_declaration",
    "function_declaration",
    "method_definition",
    "arrow_function",
    "function_expression",
}
_IDENTIFIER_NODES = {
    "identifier",
    "field_identifier",
    "type_identifier",
    "property_identifier",
    "shorthand_property_identifier",
    "package_identifier",
    "namespace_identifier",
}
_PY_BUILTINS = set(dir(builtins))


@dataclass
class Token:
    value: str
    line: int


@dataclass
class FunctionUnit:
    name: str
    start_line: int
    end_line: int
    tokens: list[str]
    node_types: list[str]


@dataclass
class ParsedCode:
    language: str
    parser: str  # python-ast | tree-sitter | pygments
    tokens: list[Token]
    node_types: list[str]
    functions: list[FunctionUnit] = field(default_factory=list)
    statements: list[tuple[str, int]] = field(default_factory=list)  # (hash, line)
    errors: list[str] = field(default_factory=list)
    line_count: int = 0

    @property
    def token_values(self) -> list[str]:
        return [t.value for t in self.tokens]


def _digest(parts: list[str]) -> str:
    return hashlib.sha1(" ".join(parts).encode("utf-8"), usedforsecurity=False).hexdigest()[:16]


# --------------------------------------------------------------------------- Python


class _NameNormalizer(ast.NodeTransformer):
    """Replace identifiers and literals so renaming and constant changes do not matter."""

    def visit_Name(self, node):
        return ast.copy_location(ast.Name(id="ID", ctx=node.ctx), node)

    def visit_arg(self, node):
        node.arg = "ID"
        node.annotation = None
        return node

    def visit_Attribute(self, node):
        self.generic_visit(node)
        node.attr = "ATTR"
        return node

    def visit_Constant(self, node):
        return ast.copy_location(ast.Constant(value=type(node.value).__name__), node)

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        node.name = "FN"
        return node

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        self.generic_visit(node)
        node.name = "CLS"
        return node


def _python_tokens(source: str) -> list[Token]:
    tokens: list[Token] = []
    skip = {
        tokenize.COMMENT,
        tokenize.NL,
        tokenize.NEWLINE,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.ENCODING,
        tokenize.ENDMARKER,
    }
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type in skip:
                continue
            if tok.type == tokenize.NAME:
                value = tok.string if keyword.iskeyword(tok.string) or tok.string in _PY_BUILTINS else "ID"
            elif tok.type == tokenize.NUMBER:
                value = "NUM"
            elif tok.type == tokenize.STRING or tok.type in _fstring_types():
                value = "STR"
            else:
                value = tok.string
            tokens.append(Token(value, tok.start[0]))
    except (tokenize.TokenError, IndentationError, SyntaxError) as exc:
        log.debug("Python tokenize stopped early: %s", exc)
    return tokens


def _fstring_types() -> set[int]:
    return {getattr(tokenize, n) for n in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END") if hasattr(tokenize, n)}


def _node_types(tree: ast.AST) -> list[str]:
    return [type(n).__name__ for n in ast.walk(tree) if not isinstance(n, (ast.Load, ast.Store, ast.Del))]


def _parse_python(source: str) -> ParsedCode:
    tokens = _python_tokens(source)
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        parsed = _parse_pygments(source, "python")
        parsed.errors.append(f"Python syntax error at line {exc.lineno}; used token comparison only.")
        return parsed

    functions = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno)
            fn_tokens = [t.value for t in tokens if node.lineno <= t.line <= end]
            functions.append(FunctionUnit(node.name, node.lineno, end, fn_tokens, _node_types(node)))

    normalized = _NameNormalizer().visit(ast.parse(source))
    statements = [
        (_digest([ast.dump(stmt, annotate_fields=False)]), stmt.lineno)
        for stmt in ast.walk(normalized)
        if isinstance(stmt, ast.stmt) and not hasattr(stmt, "body")
    ]
    return ParsedCode("python", "python-ast", tokens, _node_types(tree), functions, statements)


# --------------------------------------------------------------------------- Tree-sitter


def _parse_tree_sitter(source: str, language: str) -> ParsedCode:
    from tree_sitter_language_pack import get_parser

    data = source.encode("utf-8")
    tree = get_parser(language).parse(data)
    tokens: list[Token] = []
    node_types: list[str] = []
    functions: list[FunctionUnit] = []
    statements: list[tuple[str, int]] = []

    def leaf_value(node) -> str | None:
        if "comment" in node.type:
            return None
        if node.type in _IDENTIFIER_NODES:
            return "ID"
        if any(s in node.type for s in ("literal", "string", "number", "char")):
            return "LIT"
        return node.type

    def walk(node) -> None:
        if node.is_named:
            node_types.append(node.type)
        if node.child_count == 0 or node.type in ("string_literal", "string", "template_string"):
            value = leaf_value(node)
            if value:
                tokens.append(Token(value, node.start_point[0] + 1))
            return
        for child in node.children:
            walk(child)

    walk(tree.root_node)

    def collect(node) -> None:
        if node.type in _FUNCTION_NODES:
            start, end = node.start_point[0] + 1, node.end_point[0] + 1
            sub_types: list[str] = []
            _named_types(node, sub_types)
            functions.append(
                FunctionUnit(
                    _function_name(node, data),
                    start,
                    end,
                    [t.value for t in tokens if start <= t.line <= end],
                    sub_types,
                )
            )
        if _is_simple_statement(node):
            line = node.start_point[0] + 1
            end = node.end_point[0] + 1
            statements.append((_digest([t.value for t in tokens if line <= t.line <= end]), line))
        for child in node.named_children:
            collect(child)

    collect(tree.root_node)
    errors = ["Parser reported syntax errors; results may be partial."] if tree.root_node.has_error else []
    return ParsedCode(language, "tree-sitter", tokens, node_types, functions, statements, errors)


def _named_types(node, out: list[str]) -> None:
    if node.is_named:
        out.append(node.type)
    for child in node.children:
        _named_types(child, out)


def _is_simple_statement(node) -> bool:
    if not (node.type.endswith("_statement") or node.type.endswith("declaration")):
        return False
    if node.type in _FUNCTION_NODES or "class" in node.type:
        return False
    return not any(
        c.type.endswith("_statement") or c.type in ("block", "compound_statement") for c in node.named_children
    )


def _function_name(node, data: bytes) -> str:
    name = node.child_by_field_name("name")
    if name is None:
        declarator = node.child_by_field_name("declarator")
        while declarator is not None and declarator.child_by_field_name("declarator") is not None:
            declarator = declarator.child_by_field_name("declarator")
        name = declarator
    if name is None:
        return "<anonymous>"
    return data[name.start_byte : name.end_byte].decode("utf-8", "replace")[:80]


# --------------------------------------------------------------------------- Pygments fallback


def _parse_pygments(source: str, language: str) -> ParsedCode:
    from pygments.lexers import get_lexer_by_name
    from pygments.token import Comment, Keyword, Literal, Name, Operator, Punctuation, Text

    lexer = get_lexer_by_name({"cpp": "cpp", "c": "c"}.get(language, language))
    tokens: list[Token] = []
    line = 1
    for ttype, value in lexer.get_tokens(source):
        newlines = value.count("\n")
        if ttype in Comment or ttype in Text or not value.strip():
            line += newlines
            continue
        if ttype in Name:
            tok = "ID"
        elif ttype in Literal:
            tok = "LIT"
        elif ttype in Keyword or ttype in Operator or ttype in Punctuation:
            tok = value.strip()
        else:
            tok = value.strip()
        tokens.append(Token(tok, line))
        line += newlines
    by_line: dict[int, list[str]] = {}
    for tok in tokens:
        by_line.setdefault(tok.line, []).append(tok.value)
    statements = [(_digest(v), ln) for ln, v in by_line.items() if len(v) >= 3]
    return ParsedCode(language, "pygments", tokens, [], [], statements)


def parse_code(source: str, language: str) -> ParsedCode:
    if language == "python":
        parsed = _parse_python(source)
    elif language in TREE_SITTER_LANGS:
        try:
            parsed = _parse_tree_sitter(source, language)
        except Exception as exc:  # grammar missing/offline: degrade to lexical tokens
            log.warning("Tree-sitter unavailable for %s: %s", language, exc)
            parsed = _parse_pygments(source, language)
            parsed.errors.append("Tree-sitter grammar unavailable; structural comparison skipped.")
    else:
        parsed = _parse_pygments(source, language)
    parsed.line_count = source.count("\n") + 1
    return parsed


def detect_code_language(filename: str, source: str) -> str | None:
    from app.analysis.extraction import CODE_EXTENSIONS, file_extension

    by_ext = CODE_EXTENSIONS.get(file_extension(filename))
    if by_ext:
        return by_ext
    try:
        from pygments.lexers import guess_lexer

        alias = guess_lexer(source).aliases[0]
    except Exception:
        return None
    return alias if alias in set(CODE_EXTENSIONS.values()) else None
