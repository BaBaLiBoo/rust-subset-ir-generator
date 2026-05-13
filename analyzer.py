from __future__ import annotations

import json
from dataclasses import dataclass, field

from ast_visualizer import create_text_tree
from ir import Quadruple
from myLexer import Lexer
from myParser import ParseError, Parser
from semantic import SemanticAnalyzer


@dataclass
class AnalysisResult:
    ok: bool
    output: str
    ast: dict | None = None
    quads: list[Quadruple] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def lex_source(source: str) -> AnalysisResult:
    lexer = Lexer()
    tokens, errors = lexer.tokenize(source)
    if errors:
        lines = [f"词法错误: {err.message} (line {err.line}, col {err.col})" for err in errors]
        return AnalysisResult(False, "\n".join(lines), None, errors=lines)

    token_lines = [f"{tk.line}:{tk.col}\t{tk.kind.value}\t{tk.lexeme!r}" for tk in tokens]
    return AnalysisResult(True, "\n".join(token_lines), None)


def parse_source(source: str, with_ast: bool = False, visual_ast: bool = False) -> AnalysisResult:
    lexer = Lexer()
    tokens, errors = lexer.tokenize(source)
    if errors:
        lines = [f"词法错误: {err.message} (line {err.line}, col {err.col})" for err in errors]
        return AnalysisResult(False, "\n".join(lines), None, errors=lines)

    parser = Parser()
    try:
        ast = parser.parse(tokens)
    except ParseError as err:
        message = f"语法错误: {err.message} (line {err.line}, col {err.col})"
        return AnalysisResult(False, message, None, errors=[message])

    if with_ast:
        if visual_ast:
            tree_output = create_text_tree(ast, use_unicode=True)
            output = "Parse succeeded.\n\n" + "=" * 50 + "\n"
            output += "AST 可视化树状结构\n"
            output += "=" * 50 + "\n\n"
            output += tree_output
        else:
            output = "Parse succeeded.\n\n" + json.dumps(ast, ensure_ascii=False, indent=2)
        return AnalysisResult(True, output, ast)
    return AnalysisResult(True, "Parse succeeded.", ast)


def analyze_source(source: str, with_ir: bool = True) -> AnalysisResult:
    parsed = parse_source(source, with_ast=False)
    if not parsed.ok:
        return parsed

    analyzer = SemanticAnalyzer()
    result = analyzer.analyze(parsed.ast)
    quads = result["quads"] if with_ir else []
    errors = result["errors"]
    warnings = result["warnings"]

    if errors:
        output = "Semantic Error:\n" + "\n".join(errors)
        if warnings:
            output += "\n\nWarnings:\n" + "\n".join(warnings)
        return AnalysisResult(False, output, parsed.ast, quads, errors, warnings)

    output = "Semantic analysis succeeded."
    if warnings:
        output += "\n\nWarnings:\n" + "\n".join(warnings)
    if with_ir:
        output += "\n\nQuadruples:\n"
        output += "\n".join(f"{i}: {quad}" for i, quad in enumerate(quads))
    return AnalysisResult(True, output, parsed.ast, quads, [], warnings)
