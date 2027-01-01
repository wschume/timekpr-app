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
IMPORTANT_ICON = "dialog-warning"  # standard freedesktop icon name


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


def send_desktop_notification(
    username: str, uid: int, title: str, message: str, important: bool = False
) -> None:
    """Pop up a notification in the user's graphical session via notify-send.

    The session bus only accepts same-uid connections, and the service's own
    mount namespace may not even see /run/user (the unit sets ProtectHome=true,
    which hides /home, /root and /run/user). We therefore delegate to PID 1
    via systemd-run, which starts the command in the host namespace as the
    target user. A same-uid fallback lets dev servers run by the desktop user
    send directly.

    important=True sends a critical notification that stays on screen until
    dismissed, with a warning icon (notification size itself is owned by the
    desktop's notification daemon, not by notify-send).
    """
    runtime_dir = f"/run/user/{uid}"
    bus = f"unix:path={runtime_dir}/bus"
    notify_args = [NOTIFY_SEND, "-a", APP_NAME]
    if important:
        notify_args += ["-u", "critical", "-t", "0", "-i", IMPORTANT_ICON]
    notify_args += [title, message]
    euid = os.geteuid()
    if euid == uid:
        # Dev server run by the desktop user: direct, the fs is visible here.
        if not os.path.exists(f"{runtime_dir}/bus"):
            raise NotifyError(f"no session bus at {runtime_dir}/bus")
        args = [
            "env",
            f"DBUS_SESSION_BUS_ADDRESS={bus}",
            f"XDG_RUNTIME_DIR={runtime_dir}",
        ] + notify_args
    elif euid == 0:
        # Production (root): let PID 1 spawn the command in the host mount
        # namespace as the target user — escapes ProtectHome's /run/user
        # isolation without weakening the unit's hardening.
        args = [
            "systemd-run", "--collect", "--wait", "--pipe",
            "--uid", username,
            "--setenv", f"DBUS_SESSION_BUS_ADDRESS={bus}",
            "--setenv", f"XDG_RUNTIME_DIR={runtime_dir}",
        ] + notify_args
    else:
        raise NotifyError("must run as root or as the target user to send notifications")
    result = _run(args, timeout=15.0)
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise NotifyError(detail or f"command exited {result.returncode}")
