# ICG Visualizer

ICG Visualizer is an interactive compiler lab for a scalar subset of C. Choose a representation, paste C or load an example, and generate the result. The workspace preserves your source when you switch representations. Results include transformation steps, text export, and interactive diagrams for AST, DAG, and CFG.

Use **Light mode** or **Dark mode** in the header to switch the workspace appearance. The browser remembers your choice.

## Run on Windows

Use Python 3.11 or newer and Node.js 22.12 or newer. In PowerShell, run these commands from the project directory.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open [ICG Visualizer](http://127.0.0.1:8000) or [the API documentation](http://127.0.0.1:8000/docs).

For frontend development, run these commands in separate PowerShell terminals after installing the dependencies. Open [the Vite development app](http://127.0.0.1:5173).

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
npm.cmd --prefix frontend run dev -- --host 127.0.0.1
```

## Try a representation

| Representation | Example | What to look for |
| --- | --- | --- |
| Three Address Code | [Operator precedence](examples/precedence.c) | Lecture style lowers `x = a + b * c;` to `b = b * c`, `a = a + b`, and `x = a`. The temporary-based mode preserves the inputs. |
| Static Single Assignment | [Branches](examples/branches.c) | Each assignment gets a version. A `phi` at the join identifies the incoming value for each predecessor. |
| Postfix Code | [Operator precedence](examples/precedence.c) | `a b c * +` lists operands before operators. |
| Syntax Tree | [Function calls](examples/functions.c) | Select a function, declaration, operator, or child node to inspect its role and source line. |
| Directed Acyclic Graph | [Repeated expression](examples/common-expression.c) | Both operands of the multiplication point to the same addition node. |
| Control Flow Graph | [Loops](examples/loops.c) | Follow True/False branches, break and continue destinations, and dashed back edges. |

## Supported C

Use `int`, `float`, `double`, `char`, and `void` with scalar declarations, functions, prototypes, calls, and nested scopes. The compiler handles assignments, compound assignments, arithmetic, comparisons, logical and bitwise operators, scalar casts, prefix and postfix increment or decrement, `if`/`else`, `while`, `for`, `do`/`while`, `break`, `continue`, and `return`.

A declaration-free fragment accepts implicit `int` inputs. A fragment with a declaration or a translation unit with functions requires declarations in scope. Global scalar declarations in a translation unit accept constant initializers. Parameters and variables use ordinary C scalar conversions.

Pointers, arrays, strings, structures, qualifiers, other type specifiers, preprocessing directives, `switch`, `goto`, ternaries, and the comma operator are outside this subset. The editor shows the first diagnostic with its source position when available.

## Tests and architecture

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q backend\tests
npm.cmd --prefix frontend run build
```

The Python implementation is in [`backend/compiler`](backend/compiler) and [`backend/representations`](backend/representations). The React workspace is in [`frontend/src`](frontend/src). See [Compiler architecture](docs/architecture.md) for the algorithms, API contract, and modeling assumptions.
