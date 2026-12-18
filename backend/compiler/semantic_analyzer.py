from dataclasses import dataclass

from . import ast_nodes as ast
from .diagnostics import CompilerError


INTEGER_OPERATORS = {"%", "<<", ">>", "&", "^", "|"}
COMPARISONS = {"==", "!=", "<", "<=", ">", ">="}
LOGICAL_OPERATORS = {"&&", "||"}
TYPE_RANK = {"int": 0, "float": 1, "double": 2}


def promote(type_name: str) -> str:
    return "int" if type_name == "char" else type_name


def common_type(left: str, right: str) -> str:
    return max(promote(left), promote(right), key=TYPE_RANK.__getitem__)


@dataclass(slots=True)
class Signature:
    return_type: str
    parameters: tuple[str, ...]
    defined: bool


@dataclass(frozen=True, slots=True)
class Access:
    reads: frozenset[ast.Symbol] = frozenset()
    writes: frozenset[ast.Symbol] = frozenset()

    def merge(self, other: "Access") -> "Access":
        return Access(self.reads | other.reads, self.writes | other.writes)


@dataclass(slots=True)
class SemanticModel:
    program: ast.Program
    symbols: list[ast.Symbol]
    functions: dict[str, Signature]
    implicit_inputs: bool


class Analyzer:
    def __init__(self, program: ast.Program):
        self.program = program
        self.symbols: list[ast.Symbol] = []
        self.scopes: list[dict[str, ast.Symbol]] = [{}]
        self.functions: dict[str, Signature] = {}
        self.declared_names = {node.name for node in ast.walk(program) if isinstance(node, ast.Declaration)}
        self.implicit_inputs = program.is_fragment and not self.declared_names
        self.return_type: str | None = None
        self.loop_depth = 0

    def run(self) -> SemanticModel:
        for item in self.program.items:
            if isinstance(item, ast.Function):
                self.function(item)
            elif isinstance(item, ast.Declarations) and not self.program.is_fragment:
                for declaration in item.items:
                    self.declaration(declaration, "global")
            else:
                self.statement(item)
        return SemanticModel(self.program, self.symbols, self.functions, self.implicit_inputs)

    def error(self, node: ast.Node, message: str):
        raise CompilerError("Semantic error", message, node.loc)

    def new_symbol(self, name: str, type_name: str, kind: str) -> ast.Symbol:
        symbol = ast.Symbol(len(self.symbols), name, type_name, kind)
        self.symbols.append(symbol)
        return symbol

    def lookup(self, name: str) -> ast.Symbol | None:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def resolve(self, node: ast.Name) -> ast.Symbol:
        symbol = self.lookup(node.text)
        if symbol is None:
            if node.text in self.functions:
                self.error(node, f"Function '{node.text}' requires a call with parentheses.")
            if not self.implicit_inputs:
                if node.text in self.declared_names:
                    self.error(node, f"'{node.text}' is outside its scope or used before its declaration.")
                self.error(node, f"Use of undeclared variable '{node.text}'.")
            symbol = self.new_symbol(node.text, "int", "fragment")
            self.scopes[0][node.text] = symbol
        node.symbol = symbol
        node.type_name = symbol.type_name
        return symbol

    def declaration(self, node: ast.Declaration, kind: str):
        scope = self.scopes[-1]
        if node.type_name == "void":
            self.error(node, f"'{node.name}' cannot have type void.")
        if node.name in scope or (kind == "global" and node.name in self.functions):
            self.error(node, f"Duplicate declaration of '{node.name}' in the same scope.")
        node.symbol = self.new_symbol(node.name, node.type_name, kind)
        scope[node.name] = node.symbol
        if node.initializer is not None:
            self.expression(node.initializer)
            self.require_scalar(node.initializer, f"initialize '{node.name}'")
            if kind == "global" and any(
                isinstance(part, (ast.Name, ast.Call, ast.Assignment))
                or (isinstance(part, ast.Unary) and part.op in {"++", "--"})
                for part in ast.walk(node.initializer)
            ):
                self.error(node.initializer, "A global initializer must be a scalar constant expression.")

    def function(self, node: ast.Function):
        parameter_types = tuple(parameter.type_name for parameter in node.parameters)
        parameter_names: set[str] = set()
        for parameter in node.parameters:
            if parameter.type_name == "void":
                self.error(parameter, "Only a lone 'void' can stand for an empty parameter list.")
            if not parameter.name and node.body is not None:
                self.error(parameter, f"Every parameter in the definition of '{node.name}' must have a name.")
            if parameter.name:
                if parameter.name in parameter_names:
                    self.error(parameter, f"Duplicate parameter '{parameter.name}'.")
                parameter_names.add(parameter.name)
        if node.name in self.scopes[0]:
            self.error(node, f"'{node.name}' is already declared as a variable.")
        existing = self.functions.get(node.name)
        if existing and (existing.return_type, existing.parameters) != (node.return_type, parameter_types):
            self.error(node, f"Conflicting parameter or return types for '{node.name}'.")
        if existing and existing.defined and node.body is not None:
            self.error(node, f"Duplicate definition of function '{node.name}'.")
        self.functions[node.name] = Signature(node.return_type, parameter_types, node.body is not None or bool(existing and existing.defined))
        if node.body is None:
            return
        self.return_type = node.return_type
        self.scopes.append({})
        for parameter in node.parameters:
            self.declaration(parameter, "parameter")
        # The outer function block shares the parameters' scope in C.
        for statement in node.body.statements:
            self.statement(statement)
        self.scopes.pop()
        self.return_type = None

    def condition(self, expression: ast.Expr):
        self.expression(expression)
        self.require_scalar(expression, "test a condition")

    def loop_body(self, statement: ast.Stmt):
        self.loop_depth += 1
        self.statement(statement)
        self.loop_depth -= 1

    def statement(self, node: ast.Stmt):
        match node:
            case ast.Block():
                self.scopes.append({})
                for item in node.statements:
                    self.statement(item)
                self.scopes.pop()
            case ast.Declarations():
                for item in node.items:
                    self.declaration(item, "local")
            case ast.ExprStmt():
                self.expression(node.expression)
            case ast.If():
                self.condition(node.condition)
                self.statement(node.then_branch)
                if node.else_branch is not None:
                    self.statement(node.else_branch)
            case ast.While():
                self.condition(node.condition)
                self.loop_body(node.body)
            case ast.DoWhile():
                self.loop_body(node.body)
                self.condition(node.condition)
            case ast.For():
                self.scopes.append({})
                if node.initializer is not None:
                    self.statement(node.initializer)
                if node.condition is not None:
                    self.condition(node.condition)
                if node.update is not None:
                    self.expression(node.update)
                self.loop_body(node.body)
                self.scopes.pop()
            case ast.Break() | ast.Continue():
                if not self.loop_depth:
                    self.error(node, f"'{type(node).__name__.lower()}' requires an enclosing loop.")
            case ast.Return():
                if node.value is None:
                    if self.return_type not in {None, "void"}:
                        self.error(node, f"Return a value of type {self.return_type}.")
                else:
                    if self.return_type == "void":
                        self.error(node, "A void function cannot return a value.")
                    self.expression(node.value)
                    self.require_scalar(node.value, "return a value")
            case ast.Empty():
                pass

    def require_scalar(self, node: ast.Expr, operation: str):
        if node.type_name == "void":
            self.error(node, f"Type mismatch: cannot use a void expression to {operation}.")

    def require_integer(self, node: ast.Expr, operator: str):
        if node.type_name not in {"int", "char"}:
            self.error(node, f"Type mismatch: '{operator}' requires integer operands, got {node.type_name}.")

    def lvalue(self, node: ast.Expr) -> ast.Symbol:
        if not isinstance(node, ast.Name):
            self.error(node, "Assignment and increment targets must name a scalar variable.")
        return self.resolve(node)

    def unsequenced(self, node: ast.Expr, left: Access, right: Access):
        conflicts = (left.writes & (right.reads | right.writes)) | (right.writes & left.reads)
        if conflicts:
            symbol = min(conflicts, key=lambda item: item.id)
            self.error(node, f"Unsequenced access to '{symbol.name}'. Split its reads and writes into separate statements.")

    def expression(self, node: ast.Expr) -> Access:
        match node:
            case ast.Name():
                return Access(frozenset({self.resolve(node)}))
            case ast.Literal():
                node.type_name = node.literal_type
                return Access()
            case ast.Cast():
                access = self.expression(node.operand)
                if node.target_type != "void":
                    self.require_scalar(node.operand, f"cast to {node.target_type}")
                node.type_name = node.target_type
                return access
            case ast.Unary():
                if node.op in {"++", "--"}:
                    symbol = self.lvalue(node.operand)
                    node.type_name = symbol.type_name
                    return Access(frozenset({symbol}), frozenset({symbol}))
                access = self.expression(node.operand)
                self.require_scalar(node.operand, f"apply '{node.op}'")
                if node.op == "~":
                    self.require_integer(node.operand, node.op)
                node.type_name = "int" if node.op == "!" else promote(node.operand.type_name)
                return access
            case ast.Binary():
                left = self.expression(node.left)
                right = self.expression(node.right)
                for operand in (node.left, node.right):
                    self.require_scalar(operand, f"apply '{node.op}'")
                    if node.op in INTEGER_OPERATORS:
                        self.require_integer(operand, node.op)
                if node.op not in LOGICAL_OPERATORS:
                    self.unsequenced(node, left, right)
                if node.op in COMPARISONS | LOGICAL_OPERATORS:
                    node.type_name = "int"
                elif node.op in {"<<", ">>"}:
                    node.type_name = promote(node.left.type_name)
                else:
                    node.type_name = common_type(node.left.type_name, node.right.type_name)
                return left.merge(right)
            case ast.Assignment():
                symbol = self.lvalue(node.target)
                access = self.expression(node.value)
                self.require_scalar(node.value, f"assign to '{symbol.name}'")
                if symbol in access.writes:
                    self.error(node, f"Multiple writes to '{symbol.name}' in one assignment are outside this subset.")
                if node.op[:-1] in INTEGER_OPERATORS:
                    self.require_integer(node.target, node.op)
                    self.require_integer(node.value, node.op)
                reads = {symbol} if node.op != "=" else set()
                node.type_name = symbol.type_name
                return access.merge(Access(frozenset(reads), frozenset({symbol})))
            case ast.Call():
                signature = self.functions.get(node.name)
                if self.lookup(node.name) is not None:
                    self.error(node, f"Variable '{node.name}' is not callable.")
                if signature is None:
                    self.error(node, f"Call to undeclared function '{node.name}'. Add a prototype or definition first.")
                if len(node.arguments) != len(signature.parameters):
                    self.error(node, f"Function '{node.name}' expects {len(signature.parameters)} argument(s) but got {len(node.arguments)}.")
                access = Access()
                for index, argument in enumerate(node.arguments, 1):
                    argument_access = self.expression(argument)
                    self.require_scalar(argument, f"pass argument {index} to '{node.name}'")
                    self.unsequenced(node, access, argument_access)
                    access = access.merge(argument_access)
                node.parameter_types = signature.parameters
                node.type_name = signature.return_type
                return access
        raise AssertionError(f"Unhandled expression {type(node).__name__}")


def analyze(program: ast.Program) -> SemanticModel:
    return Analyzer(program).run()
