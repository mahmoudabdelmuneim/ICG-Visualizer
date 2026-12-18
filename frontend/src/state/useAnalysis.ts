import { useCallback, useEffect, useRef, useState } from 'react';
import { generateRepresentation } from '../services/compiler';
import type { Diagnostic, Representation, TacMode } from '../services/compiler';

export function useAnalysis() {
  const [diagnostics, setDiagnostics] = useState<Diagnostic[]>([]);
  const [busy, setBusy] = useState(false);
  const request = useRef<AbortController | null>(null);

  useEffect(() => () => request.current?.abort(), []);

  function resetAnalysis() {
    request.current?.abort();
    request.current = null;
    setBusy(false);
    setDiagnostics([]);
  }

  const analyze = useCallback(async (source: string, representation: Representation, mode: TacMode) => {
    if (!source.trim() || request.current) return null;
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setDiagnostics([]);
    try {
      const response = await generateRepresentation(source, representation, mode, controller.signal);
      if (controller.signal.aborted) return null;
      setDiagnostics(response.diagnostics);
      return response.result;
    } catch (error) {
      if (!controller.signal.aborted) {
        const message = error instanceof Error && error.message.startsWith('The compiler')
          ? error.message : 'Could not reach the compiler. Check that the backend is running and try again.';
        setDiagnostics([{ kind: 'Connection error', message, line: null, column: null }]);
      }
      return null;
    } finally {
      if (request.current === controller) {
        request.current = null;
        setBusy(false);
      }
    }
  }, []);

  return { analyze, busy, diagnostics, resetAnalysis };
}
