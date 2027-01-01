/** The three screens (mirrors the old Compose Screens.kt). */
import { useEffect, useState, type ReactNode } from "react";
import {
  checkServerOnline,
  IS_NATIVE,
  normalizeServerUrl,
  type UserStatus,
  type UserSummary,
} from "./api";
import {
  AppTitleBar,
  Card,
  ErrorText,
  LoadingIndicator,
  TimeMeter,
} from "./components";
import { formatDuration, statusColor, type Theme } from "./theme";

/** 1 · Login — shared by web + Android. */
export function LoginScreen({
  theme,
  onToggleTheme,
  error,
  busy,
  serverUrl,
  onServerUrlChange,
  serverDisplay,
  serverPlaceholder,
  onLogin,
}: {
  theme: Theme;
  onToggleTheme: () => void;
  error: string | null;
  busy: boolean;
  serverUrl: string;
  onServerUrlChange: (value: string) => void;
  serverDisplay: string;
  serverPlaceholder: string;
  onLogin: (password: string) => void;
}) {
  const [password, setPassword] = useState("");
  // Server reachability indicator. The check result is stored per-URL and the
  // displayed status is derived during render (React-recommended pattern):
  // null = hidden (invalid URL), "checking", or true/false.
  const [check, setCheck] = useState<{ url: string; online: boolean } | null>(null);
  const normalizedInput = normalizeServerUrl(serverUrl, IS_NATIVE);
  const serverOnline: boolean | "checking" | null =
    normalizedInput === null
      ? null
      : check !== null && check.url === normalizedInput
        ? check.online
        : "checking";
  useEffect(() => {
    if (normalizedInput === null) return;
    let cancelled = false;
    const timer = setTimeout(() => {
      void checkServerOnline(normalizedInput).then((ok) => {
        if (!cancelled) setCheck({ url: normalizedInput, online: ok });
      });
    }, 600); // debounce while typing
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [normalizedInput]);
  return (
    <div className="screen">
      <AppTitleBar title="Timekpr Remote" theme={theme} onToggleTheme={onToggleTheme} />
      <div className="login-body">
        <h1 className="login-title">Timekpr Remote</h1>
        <p className="login-subtitle">{serverDisplay}</p>
        {serverOnline !== null && (
          <p
            className={`server-status ${
              serverOnline === true ? "online" : serverOnline === false ? "offline" : "checking"
            }`}
            role="status"
          >
            {serverOnline === true
              ? "● Server online"
              : serverOnline === false
                ? "● Server offline — check the URL and your network"
                : "○ Checking server…"}
          </p>
        )}
        <input
          className="text-field"
          type="url"
          placeholder={serverPlaceholder}
          aria-label="Server URL"
          value={serverUrl}
          onChange={(e) => onServerUrlChange(e.target.value)}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          inputMode="url"
        />
        <input
          className="text-field"
          type="password"
          placeholder="Password"
          aria-label="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && password && !busy) onLogin(password);
          }}
        />
        <button
          className="button primary"
          disabled={busy || !password}
          onClick={() => onLogin(password)}
        >
          {busy ? "Logging in…" : "Log in"}
        </button>
        {error && <ErrorText message={error} />}
      </div>
    </div>
  );
}

/** 2 · User list — one card per allowlisted user. */
export function UserListScreen({
  theme,
  onToggleTheme,
  users,
  busy,
  error,
  serverName,
  onRefresh,
  onUserClick,
  onSendMessage,
  onLogout,
}: {
  theme: Theme;
  onToggleTheme: () => void;
  users: UserSummary[];
  busy: boolean;
  error: string | null;
  serverName: string;
  onRefresh: () => void;
  onUserClick: (username: string) => void;
  onSendMessage: () => void;
  onLogout: () => void;
}) {
  return (
    <div className="screen">
      <AppTitleBar title={serverName} theme={theme} onToggleTheme={onToggleTheme} onLogout={onLogout} />
      <div className="scroll-body">
        {busy && <LoadingIndicator />}
        {error && <ErrorText message={error} />}
        {users.map((user) => (
          <UserCard key={user.username} user={user} onClick={() => onUserClick(user.username)} />
        ))}
        <div className="center-row">
          <button className="button text" onClick={onRefresh}>
            Refresh
          </button>
        </div>
        <button className="button primary" onClick={onSendMessage} disabled={busy}>
          ✉ Send a message to the machine
        </button>
      </div>
    </div>
  );
}

