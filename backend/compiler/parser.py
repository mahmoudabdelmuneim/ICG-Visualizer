from . import ast_nodes as ast
from .diagnostics import CompilerError
from .lexer import CONTROL_WORDS, TYPES, Token, tokenize


ASSIGNMENT = {"=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "^=", "|="}
BINARY_LEVELS = (
    ("||",), ("&&",), ("|",), ("^",), ("&",), ("==", "!="), ("<", "<=", ">", ">="),
    ("<<", ">>"), ("+", "-"), ("*", "/", "%"),
)
PRECEDENCE = {op: level for level, ops in enumerate(BINARY_LEVELS, 2) for op in ops}
PRECEDENCE.update({op: 1 for op in ASSIGNMENT})
UNSUPPORTED_SYMBOLS = {
    "[": "Array declarations and subscripts",
    ".": "Structure member access",
    "->": "Pointer member access",
    "?": "The ternary conditional operator",
    ":": "Statement labels",
    "...": "Variadic parameters",
}


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.index = 0

    @property
    def current(self) -> Token:
        return self.tokens[self.index]

    def take(self) -> Token:
        token = self.current
        self.index += 1
        return token

    def match(self, text: str) -> Token | None:
        if self.current.text == text:
            return self.take()
        return None

    def unexpected(self, message: str, token: Token | None = None):
        token = token or self.current
        if token.text in UNSUPPORTED_SYMBOLS:
            self.unsupported(f"{UNSUPPORTED_SYMBOLS[token.text]} are outside this C subset.", token)
        if token.kind == "keyword" and token.text not in TYPES | CONTROL_WORDS:
            self.unsupported(f"'{token.text}' is outside this C subset.", token)
        found = repr(token.text) if token.kind != "eof" else "the end of the source"
        raise CompilerError("Syntax error", f"{message} Found {found}.", token.loc)

    def unsupported(self, message: str, token: Token | None = None):
        raise CompilerError("Unsupported construct", message, (token or self.current).loc)

    def expect(self, text: str) -> Token:
        token = self.match(text)
        if token is None:
            if self.current.text == ",":
                self.unsupported("The comma operator is outside this C subset. Use separate statements.")
            self.unexpected(f"Expected '{text}'.")
        return token

    def identifier(self) -> Token:
        token = self.current
        if token.kind == "keyword":
            raise CompilerError("Syntax error", f"Reserved keyword '{token.text}' cannot be an identifier.", token.loc)
        if token.text in {"*", "("}:
            self.unsupported("Pointer and parenthesized declarators are outside this C subset.")
        if token.kind != "name":
            self.unexpected("Expected an identifier.")
        return self.take()

    def parse(self) -> ast.Program:
        items = []
        start = self.current.loc
        while self.current.kind != "eof":
            if self.current.text in TYPES:
                type_token = self.take()
                name = self.identifier()
                if self.match("("):
                    items.append(self.function(type_token, name))
                else:
                    items.append(self.declarations(type_token, name))
            else:
                items.append(self.statement())
        if not items:
            self.unexpected("Enter a C statement or function.")
        is_fragment = not any(isinstance(item, ast.Function) for item in items)
        if not is_fragment:
            for item in items:
                if not isinstance(item, (ast.Function, ast.Declarations)):
                    raise CompilerError("Syntax error", "Place executable statements inside a C function.", item.loc)
        return ast.Program(start, items, is_fragment)

    def declarations(self, type_token: Token, first_name: Token) -> ast.Declarations:
        items = []
        name = first_name
        while True:
            if self.current.text == "(":
                self.unsupported("Function declarations must appear at file scope in this C subset.")
            initializer = self.expression() if self.match("=") else None
            items.append(ast.Declaration(name.loc, type_token.text, name.text, initializer))
            if not self.match(","):
                break
            name = self.identifier()
        self.expect(";")
        return ast.Declarations(type_token.loc, items)

    def function(self, type_token: Token, name: Token) -> ast.Function:
        parameters = []
        if self.current.text == "void" and self.tokens[self.index + 1].text == ")":
            self.take()
        elif self.current.text != ")":
            while True:
                if self.current.text not in TYPES:
                    self.unexpected("Expected a scalar parameter type.")
                parameter_type = self.take()
                if self.current.text in {",", ")"}:
                    parameters.append(ast.Declaration(parameter_type.loc, parameter_type.text, ""))
                else:
                    parameter_name = self.identifier()
                    parameters.append(ast.Declaration(parameter_name.loc, parameter_type.text, parameter_name.text))
                if not self.match(","):
                    break
        self.expect(")")
        body = None if self.match(";") else self.block()
        return ast.Function(type_token.loc, type_token.text, name.text, parameters, body)

    def block(self) -> ast.Block:
        opening = self.expect("{")
        statements = []
        while not self.match("}"):
            if self.current.kind == "eof":
                self.unexpected("Expected '}' to close the block.")
            statements.append(self.statement(allow_declaration=True))
        return ast.Block(opening.loc, statements)

    def parenthesized_expression(self) -> ast.Expr:
        self.expect("(")
        result = self.expression()
        self.expect(")")
        return result

    def statement(self, *, allow_declaration: bool = False) -> ast.Stmt:
        token = self.current
        match token.text:
            case "{":
                return self.block()
            case ";":
                self.take()
                return ast.Empty(token.loc)
            case "if":
                self.take()
                condition = self.parenthesized_expression()
                then_branch = self.statement()
                else_branch = self.statement() if self.match("else") else None
                return ast.If(token.loc, condition, then_branch, else_branch)
            case "while":
                self.take()
                return ast.While(token.loc, self.parenthesized_expression(), self.statement())
            case "for":
                self.take()
                self.expect("(")
                initializer = None if self.match(";") else self.statement_initializer()
                condition = None if self.current.text == ";" else self.expression()
                self.expect(";")
                update = None if self.current.text == ")" else self.expression()
                self.expect(")")
                return ast.For(token.loc, initializer, condition, update, self.statement())
            case "do":
                self.take()
                body = self.statement()
                self.expect("while")
                condition = self.parenthesized_expression()
                self.expect(";")
                return ast.DoWhile(token.loc, body, condition)
            case "break" | "continue":
                self.take()
                self.expect(";")
                return ast.Break(token.loc) if token.text == "break" else ast.Continue(token.loc)
            case "return":
                self.take()
                value = None if self.current.text == ";" else self.expression()
                self.expect(";")
                return ast.Return(token.loc, value)
        if token.text in TYPES and not allow_declaration:
            self.unexpected("Enclose a declaration in a block here.")
        return self.statement_initializer()

    def statement_initializer(self) -> ast.Stmt:
        token = self.current
        if token.text in TYPES:
            self.take()
            return self.declarations(token, self.identifier())
        value = self.expression()
        self.expect(";")
        return ast.ExprStmt(token.loc, value)

    def expression(self, minimum: int = 1) -> ast.Expr:
        left = self.prefix()
        while (precedence := PRECEDENCE.get(self.current.text, 0)) >= minimum:
            token = self.take()
            if token.text in ASSIGNMENT:
                left = ast.Assignment(token.loc, token.text, left, self.expression(precedence))
            else:
                left = ast.Binary(token.loc, token.text, left, self.expression(precedence + 1))
        return left

    def prefix(self) -> ast.Expr:
        token = self.current
        if token.text in {"+", "-", "!", "~", "++", "--"}:
            self.take()
            return ast.Unary(token.loc, token.text, self.prefix())
        if token.text in {"*", "&"}:
            self.unsupported("Dereference and address-of operators require pointer types.")
        if self.match("("):
            if self.current.text in TYPES:
                type_token = self.take()
                if self.current.text == "*":
                    self.unsupported("Pointer casts are outside this C subset.")
                self.expect(")")
                return ast.Cast(token.loc, type_token.text, self.prefix())
            expression = self.expression()
            self.expect(")")
        elif token.kind in {"int", "float", "double", "char-literal"}:
            self.take()
            type_name = "int" if token.kind == "char-literal" else token.kind
            expression = ast.Literal(token.loc, token.text, type_name)
        elif token.kind == "name":
            self.take()
            expression = ast.Name(token.loc, token.text)
        else:
            self.unexpected("Expected an expression.")
        while self.current.text in {"(", "++", "--"}:
            operator = self.take()
            if operator.text == "(":
                if not isinstance(expression, ast.Name):
                    self.unsupported("Only direct calls to named functions are supported.", operator)
                arguments = []
                if self.current.text != ")":
                    arguments.append(self.expression())
                    while self.match(","):
                        arguments.append(self.expression())
                self.expect(")")
                expression = ast.Call(expression.loc, expression.text, arguments)
            else:
                expression = ast.Unary(operator.loc, operator.text, expression, True)
        return expression


def parse(source: str) -> ast.Program:
    return Parser(tokenize(source)).parse()
