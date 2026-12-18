from . import ast_nodes as ast


def expression(node: ast.Expr, *, nested: bool = False) -> str:
    match node:
        case ast.Name():
            return node.text
        case ast.Literal():
            return node.text
        case ast.Call():
            return f"{node.name}({', '.join(expression(arg) for arg in node.arguments)})"
        case ast.Unary():
            operand = expression(node.operand, nested=True)
            text = operand + node.op if node.postfix else node.op + operand
            return f"({text})" if nested else text
        case ast.Cast():
            return f"({node.target_type}) {expression(node.operand, nested=True)}"
        case ast.Binary() | ast.Assignment():
            left, right = (node.left, node.right) if isinstance(node, ast.Binary) else (node.target, node.value)
            text = f"{expression(left, nested=True)} {node.op} {expression(right, nested=True)}"
            return f"({text})" if nested else text
    raise AssertionError(f"Unhandled expression {type(node).__name__}")


def function_signature(node: ast.Function) -> str:
    parameters = [f"{parameter.type_name} {parameter.name}".strip() for parameter in node.parameters]
    return f"{node.return_type} {node.name}({', '.join(parameters) or 'void'})"
