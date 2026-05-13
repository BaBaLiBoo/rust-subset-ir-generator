from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Type:
    """Small structural type descriptor used by the Rust-subset semantic pass."""

    name: str

    def __str__(self) -> str:
        return self.name


I32 = Type("i32")
BOOL = Type("bool")
UNIT = Type("unit")
UNKNOWN = Type("unknown")


@dataclass(frozen=True)
class ReferenceType(Type):
    inner: Type
    mutable: bool = False

    def __init__(self, inner: Type, mutable: bool = False):
        object.__setattr__(self, "inner", normalize_type(inner))
        object.__setattr__(self, "mutable", mutable)
        prefix = "&mut " if mutable else "&"
        object.__setattr__(self, "name", f"{prefix}{self.inner}")


@dataclass(frozen=True)
class ArrayType(Type):
    element: Type
    length: int

    def __init__(self, element: Type, length: int):
        object.__setattr__(self, "element", normalize_type(element))
        object.__setattr__(self, "length", int(length))
        object.__setattr__(self, "name", f"[{self.element};{self.length}]")


@dataclass(frozen=True)
class TupleType(Type):
    elements: list[Type]

    def __init__(self, elements: list[Type]):
        normalized = [normalize_type(t) for t in elements]
        object.__setattr__(self, "elements", normalized)
        if len(normalized) == 1:
            name = f"({normalized[0]},)"
        else:
            name = "(" + ",".join(str(t) for t in normalized) + ")"
        object.__setattr__(self, "name", name)


def normalize_type(raw: Any) -> Type:
    if raw is None:
        return UNIT
    if isinstance(raw, (ReferenceType, ArrayType, TupleType)):
        return raw
    if isinstance(raw, Type):
        if raw.name == "i32":
            return I32
        if raw.name == "bool":
            return BOOL
        if raw.name in {"unit", "None", "()"}:
            return UNIT if raw.name != "()" else TupleType([])
        if raw.name == "unknown":
            return UNKNOWN
        return raw
    if isinstance(raw, dict):
        kind = raw.get("kind")
        if kind == "i32":
            return I32
        if kind == "bool":
            return BOOL
        if kind == "unit":
            return UNIT
        if kind == "unknown":
            return UNKNOWN
        if kind == "ref":
            return ReferenceType(normalize_type(raw.get("inner")), bool(raw.get("mutable", False)))
        if kind == "array":
            return ArrayType(normalize_type(raw.get("element")), int(raw.get("length", 0)))
        if kind == "tuple":
            return TupleType([normalize_type(t) for t in raw.get("elements", [])])
    if isinstance(raw, str):
        text = raw.strip()
        if text == "i32":
            return I32
        if text == "bool":
            return BOOL
        if text in {"unit", "None"}:
            return UNIT
        if text == "unknown":
            return UNKNOWN
        if text == "()":
            return TupleType([])
    return Type(str(raw))


def same_type(left: Type | None, right: Type | None) -> bool:
    left = normalize_type(left) if left is not None else None
    right = normalize_type(right) if right is not None else None
    if left is None or right is None or is_unknown(left) or is_unknown(right):
        return False
    if isinstance(left, ReferenceType) and isinstance(right, ReferenceType):
        return left.mutable == right.mutable and same_type(left.inner, right.inner)
    if isinstance(left, ArrayType) and isinstance(right, ArrayType):
        return left.length == right.length and same_type(left.element, right.element)
    if isinstance(left, TupleType) and isinstance(right, TupleType):
        return len(left.elements) == len(right.elements) and all(same_type(a, b) for a, b in zip(left.elements, right.elements))
    return type(left) is Type and type(right) is Type and left.name == right.name


def is_i32(ty: Type | None) -> bool:
    return same_type(ty, I32)


def is_bool(ty: Type | None) -> bool:
    return same_type(ty, BOOL)


def is_unit(ty: Type | None) -> bool:
    return ty is None or same_type(ty, UNIT)


def is_unknown(ty: Type | None) -> bool:
    return ty is None or normalize_type(ty).name == UNKNOWN.name


def is_reference(ty: Type | None) -> bool:
    return isinstance(normalize_type(ty), ReferenceType) if ty is not None else False


def is_mut_reference(ty: Type | None) -> bool:
    norm = normalize_type(ty) if ty is not None else None
    return isinstance(norm, ReferenceType) and norm.mutable


def is_array(ty: Type | None) -> bool:
    return isinstance(normalize_type(ty), ArrayType) if ty is not None else False


def is_tuple(ty: Type | None) -> bool:
    return isinstance(normalize_type(ty), TupleType) if ty is not None else False
