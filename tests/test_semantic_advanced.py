import unittest

from analyzer import analyze_source
from myLexer import Lexer
from myParser import Parser
from typesys import ArrayType, I32, ReferenceType, TupleType, normalize_type, same_type


class TypeSystemAdvancedTests(unittest.TestCase):
    def test_structural_type_strings_and_equality(self):
        self.assertEqual(str(ReferenceType(I32, False)), "&i32")
        self.assertEqual(str(ReferenceType(I32, True)), "&mut i32")
        self.assertEqual(str(ArrayType(I32, 3)), "[i32;3]")
        self.assertEqual(str(TupleType([TupleType([I32, I32]), I32])), "((i32,i32),i32)")
        self.assertTrue(same_type(ArrayType(I32, 2), normalize_type({"kind": "array", "element": {"kind": "i32"}, "length": 2})))


class ParserAdvancedTests(unittest.TestCase):
    def parse_ok(self, src):
        tokens, errors = Lexer().tokenize(src)
        self.assertFalse(errors)
        return Parser().parse(tokens)

    def test_reference_array_tuple_types_and_field_expr(self):
        ast = self.parse_ok("fn main(mut p:&mut [i32;3], mut t:((i32,i32),i32)){ t.0.1 = p[0]; }")
        params = ast["functions"][0]["params"]
        self.assertEqual(params[0]["ty"]["kind"], "ref")
        stmt = ast["functions"][0]["body"]["statements"][0]
        self.assertEqual(stmt["target"]["type"], "FieldExpr")
        self.assertEqual(stmt["target"]["target"]["type"], "FieldExpr")


class SemanticAdvancedTests(unittest.TestCase):
    def ok(self, src):
        result = analyze_source(src, with_ir=True)
        self.assertTrue(result.ok, result.output)
        return result

    def fail(self, src, *needles):
        result = analyze_source(src, with_ir=True)
        self.assertFalse(result.ok, result.output)
        text = result.output.lower()
        for needle in needles:
            self.assertIn(needle.lower(), text)
        return result

    def ops(self, result):
        return [q.op for q in result.quads]

    def test_reference_positive_immutable(self):
        self.ok("fn main() { let a:i32 = 1; let b:&i32 = &a; }")

    def test_reference_positive_mut_deref_assignment(self):
        result = self.ok("fn main() { let mut a:i32 = 1; let mut p:&mut i32 = &mut a; *p = 2; }")
        self.assertIn("&mut", self.ops(result))
        self.assertIn("=*", self.ops(result))

    def test_reference_positive_multiple_immutable_borrows(self):
        self.ok("fn main() { let a:i32 = 1; let b = &a; let c = &a; }")

    def test_reference_negative_mut_borrow_immutable(self):
        self.fail("fn main() { let a:i32 = 1; let mut p:&mut i32 = &mut a; }", "immutable")

    def test_reference_negative_mut_after_immut(self):
        self.fail("fn main() { let mut a:i32 = 1; let b = &a; let mut c = &mut a; }", "borrow")

    def test_reference_negative_immut_after_mut(self):
        self.fail("fn main() { let mut a:i32 = 1; let mut p = &mut a; let q = &a; }", "borrow")

    def test_reference_negative_write_through_immutable_ref(self):
        self.fail("fn main() { let mut a:i32 = 1; let b = &a; *b = 2; }", "immutable")

    def test_reference_negative_deref_non_ref(self):
        self.fail("fn main() { let mut a:i32 = 1; let b = *a; }", "dereference")

    def test_array_positive_explicit_literal(self):
        self.ok("fn main() { let mut a:[i32;3] = [1,2,3]; }")

    def test_array_positive_infer_and_read(self):
        self.ok("fn main() { let mut a = [1,2,3]; let mut x:i32 = a[0]; }")

    def test_array_positive_assign_and_multidim(self):
        result = self.ok("fn main() { let mut a:[[i32;2];2] = [[1,2],[3,4]]; a[0][1] = 4; let mut x:i32 = a[0][1]; }")
        self.assertIn("[]", self.ops(result))
        self.assertIn("[]=", self.ops(result))

    def test_array_negative_length_mismatch(self):
        self.fail("fn main() { let mut a:[i32;2] = [1,2,3]; }", "type mismatch")

    def test_array_negative_element_type_mismatch(self):
        self.fail("fn main() { let mut a = [1, 1==1]; }", "array", "type")

    def test_array_negative_index_not_i32(self):
        self.fail("fn main() { let mut a = [1,2,3]; let mut x = a[1==1]; }", "index")

    def test_array_negative_index_out_of_bounds(self):
        self.fail("fn main() { let mut a = [1,2,3]; let mut x = a[3]; }", "out of bounds")

    def test_array_negative_immutable_element_assignment(self):
        self.fail("fn main() { let a:[i32;3] = [1,2,3]; a[0] = 4; }", "immutable")

    def test_array_negative_non_array_index(self):
        self.fail("fn main() { let a:i32 = 1; let b = a[0]; }", "non-array")

    def test_tuple_positive_explicit_literal(self):
        self.ok("fn main() { let mut t:(i32,i32) = (1,2); }")

    def test_tuple_positive_infer_and_read(self):
        self.ok("fn main() { let mut t = (1,2); let mut x:i32 = t.0; }")

    def test_tuple_positive_assignment(self):
        result = self.ok("fn main() { let mut t:(i32,i32) = (1,2); t.0 = 3; }")
        self.assertIn(".", self.ops(result))
        self.assertIn(".=", self.ops(result))

    def test_tuple_negative_length_mismatch(self):
        self.fail("fn main() { let mut t:(i32,i32) = (1,2,3); }", "type mismatch")

    def test_tuple_negative_position_type_mismatch(self):
        self.fail("fn main() { let mut t:(i32,i32) = (1,1==1); }", "type mismatch")

    def test_tuple_negative_index_out_of_bounds(self):
        self.fail("fn main() { let mut t = (1,2); let x = t.2; }", "tuple", "out of bounds")

    def test_tuple_negative_immutable_field_assignment(self):
        self.fail("fn main() { let t:(i32,i32) = (1,2); t.0 = 3; }", "immutable")

    def test_tuple_negative_non_tuple_field(self):
        self.fail("fn main() { let a:i32 = 1; let b = a.0; }", "non-tuple")

    def test_ir_contains_required_ops(self):
        result = self.ok("""
        fn add(mut a:i32, mut b:i32) -> i32 { return a + b; }
        fn main() {
            let mut x:i32 = 1;
            let mut z = add(x, 2);
            if z > 0 { z = z + 1; } else { z = 0; }
            while z > 0 { z = z - 1; }
            let mut arr = [1,2,3];
            arr[0] = z;
            let mut tup = (arr[0], z);
            tup.0 = 3;
            let mut p:&mut i32 = &mut x;
            *p = 5;
            let r = *p;
        }
        """)
        ops = set(self.ops(result))
        for op in {"&mut", "*", "[]", "[]=", ".", ".=", "param", "call", "ret", "jz", "j"}:
            self.assertIn(op, ops)


if __name__ == "__main__":
    unittest.main()
