import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analyzer import analyze_source
from myLexer import Lexer
from myParser import ParseError, Parser
from tokenType import TokenKind


class LexerTests(unittest.TestCase):
    def setUp(self):
        self.lexer = Lexer()

    def kinds(self, src: str):
        tks, errs = self.lexer.tokenize(src)
        self.assertFalse(errs)
        return [t.kind for t in tks[:-1]]

    def test_if123_identifier(self):
        ks = self.kinds("if123")
        self.assertEqual(ks, [TokenKind.IDENTIFIER])

    def test_if_equal_number(self):
        ks = self.kinds("if=123")
        self.assertEqual(ks, [TokenKind.KW_IF, TokenKind.ASSIGN, TokenKind.INTEGER])

    def test_multi_char_ops(self):
        ks = self.kinds("== >= <= != -> ..")
        self.assertEqual(
            ks,
            [TokenKind.EQ, TokenKind.GE, TokenKind.LE, TokenKind.NE, TokenKind.ARROW, TokenKind.DOT_DOT],
        )

    def test_comments_and_whitespace(self):
        ks = self.kinds("// one\n  let /*two*/ mut a:i32;")
        self.assertEqual(
            ks,
            [
                TokenKind.KW_LET,
                TokenKind.KW_MUT,
                TokenKind.IDENTIFIER,
                TokenKind.COLON,
                TokenKind.KW_I32,
                TokenKind.SEMI,
            ],
        )

    def test_keywords_vs_identifiers(self):
        ks = self.kinds("if ifa while while_1 else for in loop break continue")
        self.assertEqual(
            ks,
            [
                TokenKind.KW_IF,
                TokenKind.IDENTIFIER,
                TokenKind.KW_WHILE,
                TokenKind.IDENTIFIER,
                TokenKind.KW_ELSE,
                TokenKind.KW_FOR,
                TokenKind.KW_IN,
                TokenKind.KW_LOOP,
                TokenKind.KW_BREAK,
                TokenKind.KW_CONTINUE,
            ],
        )

    def test_mut_and_i32_keywords(self):
        ks = self.kinds("mut value:i32")
        self.assertEqual(
            ks,
            [TokenKind.KW_MUT, TokenKind.IDENTIFIER, TokenKind.COLON, TokenKind.KW_I32],
        )


