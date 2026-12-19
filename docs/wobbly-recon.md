# timekpr-next recon on wobbly (192.168.0.33) — verified facts

Gathered via SSH (key-based, no password) + read-only D-Bus introspection.
Source: `docs/PLAN.md` §4. Spike completed during milestone 1.

- Ubuntu 22.04.5 LTS; timekpr-next **0.5.2-1** (deb, jammy/universe). No `timekprctl` in this version.
- Binaries: `/usr/bin/timekpra` (admin CLI), `timekprc` (client), `timekprd` (daemon).
- Daemon: `python3 /usr/lib/python3/dist-packages/timekpr/server/timekprd.py`,
  systemd `timekpr.service`, runs as root.
- sudo on wobbly requires a password (no passwordless sudo); user `demo-user-4` is **not**
  in the `timekpr` group → admin D-Bus calls are denied for the SSH user
  (verified: `org.freedesktop.DBus.Error.AccessDenied`). **The API service must run as root.**

## Storage

- Config: `/var/lib/timekpr/config/timekpr.<user>.conf` — INI, sections `[<user>]` and
  `[<user>.PLAYTIME]`. Keys: `ALLOWED_HOURS_1..7`, `ALLOWED_WEEKDAYS`,
  `LIMITS_PER_WEEKDAYS` (seconds per weekday), `LIMIT_PER_WEEK`, `LIMIT_PER_MONTH`,
  `TRACK_INACTIVE`, `LOCKOUT_TYPE`, `PLAYTIME_ENABLED`, `PLAYTIME_LIMITS_PER_WEEKDAYS`,
  `PLAYTIME_ACTIVITY_NNN = processmask[desc]`.
- State: `/var/lib/timekpr/work/<user>.time` — INI, `TIME_SPENT_BALANCE/DAY/WEEK/MONTH`,
  `LAST_CHECKED`; `[<user>.PLAYTIME]`: `PLAYTIME_SPENT_BALANCE/DAY`.
- **Time left is NOT stored; computed as limit − spent.**
- Files are world-readable (rw-r--r--), owned by root.
- Configured users: demo-user-2, demo-user-1, demo-user-3, demo-service-1, demo-user-4 (+ `USER` template).
  The API exposes only its allowlist: **demo-user-1, demo-user-2, demo-user-3**.
- Example demo-user-1: `LIMITS_PER_WEEKDAYS = 0;0;0;0;2700;3600;3600` (45 min Fri, 60 min Sat/Sun),
  `PLAYTIME_LIMITS_PER_WEEKDAYS = 0;0;0;0;900;900;900`, activities firefox/chromium/brave,
  `LOCKOUT_TYPE = terminate`.

## D-Bus contract (verified by introspection + source reading, milestone 1)

Service `com.timekpr.server`, object path **`/com/timekpr/server`**, admin interface
**`com.timekpr.server.user.admin`** (root / group `timekpr` only, per
`/etc/dbus-1/system.d/timekpr.conf`).

| Method | Signature | Notes |
|---|---|---|
| `getUserList` | `() -> (i result, s message, aas users)` | `users` = `[[username, full_name], ...]` from **saved config files** — all configured users, online or offline (excludes `USER` template) |
| `getUserInformation` | `(s username, s infoLvl) -> (i, s, a{sv} info)` | infoLvl: `"F"` full, `"S"` saved, `"R"` realtime. Works for **offline** users (saved state; dates are adjusted). Realtime keys only present when online |
| `setTimeLeft` | `(s username, s op, i seconds) -> (i, s)` | op `"+"` / `"-"` / `"="`. Operates on **saved** state (no online requirement); if online, the session is adjusted **immediately** (`adjustTimeSpentFromControl`) |
| `setPlayTimeLeft` | `(s username, s op, i seconds) -> (i, s)` | same semantics for playtime |
| `setTimeLimitForDays`, `setPlayTimeLimitsForDays`, `setAllowedDays`, `setAllowedHours`, `setLockoutType`, ... | | post-MVP limit editing |

### `getUserInformation` result dict keys (infoLvl `"F"`)

- Config: `ALLOWED_HOURS_1..7`, `ALLOWED_WEEKDAYS` (list of day numbers), 
  `LIMITS_PER_WEEKDAYS` (list of 7 ints, seconds, index 0 = Monday), `LIMIT_PER_WEEK`,
  `LIMIT_PER_MONTH`, `TRACK_INACTIVE`, `HIDE_TRAY_ICON`, `LOCKOUT_TYPE`,
  `PLAYTIME_ENABLED`, `PLAYTIME_LIMIT_OVERRIDE_ENABLED`,
  `PLAYTIME_UNACCOUNTED_INTERVALS_ENABLED`, `PLAYTIME_ALLOWED_WEEKDAYS`,
  `PLAYTIME_LIMITS_PER_WEEKDAYS`, `PLAYTIME_ACTIVITIES`
- Saved state (always): `TIME_SPENT_BALANCE`, `TIME_SPENT_DAY`, `TIME_SPENT_WEEK`,
  `TIME_SPENT_MONTH`, **`TIME_LEFT_DAY`**, **`PLAYTIME_LEFT_DAY`**, `PLAYTIME_SPENT_DAY`
- Realtime (only if user has an active session — presence of these keys = "logged in"):
  **`ACTUAL_TIME_LEFT_DAY`**, `ACTUAL_TIME_LEFT_CONTINUOUS`, `ACTUAL_TIME_SPENT_DAY`,
  `ACTUAL_TIME_SPENT_BALANCE`, `ACTUAL_TIME_SPENT_SESSION`, `ACTUAL_TIME_INACTIVE_SESSION`,
  **`ACTUAL_PLAYTIME_LEFT_DAY`**, `ACTUAL_ACTIVE_PLAYTIME_ACTIVITY_COUNT`

### Important behavioral notes

- The daemon's *realtime* user list is built from **logged-in graphical sessions**
  (x11/wayland), not from config files. `requestTimeLeft` on the open
  `com.timekpr.server.user.limits` interface therefore returns
  `User "x" is not found` for offline users — **do not use that interface**; the admin
  `getUserInformation` covers offline users via saved state.
- `setTimeLeft` technically adjusts the *time spent balance* (operations are reversed
  internally); `"+"` grants more time. Values are clamped by the daemon
  (±`TK_LIMIT_PER_DAY`). Always re-read state after a change.
- Daemon config: poll time 3 s, save time 30 s (`/etc/timekpr/timekpr.conf`).

### Python D-Bus options

- `dbus-next` (pure Python, asyncio) — chosen for the implementation.
- `dbus-python` (`python3-dbus` in Ubuntu repos) — alternative.
- Fallback if needed: `timekpra` CLI wraps the same D-Bus calls.
