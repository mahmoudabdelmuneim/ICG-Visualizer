import re
from dataclasses import dataclass

from .diagnostics import CompilerError, Location


TYPES = frozenset({"int", "float", "double", "char", "void"})
CONTROL_WORDS = frozenset({"if", "else", "while", "for", "do", "break", "continue", "return"})
KEYWORDS = TYPES | CONTROL_WORDS | frozenset("""
    auto case const default enum extern goto inline long register restrict short signed
    sizeof static struct switch typedef union unsigned volatile _Alignas _Alignof _Atomic
    _BitInt _Bool _Complex _Decimal32 _Decimal64 _Decimal128 _Generic _Imaginary _Noreturn
    _Static_assert _Thread_local alignas alignof bool constexpr false nullptr static_assert
    thread_local true typeof typeof_unqual
""".split())

MULTI_OPERATORS = (
    "<<=", ">>=", "...", "++", "--", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=",
    "==", "!=", "<=", ">=", "&&", "||", "<<", ">>", "->",
)
PUNCTUATION = "(){}[];,:?~!+-*/%<>=&|^.#"
TOKEN = re.compile(
    r"(?P<space>[ \t\n\v\f]+)|(?P<identifier>[A-Za-z_][A-Za-z_0-9]*)|"
    r"(?P<number>(?:[0-9]|\.[0-9])(?:[eEpP][+-]|[A-Za-z_0-9.])*)|"
    r"(?P<operator>" + "|".join(map(re.escape, MULTI_OPERATORS)) + r")|"
    r"(?P<punct>[" + re.escape(PUNCTUATION) + r"])"
)
INTEGER = re.compile(r"(?:0[xX][\da-fA-F]+|0[0-7]*|[1-9]\d*)\Z", re.ASCII)
DECIMAL_FLOAT = re.compile(r"(?:(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?|\d+[eE][+-]?\d+)[fF]?\Z", re.ASCII)
HEX_FLOAT = re.compile(r"0[xX](?:[0-9a-fA-F]+\.?[0-9a-fA-F]*|\.[0-9a-fA-F]+)[pP][+-]?\d+[fF]?\Z", re.ASCII)
CHAR = re.compile(r"'(?:[^'\\\n]|\\(?:['\"?\\abfnrtv]|[0-7]{1,3}|x[0-9a-fA-F]+))'\Z")


@dataclass(frozen=True, slots=True)
class Token:
    kind: str
    text: str
    loc: Location


def quoted_end(source: str, start: int, loc: Location) -> int:
    quote = source[start]
    end = start + 1
    while end < len(source) and source[end] != "\n":
        if source[end] == quote:
            return end + 1
        if source[end] == "\\":
            if end + 1 == len(source) or source[end + 1] == "\n":
                break
            end += 1
        end += 1
    raise CompilerError("Lexical error", "Unterminated quoted literal.", loc)


def number_kind(value: str, loc: Location) -> str:
    if INTEGER.fullmatch(value):
        radix = 16 if value.lower().startswith("0x") else (8 if value.startswith("0") else 10)
        digits = (value[2:] if radix == 16 else value).lstrip("0")
        if len(digits) > 11 or int(digits or "0", radix) > 2_147_483_647:
            raise CompilerError("Unsupported construct", "Integer literals must fit in a signed 32-bit int.", loc)
        return "int"
    if DECIMAL_FLOAT.fullmatch(value) or HEX_FLOAT.fullmatch(value):
        return "float" if value.lower().endswith("f") else "double"
    if re.fullmatch(r"(?:0[xX][\da-fA-F]+|\d+)[uUlL]+", value, re.ASCII):
        raise CompilerError("Unsupported construct", "Unsigned and long integer literals are outside this C subset.", loc)
    raise CompilerError("Lexical error", f"Invalid numeric literal '{value}'.", loc)


def tokenize(source: str) -> list[Token]:
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    tokens = []
    index, line, column = 0, 1, 1
    while index < len(source):
        loc = Location(line, column)
        char = source[index]
        if source.startswith("//", index):
            newline = source.find("\n", index)
            end = len(source) if newline == -1 else newline
        elif source.startswith("/*", index):
            closing = source.find("*/", index + 2)
            if closing == -1:
                raise CompilerError("Lexical error", "Unterminated block comment.", loc)
            end = closing + 2
        elif char in "'\"":
            end = quoted_end(source, index, loc)
            word = source[index:end]
            if char == "\"":
                raise CompilerError("Unsupported construct", "String literals require pointer or array types.", loc)
            if not CHAR.fullmatch(word) or (len(word) == 3 and not word[1].isascii()):
                raise CompilerError("Unsupported construct", "Use a single ASCII character or a C character escape.", loc)
            tokens.append(Token("char-literal", word, loc))
        else:
            match = TOKEN.match(source, index)
            if match is None:
                raise CompilerError("Lexical error", f"Unexpected character {char!r}.", loc)
            end = match.end()
            word = match.group()
            kind = match.lastgroup
            if kind == "identifier":
                tokens.append(Token("keyword" if word in KEYWORDS else "name", word, loc))
            elif kind == "number":
                tokens.append(Token(number_kind(word, loc), word, loc))
            elif kind != "space":
                if word == "#":
                    raise CompilerError("Unsupported construct", "Preprocessor directives are outside this C subset.", loc)
                tokens.append(Token("symbol", word, loc))
        consumed = source[index:end]
        newlines = consumed.count("\n")
        if newlines:
            line += newlines
            column = len(consumed.rsplit("\n", 1)[1]) + 1
        else:
            column += len(consumed)
        index = end
    tokens.append(Token("eof", "", Location(line, column)))
    return tokens
