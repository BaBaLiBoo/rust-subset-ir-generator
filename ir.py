from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Quadruple:
    op: str
    arg1: str = "_"
    arg2: str = "_"
    result: str = "_"

    def __str__(self) -> str:
        return f"({self.op}, {self.arg1}, {self.arg2}, {self.result})"


class IRGenerator:
    def __init__(self) -> None:
        self.quads: list[Quadruple] = []
        self.temp_count = 0
        self.temp_types: dict[str, str] = {}

    def emit(self, op: str, arg1: object = "_", arg2: object = "_", result: object = "_") -> int:
        quad = Quadruple(op, str(arg1), str(arg2), str(result))
        self.quads.append(quad)
        return len(self.quads) - 1

    def new_temp(self, ty: str = "i32") -> str:
        self.temp_count += 1
        name = f"T{self.temp_count}"
        self.temp_types[name] = ty
        return name

    def next_quad(self) -> int:
        return len(self.quads)

    def backpatch(self, index: int, target: int) -> None:
        self.quads[index].result = str(target)

    def backpatch_list(self, indices: list[int], target: int) -> None:
        for index in indices:
            self.backpatch(index, target)

    def format_quads(self) -> str:
        return "\n".join(f"{i}: {quad}" for i, quad in enumerate(self.quads))
