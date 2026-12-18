from ..compiler import ast_nodes as ast, source_text
from .result import Graph, Result, Step


def describe(node: ast.Node) -> tuple[str, str, str]:
    match node:
        case ast.Program():
            return ("C fragment" if node.is_fragment else "Translation unit", "structure", "Root of the parsed source.")
        case ast.Function():
            return source_text.function_signature(node), "structure", "Function definition" if node.body else "Function prototype"
        case ast.Block():
            return "Block", "structure", "Statements enclosed by braces share a lexical scope."
        case ast.Declarations():
            return "Declarations", "structure", "The entries are declared in source order."
        case ast.Declaration():
            return f"{node.type_name} {node.name}".strip(), "declaration", f"Declare a {node.type_name} scalar."
        case ast.Name():
            return node.text, "identifier", f"Reference '{node.text}' of type {node.type_name}."
        case ast.Literal():
            return node.text, "literal", f"Literal of type {node.type_name}."
        case ast.Assignment():
            return node.op, "operator", "The left child names the variable. The right child computes its assigned value."
        case ast.Binary():
            return node.op, "operator", f"Apply '{node.op}' to its left and right operands."
        case ast.Unary():
            form = "Postfix" if node.postfix else "Prefix"
            return f"{node.op} ({form.lower()})", "operator", f"{form} operator applied to a single operand."
        case ast.Cast():
            return f"({node.target_type})", "operator", f"Convert the operand to {node.target_type}."
        case ast.Call():
            return f"{node.name}()", "operator", f"Call the named function with {len(node.arguments)} argument(s)."
        case ast.If():
            return "if / else" if node.else_branch else "if", "control", "Test the condition and execute the appropriate branch."
        case ast.While():
            return "while", "control", "Test before executing the body."
        case ast.For():
            return "for", "control", "Initialize once, test before the body, and update after each iteration."
        case ast.DoWhile():
            return "do / while", "control", "Execute the body before the first test."
        case ast.Break():
            return "break", "control", "Exit the nearest loop."
        case ast.Continue():
            return "continue", "control", "Advance to the nearest loop's next test or update."
        case ast.Return():
            return "return", "control", "End execution of the current routine."
        case ast.Empty():
            return ";", "structure", "An empty statement."
    raise AssertionError(f"Unhandled AST node {type(node).__name__}")


EDGE_ROLES = {"condition": "test", "then_branch": "then", "else_branch": "else", "initializer": "init", "update": "update", "body": "body"}


def generate(program: ast.Program) -> Result:
    graph = Graph()
    steps = [Step("Create the syntax tree", "Represent the parsed structure with a node for each construct and an edge to each of its children. Grouping follows C's grammar.")]
    lines = []

    def visit(node: ast.Node, prefix: str = "", connector: str = "", parent: str = "", role: str = ""):
        if isinstance(node, ast.ExprStmt):
            node = node.expression
        label, kind, detail = describe(node)
        identifier = graph.node(label, kind, detail, node.loc)
        if parent:
            graph.connect(parent, identifier, role)
        lines.append(f"{prefix}{connector}{label}")
        steps.append(Step(f"Read '{label}'", detail, line=node.loc.line, node_id=identifier))
        if parent:
            prefix += "    " if connector == "└── " else "│   "
        child_nodes = list(ast.children(node))
        for index, (name, child) in enumerate(child_nodes):
            last = index == len(child_nodes) - 1
            visit(child, prefix, "└── " if last else "├── ", identifier, EDGE_ROLES.get(name, ""))

    root = program.items[0] if program.is_fragment and len(program.items) == 1 else program
    visit(root)
    return Result("ast", "\n".join(lines), steps, graph)
