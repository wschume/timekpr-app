# Timekpr Remote Manager — Project Plan

> Repo layout and status: see `../README.md`. Verified timekpr facts: `wobbly-recon.md`.
> Frontend design mockup: `design/mockup.html`.

Remote management for [timekpr-next](https://launchpad.net/timekpr-next) (parental time controls on Linux):
a small **REST API running as root on the managed machine** ("wobbly", 192.168.0.33), plus a
**web dashboard and Android app built from the same codebase** to view and change users'
remaining time and playtime.

**Verified environment (recon done directly on wobbly):** Ubuntu 22.04.5 LTS,
**timekpr-next 0.5.2-1**, daemon `timekprd` (Python, systemd `timekpr.service`, runs as root).
Crucially, this version exposes a **D-Bus admin interface that root may call** — the API will
integrate through D-Bus instead of editing timekpr's files (see §4).

---

## 1. Goals & Scope

**MVP (first release):**
- List the users configured in the API's allowlist (demo-user-1, demo-user-2, demo-user-3 on wobbly).
- Show current status per user: time left today, configured limits, allowed time intervals,
  playtime left.
- Change "time left" and "playtime left" for a user (add/subtract minutes, or set an absolute value).
- Password protection for both the web dashboard and the Android app (hard-coded password is
  acceptable for the MVP).

**Later (out of MVP scope, but kept in mind for the API design):**
- Edit daily/weekly limits and allowed time intervals (D-Bus methods for this already exist, §4).
- Block/unblock a user immediately.
- Audit log of all changes.
- Proper per-device tokens / user management instead of a single hard-coded password.

---

## 2. Architecture

```
┌──────────────────────┐        HTTPS          ┌─────────────────────────────────────────┐
│  Android app         │ ────────────────────► │  wobbly (192.168.0.33)                  │
│  (Capacitor,         │                       │                                         │
│   shared TS UI)      │                       │                                         │
└──────────────────────┘                       │  ┌───────────────────────────────────┐  │
                                               │  │ timekpr-api (FastAPI + uvicorn)   │  │
┌──────────────────────┐        HTTPS          │  │ systemd service, runs as root     │  │
│  Web browser         │ ────────────────────► │  │ - serves HTTPS directly (no       │  │
│  (same shared UI,    │                       │  │   reverse proxy)                  │  │
│  React SPA)          │                       │  │ - serves the web build as static  │  │
└──────────────────────┘                       │  │   files at /                      │  │
                                               │  │ - REST API at /api/v1             │  │
                                               │  └──────────────┬────────────────────┘  │
                                               │                 │ D-Bus system bus      │
                                               │  ┌──────────────▼────────────────────┐  │
                                               │  │ timekprd (timekpr-next 0.5.2)     │  │
                                               │  │ com.timekpr.server (root-allowed) │  │
                                               │  │ owns /var/lib/timekpr + sessions  │  │
                                               │  └───────────────────────────────────┘  │
                                               └─────────────────────────────────────────┘
```

Key decisions:
- **No reverse proxy.** uvicorn terminates TLS itself and listens on the LAN interface
  (port **443**, so URLs are simply `https://wobbly/`). The root service is therefore directly
  reachable from the network — hardening and validation matter more (see §8).
- **Integration via D-Bus, not file editing** (§4): the daemon owns timekpr's state, validates
  changes and notifies logged-in sessions immediately — no locking or reload problems.
- **One codebase for web + Android** (§3): the same TypeScript/React UI runs in the browser
  and (packaged with Capacitor) on Android; FastAPI serves the web build as static files,
  so there is still only **one service and one port** to deploy on wobbly.
- **timekpr's own files remain the single source of truth** — no separate database in the MVP.

---

## 3. Tech Stack

| Component | Choice | Rationale | Alternatives considered |
|---|---|---|---|
| REST API + web host | **Python + FastAPI** (uvicorn), TLS built in | timekpr-next itself is Python; automatic OpenAPI docs; uvicorn can serve HTTPS directly (`--ssl-certfile/--ssl-keyfile`) so no proxy is needed | Flask (less modern), Go (single binary but more work) |
| timekpr integration | **D-Bus system bus** (`com.timekpr.server`, admin interface root-allowed) via **dbus-next** (pure Python) or **dbus-python** (`python3-dbus`, in Ubuntu repos) | Verified on wobbly: daemon exposes `getUserList`, `getUserConfigurationAndInformation`, `setTimeLeft`, `setPlayTimeLeft` — exactly the MVP operations, with validation and instant session notification built in | Direct file editing of `/var/lib/timekpr` (rejected: daemon caches state, locking/reload issues); `timekpra` CLI as fallback (wraps the same D-Bus calls) |
| API service | **systemd unit** running as `root` | Required for the D-Bus admin interface (root policy) | — |
| TLS | **Self-signed certificate** used directly by uvicorn, SANs: `wobbly`, `wobbly.local`, `192.168.0.33` | No proxy needed; works on a home LAN without public DNS | mkcert (nicer local CA, clients trust it once); plain HTTP (rejected: password would travel in cleartext) |
| Shared UI (web + Android) | **TypeScript: React (Vite) + Capacitor** (decided 2026-12-18, replacing Compose Multiplatform): React SPA built to `dist/` and served by FastAPI; the same build packaged as an Android app via Capacitor; shared screens, state and API client (`fetch`) in one codebase | One codebase, one design — the web dashboard and the Android app are the same app; FastAPI just serves the web build output; huge ecosystem, no JVM toolchain needed for web dev | Compose Multiplatform (previous choice; scaffold preserved on branch `compose-client-wip`), Flutter, separate native apps |
| Android app | Same shared module, packaged as a normal Android app (Material 3) | — | — |
| Auth (MVP) | **One hard-coded password** (server config file). `POST /auth/login` checks it and returns a **signed session token** (e.g. itsdangerous/JWT, ~30 day expiry); clients store the token and send it as `Bearer` | Simple login screen in the shared UI; the password itself is never stored on clients and not sent after login | Token = password directly (rejected: password would be sent with every request) |
| Data storage | **timekpr's own files** via the daemon (source of truth); optional **SQLite** for an audit log later | Avoids sync problems between our app and timekpr | Own database as source of truth (rejected: would fight timekpr) |

> **Note (superseded 2026-12-18):** the Compose Multiplatform decision was replaced by
> TypeScript (React + Capacitor) before any client build happened — see the stack table
> above. The old scaffold is preserved on the `compose-client-wip` branch.

---

## 4. timekpr Integration — Verified on wobbly

### Environment (recon completed via SSH)

- **Ubuntu 22.04.5 LTS, timekpr-next 0.5.2-1** (deb from jammy/universe). No `timekprctl`
  in this version; binaries are `timekpra` (admin CLI), `timekprc` (client), `timekprd` (daemon).
- Daemon: `python3 .../timekpr/server/timekprd.py`, systemd service `timekpr.service`, **runs as root**.
- Configured users in timekpr: **demo-user-2, demo-user-1, demo-user-3, demo-service-1, demo-user-4** (+ a `USER`
  template). The API does **not** expose all of them: it only serves the users listed in its
  own config file allowlist (see §5) — on wobbly these are **demo-user-1, demo-user-2 and demo-user-3**.

### Storage layout (for understanding; the API will not edit these files)

- `/var/lib/timekpr/config/timekpr.<user>.conf` — INI, sections `[<user>]` and
  `[<user>.PLAYTIME]`: `ALLOWED_HOURS_1..7`, `ALLOWED_WEEKDAYS`, `LIMITS_PER_WEEKDAYS`
  (seconds per weekday), `LIMIT_PER_WEEK`, `LIMIT_PER_MONTH`, `LOCKOUT_TYPE`,
  `PLAYTIME_ENABLED`, `PLAYTIME_LIMITS_PER_WEEKDAYS`, `PLAYTIME_ACTIVITY_NNN` (process masks).
- `/var/lib/timekpr/work/<user>.time` — INI with `TIME_SPENT_DAY/WEEK/MONTH/BALANCE`,
  `LAST_CHECKED`, and `[<user>.PLAYTIME]` with `PLAYTIME_SPENT_DAY/BALANCE`.
- **Time left is not stored — it is computed as limit − spent.**
- Example (demo-user-1): daily limits `0;0;0;0;2700;3600;3600` (45 min Fri, 60 min Sat/Sun),
  playtime `0;0;0;0;900;900;900` (15 min Fri–Sun) for processes firefox/chromium/brave,
  `LOCKOUT_TYPE = terminate`.

### Integration path: D-Bus (primary)

The daemon owns the system-bus name **`com.timekpr.server`**. Its D-Bus policy
(`/etc/dbus-1/system.d/timekpr.conf`) explicitly **allows root** (and group `timekpr`) to call
the admin interfaces `com.timekpr.server.user.admin` and `com.timekpr.server.admin`.
Methods verified in the 0.5.2 source on wobbly:

| D-Bus method | Use in our API |
|---|---|
| `getUserList()` | `GET /users` |
| `getUserConfigurationAndInformation(username, infoLvl)` | `GET /users/{username}` (exact `infoLvl` semantics to confirm in the milestone-1 spike) |
| `setTimeLeft(username, operation, timeLeft)` | `POST /users/{username}/time-left` — operation `"+"` / `"-"` / `"="` (seconds) maps exactly to our delta/absolute semantics |
| `setPlayTimeLeft(username, operation, timeLeft)` | `POST /users/{username}/playtime-left` — same semantics for playtime |
| `setTimeLimitForDays`, `setPlayTimeLimitsForDays`, `setAllowedDays`, `setAllowedHours`, `setLockoutType`, … | Post-MVP limit editing |

`setTimeLeft`/`setPlayTimeLeft` are ideal for us: the daemon **validates the user and values,
adjusts its internal accounting, and immediately notifies the affected logged-in session**
(`adjustTimeSpentFromControl`) — no config reload, no file locking, no race with the daemon.

Consequences for the implementation:
- The API service (running as root) calls these methods over the **system bus** using
  `dbus-next` or `dbus-python`; no direct file writes at all.
- Our delta/absolute API semantics map 1:1 onto the D-Bus `"+"`/`"-"`/`"="` operations.
- Fallback if a D-Bus call misbehaves: the `timekpra` CLI wraps the same calls.
- **Playtime model confirmed:** playtime is a per-user sub-configuration
  (`[<user>.PLAYTIME]`) with its own per-weekday limits and spent counters, tied to monitored
  processes — our "playtime left" maps to `PLAYTIME_LIMITS_PER_WEEKDAYS[today] − PLAYTIME_SPENT_DAY`,
  and `setPlayTimeLeft` adjusts it directly.

---

## 5. REST API Design

Base URL: `https://wobbly/api/v1` (equivalently `https://192.168.0.33/api/v1`).
All endpoints except `/auth/login` require `Authorization: Bearer <session-token>`.
All times are exchanged as **integer seconds**; the clients format them.

### Server configuration

The API has its own root-only config file `/etc/timekpr-api/config.yaml`:

```yaml
password: "..."          # MVP: hard-coded login password (storing a hash is recommended)
users:                   # allowlist: the ONLY users the API lists and may modify
  - demo-user-1
  - demo-user-2
  - demo-user-3
```

The `users` list is an **allowlist**: timekpr may know more users (on wobbly also
`demo-service-1` and `demo-user-4`), but the API only lists and accepts the configured ones —
any other username gets `404` on every endpoint. This keeps the API's surface explicitly
defined in one place, independent of what timekpr has configured.

### Authentication (MVP: single hard-coded password)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/login` | Body: `{"password": "..."}`. If it matches the configured password, returns `{"token": "<signed session token>", "expires_in": 2592000}`. Wrong password → `401`. Rate-limited (see §8). |
| `POST` | `/auth/logout` | Client-side token discard; server may keep a denylist later. Optional in MVP. |

The password lives in a server-side config file (e.g. `/etc/timekpr-api/config.yaml`), readable
only by root. For the MVP a plaintext entry is acceptable; storing a hash (e.g. bcrypt) is a
small step up and recommended even then. Post-MVP this is replaced by per-device tokens (§11).

### Status & users

| Method | Endpoint | Description | D-Bus call |
|---|---|---|---|
| `GET` | `/status` | Server name (`wobbly`), timekpr version (0.5.2-1), API version. Health check. | — |
| `GET` | `/users` | List of the **configured** users (allowlist, §Server configuration) with a summary (name, time left today, limit). | `getUserList` + per-user info |
| `GET` | `/users/{username}` | Full status: time left, playtime left, configured daily/weekly limits, allowed intervals, currently logged in / blocked state. | `getUserConfigurationAndInformation` |

### Modifying time (MVP core)

| Method | Endpoint | Description | D-Bus call |
|---|---|---|---|
| `POST` | `/users/{username}/time-left` | Body: `{"delta_seconds": 900}` (add/remove) **or** `{"value_seconds": 3600}` (set absolute). Returns the new status. | `setTimeLeft` with `"+"`/`"-"`/`"="` |
| `POST` | `/users/{username}/playtime-left` | Same semantics as above, for playtime. | `setPlayTimeLeft` |
| `POST` | `/users/{username}/block` / `/unblock` | (Post-MVP) Immediately block or release a user. | `setLockoutType` / session methods |

### Example responses

```jsonc
// GET /users/demo-user-1
{
  "username": "demo-user-1",
  "display_name": "demo-user-1",
  "time_left_seconds": 5400,          // remaining today (limit − spent)
  "playtime_left_seconds": 900,
  "daily_limit_seconds": 7200,
  "intervals": [ {"day": "mon-fri", "start": "10:00", "end": "20:00"} ],
  "logged_in": true,
  "blocked": false
}
```

```jsonc
// POST /users/demo-user-1/time-left  {"delta_seconds": 1800}
{ "username": "demo-user-1", "time_left_seconds": 7200, "changed_by": "session", "timestamp": "..." }
```

Design notes:
- **Allowlist enforcement:** every endpoint checks the username against the `users` list in
  `/etc/timekpr-api/config.yaml`; non-listed users (e.g. `demo-user-4`, `demo-service-1` on wobbly)
  get `404`, even though timekpr knows them.
- **Delta vs. absolute:** support both — "+15 min" buttons map to deltas (`"+"`/`"-"`),
  a text field to an absolute value (`"="`). Deltas are safer against stale displays
  (two screens editing at once).
- Every mutation returns the **full new user status** (re-read via D-Bus after the change),
  so clients can refresh without a second request.
- Errors use standard codes: `401` missing/expired token, `404` unknown user, `409` conflict
  (daemon rejected the change), `422` invalid value, `503` timekpr integration failure
  (with the daemon's detail message).
- OpenAPI (FastAPI auto-generates `/docs`) serves as the contract for the shared client.
- The web build is served at `/` by the same uvicorn process; `/api/v1/*` is the API →
  **same origin, no CORS**.

---

## 6. Web Dashboard & Android App — One Shared UI

Both clients are built from the **same TypeScript/React codebase** (§3). The web build is
served by FastAPI at `https://wobbly/`; the Android app is the same UI packaged with Capacitor.
There is exactly **one design and one set of screens**, maintained in one place.

**Design mockup:** [`design/mockup.html`](design/mockup.html) — open in a browser; shows all
three screens in a phone frame with a **light/dark theme toggle** (follows system setting,
persisted) and the color palette. Decisions recorded there:
- **Dark and light theme** (Material 3 color schemes, tokens listed in the mockup's palette
  section); status colors: green > 1 h, yellow 15–60 min, red < 15 min.
- **BuyMeACoffee icon in the app title bar** on every screen (yellow cup button, links to the
  BMC page — replace the placeholder URL `buymeacoffee.com/yourname` with the real one).

```
Login (shared)             Main list                  User detail
┌─────────────────┐       ┌─────────────────┐       ┌─────────────────┐
│ Timekpr Remote  │       │ wobbly       ⚙  │       │ ← demo-user-1       │
│                 │       │                 │       │                 │
│ Password:       │       │ ┌─────────────┐ │       │ Time left today │
│ [____________]  │ ───►  │ │ demo-user-1 1h30│ │ ───►  │   1 h 30 min   │
│                 │       │ │ ▓▓▓▓▓░░░░░ │ │       │  ▓▓▓▓▓░░░░░    │
│ [ Log in ]      │       │ └─────────────┘ │       │                 │
│                 │       │ ┌─────────────┐ │       │ Playtime left   │
│ https://wobbly  │       │ │ demo-user-3    2h  │ │       │   15 min       │
└─────────────────┘       │ │ ▓▓▓▓▓▓░░░░ │ │       │  ▓▓▓░░░░░░░    │
                          │ └─────────────┘ │       │                 │
                          │                 │       │ [−15] [+15]     │
                          │  [refresh]      │       │ [−30] [+30]     │
                          └─────────────────┘       │ [ custom ... ]  │
                                                    │                 │
                                                    │ Status: logged  │
                                                    │ in, not blocked │
                                                    └─────────────────┘
```

- **Login screen (both platforms):** the server URL is a fixed constant (`https://wobbly`)
  — single machine, no server picker needed; password field; on success the session token is
  stored (Android: DataStore/Keystore; web: localStorage) and the app goes straight to the
  user list on subsequent starts.
- **Main list:** one card per user, color-coded (green > 1 h, yellow < 1 h, red < 15 min),
  pull-to-refresh, tap → detail.
- **User detail:** big readable remaining times, quick-add buttons (the primary use case:
  "you get 15 more minutes"), custom amount dialog, confirmation snackbar with the new value.
- **Guards:** confirmation dialog for *subtracting* time; never show optimistic values — always
  the server-confirmed state.
- **Later:** Android home-screen widget, notifications when time is about to run out.

---

## 7. Certificates & Client Trust (no reverse proxy)

Since uvicorn terminates TLS itself with a self-signed certificate, each client must trust it
once:

- **Certificate:** generate a self-signed cert (or a small local CA via `mkcert`) with SANs
  `DNS:wobbly`, `DNS:wobbly.local`, `IP:192.168.0.33`, so both `https://wobbly/` and
  `https://192.168.0.33/` work. `wobbly` should resolve via the router's DNS or
  `/etc/hosts` on the clients.
- **Browser:** either click through the one-time warning, or install the mkcert CA —
  then no warning appears.
- **Android:** install the CA/cert as a *user* certificate (Settings → Security) and ship a
  `networkSecurityConfig` that trusts user-added CAs; alternatively, for the MVP only, an
  in-app "trust this server certificate" toggle (clearly labeled as insecure).
- **TLS settings:** TLS 1.2+, no plain HTTP listener at all — the password must never travel
  unencrypted, even on the LAN.

---

## 8. Security Considerations

- The API runs as **root and is directly reachable from the LAN** (no proxy in front) →
  attack surface must be minimal:
  - strict input validation on every endpoint (username must exist in timekpr, values within
    sane bounds, e.g. 0–24 h per day);
  - **rate-limit `/auth/login`** (e.g. 5 failures per minute per IP, in-memory is fine for MVP);
  - session tokens are signed, have an expiry, and the signing secret is generated on first
    start and stored root-only;
  - bind to the LAN interface only if the machine has multiple interfaces; consider a host
    firewall (ufw/nftables) allowing 443 only from the LAN subnet;
  - systemd hardening where compatible with root/D-Bus access (`NoNewPrivileges`,
    `PrivateTmp`, restrict file access as far as possible);
  - audit log (even a simple file) of every change: which session, what user, old/new value.
- **MVP password caveat:** a single hard-coded password means every family member shares one
  credential and it cannot be revoked individually — acceptable on a trusted home LAN, replace
  with per-device tokens later (§11).
- **LAN only:** no access from outside the home network is needed (decided). The service
  should be reachable from the LAN subnet only (host firewall), and no port forwarding or
  VPN setup is required.

---

## 9. Deployment on wobbly

1. timekpr-next 0.5.2-1 is already installed and running (verified) — nothing to do here.
2. Install Python + FastAPI app under `/opt/timekpr-api/` (venv), plus `dbus-next`
   (or system `python3-dbus`).
3. Generate the TLS certificate (§7) into `/etc/timekpr-api/` (root-only readable).
4. Write `/etc/timekpr-api/config.yaml` with the (hard-coded) password and the user allowlist
   (`demo-user-1`, `demo-user-2`, `demo-user-3`).
5. systemd unit `timekpr-api.service` (User=root, Restart=always) starting uvicorn with
   `--host 0.0.0.0 --port 443 --ssl-certfile ... --ssl-keyfile ...`.
6. Ensure `wobbly` resolves on clients (router DNS or `/etc/hosts` → 192.168.0.33); optionally
   open 443 in the host firewall for the LAN subnet only.
7. Build the shared UI's web target and have FastAPI serve its output at `/`.
8. Log in once from the browser and from the Android app with the password.

---

## 10. Milestones

| # | Milestone | Deliverable | Status |
|---|---|---|---|
| 1 | **D-Bus spike** (recon already done, §4) | Root Python script on wobbly calling `getUserList` / `getUserInformation`; confirm `infoLvl` semantics; round-trip `setTimeLeft` on a test user and observe the session notification. | **Done** (read-only parts; contract in `wobbly-recon.md`). `setTimeLeft` round-trip still pending — needs root on wobbly. |
| 2 | **API MVP** | FastAPI service with password login, `GET /users`, `GET /users/{u}`, time-left/playtime-left mutation via D-Bus; systemd unit with direct TLS; tested with curl. | **Done and live-verified on wobbly** (2026-12-18): login, `/status`, `/users`, user details, allowlist 404 all return real timekprd data. One bug found & fixed live (dbus-next `bus_type` kwarg, commit `62cd279`). Write endpoints (`setTimeLeft` round-trip) not yet exercised — needs your go-ahead for a test mutation. |
| 3 | **Shared UI MVP** | Login screen, user list, user detail with quick actions — running as web build served by FastAPI *and* as Android app from the same code. | **Done** (2026-12-19): TypeScript client (Vite + React + Capacitor). Web build deployed on wobbly at `https://wobbly/` (login/list/detail/adjust verified against live timekprd). Android debug APK built and verified on a Pixel 8 emulator (API 37.2, KVM): login, session restore, user list, detail view, and ±15/±30 min writes all work with live data. Emulator-driven fixes: wobbly cert pinned in-app (`res/raw/wobbly_cert.der`), CORS allowlist for the Capacitor origin (`https://localhost`), Android 15 edge-to-edge safe-area insets (back button was untappable under the status bar). |
| 4 | **Hardening** | Login rate-limiting, validation, audit log, systemd/firewall hardening (LAN subnet only), cert trust documented for browser + Android. | Partially done (rate limiting, validation, systemd unit, setup docs); audit log open. |
| 5 | **Polish** | Android widget, notifications, signed release build. | Open. |

---

## 11. Open Questions

1. ~~Exact timekpr-next version and storage/reload semantics~~ — **answered** (§4): 0.5.2-1,
   D-Bus admin interface, no reload needed.
2. ~~How "playtime" maps to timekpr~~ — **answered** (§4): per-user `[<user>.PLAYTIME]`
   limits/spent, adjustable via `setPlayTimeLeft`.
3. ~~Which users should the API expose~~ — **answered**: allowlist in the API's own config
   file; on wobbly `demo-user-1`, `demo-user-2`, `demo-user-3` (§5).
4. `infoLvl` semantics of `getUserConfigurationAndInformation` — confirm in the milestone-1 spike.
5. Certificate trust on Android: user-installed CA (recommended) vs. in-app trust toggle for
   the MVP.
6. ~~Compose Multiplatform vs. Flutter~~ — **answered**: Compose Multiplatform (§3).
   **Superseded 2026-12-18**: client stack changed to TypeScript (React + Capacitor), see §3.
7. ~~Access away from home~~ — **answered**: not needed, LAN only (§8).
8. ~~Multi-machine support~~ — **answered**: not needed, single machine `wobbly`.
9. Post-MVP auth: replace the hard-coded password with per-device tokens (pairing flow) —
   keep the login endpoint shape stable so clients don't need redesign.
