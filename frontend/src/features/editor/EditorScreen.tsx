import { lazy, Suspense } from 'react';
import { Braces, ChevronDown, FileCode2, LoaderCircle, Play, Trash2, TriangleAlert } from 'lucide-react';
import type { Method } from '../../representations';
import type { Diagnostic, SourcePosition, TacMode } from '../../services/compiler';
import type { Theme } from '../../state/usePreferences';
import { examples } from './examples';
import './editor.css';

const CodeEditor = lazy(() => import('./CodeEditor'));

interface Props {
  method: Method;
  theme: Theme;
  source: string;
  mode: TacMode;
  busy: boolean;
  diagnostics: Diagnostic[];
  focusAt: SourcePosition | null;
  onFocus: (position: SourcePosition) => void;
  onSource: (source: string) => void;
  onMode: (mode: TacMode) => void;
  onGenerate: () => void;
}

export function EditorScreen({ method, theme, source, mode, busy, diagnostics, focusAt, onFocus, onSource, onMode, onGenerate }: Props) {
  const lines = source.replace(/\r\n|\r/g, '\n').split('\n').length;
  return (
    <>
      <div className="screen-heading">
        <h1>Write C code</h1>
      </div>
      <div className="workspace-grid">
        <section className="panel" aria-label="C source editor">
          <div className="panel-heading">
            <span className="file-tab"><FileCode2 size={16} aria-hidden="true" /> source.c</span>
            <div className="toolbar-actions">
              <label className="example-select">
                <span className="sr-only">Load example</span>
                <select value="" onChange={(event) => {
                  const example = examples.find((item) => item.id === event.target.value);
                  if (example) onSource(example.source);
                }}>
                  <option value="" disabled>Load example</option>
                  {examples.map((example) => <option key={example.id} value={example.id}>{example.label}</option>)}
                </select>
                <ChevronDown size={14} aria-hidden="true" />
              </label>
              <button className="button secondary-button" type="button" disabled={!source} onClick={() => onSource('')}>
                <Trash2 size={15} aria-hidden="true" /> Clear
              </button>
            </div>
          </div>
          <div className="editor-body">
            <Suspense fallback={<div className="loading-panel" role="status">Loading C editor…</div>}>
              <CodeEditor source={source} theme={theme} onChange={onSource} diagnostics={diagnostics} focusAt={focusAt} />
            </Suspense>
          </div>
          <div className="editor-status">
            <span><Braces size={14} aria-hidden="true" /> C</span>
            <span>{lines} {lines === 1 ? 'line' : 'lines'}</span>
          </div>
        </section>
        <aside className="editor-sidebar">
          <section className={`panel editor-settings tone-${method.id}`} aria-labelledby="selected-method">
            <div className="selected-method">
              <span className="method-icon"><method.icon size={21} aria-hidden="true" /></span>
              <div><span className="method-abbreviation">{method.abbreviation}</span><h2 id="selected-method">{method.name}</h2></div>
            </div>
            {method.id === 'tac' && (
              <fieldset className="mode-group">
                <legend>TAC notation</legend>
                <label className="mode-option">
                  <input type="radio" name="tac-mode" checked={mode === 'lecture'} onChange={() => onMode('lecture')} />
                  <span><strong>Lecture style</strong><small>Reuse operands where the value stays safe.</small></span>
                </label>
                <label className="mode-option">
                  <input type="radio" name="tac-mode" checked={mode === 'temporary'} onChange={() => onMode('temporary')} />
                  <span><strong>Temporary-based</strong><small>Keep intermediate results in t1, t2, and so on.</small></span>
                </label>
              </fieldset>
            )}
          </section>
          <button className="button primary-button generate-button" type="button" disabled={busy || !source.trim()} onClick={onGenerate}>
            {busy ? <LoaderCircle className="spin" size={17} aria-hidden="true" /> : <Play size={17} fill="currentColor" aria-hidden="true" />}
            {busy ? 'Generating…' : 'Generate'}
            {!busy && <kbd>Ctrl ↵</kbd>}
          </button>
          {diagnostics.length > 0 && (
            <div className="diagnostics" role="alert">
              {diagnostics.map((diagnostic, index) => (
                <div className="notice error-notice" key={`${diagnostic.message}-${index}`}>
                  <TriangleAlert size={17} aria-hidden="true" />
                  <div><strong>{diagnostic.kind}</strong><p>{diagnostic.message}</p>
                    {diagnostic.line !== null && diagnostic.column !== null && (
                      <button className="inline-button" type="button" onClick={() => onFocus({ line: diagnostic.line!, column: diagnostic.column! })}>
                        Line {diagnostic.line}, column {diagnostic.column}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </aside>
      </div>
    </>
  );
}
