"""Server configuration.

Reads a YAML config file (default /etc/timekpr-api/config.yaml, override with the
TIMEKPR_API_CONFIG environment variable):

    password: "..."          # MVP hard-coded login password
    users:                   # allowlist — the ONLY users the API lists and may modify
      - demo-user-1
      - demo-user-2
      - demo-user-3
    token_secret: "..."      # optional; generated + persisted next to the config if absent
    token_ttl_seconds: 2592000
    server_name: "wobbly"
    timekpr_backend: "dbus"  # "dbus" (production) or "fake" (local UI development)
    static_dir: "/opt/timekpr-api/web"  # optional; serve the web build (client/dist) from here
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

import yaml
from pydantic import BaseModel

DEFAULT_CONFIG_PATH = "/etc/timekpr-api/config.yaml"
DEFAULT_TOKEN_TTL = 30 * 24 * 3600  # 30 days


class Settings(BaseModel):
    password: str
    users: list[str]
    token_secret: str | None = None
    token_ttl_seconds: int = DEFAULT_TOKEN_TTL
    server_name: str = "wobbly"
    timekpr_backend: str = "dbus"  # "dbus" | "fake"
    static_dir: str | None = None


def load_settings(path: str | None = None) -> Settings:
    config_path = Path(path or os.environ.get("TIMEKPR_API_CONFIG", DEFAULT_CONFIG_PATH))
    try:
        raw = config_path.read_text()
    except FileNotFoundError:
        raise SystemExit(
            f"Config file not found: {config_path}\n"
            "Create it from deploy/config.example.yaml (deploy/setup-wobbly.md step 3):\n"
            f"  sudo cp deploy/config.example.yaml {config_path}\n"
            f"  sudo editor {config_path}      # set password + users allowlist\n"
            f"  sudo chmod 600 {config_path}"
        )
    data = yaml.safe_load(raw) or {}
    settings = Settings(**data)
    if not settings.token_secret:
        settings.token_secret = _load_or_create_secret(config_path.parent)
    return settings


def _load_or_create_secret(config_dir: Path) -> str:
    """Persist a generated token secret next to the config file (root-only)."""
    secret_file = config_dir / "token_secret"
    try:
        if secret_file.exists():
            return secret_file.read_text().strip()
        secret = secrets.token_urlsafe(48)
        secret_file.write_text(secret + "\n")
        secret_file.chmod(0o600)
        return secret
    except OSError:
        # Read-only location (e.g. tests): fall back to an ephemeral secret.
        return secrets.token_urlsafe(48)