/** 2b · Send a message — pops up on the machine for whoever is logged in. */
export function MessageScreen({
  theme,
  onToggleTheme,
  busy,
  error,
  notice,
  onBack,
  onSend,
  onLogout,
}: {
  theme: Theme;
  onToggleTheme: () => void;
  busy: boolean;
  error: string | null;
  notice: string | null;
  onBack: () => void;
  onSend: (message: string, important: boolean) => void;
  onLogout: () => void;
}) {
  const [message, setMessage] = useState("");
  const [important, setImportant] = useState(false);
  return (
    <div className="screen">
      <AppTitleBar
        title="Message"
        theme={theme}
        onToggleTheme={onToggleTheme}
        onBack={onBack}
        onLogout={onLogout}
      />
      <div className="login-body">
        <p className="login-subtitle">
          Pops up on the machine for whoever is currently logged in.
        </p>
        <textarea
          className="text-field message-input"
          placeholder="Message…"
          aria-label="Message"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          maxLength={500}
          rows={4}
        />
        <label className="important-row">
          <input
            type="checkbox"
            checked={important}
            onChange={(e) => setImportant(e.target.checked)}
          />
          Important — stays on screen until dismissed
        </label>
        <button
          className="button primary"
          disabled={busy || !message.trim()}
          onClick={() => onSend(message.trim(), important)}
        >
          {busy ? "Sending…" : "Send"}
        </button>
        {notice && <p className="notice" role="status">{notice}</p>}
        {error && <ErrorText message={error} />}
      </div>
    </div>
  );
}

function UserCard({ user, onClick }: { user: UserSummary; onClick: () => void }) {
  return (
    <Card onClick={onClick}>
      <div className="card-body">
        <div className="user-card-header">
          <span className="user-name">{user.username}</span>
          <span className="spacer" />
          <span
            className="login-state"
            style={{ color: user.logged_in ? "var(--status-good)" : "var(--on-surface-variant)" }}
          >
            ● {user.logged_in ? "logged in" : "offline"}
          </span>
        </div>
        <TimeMeter label="Time left" secondsLeft={user.time_left_seconds} limitSeconds={user.daily_limit_seconds} />
        <TimeMeter label="Playtime" secondsLeft={user.playtime_left_seconds} limitSeconds={null} />
      </div>
    </Card>
  );
}

/** 3 · User detail — big values + quick actions (the primary use case). */
export function UserDetailScreen({
  theme,
  onToggleTheme,
  status,
  busy,
  error,
  onBack,
  onAdjustTime,
  onAdjustPlaytime,
  onAdjustWeeklyLimit,
  onLogout,
}: {
  theme: Theme;
  onToggleTheme: () => void;
  status: UserStatus | null;
  busy: boolean;
  error: string | null;
  onBack: () => void;
  onAdjustTime: (deltaSeconds: number) => void;
  onAdjustPlaytime: (deltaSeconds: number) => void;
  onAdjustWeeklyLimit: (kind: "time" | "playtime", weekday: number, deltaSeconds: number) => void;
  onLogout: () => void;
}) {
  return (
    <div className="screen">
      <AppTitleBar
        title={status?.username ?? "…"}
        theme={theme}
        onToggleTheme={onToggleTheme}
        onBack={onBack}
        onLogout={onLogout}
      />
      <div className="scroll-body">
        {busy && <LoadingIndicator />}
        {error && <ErrorText message={error} />}
        {status && (
          <>
            <BigTimeCard
              caption="Time left today"
              secondsLeft={status.time_left_seconds}
              limitSeconds={status.daily_limit_seconds}
              actions={
                <div className="card-actions-grid">
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-bad)" }}
                    onClick={() => onAdjustTime(-300)}
                  >
                    − 5 min
                  </button>
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-good)" }}
                    onClick={() => onAdjustTime(300)}
                  >
                    + 5 min
                  </button>
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-bad)" }}
                    onClick={() => onAdjustTime(-900)}
                  >
                    − 15 min
                  </button>
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-good)" }}
                    onClick={() => onAdjustTime(900)}
                  >
                    + 15 min
                  </button>
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-bad)" }}
                    onClick={() => onAdjustTime(-1800)}
                  >
                    − 30 min
                  </button>
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-good)" }}
                    onClick={() => onAdjustTime(1800)}
                  >
                    + 30 min
                  </button>
                </div>
              }
            />
            <BigTimeCard
              caption="Playtime left"
              secondsLeft={status.playtime_left_seconds}
              limitSeconds={status.playtime_limit_seconds}
              actions={
                <div className="card-actions-grid">
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-bad)" }}
                    onClick={() => onAdjustPlaytime(-300)}
                  >
                    − 5 min
                  </button>
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-good)" }}
                    onClick={() => onAdjustPlaytime(300)}
                  >
                    + 5 min
                  </button>
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-bad)" }}
                    onClick={() => onAdjustPlaytime(-900)}
                  >
                    − 15 min
                  </button>
                  <button
                    className="button outlined"
                    style={{ color: "var(--status-good)" }}
                    onClick={() => onAdjustPlaytime(900)}
                  >
                    + 15 min
                  </button>
                </div>
              }
            />
            <WeeklyLimitsCard status={status} busy={busy} onAdjust={onAdjustWeeklyLimit} />
          </>
        )}
      </div>
    </div>
  );
}

const WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const WEEKLY_STEP_SECONDS = 15 * 60;
const MAX_DAY_LIMIT_SECONDS = 24 * 3600;

/** Weekly limits — per-weekday screen-time / playtime limits (saves immediately). */
function WeeklyLimitsCard({
  status,
  busy,
  onAdjust,
}: {
  status: UserStatus;
  busy: boolean;
  onAdjust: (kind: "time" | "playtime", weekday: number, deltaSeconds: number) => void;
}) {
  const [kind, setKind] = useState<"time" | "playtime">("time");
  const limits = kind === "time" ? status.limits_per_weekdays : status.playtime_limits_per_weekdays;
  // Computed once per mount (lazy initializer) — not on every render.
  const [todayIdx] = useState(() => (new Date().getDay() + 6) % 7); // 0 = Monday
  return (
    <Card>
      <div className="card-body">
        <div className="weekly-toggle">
          <button
            className={`button outlined${kind === "time" ? " active" : ""}`}
            onClick={() => setKind("time")}
            disabled={busy}
          >
            Screen time
          </button>
          <button
            className={`button outlined${kind === "playtime" ? " active" : ""}`}
            onClick={() => setKind("playtime")}
            disabled={busy}
          >
            Playtime
          </button>
        </div>
        {WEEKDAY_NAMES.map((name, idx) => {
          const value = limits[idx] ?? 0;
          return (
            <div key={name} className={`weekly-row${idx === todayIdx ? " today" : ""}`}>
              <span className="weekly-day">{name}</span>
              <span className="weekly-value">{value > 0 ? formatDuration(value) : "—"}</span>
              <button
                className="button outlined"
                style={{ color: "var(--status-bad)" }}
                disabled={busy || value <= 0}
                onClick={() => onAdjust(kind, idx + 1, -WEEKLY_STEP_SECONDS)}
                aria-label={`${name} minus 15 minutes`}
              >
                −15
              </button>
              <button
                className="button outlined"
                style={{ color: "var(--status-good)" }}
                disabled={busy || value >= MAX_DAY_LIMIT_SECONDS}
                onClick={() => onAdjust(kind, idx + 1, WEEKLY_STEP_SECONDS)}
                aria-label={`${name} plus 15 minutes`}
              >
                +15
              </button>
            </div>
          );
        })}
        <div className="weekly-hint">
          Tap −/+ to change a day's limit — saves immediately. "—" = no limit that day.
        </div>
      </div>
    </Card>
  );
}

function BigTimeCard({
  caption,
  secondsLeft,
  limitSeconds,
  actions,
}: {
  caption: string;
  secondsLeft: number | null;
  limitSeconds: number | null;
  actions?: ReactNode;
}) {
  return (
    <Card>
      <div className="big-time-card">
        <span className="big-time-caption">{caption}</span>
        <span className="big-time-value" style={{ color: statusColor(secondsLeft) }}>
          {formatDuration(secondsLeft)}
        </span>
        <TimeMeter label="" secondsLeft={secondsLeft} limitSeconds={limitSeconds} showValue={false} />
        {limitSeconds !== null && (
          <span className="big-time-limit">of {formatDuration(limitSeconds)} daily limit</span>
        )}
      </div>
      {actions && (
        <div className="big-time-card-actions">
          {actions}
        </div>
      )}
    </Card>
  );
}
