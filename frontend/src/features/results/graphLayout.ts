import dagre from '@dagrejs/dagre';
import { MarkerType } from '@xyflow/react';
import type { Edge, Node, XYPosition } from '@xyflow/react';
import type { Graph, Representation } from '../../services/compiler';

export type DiagramNode = Node<{
  label: string;
  kind: string;
  lines: string[];
  block: boolean;
  onSelect: (id: string) => void;
}, 'diagram'>;

interface Route {
  points: XYPosition[];
  x?: number;
  y?: number;
}

export type DiagramEdge = Edge<{ route?: Route }>;

function orderedTreePositions(graph: Graph, widths: Map<string, number>) {
  const gap = 25;
  const children = new Map(graph.nodes.map(({ id }) => [id, [] as string[]]));
  for (const edge of graph.edges) children.get(edge.source)!.push(edge.target);
  const spans = new Map<string, number>();
  const positions = new Map<string, XYPosition>();

  function measure(id: string): number {
    const siblings = children.get(id)!;
    const combined = siblings.map(measure).reduce((sum, width) => sum + width, 0) + gap * Math.max(0, siblings.length - 1);
    const span = Math.max(combined, widths.get(id)!);
    spans.set(id, span);
    return span;
  }

  function place(id: string, left: number, depth: number) {
    const span = spans.get(id)!;
    positions.set(id, { x: left + (span - widths.get(id)!) / 2, y: depth * 90 });
    const siblings = children.get(id)!;
    const occupied = siblings.reduce((sum, child) => sum + spans.get(child)!, 0) + gap * Math.max(0, siblings.length - 1);
    let cursor = left + (span - occupied) / 2;
    for (const child of siblings) {
      place(child, cursor, depth + 1);
      cursor += spans.get(child)! + gap;
    }
  }

  const root = graph.nodes[0].id;
  measure(root);
  place(root, 0, 0);
  return positions;
}

export function layoutGraph(graph: Graph, representation: Representation, onSelect: (id: string) => void) {
  const blocks = representation === 'cfg';
  const items = graph.nodes.map((node) => {
    const lines = blocks && node.detail ? node.detail.split('\n').slice(0, 2) : [];
    const terminal = node.kind === 'entry' || node.kind === 'exit';
    const width = blocks ? (terminal ? 105 : 214) : Math.min(238, Math.max(49, 24 + node.label.length * 8));
    const height = blocks ? 35 + (lines.length ? 10 + lines.length * 16 : 0) : 42;
    return { node, lines, width, height };
  });
  let positions: Map<string, XYPosition>;
  const routes = new Map<string, Route>();
  if (representation === 'ast') {
    positions = orderedTreePositions(graph, new Map(items.map(({ node, width }) => [node.id, width])));
  } else {
    const structure = new dagre.graphlib.Graph({ multigraph: true });
    structure.setGraph({ rankdir: 'TB', ranksep: blocks ? 39 : 48, nodesep: blocks ? 33 : 25 });
    structure.setDefaultEdgeLabel(() => ({}));
    for (const { node, width, height } of items) structure.setNode(node.id, { width, height });
    for (const edge of graph.edges) {
      if (!edge.back) structure.setEdge(edge.source, edge.target, { width: edge.label.length * 7, height: 10 }, edge.id);
    }
    dagre.layout(structure);
    positions = new Map(items.map(({ node, width, height }) => {
      const position = structure.node(node.id);
      return [node.id, { x: position.x - width / 2, y: position.y - height / 2 }];
    }));
    if (blocks) {
      for (const edge of graph.edges) {
        if (!edge.back) routes.set(edge.id, structure.edge({ v: edge.source, w: edge.target, name: edge.id }));
      }
    }
  }

  const nodes: DiagramNode[] = items.map(({ node, lines, width, height }) => ({
    id: node.id,
    type: 'diagram',
    position: positions.get(node.id)!,
    style: { width, height },
    data: { label: node.label, kind: node.kind, lines, block: blocks, onSelect },
  }));
  const edges: DiagramEdge[] = graph.edges.map((edge) => {
    const port = edge.label === 'True' || edge.label === 'left' ? 'left'
      : edge.label === 'False' || edge.label === 'right' ? 'right' : null;
    const color = edge.back ? 'var(--edge-back)' : edge.label === 'True' ? 'var(--edge-true)'
      : edge.label === 'False' ? 'var(--edge-false)' : 'var(--edge-line)';
    const route = routes.get(edge.id);
    return {
      id: edge.id, source: edge.source, target: edge.target,
      type: edge.back ? 'back' : route ? 'routed' : 'default',
      sourceHandle: edge.back ? 'right-out' : port ? `bottom-${port}` : 'bottom',
      targetHandle: edge.back ? 'right-in' : port ? `top-${port}` : 'top',
      label: [edge.label, edge.back ? 'back' : ''].filter(Boolean).join(' · '),
      data: route ? { route } : undefined,
      markerEnd: { type: MarkerType.ArrowClosed, width: 16, height: 16, color },
      style: { stroke: color, strokeWidth: 1.7, strokeDasharray: edge.back ? '6 5' : undefined },
      labelStyle: { fill: color, fontSize: 12, fontWeight: 600 },
      labelBgStyle: { fill: 'var(--surface)', fillOpacity: 1 },
      labelBgPadding: [5, 3],
      labelBgBorderRadius: 4,
    };
  });
  return { nodes, edges };
}
