/** Shared UI components (mirrors the old Compose Components.kt). */
import type { ReactNode } from "react";
import { formatDuration, statusColor, type Theme } from "./theme";

export const BUYMEACOFFEE_URL = "https://www.buymeacoffee.com/woltan";

export function AppTitleBar({
  title,
  theme,
  onToggleTheme,
  onBack,
  onLogout,
}: {
  title: string;
  theme: Theme;
  onToggleTheme: () => void;
  onBack?: () => void;
  onLogout?: () => void;
}) {
  return (
    <header className="titlebar">
      {onBack && (
        <button className="icon-button" onClick={onBack} aria-label="Back">
          <svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor" aria-hidden="true">
            <path d="M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z" />
          </svg>
        </button>
      )}
      <svg className="titlebar-logo" viewBox="0 0 24 24" width="24" height="24" fill="currentColor" aria-hidden="true">
        <path d="M6 2h12v2H6V2zm0 20h12v-2H6v2zm1-2h10l-4-5.5V9l4-5H7l4 5v5.5L7 20zm2.5-2L7 13.5 9.5 9h5L17 13.5 14.5 18h-5z" />
      </svg>
      <span className="titlebar-title">{title}</span>
      <span className="spacer" />
      <BuyMeACoffeeButton />
      {onLogout && (
        <button
          className="icon-button"
          onClick={onLogout}
          aria-label="Log out"
          title="Log out"
        >
          <svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor" aria-hidden="true">
            <path d="M17 7l-1.41 1.41L18.17 11H8v2h10.17l-2.58 2.58L17 17l5-5zM4 5h8V3H4c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h8v-2H4V5z" />
          </svg>
        </button>
      )}
      <button
        className="icon-button"
        onClick={onToggleTheme}
        aria-label="Toggle theme"
        title="Toggle theme"
      >
        {theme === "dark" ? (
          <svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor" aria-hidden="true">
            <path d="M12 7a5 5 0 1 1 0 10 5 5 0 0 1 0-10zm0-5 2.39 3.42-3.09.6L12 2zm0 20-2.39-3.42 3.09-.6L12 22zM2 12l3.42-2.39.6 3.09L2 12zm20 0-3.42 2.39-.6-3.09L22 12zM4.93 4.93l4.24.35-.35 4.24-3.89-4.59zm14.14 14.14-4.24-.35.35-4.24 3.89 4.59zM19.07 4.93l-4.24 4.24.35-4.24 3.89-4.59V4.93zM4.93 19.07l4.24-4.24-.35 4.24-3.89 4.59v-4.59z" />
          </svg>
        ) : (
          <svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor" aria-hidden="true">
            <path d="M12 3a9 9 0 1 0 9 9c0-.46-.04-.92-.1-1.36a5.39 5.39 0 0 1-4.4 2.26 5.4 5.4 0 0 1-5.4-5.4c0-1.81.89-3.42 2.26-4.4-.44-.06-.9-.1-1.36-.1z" />
          </svg>
        )}
      </button>
    </header>
  );
}

/** BuyMeACoffee cup button — yellow circle with a coffee cup. */
export function BuyMeACoffeeButton({ url = BUYMEACOFFEE_URL }: { url?: string }) {
  return (
    <a
      className="bmc-button"
      href={url}
      target="_blank"
      rel="noreferrer"
      aria-label="Buy me a coffee"
      title="Buy me a coffee"
    >
      <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">
        {/* cup body */}
        <rect x="3" y="7.6" width="11" height="8.4" rx="1.6" fill="var(--bmc-ink)" />
        {/* handle */}
        <path
          d="M12 8.4h4v6h-4"
          fill="none"
          stroke="var(--bmc-ink)"
          strokeWidth="1.4"
        />
        {/* steam */}
        <line x1="6.4" y1="6" x2="6.4" y2="2.4" stroke="var(--bmc-ink)" strokeWidth="1.2" strokeLinecap="round" />
        <line x1="10.4" y1="6" x2="10.4" y2="2.4" stroke="var(--bmc-ink)" strokeWidth="1.2" strokeLinecap="round" />
      </svg>
    </a>
  );
}

/** Label + colored value + progress bar for "time left" / "playtime left". */
export function TimeMeter({
  label,
  secondsLeft,
  limitSeconds,
  showValue = true,
}: {
  label: string;
  secondsLeft: number | null;
  limitSeconds: number | null;
  showValue?: boolean;
}) {
  const color = statusColor(secondsLeft);
  const progress =
    secondsLeft !== null && limitSeconds !== null && limitSeconds > 0
      ? Math.min(Math.max(secondsLeft / limitSeconds, 0), 1)
      : 0;
  return (
    <div className="time-meter">
      {showValue && (
        <div className="time-meter-row">
          <span className="time-meter-label">{label}</span>
          <span className="time-meter-value" style={{ color }}>
            {formatDuration(secondsLeft)}
          </span>
        </div>
      )}
      <div className="progress-track">
        <div
          className="progress-fill"
          style={{ width: `${progress * 100}%`, backgroundColor: color }}
        />
      </div>
    </div>
  );
}

export function LoadingIndicator() {
  return (
    <div className="loading">
      <div className="spinner" aria-label="Loading" />
    </div>
  );
}

export function ErrorText({ message }: { message: string }) {
  return <p className="error-text">{message}</p>;
}

export function Card({ children, onClick }: { children: ReactNode; onClick?: () => void }) {
  return (
    <div className={`card${onClick ? " card-clickable" : ""}`} onClick={onClick} role={onClick ? "button" : undefined}>
      {children}
    </div>
  );
}
