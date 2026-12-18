from typing import Literal

from ..representations import cfg, dag, postfix, ssa, syntax_tree, tac
from ..representations.result import Result
from .ast_nodes import walk
from .diagnostics import CompilerError, Location
from .lowering import lower
from .parser import parse
from .semantic_analyzer import analyze


Representation = Literal["tac", "ssa", "postfix", "ast", "dag", "cfg"]
TacMode = Literal["lecture", "temporary"]
MAX_SOURCE_LENGTH = 16_000
MAX_AST_NODES = 1_500


def compile_source(source: str, representation: Representation, tac_mode: TacMode = "lecture") -> Result:
    if len(source) > MAX_SOURCE_LENGTH:
        raise CompilerError("Input limit", f"Enter at most {MAX_SOURCE_LENGTH:,} characters at a time.", Location(1, 1))
    try:
        program = parse(source)
        for index, node in enumerate(walk(program), 1):
            if index > MAX_AST_NODES:
                raise CompilerError("Input limit", "Analyze a smaller section of the program at a time.", node.loc)
        model = analyze(program)
        if representation == "ast":
            result = syntax_tree.generate(program)
        elif representation == "postfix":
            result = postfix.generate(program)
        else:
            flow = lower(model)
            match representation:
                case "tac":
                    result = tac.generate(model, flow, tac_mode)
                case "ssa":
                    result = ssa.generate(flow)
                case "dag":
                    result = dag.generate(flow)
                case "cfg":
                    result = cfg.generate(flow)
                case _:
                    raise ValueError(f"Unknown representation: {representation}")
    except RecursionError as error:
        raise CompilerError("Input limit", "This code is nested too deeply to visualize. Try a smaller fragment.", Location(1, 1)) from error
    result.input_kind = "fragment" if program.is_fragment else "program"
    return result
