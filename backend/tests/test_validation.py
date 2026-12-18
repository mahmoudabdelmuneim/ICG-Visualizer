import asyncio

import httpx
import pytest

from backend.app.main import app
from backend.compiler.diagnostics import CompilerError
from backend.compiler.pipeline import compile_source


@pytest.mark.parametrize(("source", "kind", "match"), [
    ("x = (a + b;", "Syntax error", "Expected ')'"),
    ("x = @;", "Lexical error", "Unexpected character"),
    ("/* comment", "Lexical error", "Unterminated"),
    ("int f(void) { return y; }", "Semantic error", "undeclared variable"),
    ("int x = missing;", "Semantic error", "undeclared variable"),
    ("int f(void) { { int x = 1; } return x; }", "Semantic error", "outside its scope"),
    ("int f(void) { for (int i = 0; i < 2; i++) {} return i; }", "Semantic error", "outside its scope"),
    ("int f(void) { return x; } int x;", "Semantic error", "before its declaration"),
    ("int f(int x) { int x = 1; return x; }", "Semantic error", "Duplicate declaration"),
    ("int if = 1;", "Syntax error", "Reserved keyword"),
    ("void f(void) {} int x(void) { return f(); }", "Semantic error", "Type mismatch"),
    ("int f(void) { double x = 2.5; return x % 2; }", "Semantic error", "requires integer"),
    ("int f(int x); int g(void) { return f(1, 2); }", "Semantic error", "expects 1 argument"),
    ("void v(void); int f(int x); int g(void) { return f(v()); }", "Semantic error", "argument 1"),
    ("int f(int x); int f(double x);", "Semantic error", "Conflicting parameter"),
    ("if (a) break;", "Semantic error", "enclosing loop"),
    ("int f(int x) { return x++ + x; }", "Semantic error", "Unsequenced access"),
    ("void x;", "Semantic error", "cannot have type void"),
    ("#include <stdio.h>", "Unsupported construct", "Preprocessor"),
    ("int *x;", "Unsupported construct", "Pointer"),
    ("int x[2];", "Unsupported construct", "Array"),
    ("int f(void) { switch (1) {} }", "Unsupported construct", "switch"),
])
def test_invalid_source_produces_a_positioned_diagnostic(source, kind, match):
    with pytest.raises(CompilerError) as error:
        compile_source(source, "tac")
    diagnostic = error.value.diagnostic
    assert diagnostic.kind == kind and match in diagnostic.message
    assert diagnostic.line > 0 and diagnostic.column > 0


def test_comments_and_windows_newlines_preserve_diagnostic_positions():
    with pytest.raises(CompilerError) as error:
        compile_source("int f(void) {\r\n  /* comment\r\n  over lines */\r\n  return missing;\r\n}", "ast")
    diagnostic = error.value.diagnostic
    assert (diagnostic.line, diagnostic.column) == (4, 10)


def test_real_c_literals_and_numeric_conversions():
    source = "int f(void) { float x = .5f + 0x1.2p+3f; char c = '\\n'; return x + c + 0xAB + 07; }"
    result = compile_source(source, "tac", "temporary")
    assert ".5f + 0x1.2p+3f" in result.output
    assert "(char) '\\n'" in result.output
    assert "(int)" in result.output


def test_api_reports_result_and_validation_failure():
    async def exercise_api():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/api/health")).json() == {"status": "ok"}
            response = await client.post("/api/generate", json={"source": "x = a+b*c;", "representation": "tac"})
            assert response.status_code == 200
            assert response.json()["result"]["output"] == "b = b * c\na = a + b\nx = a"
            response = await client.post("/api/generate", json={"source": "int f(void) {return y;}", "representation": "ast"})
            assert response.status_code == 422
            assert response.json()["result"] is None
            assert response.json()["diagnostics"][0]["line"] == 1

    asyncio.run(exercise_api())
