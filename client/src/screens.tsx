/** The three screens (mirrors the old Compose Screens.kt). */
import { useState } from "react";
import type { UserStatus, UserSummary } from "./api";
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
  return (
    <div className="screen">
      <AppTitleBar title="Timekpr Remote" theme={theme} onToggleTheme={onToggleTheme} />
      <div className="login-body">
        <h1 className="login-title">Timekpr Remote</h1>
        <p className="login-subtitle">{serverDisplay}</p>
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
  onRefresh,
  onUserClick,
  onLogout,
}: {
  theme: Theme;
  onToggleTheme: () => void;
  users: UserSummary[];
  busy: boolean;
  error: string | null;
  onRefresh: () => void;
  onUserClick: (username: string) => void;
  onLogout: () => void;
}) {
  return (
    <div className="screen">
      <AppTitleBar title="wobbly" theme={theme} onToggleTheme={onToggleTheme} onLogout={onLogout} />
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
            />
            <BigTimeCard
              caption="Playtime left"
              secondsLeft={status.playtime_left_seconds}
              limitSeconds={status.playtime_limit_seconds}
            />
            <QuickAdjustButtons
              onMinus15={() => onAdjustTime(-900)}
              onPlus15={() => onAdjustTime(900)}
              onMinus30={() => onAdjustTime(-1800)}
              onPlus30={() => onAdjustTime(1800)}
            />
            <div className="playtime-adjust-row">
              <button className="button text" onClick={() => onAdjustPlaytime(-900)}>
                − 15 min playtime
              </button>
              <button className="button text" onClick={() => onAdjustPlaytime(900)}>
                + 15 min playtime
              </button>
            </div>
            <p
              className="login-state"
              style={{ color: status.logged_in ? "var(--status-good)" : "var(--on-surface-variant)" }}
            >
              ● {status.logged_in
                ? "Logged in · changes apply immediately"
                : "Offline · changes apply at next login"}
            </p>
          </>
        )}
      </div>
    </div>
  );
}

function BigTimeCard({
  caption,
  secondsLeft,
  limitSeconds,
}: {
  caption: string;
  secondsLeft: number | null;
  limitSeconds: number | null;
}) {
  return (
    <Card>
      <div className="big-time-card">
        <span className="big-time-caption">{caption}</span>
        <span className="big-time-value" style={{ color: statusColor(secondsLeft) }}>
          {formatDuration(secondsLeft)}
        </span>
        <TimeMeter label="" secondsLeft={secondsLeft} limitSeconds={limitSeconds} />
        {limitSeconds !== null && (
          <span className="big-time-limit">of {formatDuration(limitSeconds)} daily limit</span>
        )}
      </div>
    </Card>
  );
}

function QuickAdjustButtons({
  onMinus15,
  onPlus15,
  onMinus30,
  onPlus30,
}: {
  onMinus15: () => void;
  onPlus15: () => void;
  onMinus30: () => void;
  onPlus30: () => void;
}) {
  return (
    <div className="quick-adjust">
      <div className="quick-adjust-row">
        <button className="button outlined" style={{ color: "var(--status-bad)" }} onClick={onMinus15}>
          − 15 min
        </button>
        <button className="button outlined" style={{ color: "var(--status-good)" }} onClick={onPlus15}>
          + 15 min
        </button>
      </div>
      <div className="quick-adjust-row">
        <button className="button outlined" style={{ color: "var(--status-bad)" }} onClick={onMinus30}>
          − 30 min
        </button>
        <button className="button outlined" style={{ color: "var(--status-good)" }} onClick={onPlus30}>
          + 30 min
        </button>
      </div>
    </div>
  );
}
