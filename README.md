# Timekpr Remote

Remote management for [timekpr-next](https://launchpad.net/timekpr-next) on a home machine
(**wobbly**, 192.168.0.33): a REST API running as root on that machine, plus a web dashboard
and Android app built from one shared codebase to view and change users' remaining time
and playtime.

**Status: planning phase.** The plan is decided; implementation has not started.
Next step: milestone 1 (D-Bus spike on wobbly), see `docs/PLAN.md` §10.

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
