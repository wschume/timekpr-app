# Timekpr Remote

Remote management for [timekpr-next](https://launchpad.net/timekpr-next) on a home machine
(**wobbly**, 192.168.0.33): a REST API running as root on that machine, plus a web dashboard
and Android app built from one shared codebase to view and change users' remaining time
and playtime.

**Status: server MVP live on wobbly; shared UI done — web dashboard deployed at `https://wobbly/`, Android app working on a Pixel 8 emulator with live timekpr data.**

- Milestone 1 (D-Bus spike on wobbly): **done** — contract verified, see `docs/wobbly-recon.md`.
- Milestone 2 (API MVP): **done** — `server/`, 18 pytest tests + curl smoke test pass.
  Run locally with the fake backend (see `server/README.md`).
- Milestone 3 (shared UI): **done** (2026-12-19) — `client/` is Vite + React + TypeScript
  with Capacitor for Android (replaces the Compose Multiplatform scaffold, preserved on
  the `compose-client-wip` branch). Web build deployed on wobbly (`/opt/timekpr-api/web`);
  Android app (debug APK) verified on a Pixel 8 emulator: login, user list, user detail,
  and ±15/±30 min adjustments all work against live timekprd data. Fixes found via the
  emulator: cert pinning for wobbly's self-signed cert, CORS for the Capacitor origin,
  Android 15 edge-to-edge safe areas.
- Milestones 4–5 (hardening, polish): open. Deploy artifacts ready in `deploy/`.

## Repo layout

```
├── docs/                     # everything that isn't code
│   ├── PLAN.md               #   project plan: architecture, API, stack, milestones
│   ├── design/mockup.html    #   frontend design mockup (open in a browser, light/dark)
│   └── wobbly-recon.md       #   verified timekpr-next 0.5.2 facts on wobbly (D-Bus!)
├── server/                   # FastAPI REST API (Python) — runs on wobbly as root,
│                             # serves HTTPS directly + the web build, talks to timekprd via D-Bus
├── client/                   # Vite + React + TypeScript — one UI for web + Android
│   ├── src/                  #   screens, API client, theme (see client/README.md)
│   ├── android/              #   Capacitor Android project (generated)
│   └── dist/                 #   web build output, served by FastAPI
└── deploy/                   # artifacts for installing on wobbly: systemd unit,
                              # config example, setup notes
```

## Key decided facts (from `docs/PLAN.md`)

- **Server:** Python + FastAPI/uvicorn as root via systemd, TLS directly (no reverse proxy),
  port 443 → `https://wobbly/`. Integration with timekpr **via D-Bus** (`com.timekpr.server`,
  root-allowed admin interface) — no file editing.
- **Auth (MVP):** one hard-coded password in `/etc/timekpr-api/config.yaml` → signed session
  token. **User allowlist** in the same config: `demo-user-1`, `demo-user-2`, `demo-user-3`.
- **Clients:** TypeScript — React web app (Vite) + Capacitor Android app from one
  codebase (decided 2026-12-18, replacing Compose Multiplatform; the FastAPI server
  and its API contract are unchanged), dark + light theme, BuyMeACoffee icon in the
  app title bar. LAN only, single machine.
