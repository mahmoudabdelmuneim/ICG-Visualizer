import { lazy, Suspense, useState } from 'react';
import { ArrowDownToLine, ArrowLeft, ArrowRight, Check, ChevronLeft, ChevronRight, Code2, Copy, ListOrdered, Network, TriangleAlert } from 'lucide-react';
import type { Method } from '../../representations';
import type { Result, Step } from '../../services/compiler';
import type { Theme } from '../../state/usePreferences';
import './results.css';

const GraphVisualizer = lazy(() => import('./GraphVisualizer'));

function CodeTokens({ text }: { text: string }) {
  const pattern = /('(?:\\.|[^'\\])*')|(\b(?:function|global|declare|if|else|goto|return|phi|call|load|store|undef|unreachable|int|float|double|char|void)\b)|(\b(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?[fF]?)\b)|(\b(?:t\d+|[A-Za-z_][\w@$]*\d+)\b)|([+*=/!&|<>~^%-]+)/g;
  const parts = [];
  let offset = 0;
  for (const match of text.matchAll(pattern)) {
    if (match.index > offset) parts.push(text.slice(offset, match.index));
    const color = match[1] || match[3] ? 'literal' : match[2] ? 'keyword' : match[4] ? 'variable' : 'operator';
    parts.push(<span className={`token-${color}`} key={match.index}>{match[0]}</span>);
    offset = match.index + match[0].length;
  }
  if (offset < text.length) parts.push(text.slice(offset));
  return parts;
}

function TextOutput({ output, highlight }: { output: string; highlight?: string | null }) {
  const lines = output.split('\n');
  return (
    <pre className="text-output" aria-label="Generated text output"><code>
      {lines.map((line, index) => (
        <span className={`output-line${highlight === line.trim() ? ' output-line-highlight' : ''}`} key={index}>
          <span className="output-number" aria-hidden="true">{index + 1}</span><span><CodeTokens text={line} /></span>
        </span>
      ))}
    </code></pre>
  );
}

function ExplanationPanel({ steps, current, onChange }: { steps: Step[]; current: number; onChange: (step: number) => void }) {
  const step = steps[current];
  return (
    <section className="panel explanation-panel" aria-labelledby="steps-heading">
      <div className="panel-heading"><h2 id="steps-heading"><ListOrdered size={18} aria-hidden="true" /> Transformation steps</h2></div>
      <div className="step-body" aria-live="polite">
        <div className="step-meta"><span>Step {current + 1} of {steps.length}</span>{step.line !== null && <span>Source line {step.line}</span>}</div>
        <progress value={current + 1} max={steps.length} aria-label="Transformation progress" />
        <h3>{step.title}</h3>
        <p>{step.description}</p>
        {step.code && <pre className="step-code"><CodeTokens text={step.code} /></pre>}
      </div>
      <div className="step-controls">
        <button className="button secondary-button" type="button" onClick={() => onChange(current - 1)} disabled={current === 0}><ChevronLeft size={16} /> Previous</button>
        <button className="button secondary-button" type="button" onClick={() => onChange(current + 1)} disabled={current + 1 === steps.length}>Next <ChevronRight size={16} /></button>
      </div>
    </section>
  );
}

export function ResultsScreen({ method, result, theme, onEdit, onChoose }: { method: Method; result: Result; theme: Theme; onEdit: () => void; onChoose: () => void }) {
  const hasGraph = Boolean(result.graph?.nodes.length);
  const [showGraph, setShowGraph] = useState(hasGraph);
  const [selection, setSelection] = useState<string | null>(null);
  const [step, setStep] = useState(0);
  const [copyStatus, setCopyStatus] = useState<'idle' | 'copied' | 'error'>('idle');

  function changeStep(index: number) {
    setStep(index);
    setSelection(result.steps[index].node_id);
  }

  async function copyOutput() {
    try {
      await navigator.clipboard.writeText(result.output);
      setCopyStatus('copied');
    } catch {
      setCopyStatus('error');
    }
  }

  function downloadOutput() {
    const url = URL.createObjectURL(new Blob([result.output + '\n'], { type: 'text/plain;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `icg-${method.id}.txt`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <>
      <div className="screen-heading result-heading">
        <button className="button back-button" type="button" onClick={onEdit}><ArrowLeft size={16} /> Back to editor</button>
        <div className="result-title-row">
          <h1>{method.name}</h1>
          <button className="button secondary-button" type="button" onClick={onChoose}>Change representation <ArrowRight size={16} /></button>
        </div>
      </div>
      {result.warnings.map((warning, index) => (
        <div className="notice warning-notice" key={`${warning.message}-${index}`}>
          <TriangleAlert size={17} aria-hidden="true" /><p>{warning.message}{warning.line !== null && <span className="warning-line"> · Line {warning.line}</span>}</p>
        </div>
      ))}
      <div className="workspace-grid">
        <section className={`panel tone-${method.id}`} aria-labelledby="output-heading">
          <div className="panel-heading">
            <div className="output-heading"><h2 id="output-heading">Generated output</h2>
              {result.effective_mode && <span className="method-abbreviation">{result.effective_mode === 'lecture' ? 'Lecture style' : 'Temporary-based'}</span>}
            </div>
            <div className="toolbar-actions">
              <button className="button secondary-button" type="button" onClick={copyOutput} aria-label="Copy output">
                {copyStatus === 'copied' ? <Check size={15} /> : <Copy size={15} />} {copyStatus === 'copied' ? 'Copied' : 'Copy'}
              </button>
              <button className="button secondary-button" type="button" onClick={downloadOutput} aria-label="Download output"><ArrowDownToLine size={16} /> Download</button>
            </div>
          </div>
          {copyStatus !== 'idle' && <div className="sr-only" role="status">{copyStatus === 'copied' ? 'Output copied to clipboard.' : 'Clipboard unavailable.'}</div>}
          {copyStatus === 'error' && <p className="copy-error">Clipboard unavailable. You can select the text or download it.</p>}
          {hasGraph && (
            <div className="view-switch" role="group" aria-label="Output view">
              <button className="button view-button" type="button" aria-pressed={showGraph} onClick={() => setShowGraph(true)}><Network size={16} /> Diagram</button>
              <button className="button view-button" type="button" aria-pressed={!showGraph} onClick={() => setShowGraph(false)}><Code2 size={17} /> Text output</button>
            </div>
          )}
          {showGraph && result.graph ? (
            <Suspense fallback={<div className="loading-panel graph-loading" role="status">Laying out the diagram…</div>}>
              <GraphVisualizer graph={result.graph} representation={method.id} theme={theme} selectedId={selection} onSelect={setSelection} />
            </Suspense>
          ) : <TextOutput output={result.output} highlight={result.steps[step]?.code} />}
        </section>
        <ExplanationPanel steps={result.steps} current={step} onChange={changeStep} />
      </div>
    </>
  );
}
