# Compiler architecture

```mermaid
flowchart TD
    A[C source] --> B[Lexer]
    B --> C[Recursive-descent parser]
    C --> D[AST and semantic analysis]
    D --> E[Syntax tree]
    D --> F[Postfix]
    D --> G[Scalar instructions and basic blocks]
    G --> H[TAC]
    G --> I[SSA]
    G --> J[Expression DAG]
    G --> K[Control flow graph]
```

## Shared analysis

[`lexer.py`](../backend/compiler/lexer.py) reads tokens with one-based line and column coordinates. It accepts C comments and common decimal, hexadecimal, octal, floating, and character literals. [`parser.py`](../backend/compiler/parser.py) parses statements with recursive descent. It uses a precedence table to build expression trees, with right-associative assignments and left-associative binary operators.

[`semantic_analyzer.py`](../backend/compiler/semantic_analyzer.py) validates each node and binds identifier references to unique symbols. This lets the generators distinguish shadowed names. It checks declarations, scope, function signatures, scalar types, and jump placement. It also detects conflicting reads and writes in unsequenced operands. Expressions are represented symbolically, including ordinary C numeric conversions. User input goes through static analysis only.

The presence of a function or a prototype makes the input a translation unit. Otherwise the parser treats it as a fragment. In a declaration-free fragment, unknown variable names are implicit `int` inputs, and a plain assignment can introduce the destination. Adding a declaration enables strict name and scope checking. A fragment's top-level variables are available on its normal fallthrough path.

## Basic blocks and representations

[`lowering.py`](../backend/compiler/lowering.py) emits scalar arithmetic, conversions, copies, and effects into basic blocks. Terminators connect each block to its control-flow successors. `&&` and `||` branch around the right operand when its value is unnecessary. A `for` loop's `continue` targets the update, a `while` loop's `continue` targets the test, and a `do`/`while` loop's `continue` targets the test after the body. Shared global storage appears through explicit loads and stores. Each function has its own CFG, with calls shown inside blocks.

TAC and SSA share instruction explanations and basic-block text formatting in [`flow_text.py`](../backend/representations/flow_text.py).

- **TAC** uses named temporaries for intermediate results. For one pure assignment in a declaration-free fragment, the default lecture style reuses an operand as scratch storage when the remaining reads allow it. The generator warns about overwritten inputs. For other input, the default uses temporary-based TAC and displays the effective mode.
- **SSA** computes immediate dominators and dominance frontiers, then places phi functions using variable liveness. A traversal of the dominator tree assigns versions, and each predecessor supplies the version it carries into a phi. Live-ins keep their input names until the first assignment. The global loads and stores model state shared across functions. [Cytron et al., Efficiently Computing Static Single Assignment Form](https://people.cs.umass.edu/~emery/classes/cmpsci710-spring2003/cytron91efficiently.pdf).
- **Postfix** emits operand subtrees before their operator. A top-level assignment contributes its computed value. A nested assignment retains its destination and operator, and unary signs use `u+` or `u-`. Logical operators show the expression structure, with their short-circuit flow available in CFG.
- **AST** maps the validated syntax to a rooted tree. The assignment is the root when the entire fragment is a single assignment. Functions and multi-statement programs retain their enclosing structure.
- **DAG** numbers values within each basic block. An operation can share a node when its operator, type, and ordered operand values agree. Reassigning a variable updates its value mapping. Calls and global loads remain distinct, and calls and stores invalidate cached operations.
- **CFG** exports the basic blocks and terminator edges directly. Conditional paths carry True/False labels. Loop back edges, breaks, continues, and returns carry their respective annotations.

The model uses signed 32-bit `int` literals, treats `f()` as an empty parameter list, and uses `undef` for uninitialized storage or a missing non-void return. It preserves the structure of constant conditions. It chooses left-to-right operand and argument evaluation where C leaves the order unspecified. Floating-point environment effects, runtime undefined-behavior analysis, preprocessing, and linking are outside the model.

## API

`POST /api/generate` accepts a JSON request with `source`, `representation` (`tac`, `ssa`, `postfix`, `ast`, `dag`, or `cfg`), and an optional `tac_mode` (`lecture` or `temporary`). A successful result includes text, steps, warnings, and graph nodes and edges when applicable. Invalid source returns HTTP 422 with a diagnostic in place of a result. The compiler limits input length to 16,000 characters and returns a diagnostic for oversized or deeply nested source.

## React workspace

| Location | Responsibility |
| --- | --- |
| [`App.tsx`](../frontend/src/App.tsx) | Moves between selection, editing, and results. |
| [`features/`](../frontend/src/features) | Groups each screen with its components and styles. The editor integrates Monaco, and results separates graph layout from React Flow rendering. |
| [`state/`](../frontend/src/state) | Manages analysis requests, source drafts, and the saved theme. |
| [`services/compiler.ts`](../frontend/src/services/compiler.ts) | Defines the API contract and sends requests to the compiler. |
| [`styles/`](../frontend/src/styles) | Defines shared controls, layouts, and color palettes for both themes. |

Monaco shows backend diagnostics at their source positions. The editor stays mounted after the first selection so the model and undo history survive navigation. The editor and backend tests share the same sample files. [Sample C programs](../examples).

Syntax trees preserve child order, and Dagre positions expression DAGs and CFGs.

FastAPI serves the built frontend from `frontend/dist` when it exists at startup.
