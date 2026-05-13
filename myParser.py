from __future__ import annotations

from dataclasses import dataclass

from tokenType import Token, TokenKind


class ASTNode(dict):
    def __eq__(self, other):
        def strip(value):
            if isinstance(value, dict):
                return {k: strip(v) for k, v in value.items() if k != "loc"}
            if isinstance(value, list):
                return [strip(v) for v in value]
            return value
        return strip(self) == strip(other)


@dataclass
class ParseError(Exception):
    message: str
    line: int
    col: int

    def __str__(self) -> str:
        return f"{self.message} at line {self.line}, col {self.col}"


class Parser:
    def __init__(self) -> None:
        self.tokens: list[Token] = []
        self.pos = 0

    def parse(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
        program = self.parse_program()
        self.expect(TokenKind.EOF, "Expected end of input")
        return self.wrap_ast_nodes(program)

    def loc(self, tk: Token) -> dict:
        return {"line": tk.line, "col": tk.col}

    def wrap_ast_nodes(self, value):
        if isinstance(value, dict):
            return ASTNode({k: self.wrap_ast_nodes(v) for k, v in value.items()})
        if isinstance(value, list):
            return [self.wrap_ast_nodes(v) for v in value]
        return value

    def parse_program(self):
        funcs = []
        while not self.check(TokenKind.EOF):
            if self.match(TokenKind.HASH):
                break
            funcs.append(self.parse_function())
        return {"type": "Program", "functions": funcs}

    def parse_function(self):
        fn_tk = self.expect(TokenKind.KW_FN, "Expected 'fn'")
        name = self.expect(TokenKind.IDENTIFIER, "Expected function name")
        self.expect(TokenKind.LPAREN, "Expected '('")
        params = []
        if not self.check(TokenKind.RPAREN):
            params = self.parse_params()
        self.expect(TokenKind.RPAREN, "Expected ')' after parameter list")

        ret_type = None
        if self.match(TokenKind.ARROW):
            ret_type = self.parse_type()

        body = self.parse_block()
        return {
            "type": "FunctionDecl",
            "name": name.lexeme,
            "params": params,
            "return_type": ret_type,
            "body": body,
            "loc": self.loc(fn_tk),
        }

    def parse_params(self):
        params = [self.parse_param()]
        while self.match(TokenKind.COMMA):
            if self.check(TokenKind.RPAREN):
                break
            params.append(self.parse_param())
        return params

    def parse_param(self):
        is_mut = self.match(TokenKind.KW_MUT)
        ident = self.expect(TokenKind.IDENTIFIER, "Expected parameter name")
        self.expect(TokenKind.COLON, "Expected ':' in parameter")
        ty = self.parse_type()
        return {"type": "Param", "mut": is_mut, "name": ident.lexeme, "ty": ty, "loc": self.loc(ident)}

    def parse_type(self):
        if self.match(TokenKind.KW_I32):
            return {"kind": "i32"}
        if self.match(TokenKind.AMP):
            mutable = self.match(TokenKind.KW_MUT)
            return {"kind": "ref", "mutable": mutable, "inner": self.parse_type()}
        if self.match(TokenKind.LBRACKET):
            element = self.parse_type()
            self.expect(TokenKind.SEMI, "Expected ';' in array type")
            length = self.expect(TokenKind.INTEGER, "Expected array length")
            self.expect(TokenKind.RBRACKET, "Expected ']' after array type")
            return {"kind": "array", "element": element, "length": int(length.lexeme)}
        if self.match(TokenKind.LPAREN):
            elements = []
            if not self.check(TokenKind.RPAREN):
                first = self.parse_type()
                if not self.match(TokenKind.COMMA):
                    self.expect(TokenKind.RPAREN, "Expected ')' after grouped type")
                    return first
                elements.append(first)
                if not self.check(TokenKind.RPAREN):
                    elements.append(self.parse_type())
                    while self.match(TokenKind.COMMA):
                        if self.check(TokenKind.RPAREN):
                            break
                        elements.append(self.parse_type())
            self.expect(TokenKind.RPAREN, "Expected ')' after tuple type")
            return {"kind": "tuple", "elements": elements}
        tk = self.peek()
        raise ParseError("Expected type", tk.line, tk.col)

    def parse_block(self):
        lbrace = self.expect(TokenKind.LBRACE, "Expected '{'")
        return self.parse_block_after_lbrace(lbrace, "Block")

    def parse_block_after_lbrace(self, lbrace: Token, node_type: str):
        stmts = []
        tail = None
        while not self.check(TokenKind.RBRACE):
            if self.check(TokenKind.EOF):
                tk = self.peek()
                raise ParseError("Unterminated block, missing '}'", tk.line, tk.col)
            if self.is_statement_start():
                stmts.append(self.parse_statement())
                continue
            expr = self.parse_expression()
            if self.match(TokenKind.ASSIGN):
                value = self.parse_expression()
                self.expect(TokenKind.SEMI, "Expected ';' after assignment")
                stmts.append({"type": "AssignStmt", "target": expr, "expr": value, "loc": expr.get("loc", self.loc(lbrace))})
                continue
            if self.match(TokenKind.SEMI):
                stmts.append({"type": "ExprStmt", "expr": expr, "loc": expr.get("loc", self.loc(lbrace))})
                continue
            tail = expr
            break
        self.expect(TokenKind.RBRACE, "Expected '}'")
        return {"type": node_type, "statements": stmts, "tail": tail, "loc": self.loc(lbrace)}

    def is_statement_start(self) -> bool:
        return self.peek().kind in {
            TokenKind.SEMI,
            TokenKind.KW_RETURN,
            TokenKind.KW_LET,
            TokenKind.KW_IF,
            TokenKind.KW_WHILE,
            TokenKind.KW_LOOP,
            TokenKind.KW_FOR,
            TokenKind.KW_BREAK,
            TokenKind.KW_CONTINUE,
        }

    def parse_statement(self):
        if self.match(TokenKind.SEMI):
            return {"type": "EmptyStmt", "loc": self.loc(self.previous())}

        if self.match(TokenKind.KW_RETURN):
            tk = self.previous()
            if self.match(TokenKind.SEMI):
                return {"type": "ReturnStmt", "expr": None, "loc": self.loc(tk)}
            expr = self.parse_expression()
            self.expect(TokenKind.SEMI, "Expected ';' after return expression")
            return {"type": "ReturnStmt", "expr": expr, "loc": self.loc(tk)}

        if self.match(TokenKind.KW_LET):
            tk = self.previous()
            decl = self.parse_var_decl(tk)
            self.expect(TokenKind.SEMI, "Expected ';' after let declaration")
            return {"type": "LetStmt", "decl": decl, "loc": self.loc(tk)}

        if self.match(TokenKind.KW_IF):
            return self.parse_if_stmt(self.previous())

        if self.match(TokenKind.KW_WHILE):
            tk = self.previous()
            cond = self.parse_expression()
            body = self.parse_block()
            return {"type": "WhileStmt", "cond": cond, "body": body, "loc": self.loc(tk)}

        if self.match(TokenKind.KW_LOOP):
            tk = self.previous()
            body = self.parse_block()
            return {"type": "LoopStmt", "body": body, "loc": self.loc(tk)}

        if self.match(TokenKind.KW_FOR):
            tk = self.previous()
            is_mut = self.match(TokenKind.KW_MUT)
            var_name = self.expect(TokenKind.IDENTIFIER, "Expected loop variable after 'for'")
            self.expect(TokenKind.KW_IN, "Expected 'in' after loop variable in for statement")
            start = self.parse_expression()
            self.expect(TokenKind.DOT_DOT, "Expected '..' in for range")
            end = self.parse_expression()
            body = self.parse_block()
            return {"type": "ForStmt", "mut": is_mut, "var": var_name.lexeme, "start": start, "end": end, "body": body, "loc": self.loc(tk)}

        if self.match(TokenKind.KW_BREAK):
            tk = self.previous()
            expr = None if self.check(TokenKind.SEMI) else self.parse_expression()
            self.expect(TokenKind.SEMI, "Expected ';' after break")
            return {"type": "BreakStmt", "expr": expr, "loc": self.loc(tk)}

        if self.match(TokenKind.KW_CONTINUE):
            tk = self.previous()
            self.expect(TokenKind.SEMI, "Expected ';' after continue")
            return {"type": "ContinueStmt", "loc": self.loc(tk)}

        expr = self.parse_expression()
        if self.match(TokenKind.ASSIGN):
            assign_tk = self.previous()
            value = self.parse_expression()
            self.expect(TokenKind.SEMI, "Expected ';' after assignment")
            return {"type": "AssignStmt", "target": expr, "expr": value, "loc": expr.get("loc", self.loc(assign_tk))}

        self.expect(TokenKind.SEMI, "Expected ';' after expression")
        return {"type": "ExprStmt", "expr": expr, "loc": expr.get("loc")}

    def parse_if_stmt(self, if_tk: Token | None = None):
        if_tk = if_tk or self.expect(TokenKind.KW_IF, "Expected 'if'")
        cond = self.parse_expression()
        then_block = self.parse_block()
        else_branch = None
        if self.match(TokenKind.KW_ELSE):
            if self.match(TokenKind.KW_IF):
                else_branch = self.parse_if_stmt(self.previous())
            else:
                else_branch = self.parse_block()
        return {"type": "IfStmt", "cond": cond, "then": then_block, "else": else_branch, "loc": self.loc(if_tk)}

    def parse_var_decl(self, let_tk: Token | None = None):
        is_mut = self.match(TokenKind.KW_MUT)
        name = self.expect(TokenKind.IDENTIFIER, "Expected variable name")
        ty = None
        init = None
        if self.match(TokenKind.COLON):
            ty = self.parse_type()
        if self.match(TokenKind.ASSIGN):
            init = self.parse_expression()
        return {"type": "VarDecl", "mut": is_mut, "name": name.lexeme, "ty": ty, "init": init, "loc": self.loc(name)}

    def parse_expression(self):
        return self.parse_comparison()

    def parse_comparison(self):
        expr = self.parse_additive()
        while self.match_any(TokenKind.LT, TokenKind.LE, TokenKind.GT, TokenKind.GE, TokenKind.EQ, TokenKind.NE):
            op_tk = self.previous()
            right = self.parse_additive()
            expr = {"type": "Binary", "op": op_tk.kind.value, "left": expr, "right": right, "loc": expr.get("loc", self.loc(op_tk))}
        return expr

    def parse_additive(self):
        expr = self.parse_multiplicative()
        while self.match_any(TokenKind.PLUS, TokenKind.MINUS):
            op_tk = self.previous()
            right = self.parse_multiplicative()
            expr = {"type": "Binary", "op": op_tk.kind.value, "left": expr, "right": right, "loc": expr.get("loc", self.loc(op_tk))}
        return expr

    def parse_multiplicative(self):
        expr = self.parse_unary()
        while self.match_any(TokenKind.STAR, TokenKind.SLASH):
            op_tk = self.previous()
            right = self.parse_unary()
            expr = {"type": "Binary", "op": op_tk.kind.value, "left": expr, "right": right, "loc": expr.get("loc", self.loc(op_tk))}
        return expr

    def parse_unary(self):
        if self.match(TokenKind.AMP):
            tk = self.previous()
            mutable = self.match(TokenKind.KW_MUT)
            return {"type": "Unary", "op": "&mut" if mutable else "&", "mutable": mutable, "expr": self.parse_unary(), "loc": self.loc(tk)}
        if self.match(TokenKind.STAR):
            tk = self.previous()
            return {"type": "Unary", "op": "*", "expr": self.parse_unary(), "loc": self.loc(tk)}
        return self.parse_postfix()

    def parse_postfix(self):
        expr = self.parse_primary()
        while True:
            if self.match(TokenKind.LPAREN):
                lparen = self.previous()
                args = []
                if not self.check(TokenKind.RPAREN):
                    args.append(self.parse_expression())
                    while self.match(TokenKind.COMMA):
                        if self.check(TokenKind.RPAREN):
                            break
                        args.append(self.parse_expression())
                self.expect(TokenKind.RPAREN, "Expected ')' after call arguments")
                if expr.get("type") != "Identifier":
                    raise ParseError("Call target must be an identifier", lparen.line, lparen.col)
                expr = {"type": "Call", "callee": expr["name"], "args": args, "loc": expr.get("loc", self.loc(lparen))}
                continue

            if self.match(TokenKind.LBRACKET):
                lb = self.previous()
                index_expr = self.parse_expression()
                self.expect(TokenKind.RBRACKET, "Expected ']' after index expression")
                expr = {"type": "IndexExpr", "target": expr, "index": index_expr, "loc": expr.get("loc", self.loc(lb))}
                continue

            if self.match(TokenKind.DOT):
                dot = self.previous()
                field = self.expect(TokenKind.INTEGER, "Expected tuple field index after '.'")
                expr = {"type": "FieldExpr", "target": expr, "field": int(field.lexeme), "loc": expr.get("loc", self.loc(dot))}
                continue

            break
        return expr

    def parse_primary(self):
        if self.match(TokenKind.INTEGER):
            tk = self.previous()
            return {"type": "IntLiteral", "value": int(tk.lexeme), "loc": self.loc(tk)}
        if self.match(TokenKind.IDENTIFIER):
            tk = self.previous()
            return {"type": "Identifier", "name": tk.lexeme, "loc": self.loc(tk)}
        if self.match(TokenKind.LBRACE):
            return self.parse_block_after_lbrace(self.previous(), "BlockExpr")
        if self.match(TokenKind.KW_IF):
            return self.parse_if_expr(self.previous())
        if self.match(TokenKind.KW_LOOP):
            tk = self.previous()
            return {"type": "LoopExpr", "body": self.parse_block(), "loc": self.loc(tk)}
        if self.match(TokenKind.LBRACKET):
            lb = self.previous()
            items = []
            if not self.check(TokenKind.RBRACKET):
                items.append(self.parse_expression())
                while self.match(TokenKind.COMMA):
                    if self.check(TokenKind.RBRACKET):
                        break
                    items.append(self.parse_expression())
            self.expect(TokenKind.RBRACKET, "Expected ']' after array literal")
            return {"type": "ArrayLiteral", "elements": items, "loc": self.loc(lb)}
        if self.match(TokenKind.LPAREN):
            lp = self.previous()
            if self.check(TokenKind.RPAREN):
                self.advance()
                return {"type": "TupleLiteral", "elements": [], "loc": self.loc(lp)}
            expr = self.parse_expression()
            if self.match(TokenKind.COMMA):
                items = [expr]
                while not self.check(TokenKind.RPAREN):
                    items.append(self.parse_expression())
                    if not self.match(TokenKind.COMMA):
                        break
                self.expect(TokenKind.RPAREN, "Expected ')' after tuple expression")
                return {"type": "TupleLiteral", "elements": items, "loc": self.loc(lp)}
            self.expect(TokenKind.RPAREN, "Expected ')' after expression")
            return {"type": "Grouped", "expr": expr, "loc": self.loc(lp)}
        tk = self.peek()
        raise ParseError("Expected expression", tk.line, tk.col)

    def parse_if_expr(self, if_tk: Token):
        cond = self.parse_expression()
        then_block = self.parse_block_expr_body()
        else_branch = None
        if self.match(TokenKind.KW_ELSE):
            if self.match(TokenKind.KW_IF):
                else_branch = self.parse_if_expr(self.previous())
            else:
                else_branch = self.parse_block_expr_body()
        return {"type": "IfExpr", "cond": cond, "then": then_block, "else": else_branch, "loc": self.loc(if_tk)}

    def parse_block_expr_body(self):
        lbrace = self.expect(TokenKind.LBRACE, "Expected '{' in expression branch")
        return self.parse_block_after_lbrace(lbrace, "BlockExpr")

    # helpers
    def peek(self) -> Token:
        return self.tokens[self.pos]

    def previous(self) -> Token:
        return self.tokens[self.pos - 1]

    def advance(self) -> Token:
        if not self.check(TokenKind.EOF):
            self.pos += 1
        return self.tokens[self.pos - 1]

    def check(self, kind: TokenKind) -> bool:
        return self.peek().kind == kind

    def check_next(self, kind: TokenKind) -> bool:
        if self.pos + 1 >= len(self.tokens):
            return False
        return self.tokens[self.pos + 1].kind == kind

    def match(self, kind: TokenKind) -> bool:
        if self.check(kind):
            self.advance()
            return True
        return False

    def match_any(self, *kinds: TokenKind) -> bool:
        for kind in kinds:
            if self.check(kind):
                self.advance()
                return True
        return False

    def expect(self, kind: TokenKind, msg: str) -> Token:
        if self.check(kind):
            return self.advance()
        tk = self.peek()
        raise ParseError(msg, tk.line, tk.col)

    # Backward-compatible method used by old GUI code
    def getParse(self, lex_items):
        tokens = []
        for item in lex_items:
            tk_kind = item["prop"]
            tokens.append(Token(tk_kind, item.get("content", ""), item["loc"]["row"], item["loc"]["col"]))
        try:
            return self.parse(tokens)
        except ParseError as e:
            return {"root": str(e), "err": {"row": e.line, "col": e.col}}
