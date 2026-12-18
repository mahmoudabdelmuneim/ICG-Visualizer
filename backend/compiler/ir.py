from dataclasses import dataclass, field
from typing import Callable

from .ast_nodes import Function, Symbol
from .diagnostics import Diagnostic, Location


@dataclass(frozen=True, slots=True)
class Constant:
    text: str
    type_name: str = "int"


@dataclass(frozen=True, slots=True)
class Temporary:
    text: str
    type_name: str


Operand = Constant | Temporary | Symbol
Formatter = Callable[[Operand], str]


@dataclass(frozen=True, slots=True)
class Instruction:
    kind: str
    result: Symbol | Temporary | None
    operands: tuple[Operand, ...]
    loc: Location
    operator: str = ""


@dataclass(frozen=True, slots=True)
class Edge:
    target: "Block"
    label: str = ""
    back: bool = False


@dataclass(frozen=True, slots=True)
class Terminator:
    kind: str
    loc: Location
    edges: tuple[Edge, ...]
    value: Operand | None = None


@dataclass(eq=False, slots=True)
class Block:
    label: str
    loc: Location
    role: str = "block"
    title: str = ""
    instructions: list[Instruction] = field(default_factory=list)
    terminator: Terminator | None = None

    @property
    def edges(self) -> tuple[Edge, ...]:
        return self.terminator.edges if self.terminator else ()


@dataclass(slots=True)
class Routine:
    function: Function | None
    blocks: list[Block]
    entry: Block
    exit: Block
    fragment_outputs: tuple[Symbol, ...] = ()

    @property
    def simple_fragment(self) -> bool:
        return self.function is None and len(self.blocks) == 3 and self.blocks[2] is self.exit


@dataclass(slots=True)
class FlowProgram:
    routines: list[Routine]
    prelude: list[str]
    names: dict[Symbol, str]
    reserved_names: set[str]
    warnings: list[Diagnostic]

    def name(self, operand: Operand) -> str:
        return self.names[operand] if isinstance(operand, Symbol) else operand.text


def instruction_text(instruction: Instruction, operand_text: Formatter, result: str | None = None) -> str:
    operands = [operand_text(operand) for operand in instruction.operands]
    operator = instruction.operator
    match instruction.kind:
        case "binary":
            value = f"{operands[0]} {operator} {operands[1]}"
        case "unary":
            value = f"{operator}{operands[0]}"
        case "cast":
            value = f"({operator}) {operands[0]}"
        case "call":
            value = f"call {operator}({', '.join(operands)})"
        case "load":
            value = f"load {operator}"
        case "store":
            return f"store {operands[0]} -> {operator}"
        case "copy":
            value = operands[0]
        case _:
            raise AssertionError(f"Unhandled instruction {instruction.kind}")
    if instruction.result is None:
        return value
    name = result if result is not None else operand_text(instruction.result)
    return f"{name} = {value}"


def terminator_text(terminator: Terminator, operand_text: Formatter) -> str:
    match terminator.kind:
        case "branch":
            yes, no = terminator.edges
            return f"if {operand_text(terminator.value)} goto {yes.target.label} else goto {no.target.label}"
        case "return":
            return "return" if terminator.value is None else f"return {operand_text(terminator.value)}"
        case "jump":
            edge = terminator.edges[0]
            return f"goto {edge.target.label}"
    raise AssertionError(f"Unhandled terminator {terminator.kind}")


def predecessors(routine: Routine) -> dict[Block, list[Block]]:
    incoming: dict[Block, list[Block]] = {block: [] for block in routine.blocks}
    for block in routine.blocks:
        for edge in block.edges:
            if block not in incoming[edge.target]:
                incoming[edge.target].append(block)
    return incoming
