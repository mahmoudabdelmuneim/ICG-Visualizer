import { useEffect, useRef } from 'react';
import { BookOpen, Check, ChevronRight, Moon, Sun, Terminal, X } from 'lucide-react';
import type { Theme } from '../state/usePreferences';
import './shell.css';

export type Screen = 'choose' | 'editor' | 'results';

const stages = [
  { id: 'choose', label: 'Choose representation', short: 'Choose' },
  { id: 'editor', label: 'Write C code', short: 'Write code' },
  { id: 'results', label: 'Explore results', short: 'Results' },
] as const;

export function Header({ theme, onToggleTheme, onHome, onGuide }: {
  theme: Theme;
  onToggleTheme: () => void;
  onHome: () => void;
  onGuide: () => void;
}) {
  const themeLabel = theme === 'dark' ? 'Light mode' : 'Dark mode';
  const ThemeIcon = theme === 'dark' ? Sun : Moon;
  return (
    <header className="app-header">
      <div className="page-width header-content">
        <button className="brand" type="button" onClick={onHome} aria-label="ICG Visualizer home">
          <span className="brand-mark"><Terminal size={20} strokeWidth={2.5} aria-hidden="true" /></span>
          <span>ICG Visualizer</span>
        </button>
        <div className="header-actions">
          <button className="button guide-button" type="button" onClick={onGuide} aria-label="C language guide" title="C language guide">
            <BookOpen size={16} aria-hidden="true" /><span>C language guide</span>
          </button>
          <button className="button secondary-button theme-button" type="button" onClick={onToggleTheme} aria-label={`Switch to ${themeLabel.toLowerCase()}`} title={themeLabel}>
            <ThemeIcon size={16} aria-hidden="true" /><span>{themeLabel}</span>
          </button>
        </div>
      </div>
    </header>
  );
}

export function Progress({ screen, onNavigate }: { screen: Screen; onNavigate: (screen: Screen) => void }) {
  const current = stages.findIndex((stage) => stage.id === screen);
  return (
    <nav className="progress" aria-label="Compiler workflow">
      <ol>
        {stages.map((stage, index) => (
          <li key={stage.id}>
            {index > 0 && <ChevronRight className="progress-divider" size={14} aria-hidden="true" />}
            <button
              className="progress-step"
              type="button"
              aria-current={index === current ? 'step' : undefined}
              aria-label={stage.label}
              data-done={index < current}
              onClick={() => onNavigate(stage.id)}
              disabled={index >= current}
            >
              <span className="step-number" aria-hidden="true">{index < current ? <Check size={13} /> : index + 1}</span>
              <span className="step-label">{stage.label}</span><span className="step-short">{stage.short}</span>
            </button>
          </li>
        ))}
      </ol>
    </nav>
  );
}

export function LanguageGuide({ open, onClose }: { open: boolean; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (open && !dialog.current?.open) dialog.current?.showModal();
    if (!open && dialog.current?.open) dialog.current.close();
  }, [open]);
  return (
    <dialog className="guide-dialog" ref={dialog} aria-labelledby="guide-heading" onClose={onClose}
      onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <header className="panel-heading">
        <h2 id="guide-heading">C language guide</h2>
        <button className="button icon-button" type="button" aria-label="Close language guide" onClick={onClose}><X size={18} /></button>
      </header>
      <div className="guide-body">
        <h3>What you can analyze</h3>
        <p>Use <code>int</code>, <code>float</code>, <code>double</code>, <code>char</code>, and <code>void</code> in declarations and functions. The compiler analyzes expressions, branches, and loops without executing the source.</p>
        <h3>Small lecture snippets</h3>
        <p>A snippet such as <code>x = a + b * c;</code> can use implicit integer inputs. Adding a declaration or a function requires every variable to be declared in scope.</p>
        <h3>Features outside this subset</h3>
        <p>Preprocessor directives, pointers, arrays, strings, structures, <code>switch</code>, and <code>goto</code> produce a diagnostic.</p>
      </div>
    </dialog>
  );
}
