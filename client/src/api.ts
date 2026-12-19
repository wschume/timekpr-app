/**
 * REST client for the timekpr-api server (contract: server/README.md).
 *
 * Base URL strategy:
 * - Web build: served by FastAPI itself at https://wobbly/ → same origin, no CORS.
 * - Native (Capacitor) app: not served by the API server → absolute https://wobbly.
 * - `npm run dev`: Vite proxies /api to the local fake backend (port 8431).
 */
import { Capacitor } from "@capacitor/core";

/** Single machine, LAN only — fixed server URL for the native app. */
export const SERVER_URL = "https://wobbly";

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

export class ApiError extends Error {
  readonly statusCode: number;

  constructor(message: string, statusCode: number) {
    super(message);
    this.name = "ApiError";
    this.statusCode = statusCode;
  }
}

/** Token persistence: localStorage (web + Capacitor WebView). */
export class TokenStore {
  private static readonly KEY = "timekpr-token";

  save(token: string): void {
    localStorage.setItem(TokenStore.KEY, token);
  }

  load(): string | null {
    return localStorage.getItem(TokenStore.KEY);
  }

  clear(): void {
    localStorage.removeItem(TokenStore.KEY);
  }
}

function defaultBaseUrl(): string {
  return Capacitor.isNativePlatform() ? SERVER_URL : "";
}

export class TimekprApi {
  token: string | null = null;
  private readonly baseUrl: string;

  constructor(baseUrl: string = defaultBaseUrl()) {
    this.baseUrl = baseUrl;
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
}
