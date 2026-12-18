from ..compiler import source_text
from ..compiler.ir import FlowProgram, instruction_text, terminator_text
from .result import Graph, Result, Step


def generate(flow: FlowProgram) -> Result:
    graph = Graph()
    lines = list(flow.prelude)
    steps = [Step("Split the code into basic blocks", "Each block runs its instructions in order and transfers control at the end. Start a new block at each branch destination, loop boundary, or join.")]
    for routine in flow.routines:
        group = routine.function.name if routine.function else "Fragment"
        signature = source_text.function_signature(routine.function) if routine.function else "C fragment"
        lines.append(f"\n{signature}")
        identifiers = {}
        for block in routine.blocks:
            code = [instruction_text(instruction, flow.name) for instruction in block.instructions]
            term = block.terminator
            if term and term.kind != "jump":
                code.append(terminator_text(term, flow.name))
            label = f"{block.label} · {block.title}" if block.title else block.label
            loc = block.instructions[0].loc if block.instructions else (term.loc if term else block.loc)
            detail = "\n".join(code)
            identifier = graph.node(label, block.role, detail, loc, group)
            identifiers[block] = identifier
            lines.append(label)
            lines.extend(f"  {instruction}" for instruction in code)
            destinations = []
            for edge in block.edges:
                annotation = " · ".join(piece for piece in (edge.label, "back" if edge.back else "") if piece)
                destinations.append(f"{edge.target.label} ({annotation})" if annotation else edge.target.label)
            if destinations:
                lines.append(f"  → {', '.join(destinations)}")
            if term and term.kind == "branch":
                description = "The tested scalar takes the True edge when nonzero and the False edge when zero. A marked back edge returns to an earlier loop block."
            elif any(edge.back for edge in block.edges):
                description = "The back edge returns control to the loop, where the next iteration is considered."
            elif term and term.kind == "return":
                description = "The return ends the current routine and transfers control to its Exit node."
            elif destinations:
                description = f"After this block, control follows the edge to {destinations[0]}."
            else:
                description = "No subsequent block runs on this path."
            steps.append(Step(f"Follow {label}", description, detail or None, loc.line, identifier))
        for block in routine.blocks:
            for edge in block.edges:
                graph.connect(identifiers[block], identifiers[edge.target], edge.label, edge.back)
    return Result("cfg", "\n".join(lines).strip() or "No function bodies to graph.", steps, graph, list(flow.warnings))
