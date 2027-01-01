/**
 * REST client for the timekpr-api server (contract: server/README.md).
 *
 * Base URL strategy:
 * - Web build: served by FastAPI itself → same origin, no CORS.
 * - Native (Capacitor) app: not served by the API server → absolute URL
 *   (default https://192.168.0.33, the server's LAN IP; the pinned
 *   certificate includes this IP in its SANs).
 * - `npm run dev`: Vite proxies /api to the local fake backend (port 8431).
 */
import { Capacitor } from "@capacitor/core";

/** Single machine, LAN only — default server URL for the native app.
 *  IP instead of hostname: phones do not resolve "wobbly" via the router's
 *  DNS consistently, the IP always works on the LAN. */
export const SERVER_URL = "https://192.168.0.33";

/** True when running inside the Capacitor native shell (Android). */
export const IS_NATIVE = Capacitor.isNativePlatform();

export interface LoginResponse {
  token: string;
  expires_in: number;
}

export interface UserSummary {
  username: string;
  display_name: string;
  logged_in: boolean;
  time_left_seconds: number | null;
  playtime_left_seconds: number | null;
  daily_limit_seconds: number | null;
}

export interface UserStatus extends UserSummary {
  playtime_enabled: boolean;
  playtime_limit_seconds: number | null;
  limits_per_weekdays: number[];
  playtime_limits_per_weekdays: number[];
  allowed_weekdays: number[];
  lockout_type: string | null;
}

export interface TimeAdjustRequest {
  delta_seconds?: number | null;
  value_seconds?: number | null;
}

export interface NotifyResponse {
  sent_to: string[];
  failed: string[];
}

export class ApiError extends Error {
  readonly statusCode: number;

  constructor(message: string, statusCode: number) {
    super(message);
    this.name = "ApiError";
    this.statusCode = statusCode;
  }
}

/**
 * Token + server persistence: localStorage (web + Capacitor WebView).
 * Tokens are namespaced per server URL, so a token issued by one server
 * is never sent to another. The chosen server URL is persisted separately
 * and restored on the next launch.
 */
export class TokenStore {
  private static readonly SERVER_KEY = "timekpr-server-url";

  private static tokenKey(server: string): string {
    return `timekpr-token:${server || "same-origin"}`;
  }

  loadServerUrl(): string | null {
    return localStorage.getItem(TokenStore.SERVER_KEY);
  }

  saveServerUrl(url: string): void {
    localStorage.setItem(TokenStore.SERVER_KEY, url);
  }

  saveToken(server: string, token: string): void {
    localStorage.setItem(TokenStore.tokenKey(server), token);
  }

  loadToken(server: string): string | null {
    return localStorage.getItem(TokenStore.tokenKey(server));
  }

  clearToken(server: string): void {
    localStorage.removeItem(TokenStore.tokenKey(server));
  }
}

/** Platform default base URL: same origin on web, absolute URL on native. */
export function defaultBaseUrl(): string {
  return IS_NATIVE ? SERVER_URL : "";
}

/**
 * Validate + normalize a user-entered server URL.
 * - Empty input means same origin on web (""), and is invalid on native
 *   (the native shell is not served by the API server).
 * - Otherwise the URL must use http(s) and have a host; trailing
 *   slashes are stripped.
 * Returns the normalized base URL, or null when invalid.
 */
export function normalizeServerUrl(raw: string, native: boolean): string | null {
  const trimmed = raw.trim();
  if (!trimmed) return native ? null : "";
  if (!/^https?:\/\//i.test(trimmed)) return null;
  const stripped = trimmed.replace(/\/+$/, "");
  try {
    if (!new URL(stripped).host) return null;
  } catch {
    return null;
  }
  return stripped;
}

/** Human-readable label for a base URL, used in login text and errors. */
export function serverLabel(baseUrl: string): string {
  if (!baseUrl) return "this server (same origin)";
  try {
    return new URL(baseUrl).host;
  } catch {
    return baseUrl;
  }
}

/**
 * Reachability check for the login screen's online indicator.
 * Any HTTP response — even 401 (auth required) — means the server is online;
 * network errors and timeouts mean it is offline.
 */
export async function checkServerOnline(baseUrl: string, timeoutMs = 5000): Promise<boolean> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    await fetch(`${baseUrl}/api/v1/status`, { signal: controller.signal });
    return true;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

export class TimekprApi {
  token: string | null = null;
  private baseUrl: string;

  constructor(baseUrl: string = defaultBaseUrl()) {
    this.baseUrl = baseUrl;
  }

  get serverUrl(): string {
    return this.baseUrl;
  }

  /**
   * Point the client at a different server. Clears the in-memory token
   * when the server changes — a token issued by one server must never
   * be sent to another.
   */
  setBaseUrl(url: string): void {
    if (url !== this.baseUrl) {
      this.baseUrl = url;
      this.token = null;
    }
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const headers = new Headers(init?.headers);
    if (this.token) headers.set("Authorization", `Bearer ${this.token}`);
    const response = await fetch(`${this.baseUrl}/api/v1${path}`, { ...init, headers });
    if (!response.ok) throw new ApiError(`HTTP ${response.status}`, response.status);
    return (await response.json()) as T;
  }

  async login(password: string): Promise<LoginResponse> {
    const res = await this.request<LoginResponse>("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    });
    this.token = res.token;
    return res;
  }

  getUsers(): Promise<UserSummary[]> {
    return this.request<UserSummary[]>("/users");
  }

  getUser(username: string): Promise<UserStatus> {
    return this.request<UserStatus>(`/users/${encodeURIComponent(username)}`);
  }

  adjustTimeLeft(
    username: string,
    deltaSeconds?: number,
    valueSeconds?: number,
  ): Promise<UserStatus> {
    return this.adjust(`/users/${encodeURIComponent(username)}/time-left`, deltaSeconds, valueSeconds);
  }

  adjustPlaytimeLeft(
    username: string,
    deltaSeconds?: number,
    valueSeconds?: number,
  ): Promise<UserStatus> {
    return this.adjust(`/users/${encodeURIComponent(username)}/playtime-left`, deltaSeconds, valueSeconds);
  }

  private adjust(url: string, deltaSeconds?: number, valueSeconds?: number): Promise<UserStatus> {
    const body: TimeAdjustRequest = {
      delta_seconds: deltaSeconds ?? null,
      value_seconds: valueSeconds ?? null,
    };
    return this.request<UserStatus>(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  }

  /** Set one weekday's screen-time limit (weekday 1 = Monday .. 7 = Sunday). */
  setWeeklyLimit(username: string, weekday: number, valueSeconds: number): Promise<UserStatus> {
    return this.setLimit(`/users/${encodeURIComponent(username)}/weekly-limits/${weekday}`, valueSeconds);
  }

  /** Set one weekday's playtime limit (weekday 1 = Monday .. 7 = Sunday). */
  setPlaytimeWeeklyLimit(username: string, weekday: number, valueSeconds: number): Promise<UserStatus> {
    return this.setLimit(
      `/users/${encodeURIComponent(username)}/playtime-weekly-limits/${weekday}`,
      valueSeconds,
    );
  }

  private setLimit(url: string, valueSeconds: number): Promise<UserStatus> {
    return this.request<UserStatus>(url, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ value_seconds: valueSeconds }),
    });
  }

  /** Pop up a message on the server machine for whoever is logged in. */
  sendMessage(message: string, title = "Timekpr Remote", important = false): Promise<NotifyResponse> {
    return this.request<NotifyResponse>("/notify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, title, important }),
    });
  }
}
