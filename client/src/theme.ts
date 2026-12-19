/**
 * Theme + status colors (from docs/design/mockup.html, mirrors the old
 * Compose Theme.kt). Colors live in CSS variables (see index.css);
 * this module holds the logic and the theme preference.
 */

export type Theme = "light" | "dark";

const THEME_KEY = "timekpr-theme";

/** Stored preference wins; otherwise follow the system setting. */
export function initialTheme(): Theme {
  const stored = localStorage.getItem(THEME_KEY);
  if (stored === "light" || stored === "dark") return stored;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem(THEME_KEY, theme);
}

/**
 * Color coding: green > 1 h, yellow 15–60 min, red < 15 min, track if unknown.
 * Returns a CSS variable reference so it follows the active theme.
 */
export function statusColor(secondsLeft: number | null): string {
  if (secondsLeft === null) return "var(--status-track)";
  if (secondsLeft > 3600) return "var(--status-good)";
  if (secondsLeft >= 900) return "var(--status-warn)";
  return "var(--status-bad)";
}

export function formatDuration(seconds: number | null): string {
  if (seconds === null) return "—";
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return hours > 0
    ? `${hours} h ${String(minutes).padStart(2, "0")} min`
    : `${minutes} min`;
}
