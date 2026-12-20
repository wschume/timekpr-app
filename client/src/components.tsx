/** Shared UI components (mirrors the old Compose Components.kt). */
import type { ReactNode } from "react";
import { ArrowLeft, Coffee, LogOut, Moon, Sun } from "lucide-react";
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
          <ArrowLeft size={24} aria-hidden="true" />
        </button>
      )}
      <img className="titlebar-logo" src="./favicon.svg" width="24" height="24" alt="" aria-hidden="true" />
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
          <LogOut size={24} aria-hidden="true" />
        </button>
      )}
      <button
        className="icon-button"
        onClick={onToggleTheme}
        aria-label="Toggle theme"
        title="Toggle theme"
      >
        {theme === "dark" ? (
          <Sun size={24} aria-hidden="true" />
        ) : (
          <Moon size={24} aria-hidden="true" />
        )}
      </button>
    </header>
  );
}

/** BuyMeACoffee button — plain icon button with a coffee cup (Lucide). */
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
      <Coffee size={20} aria-hidden="true" />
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