class ParserTests(unittest.TestCase):
    def parse_ok(self, src: str):
        lexer = Lexer()
        tokens, errs = lexer.tokenize(src)
        self.assertFalse(errs)
        parser = Parser()
        return parser.parse(tokens)

    def parse_fail(self, src: str):
        lexer = Lexer()
        tokens, errs = lexer.tokenize(src)
        self.assertFalse(errs)
        parser = Parser()
        with self.assertRaises(ParseError):
            parser.parse(tokens)

    def test_required_programs(self):
        programs = [
            "fn program_1_1() { }",
            "fn program_1_2() { ;;;;;; }",
            "fn program_1_3() { return ; }",
            "fn program_1_4(mut a:i32) { }",
            "fn program_1_5() -> i32 { return 1; }",
            "fn program_2_0() { let mut a:i32 = 1; }",
            "fn program_2_1() { let mut a; let mut b:i32; }",
            "fn program_2_2(mut a:i32) { a=32; }",
            "fn program_3_1__1() { 0; (1); ((2)); (((3))); }",
            "fn program_3_1__2(mut a:i32) { a; (a); ((a)); (((a))); }",
            "fn program_3_2() { 1<2; 3<=4; 5>6; 7>=8; 9==10; 11!=12; }",
            "fn program_3_3() { 1+2; 3-4; }",
            "fn program_3_4() { 1*2; 3/4; }",
            "fn program_3_5__1() { }",
            "fn program_3_5__2() { program_3_5__1(); }",
            "fn program_4_1(a:i32) -> i32 { if a>0 { return 1; } }",
            "fn program_5_0(a:i32,b:i32) -> i32 { return a+b; }",
            "fn program_5_1(mut n:i32) { while n>0 { n=n-1; } }",
        ]
        for p in programs:
            self.parse_ok(p)

    def test_comparison_operators_parse_success(self):
        self.parse_ok("fn cmp(){ 1<2; 1<=2; 2>1; 2>=1; 1==1; 1!=2; }")

    def test_identifier_as_lvalue_assignment(self):
        ast = self.parse_ok("fn set(mut a:i32){ a=1; }")
        first_stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(first_stmt["type"], "AssignStmt")
        self.assertEqual(first_stmt["target"], {"type": "Identifier", "name": "a"})

    def test_loop_statement_while(self):
        ast = self.parse_ok("fn loop_min(mut n:i32){ while n>0 { n=n-1; } }")
        first_stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(first_stmt["type"], "WhileStmt")

    def test_if_else_parse(self):
        ast = self.parse_ok("fn s(mut a:i32){ if a>0 { a=a-1; } else { a=a+1; } }")
        stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(stmt["type"], "IfStmt")
        self.assertEqual(stmt["else"]["type"], "Block")

    def test_if_else_if_parse(self):
        ast = self.parse_ok("fn s(mut a:i32){ if a>0 { a=1; } else if a<0 { a=2; } }")
        stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(stmt["type"], "IfStmt")
        self.assertEqual(stmt["else"]["type"], "IfStmt")

    def test_chained_else_if_else_parse(self):
        ast = self.parse_ok(
            "fn s(mut a:i32){ if a>0 { a=1; } else if a<0 { a=2; } else if a==0 { a=3; } else { a=4; } }"
        )
        stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(stmt["type"], "IfStmt")
        self.assertEqual(stmt["else"]["type"], "IfStmt")
        self.assertEqual(stmt["else"]["else"]["type"], "IfStmt")
        self.assertEqual(stmt["else"]["else"]["else"]["type"], "Block")

    def test_loop_break_parse(self):
        ast = self.parse_ok("fn s(){ loop { break; } }")
        stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(stmt["type"], "LoopStmt")
        inner = stmt["body"]["statements"][0]
        self.assertEqual(inner["type"], "BreakStmt")

    def test_while_continue_parse(self):
        ast = self.parse_ok("fn s(mut n:i32){ while n>0 { continue; } }")
        stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(stmt["type"], "WhileStmt")
        inner = stmt["body"]["statements"][0]
        self.assertEqual(inner["type"], "ContinueStmt")

    def test_for_range_parse(self):
        ast = self.parse_ok("fn s(){ for i in 0..10 { } }")
        stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(stmt["type"], "ForStmt")
        self.assertEqual(stmt["var"], "i")

    def test_for_range_with_break_parse(self):
        ast = self.parse_ok("fn s(){ for i in 0..10 { if i>5 { break; } } }")
        stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(stmt["type"], "ForStmt")
        nested_if = stmt["body"]["statements"][0]
        self.assertEqual(nested_if["type"], "IfStmt")

    def test_precedence(self):
        self.parse_ok("fn p(){ 1+2*3; (1+2)*3; a+b<c; foo(1,2+3); }")

    def test_reference_unary_expr(self):
        ast = self.parse_ok("fn p(mut a:i32){ &a; foo(&a); }")
        ref_expr = ast["functions"][0]["body"]["statements"][0]["expr"]
        self.assertEqual(ref_expr["type"], "Unary")
        self.assertEqual(ref_expr["op"], "&")

    def test_dereference_unary_expr(self):
        ast = self.parse_ok("fn p(mut p:i32){ *p + 1; }")
        expr = ast["functions"][0]["body"]["statements"][0]["expr"]
        self.assertEqual(expr["type"], "Binary")
        self.assertEqual(expr["left"]["type"], "Unary")
        self.assertEqual(expr["left"]["op"], "*")

    def test_array_literal_and_index_expr(self):
        ast = self.parse_ok("fn p(mut arr:i32){ []; [1,2,3]; arr[0]; foo([1,2], arr[0]); }")
        stmts = ast["functions"][0]["body"]["statements"]
        self.assertEqual(stmts[0]["expr"]["type"], "ArrayLiteral")
        self.assertEqual(stmts[0]["expr"]["elements"], [])
        self.assertEqual(stmts[1]["expr"]["type"], "ArrayLiteral")
        self.assertEqual(len(stmts[1]["expr"]["elements"]), 3)
        self.assertEqual(stmts[2]["expr"]["type"], "IndexExpr")
        self.assertEqual(stmts[3]["expr"]["type"], "Call")
        self.assertEqual(stmts[3]["expr"]["args"][0]["type"], "ArrayLiteral")
        self.assertEqual(stmts[3]["expr"]["args"][1]["type"], "IndexExpr")

    def test_tuple_literal_and_grouped_distinction(self):
        ast = self.parse_ok("fn p(mut a:i32, mut b:i32){ (a); (1,2); (a,b+1); ((1,2), (3,4)); }")
        stmts = ast["functions"][0]["body"]["statements"]
        self.assertEqual(stmts[0]["expr"]["type"], "Grouped")
        self.assertEqual(stmts[1]["expr"]["type"], "TupleLiteral")
        self.assertEqual(stmts[2]["expr"]["type"], "TupleLiteral")
        self.assertEqual(stmts[3]["expr"]["type"], "TupleLiteral")


    def test_missing_closing_bracket_in_array_literal(self):
        self.parse_fail("fn a(){ [1,2; }")

    def test_malformed_indexing_expr(self):
        self.parse_fail("fn a(){ arr[]; }")

    def test_malformed_tuple_expr(self):
        self.parse_fail("fn a(){ (1,,2); }")
        self.parse_fail("fn a(){ (,1); }")

    def test_invalid_cases(self):
        self.parse_fail("fn a( { }")  # missing right parenthesis
        self.parse_fail("fn a(){ return 1 }")  # missing semicolon

        # illegal token
        tks, errs = Lexer().tokenize("fn a(){ @; }")
        self.assertTrue(errs)

        self.parse_fail("fn a(){ 1+; }")  # incomplete expression
        self.parse_fail("fn a(){ if 1 return 1; }")  # if without block
        self.parse_fail("fn a(){ while 1 return 1; }")  # while without block
        self.parse_fail("fn a(){ return +; }")  # syntax error after return
        self.parse_fail("fn a(){ else { return; } }")  # else without if
        self.parse_fail("fn a(){ for i 0..10 { } }")  # for missing in
        self.parse_fail("fn a(){ for i in 0 10 { } }")  # for missing ..
        self.parse_fail("fn a(){ loop ; }")  # loop without block
        self.parse_fail("fn a(){ break }")  # break without semicolon
        self.parse_fail("fn a(){ continue }")  # continue without semicolon
        self.parse_ok("fn a(){ (1,); }")  # single-element tuple is now supported
        self.parse_fail("fn a(){ *; }")  # invalid unary usage


