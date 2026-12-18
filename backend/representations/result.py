from dataclasses import dataclass, field

from ..compiler.diagnostics import Diagnostic, Location


@dataclass(frozen=True, slots=True)
class Step:
    title: str
    description: str
    code: str | None = None
    line: int | None = None
    node_id: str | None = None


@dataclass(frozen=True, slots=True)
class GraphNode:
    id: str
    label: str
    kind: str
    detail: str
    line: int | None
    group: str = ""


@dataclass(frozen=True, slots=True)
class GraphEdge:
    id: str
    source: str
    target: str
    label: str = ""
    back: bool = False


@dataclass(slots=True)
class Graph:
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)

    def node(self, label: str, kind: str, detail: str, loc: Location, group: str = "") -> str:
        identifier = f"n{len(self.nodes) + 1}"
        self.nodes.append(GraphNode(identifier, label, kind, detail, loc.line, group))
        return identifier

    def connect(self, source: str, target: str, label: str = "", back: bool = False):
        self.edges.append(GraphEdge(f"e{len(self.edges) + 1}", source, target, label, back))


@dataclass(slots=True)
class Result:
    representation: str
    output: str
    steps: list[Step]
    graph: Graph | None = None
    warnings: list[Diagnostic] = field(default_factory=list)
    effective_mode: str | None = None
    input_kind: str = ""
