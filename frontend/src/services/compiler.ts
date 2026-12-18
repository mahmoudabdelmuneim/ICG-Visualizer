export type Representation = 'tac' | 'ssa' | 'postfix' | 'ast' | 'dag' | 'cfg';
export type TacMode = 'lecture' | 'temporary';

export interface SourcePosition {
  line: number;
  column: number;
}

export interface Diagnostic {
  kind: string;
  message: string;
  line: number | null;
  column: number | null;
}

export interface Step {
  title: string;
  description: string;
  code: string | null;
  line: number | null;
  node_id: string | null;
}

export interface GraphNode {
  id: string;
  label: string;
  kind: string;
  detail: string;
  line: number | null;
  group: string;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  back: boolean;
}

export interface Graph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface Result {
  representation: Representation;
  output: string;
  steps: Step[];
  graph: Graph | null;
  warnings: Diagnostic[];
  effective_mode: TacMode | null;
  input_kind: 'fragment' | 'program';
}

interface AnalysisResponse {
  result: Result | null;
  diagnostics: Diagnostic[];
}

export async function generateRepresentation(
  source: string, representation: Representation, tacMode: TacMode, signal: AbortSignal,
): Promise<AnalysisResponse> {
  const response = await fetch('/api/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ source, representation, tac_mode: tacMode }),
    signal,
  });
  if (!response.ok && response.status !== 422) {
    throw new Error('The compiler service did not respond. Check that the backend is running and try again.');
  }
  const body = await response.json();
  if (response.status === 422 && !Array.isArray(body.diagnostics)) {
    throw new Error('The compiler could not read this request. Try generating again.');
  }
  return body;
}
