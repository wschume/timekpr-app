"""Desktop notifications on the server machine via notify-send.

The API service runs as root (required for the timekpr D-Bus admin
interface), but desktop notifications must be delivered inside the logged-in
user's graphical session: notify-send talks to the user's D-Bus session bus,
which only accepts connections from the same uid. We therefore resolve the
graphical (seat) sessions via loginctl and run notify-send *as that user*
with their session bus address.

All subprocess calls use argument lists — never a shell — so message text
cannot inject commands.
"""

from __future__ import annotations

import os
import subprocess

NOTIFY_SEND = "/usr/bin/notify-send"
APP_NAME = "Timekpr Remote"


class NotifyError(Exception):
    """A notification could not be delivered to a user's desktop."""


def _run(args: list[str], timeout: float = 10.0) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as e:
        raise NotifyError(f"command timed out: {args[0]}") from e
    except OSError as e:
        raise NotifyError(f"cannot run {args[0]}: {e}") from e


def logged_in_desktop_users() -> list[tuple[str, int]]:
    """Users with an active graphical (seat) session: [(username, uid), ...].

    Excludes non-graphical sessions (SSH, plain TTYs) — the message should pop
    up for the person sitting at the machine, not for remote shells.
    """
    result = _run(["loginctl", "list-sessions", "--no-legend"])
    if result.returncode != 0:
        raise NotifyError(f"loginctl list-sessions failed: {result.stderr.strip()}")
    users: dict[str, int] = {}
    for line in result.stdout.splitlines():
        columns = line.split()
        if not columns:
            continue
        # Note: the uid property is "User" (not "UID") in loginctl's
        # show-session output — verified on Ubuntu 22.04 and newer systemd.
        info = _run(["loginctl", "show-session", columns[0], "-p", "Name", "-p", "User", "-p", "Seat"])
        props = dict(line.split("=", 1) for line in info.stdout.splitlines() if "=" in line)
        seat = props.get("Seat", "")
        name = props.get("Name", "")
        uid = props.get("User") or props.get("UID", "")
        if seat and name and uid.isdigit():
            users[name] = int(uid)
    return sorted(users.items())


def send_desktop_notification(username: str, uid: int, title: str, message: str) -> None:
    """Pop up a notification in the user's graphical session via notify-send."""
    runtime_dir = f"/run/user/{uid}"
    if not os.path.exists(f"{runtime_dir}/bus"):
        raise NotifyError(f"no session bus at {runtime_dir}/bus")
    command = [
        "env",
        f"DBUS_SESSION_BUS_ADDRESS=unix:path={runtime_dir}/bus",
        f"XDG_RUNTIME_DIR={runtime_dir}",
        NOTIFY_SEND, "-a", APP_NAME, title, message,
    ]
    if os.geteuid() == uid:
        # Already running as the target user (e.g. a dev server started by the
        # desktop user) — no runuser needed (and runuser requires root).
        args = command
    else:
        # Root (production): become the target user so the session bus accepts
        # the connection (D-Bus session buses only allow same-uid clients).
        args = ["runuser", "-u", username, "--"] + command
    result = _run(args)
    if result.returncode != 0:
        raise NotifyError(result.stderr.strip() or f"notify-send exited {result.returncode}")
