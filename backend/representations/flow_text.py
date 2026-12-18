from collections.abc import Mapping, Sequence

from ..compiler import source_text
from ..compiler.ir import Block, Instruction, Routine, Terminator
from .result import Step


OPERATOR_WORDS = {
    "+": "addition", "-": "subtraction", "*": "multiplication", "/": "division", "%": "remainder",
    "<": "less-than comparison", ">": "greater-than comparison", "<=": "less-than-or-equal comparison",
    ">=": "greater-than-or-equal comparison", "==": "equality comparison", "!=": "inequality comparison",
    "<<": "left shift", ">>": "right shift", "&": "bitwise AND", "|": "bitwise OR", "^": "bitwise XOR",
}


def explain_instruction(instruction: Instruction, code: str) -> Step:
    kind, op = instruction.kind, instruction.operator
    explanations = {
        "binary": (f"Evaluate the {OPERATOR_WORDS.get(op, op)}", f"Apply '{op}' to the two available operands and save the result."),
        "unary": (f"Apply unary '{op}'", "Compute one operation on the available operand."),
        "cast": (f"Convert to {op}", "Convert the value to the type required by C before its next use."),
        "copy": ("Assign the value", "Copy the computed value into its destination. An uninitialized declaration has the value undef."),
        "call": (f"Call {op}", "Pass the lowered arguments to the function and record its result when it returns a value."),
        "load": (f"Read global {op}", "Read the current value from shared global storage."),
        "store": (f"Write global {op}", "Update shared global storage with the computed value."),
    }
    title, description = explanations[kind]
    if kind == "copy" and getattr(instruction.operands[0], "text", None) != "undef":
        description = "Copy the available value to the assignment destination."
    return Step(title, description, code, instruction.loc.line)


def visible_terminator(routine: Routine, block: Block) -> Terminator | None:
    terminator = block.terminator
    if block is routine.entry or terminator is None:
        return None
    if routine.simple_fragment and terminator.kind != "return":
        return None
    return terminator


def render_routine(routine: Routine, steps_by_block: Mapping[Block, Sequence[Step]]) -> tuple[list[str], list[Step]]:
    lines, steps = [], []
    if routine.function:
        lines.append(f"\nfunction {source_text.function_signature(routine.function)}")
    indent = "" if routine.simple_fragment else "  "
    for block in routine.blocks[1:]:
        if not routine.simple_fragment:
            lines.append(f"{block.label}:")
        block_steps = steps_by_block.get(block, ())
        lines.extend(f"{indent}{step.code}" for step in block_steps if step.code is not None)
        steps.extend(block_steps)
    return lines, steps
