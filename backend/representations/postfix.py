from ..compiler import ast_nodes as ast
from .result import Result, Step


def top_expressions(node: ast.Node):
    if isinstance(node, ast.Expr):
        yield node
    else:
        for _, child in ast.children(node):
            yield from top_expressions(child)


def emit(node: ast.Expr, tokens: list[str], steps: list[Step]):
    match node:
        case ast.Name() | ast.Literal():
            tokens.append(node.text)
            return
        case ast.Unary():
            emit(node.operand, tokens, steps)
            if node.op in {"++", "--"}:
                operator = ("post" if node.postfix else "pre") + node.op
            else:
                operator = "u" + node.op if node.op in {"+", "-"} else node.op
            title, description = "Append the unary operator", "Place the operator after its single operand. Unary plus and minus carry a 'u' prefix."
        case ast.Binary():
            emit(node.left, tokens, steps)
            emit(node.right, tokens, steps)
            operator = node.op
            title, description = "Append the binary operator", "Both operands are in postfix order, so their operator can follow them."
            if operator in {"&&", "||"}:
                description += " This notation retains the logical operator. The CFG shows which operand can be skipped."
        case ast.Assignment():
            emit(node.target, tokens, steps)
            emit(node.value, tokens, steps)
            operator = node.op
            title, description = "Append the nested assignment", "Place the assignment operator after the destination and its value."
        case ast.Call():
            for argument in node.arguments:
                emit(argument, tokens, steps)
            operator = f"call({node.name},{len(node.arguments)})"
            title, description = "Append the function call", "Place the call after the arguments. Include its name and argument count."
        case ast.Cast():
            emit(node.operand, tokens, steps)
            operator = f"cast({node.target_type})"
            title, description = "Append the cast", "Place the conversion after the value it converts."
    tokens.append(operator)
    steps.append(Step(title, description, operator, node.loc.line))


def generate(program: ast.Program) -> Result:
    steps = [Step("Read the parsed expression", "Traverse each expression from its operands to its operator. The parsed structure already accounts for parentheses, precedence, and associativity.")]
    lines = []
    for expression in top_expressions(program):
        tokens: list[str] = []
        if isinstance(expression, ast.Assignment):
            if expression.op != "=":
                emit(expression.target, tokens, steps)
            emit(expression.value, tokens, steps)
            if expression.op != "=":
                tokens.append(expression.op[:-1])
            description = f"Show the value computed for '{expression.target.text}' as a postfix expression."
        else:
            emit(expression, tokens, steps)
            description = "Read the operands and operators in the order produced by the traversal."
        code = " ".join(tokens)
        lines.append(code)
        steps.append(Step("Read the postfix expression", description, code, expression.loc.line))
    return Result("postfix", "\n".join(lines) or "No expressions to convert.", steps)
