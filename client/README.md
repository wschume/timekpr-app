# client/ — TypeScript web + Android client (Vite + React + Capacitor)

One codebase, two targets (replaces the earlier Compose Multiplatform scaffold,
preserved on the `compose-client-wip` branch):

- **Web dashboard** — React SPA built to `dist/`, served by FastAPI at `https://wobbly/`
  (same origin as the API → no CORS).
- **Android app** — the same web build packaged with Capacitor; talks to
  `https://wobbly` (absolute URL, see `src/api.ts`).

Screens: login → user list → user detail with quick time/playtime adjustments.
Dark + light theme (follows system, toggle persisted). The title-bar BuyMeACoffee
button reads its username from the git-ignored `client/.env.local` and is hidden
when no username is configured.

### Local settings (never committed)

```bash
cp .env.example .env.local   # then edit VITE_BUYMEACOFFEE_USERNAME
```

`.env.local` is ignored by Git (`*.local` in `.gitignore`) — personal account
details stay out of the repository.

## Layout

```
client/
├── src/
│   ├── api.ts         # REST client (contract: server/README.md) + token store (localStorage)
│   ├── theme.ts       # theme preference, status colors, duration formatting
│   ├── components.tsx # title bar, BMC button, time meter, cards
│   ├── screens.tsx    # login / user list / user detail
│   ├── App.tsx        # state machine (three screens, no router)
│   └── index.css      # light/dark color schemes (from docs/design/mockup.html)
├── android/           # Capacitor Android project (generated; needs JDK + Android SDK to build)
├── capacitor.config.json
├── vite.config.ts     # base './' + dev proxy /api → localhost:8431
└── dist/              # web build output (git-ignored)
```

## Develop locally (web)

```bash
# 1. fake backend (demo users lennard/anna/maja), see server/README.md
cd ../server
cat > /tmp/tk-dev-config.yaml <<EOF
password: "dev-pw"
users: [lennard, anna, maja]
token_secret: "dev-secret"
timekpr_backend: "fake"
EOF
TIMEKPR_API_CONFIG=/tmp/tk-dev-config.yaml .venv/bin/uvicorn app.main:create_app_from_env --factory --port 8431

# 2. Vite dev server — proxies /api to the fake backend
cd ../client
npm install
npm run dev        # http://localhost:5173
```

## Build the web dashboard (deploy on wobbly)

```bash
npm run build      # → dist/
# copy dist/* to /opt/timekpr-api/web on wobbly (static_dir in the API config)
# see ../deploy/setup-wobbly.md §7
```

Verified end-to-end against the fake backend: FastAPI serves `dist/` at `/`,
login, user list, user detail and time adjustments all work same-origin.

## Build the Android app

Prerequisites: JDK 17+ and the Android SDK (not needed for web development).

```bash
npm run build
npx cap sync android
npx cap open android   # or: cd android && ./gradlew assembleDebug
```

**Self-signed certificate:** wobbly uses a self-signed cert (docs/PLAN.md §7).
Android's WebView rejects it unless the cert is installed as a user CA on the
device (Settings → Security → Install certificate); the app's
`network_security_config.xml` trusts user-installed CAs (carried over from the
old scaffold). No cleartext traffic is permitted.

App id: `app.timekprapp.remote` (the old scaffold used `timekprapp`; nothing was
ever built or published under either id).
