/**
 * App state machine — simple useState holder, no navigation library,
 * three screens (mirrors the old Compose App.kt).
 */
import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  IS_NATIVE,
  TimekprApi,
  TokenStore,
  defaultBaseUrl,
  normalizeServerUrl,
  serverLabel,
  type UserStatus,
  type UserSummary,
} from "./api";
import { LoginScreen, MessageScreen, UserDetailScreen, UserListScreen } from "./screens";
import { applyTheme, initialTheme, type Theme } from "./theme";

type Screen =
  | { name: "login" }
  | { name: "list" }
  | { name: "detail"; username: string }
  | { name: "message" };

export default function App() {
  const [theme, setTheme] = useState<Theme>(initialTheme);
  const [screen, setScreen] = useState<Screen>({ name: "login" });
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [selected, setSelected] = useState<UserStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // Server URL input on the login screen (controlled); prefilled on mount.
  const [serverInput, setServerInput] = useState("");

  const apiRef = useRef<TimekprApi | null>(null);
  if (apiRef.current === null) apiRef.current = new TimekprApi();
  const api = apiRef.current;
  const tokenStoreRef = useRef<TokenStore | null>(null);
  if (tokenStoreRef.current === null) tokenStoreRef.current = new TokenStore();
  const tokenStore = tokenStoreRef.current;

  useEffect(() => applyTheme(theme), [theme]);
  const toggleTheme = useCallback(
    () => setTheme((t) => (t === "dark" ? "light" : "dark")),
    [],
  );

  const refreshUsers = useCallback(async (): Promise<boolean> => {
    setBusy(true);
    setError(null);
    try {
      setUsers(await api.getUsers());
      return true;
    } catch (e) {
      setError(`Refresh failed: ${e instanceof Error ? e.message : e}`);
      return false;
    } finally {
      setBusy(false);
    }
  }, [api]);

  // Restore the saved server + session token on start. The token is only
  // ever loaded for its own server (namespaced storage), so a token
  // issued by one server is never sent to another.
  useEffect(() => {
    const saved = tokenStore.loadServerUrl();
    const server = saved ?? defaultBaseUrl();
    if (saved) api.setBaseUrl(saved);
    setServerInput(saved ?? defaultBaseUrl());
    const token = tokenStore.loadToken(server);
    if (!token) return;
    api.token = token;
    void refreshUsers().then((ok) => {
      if (ok) setScreen({ name: "list" });
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = useCallback(
    async (password: string) => {
      const normalized = normalizeServerUrl(serverInput, IS_NATIVE);
      if (normalized === null) {
        setError(
          IS_NATIVE
            ? "Enter a valid server URL, e.g. https://192.168.0.33"
            : "Invalid server URL — use http(s)://host[:port], or leave empty for same origin",
        );
        return;
      }
      setBusy(true);
      setError(null);
      try {
        api.setBaseUrl(normalized); // clears the in-memory token if the server changed
        await api.login(password);
        if (normalized) tokenStore.saveServerUrl(normalized);
        tokenStore.saveToken(normalized, api.token!);
        if (await refreshUsers()) setScreen({ name: "list" });
      } catch (e) {
        if (e instanceof ApiError) {
          setError(e.statusCode === 401 ? "Wrong password" : `Login failed (HTTP ${e.statusCode})`);
        } else {
          setError(`Cannot reach ${serverLabel(api.serverUrl)}: ${e instanceof Error ? e.message : e}`);
        }
      } finally {
        setBusy(false);
      }
    },
    [api, tokenStore, refreshUsers, serverInput],
  );

  const openUser = useCallback(
    async (username: string) => {
      setBusy(true);
      setError(null);
      try {
        setSelected(await api.getUser(username));
        setScreen({ name: "detail", username });
      } catch (e) {
        setError(`Load failed: ${e instanceof Error ? e.message : e}`);
      } finally {
        setBusy(false);
      }
    },
    [api],
  );

  const adjust = useCallback(
    async (kind: "time" | "playtime", deltaSeconds: number) => {
      if (screen.name !== "detail") return;
      const username = screen.username;
      setBusy(true);
      setError(null);
      try {
        setSelected(
          kind === "time"
            ? await api.adjustTimeLeft(username, deltaSeconds)
            : await api.adjustPlaytimeLeft(username, deltaSeconds),
        );
      } catch (e) {
        setError(`Change failed: ${e instanceof Error ? e.message : e}`);
      } finally {
        setBusy(false);
      }
    },
    [api, screen],
  );

  const adjustWeeklyLimit = useCallback(
    async (kind: "time" | "playtime", weekday: number, deltaSeconds: number) => {
      if (screen.name !== "detail" || !selected) return;
      const username = screen.username;
      const limits =
        kind === "time" ? selected.limits_per_weekdays : selected.playtime_limits_per_weekdays;
      const current = limits[weekday - 1] ?? 0;
      const value = Math.min(Math.max(current + deltaSeconds, 0), 24 * 3600);
      setBusy(true);
      setError(null);
      try {
        setSelected(
          kind === "time"
            ? await api.setWeeklyLimit(username, weekday, value)
            : await api.setPlaytimeWeeklyLimit(username, weekday, value),
        );
      } catch (e) {
        setError(`Change failed: ${e instanceof Error ? e.message : e}`);
      } finally {
        setBusy(false);
      }
    },
    [api, screen, selected],
  );

  const sendMessage = useCallback(
    async (message: string, important: boolean) => {
      setBusy(true);
      setError(null);
      setNotice(null);
      try {
        const result = await api.sendMessage(message, "Timekpr Remote", important);
        if (result.sent_to.length > 0) {
          setNotice(`Sent to: ${result.sent_to.join(", ")}`);
        } else if (result.failed.length === 0) {
          setNotice("No one is currently logged in on the machine.");
        }
        if (result.failed.length > 0) {
          setError(`Delivery failed: ${result.failed.join("; ")}`);
        }
      } catch (e) {
        setError(`Send failed: ${e instanceof Error ? e.message : e}`);
      } finally {
        setBusy(false);
      }
    },
    [api],
  );

  // Local logout: clear the in-memory + persisted token and all loaded
  // user data, then return to the login screen. (The API has no
  // token-revocation endpoint yet, so this ends the local session only.)
  // The token is namespaced per server (see api.ts), so clear the one
  // belonging to the currently configured server.
  const logout = useCallback(() => {
    api.token = null;
    tokenStore.clearToken(api.serverUrl);
    setUsers([]);
    setSelected(null);
    setError(null);
    setNotice(null);
    setScreen({ name: "login" });
  }, [api, tokenStore]);

  switch (screen.name) {
    case "login":
      return (
        <LoginScreen
          theme={theme}
          onToggleTheme={toggleTheme}
          error={error}
          busy={busy}
          serverUrl={serverInput}
          onServerUrlChange={setServerInput}
          serverDisplay={serverInput.trim() ? serverInput.trim() : serverLabel(defaultBaseUrl())}
          serverPlaceholder={IS_NATIVE ? "https://server[:port]" : "empty = same origin"}
          onLogin={(password) => void login(password)}
        />
      );
    case "list":
      return (
        <UserListScreen
          theme={theme}
          onToggleTheme={toggleTheme}
          users={users}
          busy={busy}
          error={error}
          serverName={serverInput.trim() ? serverLabel(serverInput.trim()) : "Timekpr Remote"}
          onRefresh={() => void refreshUsers()}
          onUserClick={(username) => void openUser(username)}
          onSendMessage={() => {
            setError(null);
            setNotice(null);
            setScreen({ name: "message" });
          }}
          onLogout={logout}
        />
      );
    case "message":
      return (
        <MessageScreen
          theme={theme}
          onToggleTheme={toggleTheme}
          busy={busy}
          error={error}
          notice={notice}
          onBack={() => setScreen({ name: "list" })}
          onSend={(message, important) => void sendMessage(message, important)}
          onLogout={logout}
        />
      );
    case "detail":
      return (
        <UserDetailScreen
          theme={theme}
          onToggleTheme={toggleTheme}
          status={selected}
          busy={busy}
          error={error}
          onBack={() => setScreen({ name: "list" })}
          onAdjustTime={(delta) => void adjust("time", delta)}
          onAdjustPlaytime={(delta) => void adjust("playtime", delta)}
          onAdjustWeeklyLimit={(kind, weekday, delta) => void adjustWeeklyLimit(kind, weekday, delta)}
          onLogout={logout}
        />
      );
  }
}
