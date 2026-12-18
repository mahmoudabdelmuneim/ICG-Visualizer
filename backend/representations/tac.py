from collections import Counter

from ..compiler import ast_nodes as ast
from ..compiler.diagnostics import Diagnostic
from ..compiler.ir import FlowProgram, Instruction, Operand, Temporary, instruction_text, terminator_text
from ..compiler.semantic_analyzer import SemanticModel
from .flow_text import explain_instruction, render_routine, visible_terminator
from .result import Result, Step


def lecture_candidate(model: SemanticModel) -> bool:
    items = model.program.items
    if not model.implicit_inputs or len(items) != 1 or not isinstance(items[0], ast.ExprStmt):
        return False
    root = items[0].expression
    return isinstance(root, ast.Assignment) and root.op == "=" and all(
        isinstance(node, (ast.Name, ast.Literal))
        or (isinstance(node, ast.Binary) and node.op not in {"&&", "||"})
        or (isinstance(node, ast.Unary) and node.op not in {"++", "--"})
        for node in ast.walk(root.value)
    )


def lecture_lines(flow: FlowProgram, instructions: list[Instruction]) -> tuple[list[str], list[Step], list[Diagnostic]]:
    remaining: Counter[Operand] = Counter(operand for instruction in instructions for operand in instruction.operands)
    aliases: dict[Temporary, ast.Symbol] = {}
    clobbered: set[str] = set()
    preserved = False

    def name(operand: Operand) -> str:
        return flow.name(aliases.get(operand, operand)) if isinstance(operand, Temporary) else flow.name(operand)

    lines = []
    steps = []
    for instruction in instructions:
        remaining.subtract(instruction.operands)
        target = None
        left = instruction.operands[0]
        candidate = aliases.get(left) if isinstance(left, Temporary) else left
        if isinstance(instruction.result, Temporary) and instruction.kind in {"binary", "unary"} and isinstance(candidate, ast.Symbol):
            # A scratch destination must not hide either an unread source value or a live intermediate.
            busy = remaining[candidate] > 0 or any(
                symbol == candidate and remaining[temp] > 0 for temp, symbol in aliases.items()
            )
            if busy:
                preserved = True
            else:
                target = flow.name(candidate)
                aliases[instruction.result] = candidate
                clobbered.add(target)
        line = instruction_text(instruction, name, target)
        step = explain_instruction(instruction, line)
        if target:
            step = Step(step.title, f"{step.description} Lecture notation reuses '{target}' as the destination.", line, step.line)
        lines.append(line)
        steps.append(step)
    warnings = []
    if clobbered:
        names = ", ".join(sorted(clobbered))
        warnings.append(Diagnostic("Warning", f"Lecture notation overwrites {names} while computing the result. Temporary-based TAC preserves the input values."))
    if preserved:
        warnings.append(Diagnostic("Warning", "A temporary holds an intermediate result where overwriting its operand would affect a later read."))
    return lines, steps, warnings


def generate(model: SemanticModel, flow: FlowProgram, mode: str) -> Result:
    steps = [Step("Identify operator precedence", "The syntax tree groups parentheses and higher-precedence operations into operands. Lower each operand before its parent operation.")]
    warnings = list(flow.warnings)
    if mode == "lecture" and lecture_candidate(model):
        instructions = flow.routines[0].blocks[1].instructions
        lines, lowering_steps, lecture_warnings = lecture_lines(flow, instructions)
        return Result("tac", "\n".join(lines), steps + lowering_steps, warnings=warnings + lecture_warnings, effective_mode="lecture")
    if mode == "lecture":
        warnings.append(Diagnostic("Warning", "Temporary-based TAC was used for this input to preserve source values across statements, control flow, or side effects."))
    lines = list(flow.prelude)
    for routine in flow.routines:
        steps_by_block = {}
        for block in routine.blocks[1:]:
            block_steps = steps_by_block[block] = []
            for instruction in block.instructions:
                code = instruction_text(instruction, flow.name)
                block_steps.append(explain_instruction(instruction, code))
            terminator = visible_terminator(routine, block)
            if terminator:
                code = terminator_text(terminator, flow.name)
                block_steps.append(Step("Transfer control", "The block ends by branching, jumping, or returning to the caller.", code, terminator.loc.line))
        routine_lines, routine_steps = render_routine(routine, steps_by_block)
        lines.extend(routine_lines)
        steps.extend(routine_steps)
    return Result("tac", "\n".join(lines).strip() or "No executable instructions.", steps, warnings=warnings, effective_mode="temporary")
