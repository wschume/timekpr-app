# Timekpr Remote

Remote management for [timekpr-next](https://launchpad.net/timekpr-next) on a home machine
(**wobbly**, 192.168.0.33): a REST API running as root on that machine, plus a web dashboard
and Android app built from one shared codebase to view and change users' remaining time
and playtime.

**Status: server MVP implemented and tested; client scaffolded (not yet built).**

- Milestone 1 (D-Bus spike on wobbly): **done** — contract verified, see `docs/wobbly-recon.md`.
- Milestone 2 (API MVP): **done** — `server/`, 18 pytest tests + curl smoke test pass.
  Run locally with the fake backend (see `server/README.md`).
- Milestone 3 (shared UI): **scaffolded** — `client/` Compose Multiplatform code written,
  not yet built (needs JDK + Android SDK).
- Milestones 4–5 (hardening, polish): open. Deploy artifacts ready in `deploy/`.

## Repo layout

```
├── docs/                     # everything that isn't code
│   ├── PLAN.md               #   project plan: architecture, API, stack, milestones
│   ├── design/mockup.html    #   frontend design mockup (open in a browser, light/dark)
│   └── wobbly-recon.md       #   verified timekpr-next 0.5.2 facts on wobbly (D-Bus!)
├── server/                   # FastAPI REST API (Python) — runs on wobbly as root,
│                             # serves HTTPS directly + the web build, talks to timekprd via D-Bus
├── client/                   # Compose Multiplatform Gradle project — one UI for
│   └── composeApp/           #   Android (androidMain) and Web/Kotlin-Wasm (wasmJsMain),
│       └── src/              #   shared code in commonMain
└── deploy/                   # artifacts for installing on wobbly: systemd unit,
                              # config example, setup notes
```

## Key decided facts (from `docs/PLAN.md`)

- **Server:** Python + FastAPI/uvicorn as root via systemd, TLS directly (no reverse proxy),
  port 443 → `https://wobbly/`. Integration with timekpr **via D-Bus** (`com.timekpr.server`,
  root-allowed admin interface) — no file editing.
- **Auth (MVP):** one hard-coded password in `/etc/timekpr-api/config.yaml` → signed session
  token. **User allowlist** in the same config: `lennard`, `anna`, `maja`.
- **Clients:** Kotlin Multiplatform + Compose Multiplatform (decided), dark + light theme,
  BuyMeACoffee icon in the app title bar. LAN only, single machine.
