from dataclasses import dataclass

from . import ast_nodes as ast, source_text
from .diagnostics import Diagnostic, Location
from .ir import Block, Constant, Edge, FlowProgram, Instruction, Operand, Routine, Temporary, Terminator
from .semantic_analyzer import LOGICAL_OPERATORS, SemanticModel, common_type, promote


@dataclass(frozen=True, slots=True)
class LoopTargets:
    end: Block
    next_iteration: Block
    continue_is_back_edge: bool = False


class Lowerer:
    def __init__(self, model: SemanticModel):
        self.model = model
        self.flow = FlowProgram([], [], {}, {symbol.name for symbol in model.symbols} | model.functions.keys(), [])
        for symbol in model.symbols:
            suffix = 2
            name = symbol.name
            while name in self.flow.names.values():
                name = f"{symbol.name}@{suffix}"
                suffix += 1
            self.flow.names[symbol] = name
            self.flow.reserved_names.add(name)
        self.temp_number = 0
        self.logic_number = 0

    def run(self) -> FlowProgram:
        program = self.model.program
        if program.is_fragment:
            routine = self.routine(None, program.items, program.loc)
            declared = (
                declaration.symbol for item in program.items if isinstance(item, ast.Declarations)
                for declaration in item.items
            )
            implicit = (symbol for symbol in self.model.symbols if symbol.kind == "fragment")
            routine.fragment_outputs = (*declared, *implicit)
            self.flow.routines.append(routine)
        else:
            for item in program.items:
                if isinstance(item, ast.Declarations):
                    for node in item.items:
                        value = source_text.expression(node.initializer) if node.initializer else "0"
                        self.flow.prelude.append(f"global {node.type_name} {node.name} = {value}")
                elif item.body is None:
                    self.flow.prelude.append(f"declare {source_text.function_signature(item)}")
                else:
                    self.flow.routines.append(self.routine(item, item.body.statements, item.loc))
        return self.flow

    def new_block(self, loc: Location, title: str = "", role: str = "block") -> Block:
        block = Block(f"B{len(self.blocks)}", loc, role, title)
        self.blocks.append(block)
        return block

    def routine(self, function: ast.Function | None, statements: list[ast.Stmt], loc: Location) -> Routine:
        self.function = function
        entry = Block("Entry", loc, "entry")
        self.exit = Block("Exit", loc, "exit")
        self.blocks = [entry]
        self.loop_targets: list[LoopTargets] = []
        start = self.new_block(loc)
        self.jump(entry, start, loc)
        open_block = self.sequence(statements, start)
        reached = self.reachable(entry)
        if open_block in reached:
            end_loc = open_block.instructions[-1].loc if open_block.instructions else open_block.loc
            if function is None or function.return_type == "void":
                self.jump(open_block, self.exit, end_loc)
            elif function.name == "main" and function.return_type == "int":
                self.terminate_return(open_block, end_loc, Constant("0"))
            else:
                self.flow.warnings.append(Diagnostic(
                    "Warning", f"A path through '{function.name}' reaches the end without a value. A caller that uses the result would read an undefined value.",
                    end_loc.line, end_loc.column,
                ))
                self.terminate_return(open_block, end_loc, Constant("undef", function.return_type))
        blocks = [block for block in self.blocks if block in reached]
        if self.exit in self.reachable(entry):
            blocks.append(self.exit)
        return Routine(function, blocks, entry, self.exit)

    @staticmethod
    def reachable(entry: Block) -> set[Block]:
        seen: set[Block] = set()
        pending = [entry]
        while pending:
            block = pending.pop()
            if block not in seen:
                seen.add(block)
                pending.extend(edge.target for edge in block.edges)
        return seen

    @staticmethod
    def jump(block: Block, target: Block, loc: Location, label: str = "", back: bool = False):
        block.terminator = Terminator("jump", loc, (Edge(target, label, back),))

    def terminate_return(self, block: Block, loc: Location, value: Operand | None):
        block.terminator = Terminator("return", loc, (Edge(self.exit, "Return"),), value)

    def sequence(self, statements: list[ast.Stmt], block: Block) -> Block | None:
        for node in statements:
            block = self.statement(node, block)
            if block is None:
                break
        return block

    def statement(self, node: ast.Stmt, block: Block) -> Block | None:
        match node:
            case ast.Empty():
                return block
            case ast.Block():
                return self.sequence(node.statements, block)
            case ast.ExprStmt():
                block, _ = self.expression(node.expression, block, used=False)
                return block
            case ast.Declarations():
                for declaration in node.items:
                    value: Operand = Constant("undef", declaration.type_name)
                    if declaration.initializer is not None:
                        block, value = self.expression(declaration.initializer, block)
                        value = self.convert(block, value, declaration.type_name, declaration.loc)
                    self.write(block, declaration.symbol, value, declaration.loc)
                return block
            case ast.If():
                return self.if_statement(node, block)
            case ast.While() | ast.For() | ast.DoWhile():
                return self.loop_statement(node, block)
            case ast.Break():
                self.jump(block, self.loop_targets[-1].end, node.loc, "Break")
                return None
            case ast.Continue():
                loop = self.loop_targets[-1]
                self.jump(block, loop.next_iteration, node.loc, "Continue", loop.continue_is_back_edge)
                return None
            case ast.Return():
                value = None
                if node.value is not None:
                    block, value = self.expression(node.value, block)
                    if self.function is not None:
                        value = self.convert(block, value, self.function.return_type, node.loc)
                self.terminate_return(block, node.loc, value)
                return None
        raise AssertionError(f"Unhandled statement {type(node).__name__}")

    def if_statement(self, node: ast.If, block: Block) -> Block | None:
        yes = self.new_block(node.then_branch.loc, "Then")
        if node.else_branch is None:
            join = self.new_block(node.loc, "After if")
            self.condition(node.condition, block, yes, join)
            then_end = self.statement(node.then_branch, yes)
            if then_end is not None:
                self.jump(then_end, join, node.loc)
            return join
        no = self.new_block(node.else_branch.loc, "Else")
        self.condition(node.condition, block, yes, no)
        then_end = self.statement(node.then_branch, yes)
        else_end = self.statement(node.else_branch, no)
        if then_end is None and else_end is None:
            return None
        join = self.new_block(node.loc, "After if / else")
        for end in (then_end, else_end):
            if end is not None:
                self.jump(end, join, node.loc)
        return join

    def loop_statement(self, node: ast.While | ast.For | ast.DoWhile, block: Block) -> Block:
        if isinstance(node, ast.For) and node.initializer is not None:
            block = self.statement(node.initializer, block)
        if isinstance(node, ast.DoWhile):
            body = self.new_block(node.body.loc, "Do body", "loop")
            test = self.new_block(node.condition.loc, "Do / while test", "loop")
            after = self.new_block(node.loc, "After do / while")
            self.jump(block, body, node.loc)
            self.loop_targets.append(LoopTargets(after, test))
            body_end = self.statement(node.body, body)
            self.loop_targets.pop()
            if body_end is not None:
                self.jump(body_end, test, node.loc)
            self.condition(node.condition, test, body, after, true_back=True)
            return after
        loop_name = "For" if isinstance(node, ast.For) else "While"
        test = self.new_block(node.loc, f"{loop_name} test", "loop")
        body = self.new_block(node.body.loc, f"{loop_name} body")
        update = self.new_block(node.update.loc if node.update else node.loc, "For update") if isinstance(node, ast.For) else test
        after = self.new_block(node.loc, f"After {loop_name.lower()}")
        self.jump(block, test, node.loc)
        if node.condition is not None:
            self.condition(node.condition, test, body, after)
        else:
            self.jump(test, body, node.loc)
        self.loop_targets.append(LoopTargets(after, update, update is test))
        body_end = self.statement(node.body, body)
        self.loop_targets.pop()
        if body_end is not None:
            self.jump(body_end, update, node.loc, back=update is test)
        if isinstance(node, ast.For):
            update_end = update
            if node.update is not None:
                update_end, _ = self.expression(node.update, update, used=False)
            self.jump(update_end, test, node.loc, back=True)
        return after

    def condition(
        self, node: ast.Expr, block: Block, yes: Block, no: Block,
        *, true_back: bool = False, false_back: bool = False,
    ):
        if isinstance(node, ast.Binary) and node.op in LOGICAL_OPERATORS:
            right = self.new_block(node.right.loc, f"Right operand of {node.op}")
            if node.op == "&&":
                self.condition(node.left, block, right, no, false_back=false_back)
            else:
                self.condition(node.left, block, yes, right, true_back=true_back)
            self.condition(node.right, right, yes, no, true_back=true_back, false_back=false_back)
        else:
            block, value = self.expression(node, block)
            if block.role == "block":
                block.role = "condition"
            block.terminator = Terminator(
                "branch", node.loc, (Edge(yes, "True", true_back), Edge(no, "False", false_back)), value,
            )

    def temporary(self, type_name: str) -> Temporary:
        while True:
            self.temp_number += 1
            name = f"t{self.temp_number}"
            if name not in self.flow.reserved_names:
                self.flow.reserved_names.add(name)
                return Temporary(name, type_name)

    def compute(
        self, block: Block, kind: str, operands: tuple[Operand, ...], type_name: str, loc: Location,
        operator: str = "",
    ) -> Temporary | None:
        result = None if type_name == "void" else self.temporary(type_name)
        block.instructions.append(Instruction(kind, result, operands, loc, operator))
        return result

    def convert(self, block: Block, value: Operand, type_name: str, loc: Location) -> Operand:
        if value.type_name == type_name:
            return value
        return self.compute(block, "cast", (value,), type_name, loc, type_name)

    def binary(self, block: Block, op: str, left: Operand, right: Operand, type_name: str, loc: Location) -> Operand:
        if op in {"<<", ">>"}:
            left_type, right_type = promote(left.type_name), promote(right.type_name)
        else:
            left_type = right_type = common_type(left.type_name, right.type_name)
        left = self.convert(block, left, left_type, loc)
        right = self.convert(block, right, right_type, loc)
        return self.compute(block, "binary", (left, right), type_name, loc, op)

    def read(self, block: Block, symbol: ast.Symbol, loc: Location) -> Operand:
        if symbol.kind == "global":
            return self.compute(block, "load", (), symbol.type_name, loc, self.flow.name(symbol))
        return symbol

    def write(self, block: Block, symbol: ast.Symbol, value: Operand, loc: Location):
        if symbol.kind == "global":
            block.instructions.append(Instruction("store", None, (value,), loc, self.flow.name(symbol)))
        else:
            block.instructions.append(Instruction("copy", symbol, (value,), loc))

    def logical_value(self, node: ast.Binary, block: Block, used: bool) -> tuple[Block, Operand | None]:
        exit_block = self.new_block(node.loc, "After short-circuit test")
        if not used:
            # Both outcomes can share a continuation when the boolean result is discarded.
            self.condition(node, block, exit_block, exit_block)
            return exit_block, None
        yes = self.new_block(node.loc, "Boolean true")
        no = self.new_block(node.loc, "Boolean false")
        self.condition(node, block, yes, no)
        self.logic_number += 1
        name = f"logic${self.logic_number}"
        symbol = ast.Symbol(-self.logic_number, name, "int", "flow")
        self.flow.names[symbol] = name
        for target, value in ((yes, "1"), (no, "0")):
            self.write(target, symbol, Constant(value), node.loc)
            self.jump(target, exit_block, node.loc)
        return exit_block, symbol

    def expression(self, node: ast.Expr, block: Block, *, used: bool = True) -> tuple[Block, Operand | None]:
        match node:
            case ast.Literal():
                return block, Constant(node.text, node.type_name)
            case ast.Name():
                return block, self.read(block, node.symbol, node.loc)
            case ast.Cast():
                block, value = self.expression(node.operand, block, used=node.target_type != "void")
                if node.target_type == "void":
                    return block, None
                return block, self.convert(block, value, node.target_type, node.loc)
            case ast.Unary():
                if node.op in {"++", "--"}:
                    symbol = node.operand.symbol
                    old = self.read(block, symbol, node.loc)
                    # Postfix returns the old value even after the source variable changes.
                    if used and node.postfix and isinstance(old, ast.Symbol):
                        old = self.compute(block, "copy", (old,), old.type_name, node.loc)
                    value = self.binary(block, node.op[0], old, Constant("1"), promote(old.type_name), node.loc)
                    value = self.convert(block, value, symbol.type_name, node.loc)
                    self.write(block, symbol, value, node.loc)
                    return block, old if node.postfix else value
                block, value = self.expression(node.operand, block)
                if node.op != "!":
                    value = self.convert(block, value, node.type_name, node.loc)
                return block, self.compute(block, "unary", (value,), node.type_name, node.loc, node.op)
            case ast.Binary():
                if node.op in LOGICAL_OPERATORS:
                    return self.logical_value(node, block, used)
                block, left = self.expression(node.left, block)
                block, right = self.expression(node.right, block)
                return block, self.binary(block, node.op, left, right, node.type_name, node.loc)
            case ast.Assignment():
                symbol = node.target.symbol
                if node.op != "=":
                    old = self.read(block, symbol, node.loc)
                block, value = self.expression(node.value, block)
                if node.op != "=":
                    op = node.op[:-1]
                    type_name = promote(old.type_name) if op in {"<<", ">>"} else common_type(old.type_name, value.type_name)
                    value = self.binary(block, op, old, value, type_name, node.loc)
                value = self.convert(block, value, symbol.type_name, node.loc)
                self.write(block, symbol, value, node.loc)
                return block, value
            case ast.Call():
                operands = []
                for argument, type_name in zip(node.arguments, node.parameter_types):
                    block, value = self.expression(argument, block)
                    operands.append(self.convert(block, value, type_name, argument.loc))
                return block, self.compute(block, "call", tuple(operands), node.type_name, node.loc, node.name)
        raise AssertionError(f"Unhandled expression {type(node).__name__}")


def lower(model: SemanticModel) -> FlowProgram:
    return Lowerer(model).run()
