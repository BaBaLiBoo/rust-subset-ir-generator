from __future__ import annotations

from dataclasses import dataclass, field

from ir import IRGenerator, Quadruple
from symbols import FunctionSymbol, Symbol, SymbolTable
from typesys import BOOL, I32, UNIT, UNKNOWN, Type, is_unknown, is_unit, normalize_type, same_type


@dataclass
class ExprResult:
    ty: Type
    place: str = "_"


@dataclass
class LoopContext:
    continue_target: int | None
    break_jumps: list[int] = field(default_factory=list)
    continue_jumps: list[int] = field(default_factory=list)


class SemanticAnalyzer:
    """AST Visitor that performs semantic checks and emits quadruple IR."""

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
        self.symbols = SymbolTable()
        self.ir = IRGenerator()
        self.errors = []
        self.warnings = []
        self.current_function = None
        self.loop_stack = []
        self.visit(ast)
        return {
            "ok": not self.errors,
            "errors": self.errors,
            "warnings": self.warnings,
            "quads": self.ir.quads,
        }

    def visit(self, node):
        if node is None:
            return False
        kind = node.get("type")
        method = getattr(self, f"visit_{kind}", None)
        if method is None:
            self.error(f"Unsupported AST node '{kind}'.")
            return False
        return method(node)

    def error(self, message: str) -> None:
        self.errors.append(message)

    def visit_Program(self, node: dict) -> bool:
        for func in node.get("functions", []):
            params = [
                Symbol(
                    p["name"],
                    normalize_type(p.get("ty")),
                    bool(p.get("mut", False)),
                    initialized=True,
                    is_param=True,
                )
                for p in func.get("params", [])
            ]
            symbol = FunctionSymbol(func["name"], params, normalize_type(func.get("return_type")))
            if not self.symbols.define_func(symbol):
                self.error(f"Function '{func['name']}' is defined more than once.")

        any_return = False
        for func in node.get("functions", []):
            any_return = self.visit_function_decl(func) or any_return
        return any_return

    def visit_FunctionDecl(self, node: dict) -> bool:  # compatibility with direct visit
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
            self.error(f"Function '{func.name}' with return type '{func.return_type}' may exit without return.")

        self.check_unresolved_symbols(self.symbols.pop_scope())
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
            stmt_returns = self.visit_stmt(stmt)
            definitely_returns = definitely_returns or stmt_returns
        if create_scope:
            self.check_unresolved_symbols(self.symbols.pop_scope())
        return definitely_returns

    def check_unresolved_symbols(self, scope) -> None:
        for bindings in scope.symbols.values():
            for sym in bindings:
                if is_unknown(sym.ty):
                    self.error(f"Variable '{sym.name}' leaves scope before its type can be inferred.")

    def visit_stmt(self, node: dict) -> bool:
        return bool(self.visit(node))

    def visit_EmptyStmt(self, node: dict) -> bool:
        return False

    def visit_LetStmt(self, node: dict) -> bool:
        decl = node["decl"]
        explicit_ty = normalize_type(decl.get("ty")) if decl.get("ty") is not None else UNKNOWN
        init = decl.get("init")
        initialized = init is not None
        final_ty = explicit_ty
        init_res = None
        if init is not None:
            init_res = self.visit_expr(init, require_value=True)
            if is_unknown(final_ty):
                final_ty = init_res.ty
            elif not same_type(final_ty, init_res.ty):
                self.error(
                    f"Variable '{decl['name']}' initializer type mismatch: expected '{final_ty}', got '{init_res.ty}'."
                )
        sym_ty = None if is_unknown(final_ty) else final_ty
        self.symbols.define_var(decl["name"], sym_ty, bool(decl.get("mut", False)), initialized)
        if init_res is not None:
            self.ir.emit("=", init_res.place, "_", decl["name"])
        return False

    def visit_AssignStmt(self, node: dict) -> bool:
        sym = self.symbols.lookup_var(node["target"])
        expr = self.visit_expr(node["expr"], require_value=True)
        if sym is None:
            self.error(f"Variable '{node['target']}' is assigned before declaration.")
            return False
        if sym.initialized and not sym.mutable:
            self.error(f"Immutable variable '{sym.name}' cannot be assigned twice.")
        if is_unknown(sym.ty):
            sym.ty = expr.ty
        elif not same_type(sym.ty, expr.ty):
            self.error(f"Assignment to '{sym.name}' has type mismatch: expected '{sym.ty}', got '{expr.ty}'.")
        sym.initialized = True
        self.ir.emit("=", expr.place, "_", sym.name)
        return False

    def visit_ReturnStmt(self, node: dict) -> bool:
        expected = self.current_function.return_type if self.current_function else UNIT
        expr = node.get("expr")
        if expr is None:
            if not is_unit(expected):
                self.error(
                    f"Function '{self.current_function.name}' must return '{expected}', but found bare return."
                )
            self.ir.emit("ret")
            return True

        res = self.visit_expr(expr, require_value=True)
        if is_unit(expected):
            self.error(f"Function '{self.current_function.name}' has no return type but returns a value.")
        elif not same_type(expected, res.ty):
            self.error(
                f"Return type mismatch in function '{self.current_function.name}': expected '{expected}', got '{res.ty}'."
            )
        self.ir.emit("ret", res.place)
        return True

    def visit_ExprStmt(self, node: dict) -> bool:
        self.visit_expr(node["expr"], require_value=False)
        return False

    def visit_IfStmt(self, node: dict) -> bool:
        cond = self.visit_expr(node["cond"], require_value=True)
        if not same_type(cond.ty, BOOL):
            self.error(f"if condition must be bool, got '{cond.ty}'.")
        jz = self.ir.emit("jz", cond.place, "_", "_")
        then_returns = self.visit_block(node["then"], create_scope=True)
        j_end = self.ir.emit("j", "_", "_", "_")
        else_start = self.ir.next_quad()
        self.ir.backpatch(jz, else_start)

        else_returns = False
        else_branch = node.get("else")
        if else_branch is not None:
            if else_branch.get("type") == "IfStmt":
                else_returns = self.visit_IfStmt(else_branch)
            else:
                else_returns = self.visit_block(else_branch, create_scope=True)
        end = self.ir.next_quad()
        self.ir.backpatch(j_end, end)
        return then_returns and else_branch is not None and else_returns

    def visit_WhileStmt(self, node: dict) -> bool:
        loop_start = self.ir.next_quad()
        cond = self.visit_expr(node["cond"], require_value=True)
        if not same_type(cond.ty, BOOL):
            self.error(f"while condition must be bool, got '{cond.ty}'.")
        exit_jump = self.ir.emit("jz", cond.place, "_", "_")
        ctx = LoopContext(continue_target=loop_start)
        self.loop_stack.append(ctx)
        self.visit_block(node["body"], create_scope=True)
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
        self.visit_block(node["body"], create_scope=True)
        self.loop_stack.pop()
        self.ir.backpatch_list(ctx.continue_jumps, loop_start)
        self.ir.emit("j", "_", "_", loop_start)
        loop_end = self.ir.next_quad()
        self.ir.backpatch_list(ctx.break_jumps, loop_end)
        return False

    def visit_ForStmt(self, node: dict) -> bool:
        start = self.visit_expr(node["start"], require_value=True)
        end_expr = self.visit_expr(node["end"], require_value=True)
        if not same_type(start.ty, I32):
            self.error(f"for range start must be i32, got '{start.ty}'.")
        if not same_type(end_expr.ty, I32):
            self.error(f"for range end must be i32, got '{end_expr.ty}'.")

        self.symbols.push_scope()
        loop_var = self.symbols.define_var(node["var"], I32, bool(node.get("mut", False)), True)
        self.ir.emit("=", start.place, "_", loop_var.name)
        loop_start = self.ir.next_quad()
        cond_tmp = self.ir.new_temp("bool")
        self.ir.emit("<", loop_var.name, end_expr.place, cond_tmp)
        exit_jump = self.ir.emit("jz", cond_tmp, "_", "_")
        ctx = LoopContext(continue_target=None)
        self.loop_stack.append(ctx)
        self.visit_block(node["body"], create_scope=True)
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
        self.check_unresolved_symbols(self.symbols.pop_scope())
        return False

    def visit_BreakStmt(self, node: dict) -> bool:
        if not self.loop_stack:
            self.error("break can only be used inside a loop.")
            return False
        jump = self.ir.emit("j", "_", "_", "_")
        self.loop_stack[-1].break_jumps.append(jump)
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
                self.error(f"Variable '{node['name']}' is used before declaration.")
                return ExprResult(UNKNOWN, node["name"])
            if not sym.initialized:
                self.error(f"Variable '{node['name']}' is used before initialization.")
            if is_unknown(sym.ty):
                self.error(f"Variable '{node['name']}' is used before its type can be inferred.")
                return ExprResult(UNKNOWN, node["name"])
            return ExprResult(sym.ty, sym.name)
        if kind == "Grouped":
            return self.visit_expr(node["expr"], require_value=require_value)
        if kind == "Binary":
            left = self.visit_expr(node["left"], require_value=True)
            right = self.visit_expr(node["right"], require_value=True)
            op = node["op"]
            if op in self.ARITH_OPS:
                if not same_type(left.ty, I32) or not same_type(right.ty, I32):
                    self.error(f"Operator '{op}' requires i32 operands, got '{left.ty}' and '{right.ty}'.")
                tmp = self.ir.new_temp("i32")
                self.ir.emit(op, left.place, right.place, tmp)
                return ExprResult(I32, tmp)
            if op in self.CMP_OPS:
                if not same_type(left.ty, right.ty):
                    self.error(f"Operator '{op}' requires operands of the same type, got '{left.ty}' and '{right.ty}'.")
                tmp = self.ir.new_temp("bool")
                self.ir.emit(op, left.place, right.place, tmp)
                return ExprResult(BOOL, tmp)
        if kind == "Call":
            return self.visit_call_expr(node, require_value=require_value)
        if kind in {"Unary", "ArrayLiteral", "TupleLiteral", "IndexExpr"}:
            self.error(f"Semantic analysis for '{kind}' is reserved for a later extension.")
            return ExprResult(UNKNOWN, "_")
        self.error(f"Unsupported expression node '{kind}'.")
        return ExprResult(UNKNOWN, "_")

    def visit_call_expr(self, node: dict, require_value: bool) -> ExprResult:
        func = self.symbols.lookup_func(node["callee"])
        if func is None:
            self.error(f"Function '{node['callee']}' is not defined.")
            return ExprResult(UNKNOWN, "_")
        args = node.get("args", [])
        if len(args) != len(func.params):
            self.error(
                f"Function '{func.name}' expects {len(func.params)} argument(s), got {len(args)}."
            )
        evaluated: list[ExprResult] = []
        for index, arg in enumerate(args):
            res = self.visit_expr(arg, require_value=True)
            evaluated.append(res)
            if index < len(func.params) and not same_type(res.ty, func.params[index].ty):
                self.error(
                    f"Argument {index + 1} of function '{func.name}' expects '{func.params[index].ty}', got '{res.ty}'."
                )
        for res in evaluated:
            self.ir.emit("param", res.place)
        ret_place = "_"
        if not is_unit(func.return_type):
            ret_place = self.ir.new_temp(str(func.return_type))
        elif require_value:
            self.error(f"Function '{func.name}' has no return value and cannot be used as a value.")
        self.ir.emit("call", func.name, len(args), ret_place)
        return ExprResult(func.return_type, ret_place)
