# Setup on wobbly (192.168.0.33)

Installs the timekpr-api service (root, HTTPS on port 443, D-Bus integration with
timekprd). Prerequisite: timekpr-next 0.5.2-1 already installed and running (verified).

## 1. Install the server code

```bash
sudo mkdir -p /opt/timekpr-api
sudo cp -r server /opt/timekpr-api/server
cd /opt/timekpr-api/server
sudo python3 -m venv /opt/timekpr-api/.venv
sudo /opt/timekpr-api/.venv/bin/pip install -e /opt/timekpr-api/server
```

## 2. TLS certificate (self-signed, SANs for name + IP)

```bash
sudo mkdir -p /etc/timekpr-api && sudo chmod 700 /etc/timekpr-api
sudo openssl req -x509 -newkey rsa:3072 -nodes -days 3650 \
  -keyout /etc/timekpr-api/key.pem -out /etc/timekpr-api/cert.pem \
  -subj "/CN=wobbly" \
  -addext "subjectAltName=DNS:wobbly,DNS:wobbly.local,IP:192.168.0.33"
sudo chmod 600 /etc/timekpr-api/key.pem
```

Client trust (once per device):
- **Browser:** accept the warning once, or install the cert as a trusted CA.
- **Android:** install `cert.pem` as a *user* certificate (Settings → Security →
  Install from storage) and trust user CAs in the app's network security config.

## 3. Config

```bash
sudo cp deploy/config.example.yaml /etc/timekpr-api/config.yaml
sudo $EDITOR /etc/timekpr-api/config.yaml   # set password; users: demo-user-1, demo-user-2, demo-user-3
sudo chmod 600 /etc/timekpr-api/config.yaml
```

## 4. systemd service

```bash
sudo cp deploy/timekpr-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now timekpr-api
sudo systemctl status timekpr-api
```

## 5. Firewall (LAN only)

```bash
sudo ufw allow from 192.168.0.0/24 to any port 443 proto tcp
```

## 6. Verify

```bash
curl -k -X POST https://wobbly/api/v1/auth/login \
  -H 'Content-Type: application/json' -d '{"password":"<your-password>"}'
curl -k https://wobbly/api/v1/users -H "Authorization: Bearer <token>"
```

## 7. Web dashboard

Build the web target (`cd client && npm install && npm run build`), copy `client/dist/*`
to `/opt/timekpr-api/web`, set `static_dir: "/opt/timekpr-api/web"` in the config,
restart the service. The dashboard is then served at `https://wobbly/`
(same origin as the API). See `client/README.md` for the Android build.

## Notes

- The service must run as **root**: the timekpr D-Bus admin interface
  (`com.timekpr.server.user.admin`) is root/timekpr-group only (verified on wobbly).
- Logs: `journalctl -u timekpr-api -f`
- LAN only — no port forwarding, no VPN.
