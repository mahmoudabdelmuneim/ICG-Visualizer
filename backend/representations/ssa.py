from collections import defaultdict, deque
from dataclasses import dataclass, field

from ..compiler.ast_nodes import Symbol
from ..compiler.ir import Block, FlowProgram, Operand, Routine, instruction_text, predecessors, terminator_text
from .flow_text import explain_instruction, render_routine, visible_terminator
from .result import Result, Step


@dataclass(slots=True)
class Phi:
    version: str = ""
    inputs: dict[Block, str] = field(default_factory=dict)


def dominators(routine: Routine, incoming: dict[Block, list[Block]]) -> dict[Block, Block]:
    """At a join, a dominator must appear on every incoming path."""
    entry = routine.entry
    dom = {block: ({entry} if block is entry else set(routine.blocks)) for block in routine.blocks}
    changed = True
    while changed:
        changed = False
        for block in routine.blocks[1:]:
            updated = {block} | set.intersection(*(dom[parent] for parent in incoming[block]))
            if updated != dom[block]:
                dom[block] = updated
                changed = True
    return {
        block: max(dom[block] - {block}, key=lambda candidate: len(dom[candidate]))
        for block in routine.blocks[1:]
    }


def live_sets(routine: Routine) -> tuple[dict[Block, set[Symbol]], dict[Block, set[Symbol]]]:
    uses: dict[Block, set[Symbol]] = {}
    definitions: dict[Block, set[Symbol]] = {}
    for block in routine.blocks:
        used: set[Symbol] = set()
        defined: set[Symbol] = set()
        for instruction in block.instructions:
            used.update(operand for operand in instruction.operands if isinstance(operand, Symbol) and operand not in defined)
            if isinstance(instruction.result, Symbol):
                defined.add(instruction.result)
        if block.terminator and isinstance(block.terminator.value, Symbol) and block.terminator.value not in defined:
            used.add(block.terminator.value)
        if block.terminator and block.terminator.kind == "jump" and block.edges[0].target is routine.exit:
            # A pasted fragment can continue in the caller's scope after falling through.
            used.update(symbol for symbol in routine.fragment_outputs if symbol not in defined)
        uses[block], definitions[block] = used, defined
    live_in: dict[Block, set[Symbol]] = {block: set() for block in routine.blocks}
    changed = True
    while changed:
        changed = False
        for block in reversed(routine.blocks):
            live_out = set().union(*(live_in[edge.target] for edge in block.edges))
            updated = uses[block] | (live_out - definitions[block])
            if updated != live_in[block]:
                live_in[block] = updated
                changed = True
    return live_in, definitions


def place_phis(
    routine: Routine, incoming: dict[Block, list[Block]], idom: dict[Block, Block],
) -> dict[Block, dict[Symbol, Phi]]:
    frontier = {block: set() for block in routine.blocks}
    for block, parents in incoming.items():
        if len(parents) < 2:
            continue
        for parent in parents:
            # Walk upward until the join is already dominated by the current block.
            runner = parent
            while runner is not idom[block]:
                frontier[runner].add(block)
                runner = idom[runner]
    live_in, definitions = live_sets(routine)
    defining_blocks: dict[Symbol, list[Block]] = defaultdict(list)
    order = {block: index for index, block in enumerate(routine.blocks)}
    for block in routine.blocks:
        for symbol in definitions[block]:
            defining_blocks[symbol].append(block)
    phis: dict[Block, dict[Symbol, Phi]] = {block: {} for block in routine.blocks}
    for symbol in sorted(defining_blocks, key=lambda item: item.id):
        pending = deque(defining_blocks[symbol])
        while pending:
            defining = pending.popleft()
            for join in sorted(frontier[defining], key=order.__getitem__):
                if symbol in live_in[join] and symbol not in phis[join]:
                    phis[join][symbol] = Phi()
                    if symbol not in definitions[join]:
                        pending.append(join)
    return phis


