from dataclasses import dataclass, field, fields
from typing import Iterator

from .diagnostics import Location


@dataclass(frozen=True, slots=True)
class Symbol:
    id: int
    name: str
    type_name: str
    kind: str


@dataclass(slots=True, eq=False)
class Node:
    loc: Location


@dataclass(slots=True, eq=False)
class Expr(Node):
    type_name: str = field(init=False, default="")


@dataclass(slots=True, eq=False)
class Name(Expr):
    text: str
    symbol: Symbol = field(init=False)


@dataclass(slots=True, eq=False)
class Literal(Expr):
    text: str
    literal_type: str


@dataclass(slots=True, eq=False)
class Unary(Expr):
    op: str
    operand: Expr
    postfix: bool = False


@dataclass(slots=True, eq=False)
class Binary(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass(slots=True, eq=False)
class Assignment(Expr):
    op: str
    target: Expr
    value: Expr


@dataclass(slots=True, eq=False)
class Call(Expr):
    name: str
    arguments: list[Expr]
    parameter_types: tuple[str, ...] = field(init=False)


@dataclass(slots=True, eq=False)
class Cast(Expr):
    target_type: str
    operand: Expr


@dataclass(slots=True, eq=False)
class Stmt(Node):
    pass


@dataclass(slots=True, eq=False)
class Empty(Stmt):
    pass


@dataclass(slots=True, eq=False)
class ExprStmt(Stmt):
    expression: Expr


@dataclass(slots=True, eq=False)
class Declaration(Node):
    type_name: str
    name: str
    initializer: Expr | None = None
    symbol: Symbol = field(init=False)


@dataclass(slots=True, eq=False)
class Declarations(Stmt):
    items: list[Declaration]


@dataclass(slots=True, eq=False)
class Block(Stmt):
    statements: list[Stmt]


@dataclass(slots=True, eq=False)
class If(Stmt):
    condition: Expr
    then_branch: Stmt
    else_branch: Stmt | None


@dataclass(slots=True, eq=False)
class While(Stmt):
    condition: Expr
    body: Stmt


@dataclass(slots=True, eq=False)
class For(Stmt):
    initializer: Stmt | None
    condition: Expr | None
    update: Expr | None
    body: Stmt


@dataclass(slots=True, eq=False)
class DoWhile(Stmt):
    body: Stmt
    condition: Expr


@dataclass(slots=True, eq=False)
class Break(Stmt):
    pass


@dataclass(slots=True, eq=False)
class Continue(Stmt):
    pass


@dataclass(slots=True, eq=False)
class Return(Stmt):
    value: Expr | None


@dataclass(slots=True, eq=False)
class Function(Node):
    return_type: str
    name: str
    parameters: list[Declaration]
    body: Block | None


@dataclass(slots=True, eq=False)
class Program(Node):
    items: list[Stmt | Function]
    is_fragment: bool


def children(node: Node) -> Iterator[tuple[str, Node]]:
    for member in fields(node):
        value = getattr(node, member.name, None)
        if isinstance(value, Node):
            yield member.name, value
        elif isinstance(value, list):
            for child in value:
                if isinstance(child, Node):
                    yield member.name, child


def walk(root: Node) -> Iterator[Node]:
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(child for _, child in reversed(list(children(node))))
