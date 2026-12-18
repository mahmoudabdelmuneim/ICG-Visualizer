import re
from pathlib import Path

import pytest

from backend.compiler.pipeline import compile_source


EXPRESSION = "x = a + b * c;"
TEMPORARIES = "t1 = b * c\nt2 = a + t1\nx = t2"
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def test_default_lecture_tac_matches_course_notation():
    result = compile_source(EXPRESSION, "tac")
    assert result.output == "b = b * c\na = a + b\nx = a"
    assert result.effective_mode == "lecture"
    assert [step.code for step in result.steps[1:]] == result.output.splitlines()


def test_temporary_tac_preserves_sources():
    assert compile_source(EXPRESSION, "tac", "temporary").output == TEMPORARIES


def test_lecture_tac_preserves_a_later_operand():
    result = compile_source("x = a + a * b;", "tac")
    assert result.output == "t1 = a * b\na = a + t1\nx = a"
    assert any("later read" in warning.message for warning in result.warnings)


def test_program_tac_falls_back_to_temporaries_with_warning():
    result = compile_source("int f(int a, int b) { int x = a + b; return a + x; }", "tac")
    assert result.effective_mode == "temporary"
    assert "t1 = a + b" in result.output and "t2 = a + x" in result.output
    assert result.warnings


def test_ssa_keeps_live_in_inputs_and_versions_the_destination():
    assert compile_source(EXPRESSION, "ssa").output == "t1 = b * c\nt2 = a + t1\nx1 = t2"


def test_ssa_reads_prior_versions_on_reassignment():
    assert compile_source("x = 1; x = x + 2; return x;", "ssa").output == "x1 = 1\nt1 = x1 + 2\nx2 = t1\nreturn x2"


def test_if_else_phi_uses_the_version_from_each_predecessor():
    result = compile_source((EXAMPLES / "branches.c").read_text(), "ssa")
    assert "x4 = phi(B2: x2, B3: x3)" in result.output
    assert "return x4" in result.output


def test_if_without_else_keeps_original_version_on_false_path():
    result = compile_source("x = 10; if (flag) x = 20; return x;", "ssa")
    assert "x3 = phi(B1: x1, B2: x2)" in result.output
    assert "return x3" in result.output


def test_ssa_merges_values_available_after_a_fragment_falls_through():
    result = compile_source("x = 10; if (flag) x = 20; else x = 30;", "ssa")
    assert "x4 = phi(B2: x2, B3: x3)" in result.output


def test_ssa_loop_phi_pairs_entry_and_back_edge():
    result = compile_source("int f(int n) { int i = 0; while (i < n) { i++; } return i; }", "ssa")
    assert "i2 = phi(B1: i1, B3: i3)" in result.output
    assert "t1 = i2 < n" in result.output
    assert "return i2" in result.output


def test_ssa_uses_symbol_identity_and_avoids_version_name_collisions():
    source = "int f(int x1, int t1) { int x = x1 + t1; { int x = 8; x++; } return x; }"
    result = compile_source(source, "ssa")
    assert "t2 = x1 + t1" in result.output
    assert "x2 = t2" in result.output
    assert "x@2.1 = 8" in result.output
    assert "return x2" in result.output


def test_ssa_preserves_global_storage_across_calls():
    source = "int g = 2; int update(void); int f(void) { int x = g; update(); return x + g; }"
    result = compile_source(source, "ssa").output
    assert result.index("load g") < result.index("call update()") < result.rindex("load g")


@pytest.mark.parametrize(("source", "postfix"), [
    (EXPRESSION, "a b c * +"),
    ("x = (a + b) * (c - d);", "a b + c d - *"),
    ("x = !a || -(b + c) >= d && e;", "a ! b c + u- d >= e && ||"),
    ("x = a - b - c;", "a b - c -"),
    ("x = a = b + c;", "a b c + ="),
])
def test_postfix_operator_order(source, postfix):
    assert compile_source(source, "postfix").output == postfix


def test_ast_assignment_root_and_operator_hierarchy():
    result = compile_source(EXPRESSION, "ast")
    nodes = {node.label: node.id for node in result.graph.nodes}
    edges = {(edge.source, edge.target) for edge in result.graph.edges}
    assert result.graph.nodes[0].label == "="
    assert (nodes["="], nodes["+"]) in edges
    assert (nodes["+"], nodes["*"]) in edges
    assert (nodes["="], nodes["x"]) in edges


