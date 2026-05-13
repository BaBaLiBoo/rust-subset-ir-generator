import unittest

from analyzer import analyze_source, parse_source


class ExpressionExtensionTests(unittest.TestCase):
    def ok(self, src):
        result = analyze_source(src, with_ir=True)
        self.assertTrue(result.ok, result.output)
        return result

    def fail_src(self, src, *needles):
        result = analyze_source(src, with_ir=True)
        self.assertFalse(result.ok, result.output)
        text = result.output.lower()
        for needle in needles:
            self.assertIn(needle.lower(), text)
        return result

    def test_single_element_tuple_expression_and_type(self):
        self.ok("fn main() { let mut t:(i32,) = (1,); let mut x:i32 = t.0; }")

    def test_tuple_trailing_comma(self):
        parsed = parse_source("fn main() { let mut t = (1,2,); }", with_ast=True)
        self.assertTrue(parsed.ok, parsed.output)

    def test_single_element_tuple_length_mismatch(self):
        self.fail_src("fn main() { let mut t:(i32,) = (1,2); }", "type mismatch")

    def test_block_expr_with_tail(self):
        self.ok("""
        fn main() {
            let mut x:i32 = 2;
            let mut z:i32 = {
                let mut t:i32 = x * x + x;
                t = t + x;
                t
            };
        }
        """)

    def test_block_expr_without_tail_is_unit(self):
        self.ok("fn main() { let u = { let mut t:i32 = 1; }; }")

    def test_block_expr_unit_to_i32_error(self):
        self.fail_src("fn main() { let mut x:i32 = { let mut t:i32 = 1; }; }", "expected i32", "unit")

    def test_if_expr(self):
        self.ok("fn main() { let mut a:i32 = 1; let mut b:i32 = if a > 0 { 1 } else { 0 }; }")

    def test_else_if_expr(self):
        self.ok("fn main() { let mut a:i32 = 1; let mut b:i32 = if a > 0 { 1 } else if a < 0 { 0 - 1 } else { 0 }; }")

    def test_if_expr_requires_else(self):
        self.fail_src("fn main() { let mut a:i32 = 1; let mut b:i32 = if a > 0 { 1 }; }", "requires else")

    def test_if_expr_branch_type_mismatch(self):
        self.fail_src("fn main() { let mut a:i32 = 1; let mut b:i32 = if a > 0 { 1 } else { 1 == 1 }; }", "branch type mismatch")

    def test_loop_expr_break_value(self):
        self.ok("fn main() { let mut a:i32 = loop { break 1; }; }")

    def test_loop_expr_multiple_breaks_same_type(self):
        self.ok("""
        fn main() {
            let mut a:i32 = 1;
            let mut b:i32 = loop {
                if a > 0 { break a; } else { break 0; }
            };
        }
        """)

    def test_loop_expr_break_without_value(self):
        self.fail_src("fn main() { let mut a:i32 = loop { break; }; }", "requires break value")

    def test_loop_expr_break_type_mismatch(self):
        self.fail_src("""
        fn main() {
            let mut a:i32 = loop {
                if 1 == 1 { break 1; } else { break 1 == 1; }
            };
        }
        """, "loop break value type mismatch")

    def test_break_expr_outside_loop(self):
        self.fail_src("fn main() { break 2; }", "inside loop")

    def test_function_body_tail_expression(self):
        self.ok("fn f(mut x:i32, mut y:i32) -> i32 { let mut t = x * x + x; t = t + x * y; t }")

    def test_function_body_tail_type_mismatch(self):
        self.fail_src("fn f() -> i32 { 1 == 1 }", "tail expression type mismatch")

    def test_function_missing_tail_or_return(self):
        self.fail_src("fn f() -> i32 { let mut x:i32 = 1; }", "may exit without return")

    def test_semantic_error_line_col(self):
        result = self.fail_src("fn main() {\n  let mut x:i32 = y;\n}\n", "Semantic Error at line 2, col")
        self.assertIn("used before declaration", result.output)


if __name__ == "__main__":
    unittest.main()
