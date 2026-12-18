from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Location:
    line: int
    column: int


@dataclass(frozen=True, slots=True)
class Diagnostic:
    kind: str
    message: str
    line: int | None = None
    column: int | None = None


class CompilerError(Exception):
    def __init__(self, kind: str, message: str, location: Location):
        super().__init__(message)
        self.diagnostic = Diagnostic(kind, message, location.line, location.column)
