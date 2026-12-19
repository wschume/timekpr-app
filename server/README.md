# server/ — FastAPI REST API (runs on wobbly as root)

Implemented MVP (milestone 2). Talks to timekprd via the D-Bus admin interface
(verified contract: `docs/wobbly-recon.md`).

## Layout

```
server/
├── app/
│   ├── main.py          # FastAPI app factory, endpoints, static web serving
│   ├── config.py        # YAML config: password, user allowlist, token secret, backend
│   ├── auth.py          # password check, signed session tokens (itsdangerous), rate limiting
│   ├── timekpr.py       # TimekprBackend protocol + DBusTimekpr (dbus-next) + status parsing
│   ├── fake_backend.py  # in-memory backend for local dev ("timekpr_backend: fake") and tests
│   └── models.py        # request/response models incl. delta/absolute validation
├── tests/               # pytest: auth, allowlist, status mapping, adjustments (18 tests)
└── pyproject.toml
```

## API

Base `https://wobbly/api/v1` — all endpoints except login need `Authorization: Bearer <token>`.

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/login` | `{"password": "..."}` → `{"token": ..., "expires_in": ...}`; 401 wrong password; 429 after 5 failures/min |
| `GET` | `/status` | server name, API version, timekpr version |
| `GET` | `/users` | allowlisted users known to timekpr, with summary |
| `GET` | `/users/{username}` | full status (404 if not allowlisted or unknown to timekpr) |
| `POST` | `/users/{username}/time-left` | `{"delta_seconds": 900}` or `{"value_seconds": 3600}` → new full status; 409 if daemon rejects |
| `POST` | `/users/{username}/playtime-left` | same for playtime |

Interactive docs: `https://wobbly/api/v1/docs` (FastAPI/OpenAPI).

## Develop & test locally

```bash
cd server
uv venv .venv && uv pip install --python .venv/bin/python -e ".[test]"
.venv/bin/python -m pytest -q

# run with the fake backend (demo data: demo-user-1, demo-user-2, demo-user-3):
cat > /tmp/tk-dev-config.yaml <<EOF
password: "dev-pw"
users: [demo-user-1, demo-user-2, demo-user-3]
token_secret: "dev-secret"
timekpr_backend: "fake"
EOF
TIMEKPR_API_CONFIG=/tmp/tk-dev-config.yaml .venv/bin/uvicorn app.main:create_app_from_env --factory --port 8431
```

## Deploy on wobbly

See `../deploy/setup-wobbly.md`. Production runs as root with the `dbus` backend
and TLS directly in uvicorn (no reverse proxy).
