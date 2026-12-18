import type { editor } from 'monaco-editor/esm/vs/editor/editor.api.js';
import type { Theme } from '../../state/usePreferences';

export const editorThemes: Record<Theme, editor.IStandaloneThemeData> = {
  dark: {
    base: 'vs-dark', inherit: true,
    rules: [
      { token: 'keyword', foreground: 'b6a7ff' },
      { token: 'number', foreground: 'edbb83' },
      { token: 'string', foreground: '99d3aa' },
      { token: 'comment', foreground: '8090a9' },
      { token: 'delimiter', foreground: '9da9c2' },
      { token: 'operator', foreground: 'c2adff' },
    ],
    colors: {
      'editor.background': '#10141e',
      'editor.foreground': '#e1e7f5',
      'editorLineNumber.foreground': '#7986a1',
      'editorLineNumber.activeForeground': '#b8adff',
      'editor.lineHighlightBackground': '#181e2d',
      'editor.selectionBackground': '#483b78',
      'editorCursor.foreground': '#c0b4ff',
      'editorIndentGuide.background1': '#252c3d',
      'editorIndentGuide.activeBackground1': '#4a5275',
      'editorError.foreground': '#fb8496',
    },
  },
  light: {
    base: 'vs', inherit: true,
    rules: [
      { token: 'keyword', foreground: '6039a5' },
      { token: 'number', foreground: '924814' },
      { token: 'string', foreground: '216147' },
      { token: 'comment', foreground: '54657f' },
      { token: 'delimiter', foreground: '45536a' },
      { token: 'operator', foreground: '6039a5' },
    ],
    colors: {
      'editor.background': '#fbfcff',
      'editor.foreground': '#202a40',
      'editorLineNumber.foreground': '#596980',
      'editorLineNumber.activeForeground': '#5a3aa4',
      'editor.lineHighlightBackground': '#efeffb',
      'editor.selectionBackground': '#ddd4fb',
      'editorCursor.foreground': '#5a3aa4',
      'editorIndentGuide.background1': '#d7deeb',
      'editorIndentGuide.activeBackground1': '#a9a7c6',
      'editorError.foreground': '#b93550',
    },
  },
};
