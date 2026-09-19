export function applyTheme(darkMode: boolean): void {
  const root = document.documentElement
  root.dataset.theme = darkMode ? 'dark' : 'light'
  root.style.colorScheme = darkMode ? 'dark' : 'light'
}

export function readCssColor(name: string, fallback: string): string {
  if (typeof document === 'undefined') {
    return fallback
  }
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || fallback
}
