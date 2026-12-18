# timekpr-next recon on wobbly (192.168.0.33) — verified facts

Gathered via SSH (key-based, no password). Source: `docs/PLAN.md` §4.

- Ubuntu 22.04.5 LTS; timekpr-next **0.5.2-1** (deb, jammy/universe). No `timekprctl` in this version.
- Binaries: `/usr/bin/timekpra` (admin CLI), `timekprc` (client), `timekprd` (daemon).
- Daemon: `python3 /usr/lib/python3/dist-packages/timekpr/server/timekprd.py`,
  systemd `timekpr.service`, runs as root.
- sudo on wobbly requires a password (no passwordless sudo).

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
- Configured users: anna, lennard, maja, media_control, niklas (+ `USER` template).
  The API exposes only its allowlist: **lennard, anna, maja**.
- Example lennard: `LIMITS_PER_WEEKDAYS = 0;0;0;0;2700;3600;3600` (45 min Fri, 60 min Sat/Sun),
  `PLAYTIME_LIMITS_PER_WEEKDAYS = 0;0;0;0;900;900;900`, activities firefox/chromium/brave,
  `LOCKOUT_TYPE = terminate`.

## D-Bus integration (the key finding)

- System bus service `com.timekpr.server`; `/etc/dbus-1/system.d/timekpr.conf` allows **root**
  (and group `timekpr`) to call admin interfaces `com.timekpr.server.user.admin` /
  `com.timekpr.server.admin`.
- Verified in the 0.5.2 source on wobbly (`server/interface/dbus/daemon.py`,
  `client/interface/dbus/administration.py`):
  - `getUserList()`
  - `getUserConfigurationAndInformation(username, infoLvl)` — infoLvl semantics still to confirm
  - `setTimeLeft(username, operation, timeLeft)` — operation `"+"` / `"-"` / `"="` (or empty),
    seconds; the daemon validates and **immediately adjusts the user's session**
    (`adjustTimeSpentFromControl`) — no reload needed
  - `setPlayTimeLeft(username, operation, timeLeft)` — same semantics for playtime
  - Post-MVP: `setTimeLimitForDays`, `setPlayTimeLimitsForDays`, `setAllowedDays`,
    `setAllowedHours`, `setLockoutType`, ...
- Consequence: the API talks **D-Bus as root**, not files. Delta → `"+"`/`"-"`, absolute → `"="`.
  Fallback: `timekpra` CLI wraps the same calls.
- Python options: `dbus-next` (pure Python) or `dbus-python` (`python3-dbus` in Ubuntu repos).
