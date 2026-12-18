import { useMemo } from 'react';
import { Background, BaseEdge, Controls, Handle, Position, ReactFlow } from '@xyflow/react';
import type { EdgeProps, NodeProps } from '@xyflow/react';
import { MousePointer2 } from 'lucide-react';
import '@xyflow/react/dist/style.css';
import type { Graph, Representation } from '../../services/compiler';
import type { Theme } from '../../state/usePreferences';
import { layoutGraph } from './graphLayout';
import type { DiagramEdge, DiagramNode } from './graphLayout';
import './graph.css';

const handleStyle = { opacity: 0, pointerEvents: 'none' } as const;

function DiagramNodeView({ id, data, selected }: NodeProps<DiagramNode>) {
  return (
    <div className={`diagram-node-frame node-kind-${data.kind}`}>
      <Handle type="target" position={Position.Top} id="top" style={handleStyle} />
      <Handle type="target" position={Position.Top} id="top-left" style={{ ...handleStyle, left: '36%' }} />
      <Handle type="target" position={Position.Top} id="top-right" style={{ ...handleStyle, left: '64%' }} />
      <Handle type="target" position={Position.Right} id="right-in" style={handleStyle} />
      <button type="button" className={`graph-node-button${data.block ? ' graph-block-button' : ''}`} aria-pressed={selected ?? false} onClick={() => data.onSelect(id)}>
        <span className="graph-node-label">{data.label}</span>
        {data.lines.length > 0 && (
          <span className="graph-node-lines">
            {data.lines.map((line, index) => <span key={`${line}-${index}`}>{line}</span>)}
          </span>
        )}
      </button>
      <Handle type="source" position={Position.Bottom} id="bottom" style={handleStyle} />
      <Handle type="source" position={Position.Bottom} id="bottom-left" style={{ ...handleStyle, left: '34%' }} />
      <Handle type="source" position={Position.Bottom} id="bottom-right" style={{ ...handleStyle, left: '66%' }} />
      <Handle type="source" position={Position.Right} id="right-out" style={handleStyle} />
    </div>
  );
}

function BackEdge({ id, sourceX, sourceY, targetX, targetY, label, labelStyle, labelBgStyle, markerEnd, style }: EdgeProps) {
  const bend = Math.max(sourceX, targetX) + 70;
  const path = `M ${sourceX} ${sourceY} C ${bend} ${sourceY}, ${bend} ${targetY}, ${targetX} ${targetY}`;
  return <BaseEdge id={id} path={path} markerEnd={markerEnd} style={style} label={label} labelX={bend - 11} labelY={(sourceY + targetY) / 2} labelStyle={labelStyle} labelBgStyle={labelBgStyle} />;
}

function RoutedEdge({ id, data, label, labelStyle, labelBgStyle, markerEnd, style }: EdgeProps<DiagramEdge>) {
  const route = data?.route;
  if (!route) return null;
  const path = route.points.map(({ x, y }, index) => `${index === 0 ? 'M' : 'L'} ${x} ${y}`).join(' ');
  return <BaseEdge id={id} path={path} markerEnd={markerEnd} style={style} label={label} labelX={route.x} labelY={route.y} labelStyle={labelStyle} labelBgStyle={labelBgStyle} />;
}

const nodeTypes = { diagram: DiagramNodeView };
const edgeTypes = { back: BackEdge, routed: RoutedEdge };

export default function GraphVisualizer({ graph, representation, theme, selectedId, onSelect }: {
  graph: Graph;
  representation: Representation;
  theme: Theme;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}) {
  const { nodes, edges } = useMemo(() => layoutGraph(graph, representation, onSelect), [graph, representation, onSelect]);
  const selected = graph.nodes.find((node) => node.id === selectedId);
  return (
    <>
      <div className={`graph-canvas${representation === 'cfg' ? ' graph-canvas-cfg' : ''}`} aria-label="Interactive compiler diagram">
        <ReactFlow<DiagramNode, DiagramEdge>
          nodes={nodes.map((node) => ({ ...node, selected: node.id === selectedId }))}
          edges={edges}
          nodeTypes={nodeTypes}
          edgeTypes={edgeTypes}
          fitView
          fitViewOptions={{ padding: 0.14, maxZoom: 1.25 }}
          minZoom={0.08}
          maxZoom={2.6}
          nodesDraggable={false}
          nodesConnectable={false}
          nodesFocusable={false}
          edgesFocusable={false}
          onPaneClick={() => onSelect(null)}
          colorMode={theme}
          aria-label="Representation graph"
        >
          <Background gap={20} size={1.2} color="var(--diagram-grid)" />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
      <div className="node-inspector" aria-live="polite">
        {selected ? (
          <><div className="node-inspector-title"><strong>{selected.label}</strong><span>{[selected.group, selected.line === null ? '' : `Line ${selected.line}`].filter(Boolean).join(' · ')}</span></div>
            {selected.detail && <pre>{selected.detail}</pre>}
          </>
        ) : <span><MousePointer2 size={15} aria-hidden="true" /> Select a node to inspect it. Drag the canvas to pan.</span>}
      </div>
    </>
  );
}
