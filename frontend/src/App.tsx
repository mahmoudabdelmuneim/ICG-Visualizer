import { useCallback, useEffect, useRef, useState } from 'react';
import { Header, LanguageGuide, Progress } from './components/Shell';
import type { Screen } from './components/Shell';
import { EditorScreen } from './features/editor/EditorScreen';
import { starterSource } from './features/editor/examples';
import { MethodSelector } from './features/selection/MethodSelector';
import { ResultsScreen } from './features/results/ResultsScreen';
import type { Method } from './representations';
import type { Result, SourcePosition, TacMode } from './services/compiler';
import { useAnalysis } from './state/useAnalysis';
import { usePreferences } from './state/usePreferences';

export default function App() {
  const [screen, setScreen] = useState<Screen>('choose');
  const [method, setMethod] = useState<Method | null>(null);
  const { source, setSource, theme, toggleTheme } = usePreferences(starterSource);
  const { analyze, busy, diagnostics, resetAnalysis } = useAnalysis();
  const [mode, setMode] = useState<TacMode>('lecture');
  const [result, setResult] = useState<Result | null>(null);
  const [guide, setGuide] = useState(false);
  const [focusAt, setFocusAt] = useState<SourcePosition | null>(null);
  const main = useRef<HTMLElement>(null);

  const navigate = useCallback((next: Screen) => {
    setScreen(next);
    window.scrollTo({ top: 0 });
    main.current?.focus({ preventScroll: true });
  }, []);

  function choose() {
    resetAnalysis();
    setFocusAt(null);
    navigate('choose');
  }

  function edit() { navigate('editor'); }

  function selectMethod(next: Method) {
    setMethod(next);
    setResult(null);
    edit();
  }

  function updateSource(next: string) {
    if (next === source) return;
    resetAnalysis();
    setFocusAt(null);
    setSource(next);
  }

  function updateMode(next: TacMode) {
    resetAnalysis();
    setMode(next);
  }

  const generate = useCallback(async () => {
    if (!method) return;
    const next = await analyze(source, method.id, mode);
    if (next) {
      setResult(next);
      navigate('results');
    }
  }, [analyze, method, source, mode, navigate]);

  useEffect(() => {
    if (screen !== 'editor' || guide) return;
    const shortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
        event.preventDefault();
        event.stopPropagation();
        void generate();
      }
    };
    window.addEventListener('keydown', shortcut, true);
    return () => window.removeEventListener('keydown', shortcut, true);
  }, [screen, guide, generate]);

  return (
    <>
      <Header theme={theme} onToggleTheme={toggleTheme} onHome={choose} onGuide={() => setGuide(true)} />
      <main className="page-width main-content" ref={main} tabIndex={-1}>
        <Progress screen={screen} onNavigate={(next) => { if (next === 'choose') choose(); else if (next === 'editor') edit(); }} />
        {screen === 'choose' && <MethodSelector onSelect={selectMethod} />}
        {method && (
          <div hidden={screen !== 'editor'}>
            <EditorScreen method={method} theme={theme} source={source} mode={mode} busy={busy} diagnostics={diagnostics}
              focusAt={focusAt} onFocus={setFocusAt} onSource={updateSource} onMode={updateMode} onGenerate={generate} />
          </div>
        )}
        {screen === 'results' && method && result && <ResultsScreen method={method} result={result} theme={theme} onEdit={edit} onChoose={choose} />}
      </main>
      <LanguageGuide open={guide} onClose={() => setGuide(false)} />
    </>
  );
}
