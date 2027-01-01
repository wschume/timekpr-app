"""Desktop notifications: POST /api/v1/notify (notify-send on the machine)."""

import subprocess

import pytest
from fastapi.testclient import TestClient

from app.notify import NotifyError, logged_in_desktop_users, send_desktop_notification


def test_notify_requires_auth(client: TestClient):
    response = client.post("/api/v1/notify", json={"message": "hi"})
    assert response.status_code == 401


def test_notify_sends_to_logged_in_desktop_users(client: TestClient, auth_headers: dict, monkeypatch):
    monkeypatch.setattr(
        "app.main.logged_in_desktop_users", lambda: [("maja", 1003), ("lennard", 1001)]
    )
    sent: list[tuple] = []
    monkeypatch.setattr(
        "app.main.send_desktop_notification",
        lambda username, uid, title, message, important: sent.append((username, uid, title, message, important)),
    )
    response = client.post(
        "/api/v1/notify", headers=auth_headers, json={"message": "Dinner is ready!"}
    )
    assert response.status_code == 200
    assert response.json() == {"sent_to": ["maja", "lennard"], "failed": []}
    assert sent == [
        ("maja", 1003, "Timekpr Remote", "Dinner is ready!", False),
        ("lennard", 1001, "Timekpr Remote", "Dinner is ready!", False),
    ]


def test_notify_custom_title(client: TestClient, auth_headers: dict, monkeypatch):
    monkeypatch.setattr("app.main.logged_in_desktop_users", lambda: [("maja", 1003)])
    sent: list[tuple] = []
    monkeypatch.setattr(
        "app.main.send_desktop_notification",
        lambda username, uid, title, message, important: sent.append((username, title, message, important)),
    )
    response = client.post(
        "/api/v1/notify",
        headers=auth_headers,
        json={"message": "hello", "title": "Mom"},
    )
    assert response.status_code == 200
    assert sent == [("maja", "Mom", "hello", False)]


