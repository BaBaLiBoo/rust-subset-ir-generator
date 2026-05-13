from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Type:
    """Small type descriptor used by the Rust-subset semantic pass."""

    name: str

    def __str__(self) -> str:
        return self.name


I32 = Type("i32")
BOOL = Type("bool")
UNIT = Type("unit")
UNKNOWN = Type("unknown")


class ReferenceType(Type):
    def __init__(self, inner: Type):
        super().__init__(f"&{inner}")
        self.inner = inner


class ArrayType(Type):
    def __init__(self, element: Type):
        super().__init__(f"[{element}]")
        self.element = element


class TupleType(Type):
    def __init__(self, elements: list[Type]):
        super().__init__("(" + ", ".join(str(t) for t in elements) + ")")
        self.elements = elements


def normalize_type(ty: str | Type | None) -> Type:
    if ty is None:
        return UNIT
    if isinstance(ty, Type):
        return ty
    if ty == "i32":
        return I32
    if ty == "bool":
        return BOOL
    if ty in {"unit", "None"}:
        return UNIT
    return Type(ty)


def same_type(left: Type | None, right: Type | None) -> bool:
    if left is None or right is None:
        return False
    return left.name == right.name


def is_unknown(ty: Type | None) -> bool:
    return ty is None or ty.name == UNKNOWN.name


def is_unit(ty: Type | None) -> bool:
    return ty is None or ty.name == UNIT.name