def test_ast_full_program_shows_constructs():
    result = compile_source("int g(int x); int f(int n) { int i = 0; while (i < n) i++; return g(i); }", "ast")
    assert {"Translation unit", "int g(int x)", "while", "g()", "return", "int i"} <= {node.label for node in result.graph.nodes}


def test_dag_shares_one_addition_for_both_operands():
    result = compile_source("x = (a + b) * (a + b);", "dag")
    adds = [node for node in result.graph.nodes if node.label == "+"]
    multiply = next(node for node in result.graph.nodes if node.label == "*")
    assert len(adds) == 1
    assert [edge.target for edge in result.graph.edges if edge.source == multiply.id] == [adds[0].id, adds[0].id]


def test_dag_rebinding_prevents_incorrect_expression_sharing():
    result = compile_source("x = a + b; a = c; y = a + b;", "dag")
    assert sum(node.label == "+" for node in result.graph.nodes) == 2


def test_dag_is_local_to_basic_blocks():
    result = compile_source("if (cond) x = a + b; else x = a + b; return x;", "dag")
    additions = [node for node in result.graph.nodes if node.label == "+"]
    assert len({node.group for node in additions}) == 2


def test_cfg_if_else_edges_and_join():
    result = compile_source((EXAMPLES / "branches.c").read_text(), "cfg")
    nodes = {node.label: node.id for node in result.graph.nodes}
    edges = {(edge.source, edge.target, edge.label) for edge in result.graph.edges}
    assert (nodes["B1"], nodes["B2 · Then"], "True") in edges
    assert (nodes["B1"], nodes["B3 · Else"], "False") in edges
    assert (nodes["B2 · Then"], nodes["B4 · After if / else"], "") in edges
    assert (nodes["B4 · After if / else"], nodes["Exit"], "Return") in edges


@pytest.mark.parametrize(("loop", "test", "update"), [
    ("while (i < n) { i++; if (i == 1) continue; if (i == 2) break; }", "While test", "While test"),
    ("for (; i < n; i++) { if (i == 1) continue; if (i == 2) break; }", "For test", "For update"),
    ("do { i++; if (i == 1) continue; if (i == 2) break; } while (i < n);", "Do / while test", "Do / while test"),
])
def test_cfg_loop_back_edges_and_jump_targets(loop, test, update):
    graph = compile_source(f"int f(int n) {{ int i = 0; {loop} return i; }}", "cfg").graph
    nodes = {node.id: node.label for node in graph.nodes}
    assert any(edge.back and (test in nodes[edge.target] or "Do body" in nodes[edge.target]) for edge in graph.edges)
    assert any(edge.label == "Continue" and update in nodes[edge.target] for edge in graph.edges)
    assert any(edge.label == "Break" and "After" in nodes[edge.target] for edge in graph.edges)


def test_logical_and_skips_division_and_produces_ssa_merge():
    source = (EXAMPLES / "short-circuit.c").read_text()
    graph = compile_source(source, "cfg").graph
    division = next(node for node in graph.nodes if "12 / denominator" in node.detail)
    assert [edge.label for edge in graph.edges if edge.target == division.id] == ["True"]
    assert "phi(" in compile_source(source, "ssa").output


def test_cfg_while_true_syntactic_branches_and_returnless_infinite_for():
    graph = compile_source("int loop(void) { for (;;) {} }", "cfg").graph
    assert not any(node.label == "Exit" for node in graph.nodes)
    assert any(edge.back for edge in graph.edges)


def test_non_void_fallthrough_keeps_the_return_path_for_discarded_results():
    source = "int g; int update(void) { g = 3; } int f(void) { update(); return g; }"
    result = compile_source(source, "tac", "temporary")
    assert "return undef" in result.output
    assert any("reaches the end" in warning.message for warning in result.warnings)


def test_tac_explicit_conversions_and_post_increment_snapshot():
    source = "double f(void) { char i = 'a'; double a = i++; return a; }"
    result = compile_source(source, "tac", "temporary").output
    assert re.search(r"(t\d+) = i\n.*\n.*\n.*\n +i = t\d+\n +t\d+ = \(double\) \1", result)


@pytest.mark.parametrize("representation", ["tac", "ssa", "postfix", "ast", "dag", "cfg"])
def test_examples_and_determinism(representation):
    for example in sorted(EXAMPLES.glob("*.c")):
        source = example.read_text()
        first = compile_source(source, representation)
        assert first.output
        assert first == compile_source(source, representation)