def test_notify_collects_per_user_failures(client: TestClient, auth_headers: dict, monkeypatch):
    monkeypatch.setattr(
        "app.main.logged_in_desktop_users", lambda: [("maja", 1003), ("lennard", 1001)]
    )

    def fake_send(username, uid, title, message, important):
        if username == "lennard":
            raise NotifyError("no session bus")

    monkeypatch.setattr("app.main.send_desktop_notification", fake_send)
    response = client.post(
        "/api/v1/notify", headers=auth_headers, json={"message": "hi"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["sent_to"] == ["maja"]
    assert body["failed"] == ["lennard: no session bus"]


def test_notify_no_one_logged_in(client: TestClient, auth_headers: dict, monkeypatch):
    monkeypatch.setattr("app.main.logged_in_desktop_users", lambda: [])
    response = client.post(
        "/api/v1/notify", headers=auth_headers, json={"message": "hi"}
    )
    assert response.status_code == 200
    assert response.json() == {"sent_to": [], "failed": []}


def test_notify_session_listing_error_maps_to_503(
    client: TestClient, auth_headers: dict, monkeypatch
):
    def boom():
        raise NotifyError("loginctl failed")

    monkeypatch.setattr("app.main.logged_in_desktop_users", boom)
    response = client.post(
        "/api/v1/notify", headers=auth_headers, json={"message": "hi"}
    )
    assert response.status_code == 503


def test_notify_validation(client: TestClient, auth_headers: dict):
    url = "/api/v1/notify"
    # empty message
    assert client.post(url, headers=auth_headers, json={"message": ""}).status_code == 422
    # missing message
    assert client.post(url, headers=auth_headers, json={}).status_code == 422
    # too long
    assert (
        client.post(url, headers=auth_headers, json={"message": "x" * 501}).status_code == 422
    )
    # empty title
    assert (
        client.post(
            url, headers=auth_headers, json={"message": "hi", "title": ""}
        ).status_code
        == 422
    )


# ---------- notify.py internals (loginctl parsing, command construction) ----------


def _completed(stdout: str, returncode: int = 0, stderr: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


def test_logged_in_desktop_users_parses_loginctl(monkeypatch):
    """Regression: the uid property is 'User' (not 'UID') in show-session
    output — reading 'UID' silently skipped every user."""
    outputs = {
        "list-sessions": _completed(
            "c1 1000 niklas seat0 tty7 active no -\n"
            "4 1000 niklas - pts/0 active no -\n"
            "c2 1003 maja seat0 tty8 active no -\n"
        ),
        "c1": _completed("Name=niklas\nUser=1000\nSeat=seat0\n"),
        "4": _completed("Name=niklas\nUser=1000\nSeat=\n"),  # SSH session: no seat
        "c2": _completed("Name=maja\nUser=1003\nSeat=seat0\n"),
    }

    def fake_run(args, timeout=10.0):
        if args[1] == "list-sessions":
            return outputs["list-sessions"]
        return outputs[args[2]]

    monkeypatch.setattr("app.notify._run", fake_run)
    # SSH session (no seat) excluded; graphical users deduplicated + sorted
    assert logged_in_desktop_users() == [("maja", 1003), ("niklas", 1000)]


def test_send_desktop_notification_command_construction(monkeypatch):
    """Root (production) delegates to PID 1 via systemd-run: the unit's
    ProtectHome=true hides /run/user from the service's mount namespace, so
    the command must be spawned in the host namespace as the target user."""
    calls: list[list[str]] = []

    def fake_run(args, timeout=10.0):
        calls.append(args)
        return _completed("")

    monkeypatch.setattr("app.notify._run", fake_run)
    monkeypatch.setattr("app.notify.os.geteuid", lambda: 0)  # root, as in production
    send_desktop_notification("maja", 1003, "Title", "Dinner; rm -rf /")
    (args,) = calls
    assert args[0] == "systemd-run"
    assert "--uid" in args and args[args.index("--uid") + 1] == "maja"
    assert "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1003/bus" in "\n".join(args)
    assert args[-2:] == ["Title", "Dinner; rm -rf /"]  # message passed as one argv element
    assert "runuser" not in args


def test_notify_important_passed_through(client: TestClient, auth_headers: dict, monkeypatch):
    monkeypatch.setattr("app.main.logged_in_desktop_users", lambda: [("maja", 1003)])
    sent: list[tuple] = []
    monkeypatch.setattr(
        "app.main.send_desktop_notification",
        lambda username, uid, title, message, important: sent.append((username, important)),
    )
    response = client.post(
        "/api/v1/notify",
        headers=auth_headers,
        json={"message": "hi", "important": True},
    )
    assert response.status_code == 200
    assert sent == [("maja", True)]


def test_send_important_notification_args(monkeypatch):
    """Important = critical urgency, never expires, warning icon."""
    calls: list[list[str]] = []

    def fake_run(args, timeout=10.0):
        calls.append(args)
        return _completed("")

    monkeypatch.setattr("app.notify._run", fake_run)
    monkeypatch.setattr("app.notify.os.geteuid", lambda: 0)
    send_desktop_notification("maja", 1003, "Title", "hi", important=True)
    (args,) = calls
    assert args[args.index("-u") + 1] == "critical"
    assert args[args.index("-t") + 1] == "0"
    assert args[args.index("-i") + 1] == "dialog-warning"


def test_send_normal_notification_has_no_urgency_args(monkeypatch):
    calls: list[list[str]] = []

    def fake_run(args, timeout=10.0):
        calls.append(args)
        return _completed("")

    monkeypatch.setattr("app.notify._run", fake_run)
    monkeypatch.setattr("app.notify.os.geteuid", lambda: 0)
    send_desktop_notification("maja", 1003, "Title", "hi", important=False)
    (args,) = calls
    assert "-u" not in args and "-t" not in args and "-i" not in args  # exact arg match


def test_send_desktop_notification_same_user_skips_runuser(monkeypatch):
    """A dev server already running as the target user sends directly."""
    calls: list[list[str]] = []

    def fake_run(args, timeout=10.0):
        calls.append(args)
        return _completed("")

    monkeypatch.setattr("app.notify._run", fake_run)
    monkeypatch.setattr("app.notify.os.path.exists", lambda path: True)
    monkeypatch.setattr("app.notify.os.geteuid", lambda: 1003)
    send_desktop_notification("maja", 1003, "Title", "hi")
    (args,) = calls
    assert args[0] == "env"  # no runuser, no systemd-run
    assert "runuser" not in args and "systemd-run" not in args


def test_send_desktop_notification_non_root_other_user_rejected(monkeypatch):
    monkeypatch.setattr("app.notify.os.geteuid", lambda: 1000)
    with pytest.raises(NotifyError, match="must run as root"):
        send_desktop_notification("maja", 1003, "Title", "hi")


def test_send_desktop_notification_without_session_bus(monkeypatch):
    monkeypatch.setattr("app.notify.os.path.exists", lambda path: False)
    monkeypatch.setattr("app.notify.os.geteuid", lambda: 1003)  # same-uid branch
    with pytest.raises(NotifyError, match="no session bus"):
        send_desktop_notification("maja", 1003, "Title", "hi")
