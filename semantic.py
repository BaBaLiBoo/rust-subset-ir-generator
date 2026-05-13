from __future__ import annotations

from dataclasses import dataclass, field

from ir import IRGenerator
from symbols import FunctionSymbol, Symbol, SymbolTable
from typesys import (
    ArrayType,
    BOOL,
    I32,
    ReferenceType,
    TupleType,
    Type,
    UNIT,
    UNKNOWN,
    is_array,
    is_bool,
    is_i32,
    is_reference,
    is_unknown,
    is_unit,
    normalize_type,
    same_type,
)


@dataclass
class ExprResult:
    ty: Type
    place: str = "_"


@dataclass
class LValueResult:
    ty: Type
    place: str
    mutable: bool
    symbol: Symbol | None = None
    root_name: str | None = None


@dataclass
class LoopContext:
    continue_target: int | None
    break_jumps: list[int] = field(default_factory=list)
    continue_jumps: list[int] = field(default_factory=list)
    is_expr_loop: bool = False
    result_temp: str | None = None
    break_value_types: list[Type] = field(default_factory=list)


class SemanticAnalyzer:
    """AST visitor that performs semantic checks and emits quadruple IR."""

    ARITH_OPS = {"+", "-", "*", "/"}
    CMP_OPS = {"<", "<=", ">", ">=", "==", "!="}

    def __init__(self) -> None:
        self.symbols = SymbolTable()
        self.ir = IRGenerator()
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.current_function: FunctionSymbol | None = None
        self.loop_stack: list[LoopContext] = []

    def analyze(self, ast: dict) -> dict:
        self.__init__()
        self.visit(ast)
        return {"ok": not self.errors, "errors": self.errors, "warnings": self.warnings, "quads": self.ir.quads}

    def error(self, message: str, node: dict | None = None) -> None:
        loc = node.get("loc") if isinstance(node, dict) else None
        if loc and "line" in loc and "col" in loc:
            self.errors.append(f"Semantic Error at line {loc['line']}, col {loc['col']}: {message}")
        else:
            self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def visit(self, node):
        if node is None:
            return False
        method = getattr(self, f"visit_{node.get('type')}", None)
        if method is None:
            self.error(f"Unsupported AST node '{node.get('type')}'.")
            return False
        return method(node)

    def visit_Program(self, node: dict) -> bool:
        for func in node.get("functions", []):
            params = [
                Symbol(p["name"], normalize_type(p.get("ty")), bool(p.get("mut", False)), True, is_param=True)
                for p in func.get("params", [])
            ]
            symbol = FunctionSymbol(func["name"], params, normalize_type(func.get("return_type")))
            if not self.symbols.define_func(symbol):
                self.error(f"Function '{func['name']}' is defined more than once.")
        any_return = False
        for func in node.get("functions", []):
            any_return = self.visit_function_decl(func) or any_return
        return any_return

    def visit_FunctionDecl(self, node: dict) -> bool:
        return self.visit_function_decl(node)

    def visit_function_decl(self, node: dict) -> bool:
        func = self.symbols.lookup_func(node["name"])
        if func is None:
            return False
        self.current_function = func
        self.symbols.push_scope()
        self.ir.emit("func", func.name)
        for param in func.params:
            self.symbols.define_var(param.name, param.ty, param.mutable, True, is_param=True)
        definitely_returns = self.visit_block(node["body"], create_scope=False)
        if not is_unit(func.return_type) and not definitely_returns:
            self.error(f"Function '{func.name}' with return type '{func.return_type}' may exit without return.", node)
        self.close_scope()
        self.ir.emit("endfunc", func.name)
        self.current_function = None
        return definitely_returns

    def visit_Block(self, node: dict) -> bool:
        return self.visit_block(node, create_scope=True)

    def visit_block(self, node: dict, create_scope: bool = True) -> bool:
        if create_scope:
            self.symbols.push_scope()
        definitely_returns = False
        for stmt in node.get("statements", []):
            if definitely_returns:
                self.warn("Unreachable code after return.")
            definitely_returns = bool(self.visit(stmt)) or definitely_returns
        tail = node.get("tail")
        if tail is not None:
            if definitely_returns:
                self.warn("Unreachable code after return.")
            else:
                res = self.visit_expr(tail, True)
                if not create_scope and self.current_function is not None:
                    expected = self.current_function.return_type
                    if is_unit(expected):
                        if not is_unit(res.ty):
                            self.error(f"Function '{self.current_function.name}' has no return type but tail expression has type {res.ty}.", tail)
                    elif not same_type(expected, res.ty):
                        self.error(f"Function tail expression type mismatch in function '{self.current_function.name}': expected {expected}, got {res.ty}.", tail)
                    self.ir.emit("ret", res.place)
                    definitely_returns = True
                elif create_scope:
                    self.warn("Tail expression in statement block is evaluated and ignored.")
        if create_scope:
            self.close_scope()
        return definitely_returns

    def close_scope(self) -> None:
        scope = self.symbols.pop_scope()
        self.release_borrows(scope)
        self.check_unresolved_symbols(scope)

    def release_borrows(self, scope) -> None:
        for bindings in scope.symbols.values():
            for sym in bindings:
                if sym.owner:
                    owner = self.symbols.lookup_var(sym.owner)
                    if owner is not None:
                        if sym.ref_mutable:
                            owner.mut_borrowed = False
                        elif owner.immut_borrows > 0:
                            owner.immut_borrows -= 1

    def check_unresolved_symbols(self, scope) -> None:
        for bindings in scope.symbols.values():
            for sym in bindings:
                if is_unknown(sym.ty):
                    self.error(f"Variable '{sym.name}' leaves scope before its type can be inferred.")

    def visit_EmptyStmt(self, node: dict) -> bool:
        return False

    def visit_LetStmt(self, node: dict) -> bool:
        decl = node["decl"]
        explicit_ty = normalize_type(decl.get("ty")) if decl.get("ty") is not None else UNKNOWN
        init = decl.get("init")
        final_ty = explicit_ty
        init_res = None
        if init is not None:
            init_res = self.visit_expr(init, require_value=True)
            if is_unknown(final_ty):
                final_ty = init_res.ty
            elif not same_type(final_ty, init_res.ty):
                self.error(f"Type mismatch in initializer for '{decl['name']}': expected {final_ty}, got {init_res.ty}.")
        sym_ty = None if is_unknown(final_ty) else final_ty
        sym = self.symbols.define_var(decl["name"], sym_ty, bool(decl.get("mut", False)), init is not None)
        if isinstance(sym_ty, ReferenceType) and init and init.get("type") == "Unary" and init.get("op") in {"&", "&mut"}:
            root = self.root_lvalue_name(init.get("expr"))
            sym.owner = root
            sym.ref_mutable = sym_ty.mutable
        if init_res is not None:
            self.ir.emit("=", init_res.place, "_", decl["name"])
        return False

    def visit_AssignStmt(self, node: dict) -> bool:
        expr = self.visit_expr(node["expr"], require_value=True)
        target = node["target"]
        if isinstance(target, str):
            target = {"type": "Identifier", "name": target}
        lvalue = self.analyze_lvalue(target, for_write=True)
        if lvalue is None:
            return False
        if not lvalue.mutable:
            name = lvalue.root_name or lvalue.place
            self.error(f"Cannot assign to immutable lvalue '{name}'.")
        if is_unknown(lvalue.ty) and lvalue.symbol is not None:
            lvalue.symbol.ty = expr.ty
            lvalue.symbol.initialized = True
        elif not same_type(lvalue.ty, expr.ty):
            self.error(f"Type mismatch in assignment to '{lvalue.place}': expected {lvalue.ty}, got {expr.ty}.")
        if lvalue.symbol is not None:
            lvalue.symbol.initialized = True
        self.emit_store(target, lvalue, expr)
        return False

    def visit_ReturnStmt(self, node: dict) -> bool:
        expected = self.current_function.return_type if self.current_function else UNIT
        expr = node.get("expr")
        if expr is None:
            if not is_unit(expected):
                self.error(f"Function '{self.current_function.name}' must return '{expected}', but found bare return.")
            self.ir.emit("ret")
            return True
        res = self.visit_expr(expr, require_value=True)
        if is_unit(expected):
            self.error(f"Function '{self.current_function.name}' has no return type but returns a value.")
        elif not same_type(expected, res.ty):
            self.error(f"Return type mismatch in function '{self.current_function.name}': expected {expected}, got {res.ty}.")
        self.ir.emit("ret", res.place)
        return True

    def visit_ExprStmt(self, node: dict) -> bool:
        self.visit_expr(node["expr"], require_value=False)
        return False

    def visit_IfStmt(self, node: dict) -> bool:
        cond = self.visit_expr(node["cond"], True)
        if not is_bool(cond.ty):
            self.error(f"if condition must be bool, got {cond.ty}.")
        jz = self.ir.emit("jz", cond.place, "_", "_")
        then_returns = self.visit_block(node["then"], True)
        j_end = self.ir.emit("j", "_", "_", "_")
        else_start = self.ir.next_quad()
        self.ir.backpatch(jz, else_start)
        else_returns = False
        else_branch = node.get("else")
        if else_branch is not None:
            if else_branch.get("type") == "IfStmt":
                else_returns = self.visit_IfStmt(else_branch)
            else:
                else_returns = self.visit_block(else_branch, True)
        end = self.ir.next_quad()
        self.ir.backpatch(j_end, end)
        return then_returns and else_branch is not None and else_returns

    def visit_WhileStmt(self, node: dict) -> bool:
        loop_start = self.ir.next_quad()
        cond = self.visit_expr(node["cond"], True)
        if not is_bool(cond.ty):
            self.error(f"while condition must be bool, got {cond.ty}.")
        exit_jump = self.ir.emit("jz", cond.place, "_", "_")
        ctx = LoopContext(continue_target=loop_start)
        self.loop_stack.append(ctx)
        self.visit_block(node["body"], True)
        self.loop_stack.pop()
        self.ir.backpatch_list(ctx.continue_jumps, loop_start)
        self.ir.emit("j", "_", "_", loop_start)
        loop_end = self.ir.next_quad()
        self.ir.backpatch(exit_jump, loop_end)
        self.ir.backpatch_list(ctx.break_jumps, loop_end)
        return False

    def visit_LoopStmt(self, node: dict) -> bool:
        loop_start = self.ir.next_quad()
        ctx = LoopContext(continue_target=loop_start)
        self.loop_stack.append(ctx)
        self.visit_block(node["body"], True)
        self.loop_stack.pop()
        self.ir.backpatch_list(ctx.continue_jumps, loop_start)
        self.ir.emit("j", "_", "_", loop_start)
        loop_end = self.ir.next_quad()
        self.ir.backpatch_list(ctx.break_jumps, loop_end)
        return False

    def visit_ForStmt(self, node: dict) -> bool:
        start = self.visit_expr(node["start"], True)
        end_expr = self.visit_expr(node["end"], True)
        if not is_i32(start.ty):
            self.error(f"for range start must be i32, got {start.ty}.")
        if not is_i32(end_expr.ty):
            self.error(f"for range end must be i32, got {end_expr.ty}.")
        self.symbols.push_scope()
        loop_var = self.symbols.define_var(node["var"], I32, bool(node.get("mut", False)), True)
        self.ir.emit("=", start.place, "_", loop_var.name)
        loop_start = self.ir.next_quad()
        cond_tmp = self.ir.new_temp("bool")
        self.ir.emit("<", loop_var.name, end_expr.place, cond_tmp)
        exit_jump = self.ir.emit("jz", cond_tmp, "_", "_")
        ctx = LoopContext(continue_target=None)
        self.loop_stack.append(ctx)
        self.visit_block(node["body"], True)
        self.loop_stack.pop()
        increment_start = self.ir.next_quad()
        self.ir.backpatch_list(ctx.continue_jumps, increment_start)
        inc_tmp = self.ir.new_temp("i32")
        self.ir.emit("+", loop_var.name, "1", inc_tmp)
        self.ir.emit("=", inc_tmp, "_", loop_var.name)
        self.ir.emit("j", "_", "_", loop_start)
        loop_end = self.ir.next_quad()
        self.ir.backpatch(exit_jump, loop_end)
        self.ir.backpatch_list(ctx.break_jumps, loop_end)
        self.close_scope()
        return False

    def visit_BreakStmt(self, node: dict) -> bool:
        if not self.loop_stack:
            self.error("break expr must be inside loop." if node.get("expr") is not None else "break can only be used inside a loop.", node)
            return False
        ctx = self.loop_stack[-1]
        expr = node.get("expr")
        if expr is None:
            if ctx.is_expr_loop:
                self.error("loop expression requires break value.", node)
            ctx.break_jumps.append(self.ir.emit("j", "_", "_", "_"))
            return False
        res = self.visit_expr(expr, True)
        if ctx.is_expr_loop:
            ctx.break_value_types.append(res.ty)
            if ctx.result_temp is not None:
                self.ir.emit("=", res.place, "_", ctx.result_temp)
        else:
            self.warn("break value in statement loop is ignored.")
        ctx.break_jumps.append(self.ir.emit("j", "_", "_", "_"))
        return False

    def visit_ContinueStmt(self, node: dict) -> bool:
        if not self.loop_stack:
            self.error("continue can only be used inside a loop.")
            return False
        ctx = self.loop_stack[-1]
        jump = self.ir.emit("j", "_", "_", ctx.continue_target if ctx.continue_target is not None else "_")
        if ctx.continue_target is None:
            ctx.continue_jumps.append(jump)
        return False

    def visit_expr(self, node: dict, require_value: bool = True) -> ExprResult:
        kind = node.get("type")
        if kind == "IntLiteral":
            return ExprResult(I32, str(node["value"]))
        if kind == "Identifier":
            sym = self.symbols.lookup_var(node["name"])
            if sym is None:
                self.error(f"Variable '{node['name']}' is used before declaration.", node)
                return ExprResult(UNKNOWN, node["name"])
            if not sym.initialized:
                self.error(f"Variable '{node['name']}' is used before initialization.", node)
            if is_unknown(sym.ty):
                self.error(f"Variable '{node['name']}' is used before its type can be inferred.", node)
                return ExprResult(UNKNOWN, node["name"])
            return ExprResult(sym.ty, sym.name)
        if kind == "Grouped":
            return self.visit_expr(node["expr"], require_value)
        if kind == "Unary":
            return self.visit_unary(node)
        if kind == "Binary":
            left = self.visit_expr(node["left"], True)
            right = self.visit_expr(node["right"], True)
            op = node["op"]
            if op in self.ARITH_OPS:
                if not is_i32(left.ty) or not is_i32(right.ty):
                    self.error(f"Operator '{op}' requires i32 operands, got {left.ty} and {right.ty}.")
                tmp = self.ir.new_temp("i32")
                self.ir.emit(op, left.place, right.place, tmp)
                return ExprResult(I32, tmp)
            if op in self.CMP_OPS:
                if not same_type(left.ty, right.ty):
                    self.error(f"Operator '{op}' requires operands of the same type, got {left.ty} and {right.ty}.")
                tmp = self.ir.new_temp("bool")
                self.ir.emit(op, left.place, right.place, tmp)
                return ExprResult(BOOL, tmp)
        if kind == "Call":
            return self.visit_call_expr(node, require_value)
        if kind == "ArrayLiteral":
            return self.visit_array_literal(node)
        if kind == "TupleLiteral":
            return self.visit_tuple_literal(node)
        if kind == "IndexExpr":
            return self.visit_index_expr(node)
        if kind == "FieldExpr":
            return self.visit_field_expr(node)
        if kind == "BlockExpr":
            return self.visit_block_expr(node)
        if kind == "IfExpr":
            return self.visit_if_expr(node)
        if kind == "LoopExpr":
            return self.visit_loop_expr(node)
        self.error(f"Unsupported expression node '{kind}'.", node)
        return ExprResult(UNKNOWN, "_")

    def visit_block_expr(self, node: dict) -> ExprResult:
        self.symbols.push_scope()
        definitely_returns = False
        for stmt in node.get("statements", []):
            if definitely_returns:
                self.warn("Unreachable code after return.")
            definitely_returns = bool(self.visit(stmt)) or definitely_returns
        tail = node.get("tail")
        if definitely_returns:
            result = ExprResult(UNIT, "_")
        elif tail is not None:
            result = self.visit_expr(tail, True)
        else:
            result = ExprResult(UNIT, "_")
        self.close_scope()
        return result

    def visit_if_expr(self, node: dict) -> ExprResult:
        cond = self.visit_expr(node["cond"], True)
        if not is_bool(cond.ty):
            self.error(f"if expression condition must be bool, got {cond.ty}.", node.get("cond"))
        else_branch = node.get("else")
        if else_branch is None:
            self.error("if expression requires else branch.", node)
            return ExprResult(UNKNOWN, "_")
        result_tmp = self.ir.new_temp("ifexpr")
        jz = self.ir.emit("jz", cond.place, "_", "_")
        then_res = self.visit_expr(node["then"], True)
        self.ir.emit("=", then_res.place, "_", result_tmp)
        j_end = self.ir.emit("j", "_", "_", "_")
        else_start = self.ir.next_quad()
        self.ir.backpatch(jz, else_start)
        else_res = self.visit_expr(else_branch, True)
        self.ir.emit("=", else_res.place, "_", result_tmp)
        end = self.ir.next_quad()
        self.ir.backpatch(j_end, end)
        if not same_type(then_res.ty, else_res.ty):
            self.error(f"if expression branch type mismatch: then {then_res.ty}, else {else_res.ty}.", node)
            return ExprResult(UNKNOWN, result_tmp)
        return ExprResult(then_res.ty, result_tmp)

    def visit_loop_expr(self, node: dict) -> ExprResult:
        result_tmp = self.ir.new_temp("loopexpr")
        loop_start = self.ir.next_quad()
        ctx = LoopContext(continue_target=loop_start, is_expr_loop=True, result_temp=result_tmp)
        self.loop_stack.append(ctx)
        self.visit_block(node["body"], True)
        self.loop_stack.pop()
        self.ir.backpatch_list(ctx.continue_jumps, loop_start)
        self.ir.emit("j", "_", "_", loop_start)
        loop_end = self.ir.next_quad()
        self.ir.backpatch_list(ctx.break_jumps, loop_end)
        if not ctx.break_value_types:
            self.error("loop expression must break with a value.", node)
            return ExprResult(UNKNOWN, result_tmp)
        first = ctx.break_value_types[0]
        for ty in ctx.break_value_types[1:]:
            if not same_type(first, ty):
                self.error(f"loop break value type mismatch: expected {first}, got {ty}.", node)
                return ExprResult(UNKNOWN, result_tmp)
        return ExprResult(first, result_tmp)

    def visit_unary(self, node: dict) -> ExprResult:
        op = node.get("op")
        if op in {"&", "&mut"}:
            mutable = op == "&mut" or bool(node.get("mutable", False))
            lv = self.analyze_lvalue(node["expr"], for_write=False)
            if lv is None:
                self.error(f"Cannot borrow non-lvalue expression with '{op}'.")
                return ExprResult(UNKNOWN, "_")
            if lv.symbol is not None:
                if mutable:
                    if not lv.mutable:
                        self.error(f"Cannot mutably borrow immutable variable '{lv.root_name}'.")
                    if lv.symbol.immut_borrows > 0:
                        self.error(f"Cannot create mutable borrow of '{lv.root_name}' because it is already immutably borrowed.")
                    if lv.symbol.mut_borrowed:
                        self.error(f"Cannot create mutable borrow of '{lv.root_name}' because it is already mutably borrowed.")
                    lv.symbol.mut_borrowed = True
                else:
                    if lv.symbol.mut_borrowed:
                        self.error(f"Cannot create immutable borrow of '{lv.root_name}' because it is already mutably borrowed.")
                    lv.symbol.immut_borrows += 1
            tmp = self.ir.new_temp(str(ReferenceType(lv.ty, mutable)))
            self.ir.emit("&mut" if mutable else "&", lv.place, "_", tmp)
            return ExprResult(ReferenceType(lv.ty, mutable), tmp)
        if op == "*":
            inner = self.visit_expr(node["expr"], True)
            if not isinstance(normalize_type(inner.ty), ReferenceType):
                self.error(f"Cannot dereference non-reference type {inner.ty}.")
                return ExprResult(UNKNOWN, "_")
            ref_ty = normalize_type(inner.ty)
            tmp = self.ir.new_temp(str(ref_ty.inner))
            self.ir.emit("*", inner.place, "_", tmp)
            return ExprResult(ref_ty.inner, tmp)
        self.error(f"Unsupported unary operator '{op}'.")
        return ExprResult(UNKNOWN, "_")

    def visit_array_literal(self, node: dict) -> ExprResult:
        elems = [self.visit_expr(e, True) for e in node.get("elements", [])]
        elem_ty = elems[0].ty if elems else UNKNOWN
        for i, elem in enumerate(elems):
            if not same_type(elem_ty, elem.ty):
                self.error(f"Array literal element {i} type mismatch: expected {elem_ty}, got {elem.ty}.")
        arr_ty = ArrayType(elem_ty, len(elems))
        tmp = self.ir.new_temp(str(arr_ty))
        self.ir.emit("array", len(elems), "_", tmp)
        for i, elem in enumerate(elems):
            self.ir.emit("[]=", elem.place, i, tmp)
        return ExprResult(arr_ty, tmp)

    def visit_tuple_literal(self, node: dict) -> ExprResult:
        elems = [self.visit_expr(e, True) for e in node.get("elements", [])]
        tup_ty = TupleType([e.ty for e in elems])
        tmp = self.ir.new_temp(str(tup_ty))
        self.ir.emit("tuple", len(elems), "_", tmp)
        for i, elem in enumerate(elems):
            self.ir.emit(".=", elem.place, i, tmp)
        return ExprResult(tup_ty, tmp)

    def visit_index_expr(self, node: dict) -> ExprResult:
        target = self.visit_expr(node["target"], True)
        index = self.visit_expr(node["index"], True)
        arr_ty = normalize_type(target.ty)
        if not is_i32(index.ty):
            self.error(f"Array index must be i32, got {index.ty}.")
        if not isinstance(arr_ty, ArrayType):
            self.error(f"Cannot index non-array type {target.ty}.")
            return ExprResult(UNKNOWN, "_")
        self.check_constant_index(node["index"], arr_ty)
        tmp = self.ir.new_temp(str(arr_ty.element))
        self.ir.emit("[]", target.place, index.place, tmp)
        return ExprResult(arr_ty.element, tmp)

    def visit_field_expr(self, node: dict) -> ExprResult:
        target = self.visit_expr(node["target"], True)
        tup_ty = normalize_type(target.ty)
        field = int(node.get("field", 0))
        if not isinstance(tup_ty, TupleType):
            self.error(f"Cannot access tuple field .{field} on non-tuple type {target.ty}.")
            return ExprResult(UNKNOWN, "_")
        if field < 0 or field >= len(tup_ty.elements):
            self.error(f"Tuple index {field} out of bounds for type {tup_ty}.")
            return ExprResult(UNKNOWN, "_")
        tmp = self.ir.new_temp(str(tup_ty.elements[field]))
        self.ir.emit(".", target.place, field, tmp)
        return ExprResult(tup_ty.elements[field], tmp)

    def visit_call_expr(self, node: dict, require_value: bool) -> ExprResult:
        func = self.symbols.lookup_func(node["callee"])
        if func is None:
            self.error(f"Function '{node['callee']}' is not defined.")
            return ExprResult(UNKNOWN, "_")
        args = node.get("args", [])
        if len(args) != len(func.params):
            self.error(f"Function '{func.name}' expects {len(func.params)} argument(s), got {len(args)}.")
        evaluated = []
        for index, arg in enumerate(args):
            res = self.visit_expr(arg, True)
            evaluated.append(res)
            if index < len(func.params) and not same_type(res.ty, func.params[index].ty):
                self.error(f"Argument {index + 1} of function '{func.name}' expects {func.params[index].ty}, got {res.ty}.")
        for res in evaluated:
            self.ir.emit("param", res.place)
        ret_place = "_"
        if not is_unit(func.return_type):
            ret_place = self.ir.new_temp(str(func.return_type))
        elif require_value:
            self.error(f"Function '{func.name}' has no return value and cannot be used as a value.")
        self.ir.emit("call", func.name, len(args), ret_place)
        return ExprResult(func.return_type, ret_place)

    def analyze_lvalue(self, node: dict, for_write: bool) -> LValueResult | None:
        kind = node.get("type")
        if kind == "Identifier":
            sym = self.symbols.lookup_var(node["name"])
            if sym is None:
                self.error(f"Variable '{node['name']}' is assigned before declaration.")
                return None
            return LValueResult(sym.ty or UNKNOWN, sym.name, bool(sym.mutable), sym, sym.name)
        if kind == "Unary" and node.get("op") == "*":
            base = self.visit_expr(node["expr"], True)
            ref_ty = normalize_type(base.ty)
            if not isinstance(ref_ty, ReferenceType):
                self.error(f"Cannot dereference non-reference type {base.ty}.")
                return None
            mutable = ref_ty.mutable
            if for_write and not mutable:
                self.error("Cannot assign through immutable reference.")
            return LValueResult(ref_ty.inner, base.place, mutable, None, base.place)
        if kind == "IndexExpr":
            target_lv = self.analyze_lvalue(node["target"], for_write=False)
            target_res = self.visit_expr(node["target"], True)
            index = self.visit_expr(node["index"], True)
            arr_ty = normalize_type(target_res.ty)
            if not is_i32(index.ty):
                self.error(f"Array index must be i32, got {index.ty}.")
            if not isinstance(arr_ty, ArrayType):
                self.error(f"Cannot index non-array type {target_res.ty}.")
                return None
            self.check_constant_index(node["index"], arr_ty)
            place = f"{target_res.place}[{index.place}]"
            return LValueResult(arr_ty.element, place, target_lv.mutable if target_lv else False, target_lv.symbol if target_lv else None, target_lv.root_name if target_lv else None)
        if kind == "FieldExpr":
            target_lv = self.analyze_lvalue(node["target"], for_write=False)
            target_res = self.visit_expr(node["target"], True)
            tup_ty = normalize_type(target_res.ty)
            field = int(node.get("field", 0))
            if not isinstance(tup_ty, TupleType):
                self.error(f"Cannot access tuple field .{field} on non-tuple type {target_res.ty}.")
                return None
            if field < 0 or field >= len(tup_ty.elements):
                self.error(f"Tuple index {field} out of bounds for type {tup_ty}.")
                return None
            place = f"{target_res.place}.{field}"
            return LValueResult(tup_ty.elements[field], place, target_lv.mutable if target_lv else False, target_lv.symbol if target_lv else None, target_lv.root_name if target_lv else None)
        self.error(f"Expression of type '{kind}' is not assignable lvalue.")
        return None

    def emit_store(self, target: dict, lvalue: LValueResult, expr: ExprResult) -> None:
        kind = target.get("type")
        if kind == "Unary" and target.get("op") == "*":
            ptr = self.visit_expr(target["expr"], True)
            self.ir.emit("=*", expr.place, "_", ptr.place)
        elif kind == "IndexExpr":
            base = self.visit_expr(target["target"], True)
            idx = self.visit_expr(target["index"], True)
            self.ir.emit("[]=", expr.place, idx.place, base.place)
        elif kind == "FieldExpr":
            base = self.visit_expr(target["target"], True)
            self.ir.emit(".=", expr.place, target.get("field", 0), base.place)
        else:
            self.ir.emit("=", expr.place, "_", lvalue.place)

    def check_constant_index(self, index_node: dict, arr_ty: ArrayType) -> None:
        if index_node.get("type") == "IntLiteral":
            value = int(index_node.get("value", 0))
            if value < 0 or value >= arr_ty.length:
                self.error(f"Array index {value} out of bounds for type {arr_ty}.")

    def root_lvalue_name(self, node: dict | None) -> str | None:
        if not node:
            return None
        if node.get("type") == "Identifier":
            return node.get("name")
        if node.get("type") in {"IndexExpr", "FieldExpr"}:
            return self.root_lvalue_name(node.get("target"))
        if node.get("type") == "Unary" and node.get("op") == "*":
            return self.root_lvalue_name(node.get("expr"))
        return None