if __name__ == "__main__":
    unittest.main()


class SemanticTests(unittest.TestCase):
    def semantic_ok(self, src: str):
        result = analyze_source(src, with_ir=True)
        self.assertTrue(result.ok, result.output)
        return result

    def semantic_fail(self, src: str):
        result = analyze_source(src, with_ir=True)
        self.assertFalse(result.ok, result.output)
        self.assertIn("Semantic Error", result.output)
        return result

    def op_names(self, result):
        return [quad.op for quad in result.quads]

    def test_positive_empty_function(self):
        self.semantic_ok("fn main() { }")

    def test_positive_returning_function(self):
        result = self.semantic_ok("fn add(mut a:i32, mut b:i32) -> i32 { return a + b; }")
        self.assertIn("ret", self.op_names(result))

    def test_positive_let_init_and_assignment(self):
        result = self.semantic_ok("fn main() { let mut a:i32 = 1; a = a + 1; }")
        self.assertIn("+", self.op_names(result))

    def test_positive_type_inference(self):
        self.semantic_ok("fn main() { let mut b; b = 1; }")

    def test_positive_shadowing(self):
        self.semantic_ok("fn main() { let a:i32 = 1; let a:i32 = 2; }")

    def test_positive_function_call_ir(self):
        result = self.semantic_ok(
            "fn add(mut a:i32, mut b:i32) -> i32 { return a + b; }"
            "fn main() { let mut x:i32 = add(1, 2); }"
        )
        ops = self.op_names(result)
        self.assertIn("param", ops)
        self.assertIn("call", ops)

    def test_positive_if_else_ir(self):
        # Use an if-else where the then-branch falls through, so the
        # "skip-else" jump is actually reachable and must be emitted.
        result = self.semantic_ok(
            "fn clamp(mut a:i32) { if a > 0 { a = a - 1; } else { a = a + 1; } }"
        )
        ops = self.op_names(result)
        self.assertIn("jz", ops)
        self.assertIn("j", ops)

    def test_positive_if_else_full_return_no_dead_jump(self):
        # When both branches definitely return, the optimizer must not emit
        # an unreachable jump after the then-branch.
        result = self.semantic_ok(
            "fn abs(mut a:i32) -> i32 { if a > 0 { return a; } else { return 0 - a; } }"
        )
        ops = self.op_names(result)
        self.assertEqual(ops.count("ret"), 2)
        self.assertEqual(ops.count("j"), 0)
        self.assertIn("jz", ops)

    def test_positive_while_loop_ir(self):
        result = self.semantic_ok("fn countdown(mut n:i32) { while n > 0 { n = n - 1; } }")
        ops = self.op_names(result)
        self.assertIn("jz", ops)
        self.assertIn("j", ops)

    def test_positive_loop_break_ir(self):
        result = self.semantic_ok("fn test() { loop { break; } }")
        self.assertIn("j", self.op_names(result))

    def test_positive_for_loop_ir(self):
        result = self.semantic_ok("fn sum(mut n:i32) { for mut i in 0..n { n = n - 1; } }")
        ops = self.op_names(result)
        self.assertIn("<", ops)
        self.assertIn("jz", ops)

    def test_parser_accepts_immutable_let_forms(self):
        result = self.semantic_ok("fn main(){ let a:i32; let b:i32 = 1; let c = 1; let mut d; d = 1; }")
        self.assertTrue(result.ok)

    def test_parser_for_mut_flag(self):
        ast = Parser().parse(Lexer().tokenize("fn s(){ for mut i in 0..10 { } }")[0])
        stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(stmt["type"], "ForStmt")
        self.assertTrue(stmt["mut"])

    def test_negative_undeclared_variable(self):
        self.semantic_fail("fn main() { a = 1; }")

    def test_negative_uninitialized_variable(self):
        self.semantic_fail("fn main() { let mut a:i32; let mut b:i32 = a; }")

    def test_negative_immutable_reassignment(self):
        self.semantic_fail("fn main() { let a:i32 = 1; a = 2; }")

    def test_negative_type_mismatch(self):
        self.semantic_fail("fn main() { let mut a:i32 = 1 == 1; }")

    def test_negative_return_type_error(self):
        self.semantic_fail("fn f() -> i32 { return; }")

    def test_negative_unit_function_return_expr(self):
        self.semantic_fail("fn f() { return 1; }")

    def test_negative_undefined_function(self):
        self.semantic_fail("fn main() { foo(); }")

    def test_negative_arg_count(self):
        self.semantic_fail("fn add(mut a:i32, mut b:i32) -> i32 { return a + b; } fn main() { add(1); }")

    def test_negative_arg_type(self):
        self.semantic_fail("fn f(mut a:i32) { } fn main() { f(1 == 1); }")

    def test_negative_break_outside_loop(self):
        self.semantic_fail("fn main() { break; }")

    def test_negative_continue_outside_loop(self):
        self.semantic_fail("fn main() { continue; }")
