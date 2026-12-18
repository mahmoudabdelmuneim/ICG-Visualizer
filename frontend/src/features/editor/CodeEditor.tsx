import { useEffect, useState } from 'react';
import Editor, { loader } from '@monaco-editor/react';
import type { BeforeMount, OnMount } from '@monaco-editor/react';
import * as monaco from 'monaco-editor/esm/vs/editor/editor.api.js';
import 'monaco-editor/esm/vs/basic-languages/cpp/cpp.contribution.js';
import 'monaco-editor/esm/vs/editor/contrib/bracketMatching/browser/bracketMatching.js';
import 'monaco-editor/esm/vs/editor/contrib/find/browser/findController.js';
import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker.js?worker';
import type { Diagnostic, SourcePosition } from '../../services/compiler';
import type { Theme } from '../../state/usePreferences';
import { editorThemes } from './editorThemes';

Object.assign(globalThis, { MonacoEnvironment: { getWorker: () => new EditorWorker() } });
loader.config({ monaco });

const defineThemes: BeforeMount = ({ editor }) => {
  editor.defineTheme('icg-dark', editorThemes.dark);
  editor.defineTheme('icg-light', editorThemes.light);
};

interface Props {
  source: string;
  theme: Theme;
  onChange: (source: string) => void;
  diagnostics: Diagnostic[];
  focusAt: SourcePosition | null;
}

export default function CodeEditor({ source, theme, onChange, diagnostics, focusAt }: Props) {
  const [instance, setInstance] = useState<monaco.editor.IStandaloneCodeEditor | null>(null);
  const mounted: OnMount = (editor) => setInstance(editor);

  useEffect(() => {
    const model = instance?.getModel();
    if (!model) return;
    const markers = diagnostics.flatMap((diagnostic) => {
      if (diagnostic.line === null || diagnostic.column === null) return [];
      const line = Math.min(diagnostic.line, model.getLineCount());
      const column = Math.min(diagnostic.column, model.getLineMaxColumn(line));
      return [{
        severity: monaco.MarkerSeverity.Error,
        startLineNumber: line, endLineNumber: line, startColumn: column,
        endColumn: Math.min(column + 1, model.getLineMaxColumn(line)),
        message: diagnostic.message,
      }];
    });
    monaco.editor.setModelMarkers(model, 'icg', markers);
  }, [instance, diagnostics]);

  useEffect(() => {
    if (instance && focusAt) {
      const position = { lineNumber: focusAt.line, column: focusAt.column };
      instance.revealPositionInCenter(position);
      instance.setPosition(position);
      instance.focus();
    }
  }, [instance, focusAt]);

  return (
    <Editor
      height="100%"
      path="source.c"
      language="c"
      value={source}
      onChange={(value) => onChange(value ?? '')}
      beforeMount={defineThemes}
      onMount={mounted}
      theme={`icg-${theme}`}
      loading={<div className="loading-panel" role="status">Loading C editor…</div>}
      options={{
        ariaLabel: 'C source code', fontFamily: 'JetBrains Mono Variable, monospace', fontSize: 14,
        lineHeight: 25, tabSize: 4, insertSpaces: true, detectIndentation: false, autoIndent: 'full',
        minimap: { enabled: false }, automaticLayout: true, scrollBeyondLastLine: false,
        padding: { top: 18, bottom: 18 }, glyphMargin: true, overviewRulerLanes: 0,
        roundedSelection: false, lineNumbersMinChars: 3, renderLineHighlight: 'line',
        scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
      }}
    />
  );
}
