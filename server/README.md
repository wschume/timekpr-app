# server/ — FastAPI REST API (runs on wobbly as root)

Planned contents (see `docs/PLAN.md` §3–§5):

```
server/
├── app/
│   ├── main.py          # FastAPI app, serves API (/api/v1) + web build (/) 
│   ├── config.py        # reads /etc/timekpr-api/config.yaml (password, user allowlist)
│   ├── auth.py          # password login → signed session token, rate limiting
│   ├── timekpr.py       # D-Bus client for com.timekpr.server (getUserList,
│   │                    #   getUserConfigurationAndInformation, setTimeLeft, setPlayTimeLeft)
│   └── models.py        # request/response models
├── tests/
└── pyproject.toml       # fastapi, uvicorn, dbus-next (or python3-dbus)
```

Milestone 1 first: a small D-Bus spike script to confirm `infoLvl` semantics and a
`setTimeLeft` round-trip on wobbly (see `docs/wobbly-recon.md`).
