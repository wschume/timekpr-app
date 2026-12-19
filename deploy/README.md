# deploy/ — artifacts for installing on wobbly

Planned contents (see `docs/PLAN.md` §7, §9):

- `config.example.yaml` — template for `/etc/timekpr-api/config.yaml` (password + user
  allowlist: demo-user-1, demo-user-2, demo-user-3). The real file is git-ignored.
- `timekpr-api.service` — systemd unit (User=root, uvicorn on 0.0.0.0:443 with TLS cert/key)
- `setup-wobbly.md` — installation steps: venv under `/opt/timekpr-api/`, self-signed
  certificate with SANs `wobbly`, `wobbly.local`, `192.168.0.33`, firewall limited to the
  LAN subnet, client cert trust (browser + Android)

LAN only — no reverse proxy, no port forwarding, no VPN.
