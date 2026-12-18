import { useEffect, useLayoutEffect, useState } from 'react';

export type Theme = 'dark' | 'light';

const sourceKey = 'icg-visualizer.source';
const themeKey = 'icg-visualizer.theme';

function readPreference(key: string) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function savePreference(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // The active workspace can still use the preference in memory.
  }
}

export function usePreferences(starterSource: string) {
  const [source, setSource] = useState(() => readPreference(sourceKey) ?? starterSource);
  const [theme, setTheme] = useState<Theme>(() => readPreference(themeKey) === 'light' ? 'light' : 'dark');

  useEffect(() => savePreference(sourceKey, source), [source]);
  useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = theme;
    const color = getComputedStyle(root).getPropertyValue('--page-bg').trim();
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', color);
  }, [theme]);
  useEffect(() => savePreference(themeKey, theme), [theme]);

  function toggleTheme() {
    setTheme((previous) => previous === 'dark' ? 'light' : 'dark');
  }

  return { source, setSource, theme, toggleTheme };
}
