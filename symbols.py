from __future__ import annotations

from dataclasses import dataclass, field

from typesys import Type


@dataclass
class Symbol:
    name: str
    ty: Type | None
    mutable: bool
    initialized: bool
    is_param: bool = False
    immut_borrows: int = 0
    mut_borrowed: bool = False
    owner: str | None = None
    ref_mutable: bool = False


@dataclass
class FunctionSymbol:
    name: str
    params: list[Symbol]
    return_type: Type


@dataclass
class Scope:
    symbols: dict[str, list[Symbol]] = field(default_factory=dict)


class SymbolTable:
    """Stacked scopes with Rust-style shadowing for `let` bindings."""

    def __init__(self) -> None:
        self.scopes: list[Scope] = []
        self.functions: dict[str, FunctionSymbol] = {}

    def push_scope(self) -> None:
        self.scopes.append(Scope())

    def pop_scope(self) -> Scope:
        return self.scopes.pop()

    def define_var(
        self,
        name: str,
        ty: Type | None,
        mutable: bool,
        initialized: bool,
        is_param: bool = False,
    ) -> Symbol:
        if not self.scopes:
            self.push_scope()
        sym = Symbol(name, ty, mutable, initialized, is_param)
        self.scopes[-1].symbols.setdefault(name, []).append(sym)
        return sym

    def lookup_var(self, name: str) -> Symbol | None:
        for scope in reversed(self.scopes):
            bindings = scope.symbols.get(name)
            if bindings:
                return bindings[-1]
        return None

    def define_func(self, func: FunctionSymbol) -> bool:
        if func.name in self.functions:
            return False
        self.functions[func.name] = func
        return True

    def lookup_func(self, name: str) -> FunctionSymbol | None:
        return self.functions.get(name)
