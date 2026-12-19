/**
 * App state machine — simple useState holder, no navigation library,
 * three screens (mirrors the old Compose App.kt).
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, TimekprApi, TokenStore, type UserStatus, type UserSummary } from "./api";
import { LoginScreen, UserDetailScreen, UserListScreen } from "./screens";
import { applyTheme, initialTheme, type Theme } from "./theme";

type Screen =
  | { name: "login" }
  | { name: "list" }
  | { name: "detail"; username: string };

export default function App() {
  const [theme, setTheme] = useState<Theme>(initialTheme);
  const [screen, setScreen] = useState<Screen>({ name: "login" });
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [selected, setSelected] = useState<UserStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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

  // Restore a stored session token on start.
  useEffect(() => {
    const token = tokenStore.load();
    if (!token) return;
    api.token = token;
    void refreshUsers().then((ok) => {
      if (ok) setScreen({ name: "list" });
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = useCallback(
    async (password: string) => {
      setBusy(true);
      setError(null);
      try {
        await api.login(password);
        tokenStore.save(api.token!);
        if (await refreshUsers()) setScreen({ name: "list" });
      } catch (e) {
        if (e instanceof ApiError) {
          setError(e.statusCode === 401 ? "Wrong password" : `Login failed (HTTP ${e.statusCode})`);
        } else {
          setError(`Cannot reach wobbly: ${e instanceof Error ? e.message : e}`);
        }
      } finally {
        setBusy(false);
      }
    },
    [api, tokenStore, refreshUsers],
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

  // Local logout: clear the in-memory + persisted token and all loaded
  // user data, then return to the login screen. (The API has no
  // token-revocation endpoint yet, so this ends the local session only.)
  const logout = useCallback(() => {
    api.token = null;
    tokenStore.clear();
    setUsers([]);
    setSelected(null);
    setError(null);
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
          onRefresh={() => void refreshUsers()}
          onUserClick={(username) => void openUser(username)}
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
          onLogout={logout}
        />
      );
  }
}
