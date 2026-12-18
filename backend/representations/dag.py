from collections import defaultdict

from ..compiler.ast_nodes import Symbol
from ..compiler.diagnostics import Location
from ..compiler.ir import Constant, FlowProgram, Instruction, Operand, Temporary, instruction_text
from .result import Graph, Result, Step


class ValueGraph:
    def __init__(self, graph: Graph, steps: list[Step], flow: FlowProgram, group: str):
        self.graph, self.steps, self.flow, self.group = graph, steps, flow, group
        self.values: dict[Symbol | Temporary, str] = {}
        self.constants: dict[Constant, str] = {}
        self.operations: dict[tuple, str] = {}

    def value(self, operand: Operand, loc: Location) -> str:
        if isinstance(operand, Constant):
            if operand.text == "undef":
                return self.graph.node("undef", "literal", "Uninitialized value.", loc, self.group)
            if operand not in self.constants:
                self.constants[operand] = self.graph.node(operand.text, "literal", f"Constant of type {operand.type_name}.", loc, self.group)
            return self.constants[operand]
        if operand not in self.values:
            self.values[operand] = self.graph.node(self.flow.name(operand), "identifier", "Value available on entry to this basic block.", loc, self.group)
        return self.values[operand]

    def root(self, label: str, kind: str, code: str, loc: Location, operand_nodes: list[str]) -> str:
        node = self.graph.node(label, kind, code, loc, self.group)
        for index, operand in enumerate(operand_nodes):
            role = ("left", "right")[index] if kind == "operator" and len(operand_nodes) == 2 else ""
            self.graph.connect(node, operand, role)
        return node

    def instruction(self, instruction: Instruction):
        operand_nodes = [self.value(operand, instruction.loc) for operand in instruction.operands]
        target = instruction.result
        code = instruction_text(instruction, self.flow.name)
        kind, operator = instruction.kind, instruction.operator
        if kind == "copy":
            self.values[target] = operand_nodes[0]
            if isinstance(target, Symbol):
                node = self.root(f"{self.flow.name(target)} =", "declaration", code, instruction.loc, operand_nodes)
                self.steps.append(Step("Record the assigned value", "Point the destination at its new value. Later expressions read from this updated mapping.", code, instruction.loc.line, node))
            return
        if kind in {"call", "load", "store"}:
            label = f"{operator}()" if kind == "call" else f"{kind} {operator}"
            node = self.root(label, "control", code, instruction.loc, operand_nodes)
            if target is not None:
                self.values[target] = node
            if kind in {"call", "store"}:
                self.operations.clear()
            self.steps.append(Step("Record a separate effect", "Keep calls and global memory operations distinct. Writes and calls also clear cached operations.", code, instruction.loc.line, node))
            return
        key = (kind, operator, target.type_name, *operand_nodes)
        node = self.operations.get(key)
        if node is None:
            label = f"({operator})" if kind == "cast" else operator
            node = self.root(label, "operator", code, instruction.loc, operand_nodes)
            self.operations[key] = node
            self.steps.append(Step("Create an expression node", "This operator and its ordered operand values have a new identity in the block.", code, instruction.loc.line, node))
        else:
            self.steps.append(Step("Reuse the shared expression", "The operator, type, and ordered operand values match an existing node. Both uses share that node.", code, instruction.loc.line, node))
        self.values[target] = node


def generate(flow: FlowProgram) -> Result:
    graph = Graph()
    steps = [Step("Number values within each block", "Start a fresh value map for each basic block. Share an expression only when its operator and the identities of its operands match within that block.")]
    for routine in flow.routines:
        name = routine.function.name if routine.function else "Fragment"
        for block in routine.blocks:
            values = ValueGraph(graph, steps, flow, f"{name} · {block.label}")
            for instruction in block.instructions:
                values.instruction(instruction)
            term = block.terminator
            if term and term.value is not None:
                label = "test" if term.kind == "branch" else "return"
                operand = values.value(term.value, term.loc)
                values.root(label, "control", f"{label} {flow.name(term.value)}", term.loc, [operand])

    lines = list(flow.prelude)
    outgoing = defaultdict(list)
    for edge in graph.edges:
        outgoing[edge.source].append(f"{edge.target} ({edge.label})" if edge.label else edge.target)
    group = ""
    for node in graph.nodes:
        if node.group != group:
            group = node.group
            lines.append(f"\n{group}")
        tail = f" → {', '.join(outgoing[node.id])}" if outgoing[node.id] else ""
        lines.append(f"  {node.id}  {node.label}{tail}")
    return Result("dag", "\n".join(lines).strip() or "No expression values to graph.", steps, graph, list(flow.warnings))