class Renamer:
    def __init__(self, flow: FlowProgram):
        self.flow = flow
        self.used_names = set(flow.reserved_names) | set(flow.names.values())
        self.versions: dict[Symbol, int] = defaultdict(int)
        self.stacks: dict[Symbol, list[str]] = defaultdict(list)

    def use(self, operand: Operand) -> str:
        if not isinstance(operand, Symbol):
            return self.flow.name(operand)
        if self.stacks[operand]:
            return self.stacks[operand][-1]
        return self.flow.name(operand) if operand.kind in {"parameter", "fragment"} else "undef"

    def define(self, symbol: Symbol) -> str:
        while True:
            self.versions[symbol] += 1
            base = self.flow.name(symbol)
            separator = "." if "@" in base or symbol.kind == "flow" else ""
            name = f"{base}{separator}{self.versions[symbol]}"
            if name not in self.used_names:
                break
        self.used_names.add(name)
        self.stacks[symbol].append(name)
        return name

    def routine(self, routine: Routine) -> tuple[list[str], list[Step]]:
        incoming = predecessors(routine)
        idom = dominators(routine, incoming)
        phis = place_phis(routine, incoming, idom)
        tree: dict[Block, list[Block]] = defaultdict(list)
        for child, parent in idom.items():
            tree[parent].append(child)
        written: dict[Block, list[Step]] = defaultdict(list)
        undo: dict[Block, list[Symbol]] = {}
        work = [(routine.entry, False)]
        while work:
            block, leaving = work.pop()
            if leaving:
                for symbol in reversed(undo.pop(block)):
                    self.stacks[symbol].pop()
                continue
            pushed = undo[block] = []
            for symbol, phi in phis[block].items():
                phi.version = self.define(symbol)
                pushed.append(symbol)
            for instruction in block.instructions:
                # Read all operands before pushing the new target version.
                if isinstance(instruction.result, Symbol):
                    operands = {operand: self.use(operand) for operand in instruction.operands}
                    name = self.define(instruction.result)
                    pushed.append(instruction.result)
                    code = instruction_text(instruction, operands.__getitem__, name)
                    written[block].append(Step(
                        f"Define {name}", f"Give the assignment to '{instruction.result.name}' a fresh version.", code, instruction.loc.line,
                    ))
                else:
                    code = instruction_text(instruction, self.use)
                    written[block].append(explain_instruction(instruction, code))
            terminator = visible_terminator(routine, block)
            if terminator:
                code = terminator_text(terminator, self.use)
                written[block].append(Step("Transfer control", "Use the current versions along this path.", code, terminator.loc.line))
            for edge in block.edges:
                for symbol, phi in phis[edge.target].items():
                    phi.inputs[block] = self.use(symbol)
            work.append((block, True))
            work.extend((child, False) for child in reversed(tree[block]))

        for block in routine.blocks[1:]:
            if not phis[block]:
                continue
            merge_steps = []
            for symbol, phi in phis[block].items():
                values = ", ".join(f"{parent.label}: {phi.inputs[parent]}" for parent in incoming[block])
                code = f"{phi.version} = phi({values})"
                merge_steps.append(Step("Merge incoming versions", f"Choose the version of '{symbol.name}' associated with the predecessor block that transferred control here.", code, block.loc.line))
            written[block] = merge_steps + written[block]
        return render_routine(routine, written)


def generate(flow: FlowProgram) -> Result:
    lines = list(flow.prelude)
    steps = [Step("Find definitions and joins", "Build basic blocks, identify where definitions reach a join, and insert a phi function when a variable is live there. Incoming values keep their original names until assigned.")]
    renamer = Renamer(flow)
    for routine in flow.routines:
        code, routine_steps = renamer.routine(routine)
        lines.extend(code)
        steps.extend(routine_steps)
    return Result("ssa", "\n".join(lines).strip() or "No executable instructions.", steps, warnings=list(flow.warnings))
