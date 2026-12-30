"""Users: allowlist enforcement, status mapping, time adjustments."""

from fastapi.testclient import TestClient

from app.fake_backend import FakeTimekpr
from app.main import create_app
from app.timekpr import TimekprError

from .conftest import make_info


class LaggyPlaytimeBackend(FakeTimekpr):
    """Mimics timekprd 0.5.2 (verified in its source on wobbly): setPlayTimeLeft
    updates the saved balance immediately, but the ONLINE ("ACTUAL_*")
    playtime-left is only recalculated on the daemon's next poll cycles
    (recalculateTimeLeft, called from the ~3 s poll loop)."""

    def __init__(self, users: dict, lag_reads: int = 2):
        super().__init__(users)
        self._lag_reads = lag_reads
        self._pending: dict[str, int] = {}

    async def set_playtime_left(self, username: str, operation: str, seconds: int) -> None:
        info = self._users[username]
        actual_key, saved_key = "ACTUAL_PLAYTIME_LEFT_DAY", "PLAYTIME_LEFT_DAY"
        current = info.get(actual_key, info.get(saved_key, 0))
        if operation == "+":
            new = current + seconds
        elif operation == "-":
            new = current - seconds
        else:
            new = seconds
        new = max(new, 0)
        info[saved_key] = new  # saved state: immediate
        if actual_key in info:
            self._pending[username] = new  # online value: only after poll cycles
        self.calls.append((username, operation, seconds, True))

    async def get_user(self, username: str):
        if username in self._pending:
            self._lag_reads -= 1
            if self._lag_reads <= 0:
                self._users[username]["ACTUAL_PLAYTIME_LEFT_DAY"] = self._pending.pop(username)
        return await super().get_user(username)


def test_users_lists_only_allowlisted_known_users(client: TestClient, auth_headers: dict):
    response = client.get("/api/v1/users", headers=auth_headers)
    assert response.status_code == 200
    usernames = [u["username"] for u in response.json()]
    # demo-user-4 is known to timekpr but not allowlisted; demo-ghost is allowlisted but unknown
    assert usernames == ["demo-user-1", "demo-user-2", "demo-user-3"]


def test_user_detail_online_uses_realtime_values(client: TestClient, auth_headers: dict):
    response = client.get("/api/v1/users/demo-user-1", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["logged_in"] is True
    assert body["time_left_seconds"] == 5400
    assert body["playtime_left_seconds"] == 600
    assert body["daily_limit_seconds"] == 3600
    assert body["playtime_limit_seconds"] == 900
    assert body["lockout_type"] == "terminate"
    assert body["limits_per_weekdays"] == [3600] * 7


def test_user_detail_offline_uses_saved_values(client: TestClient, auth_headers: dict):
    response = client.get("/api/v1/users/demo-user-2", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["logged_in"] is False
    assert body["time_left_seconds"] == 2700


def test_non_allowlisted_user_is_404_even_if_timekpr_knows_it(client: TestClient, auth_headers: dict):
    assert client.get("/api/v1/users/demo-user-4", headers=auth_headers).status_code == 404
    response = client.post(
        "/api/v1/users/demo-user-4/time-left", headers=auth_headers, json={"delta_seconds": 60}
    )
    assert response.status_code == 404


def test_allowlisted_but_unknown_user_is_404(client: TestClient, auth_headers: dict):
    assert client.get("/api/v1/users/demo-ghost", headers=auth_headers).status_code == 404


def test_adjust_time_left_delta(client: TestClient, auth_headers: dict, backend: FakeTimekpr):
    response = client.post(
        "/api/v1/users/demo-user-1/time-left", headers=auth_headers, json={"delta_seconds": 900}
    )
    assert response.status_code == 200
    assert response.json()["time_left_seconds"] == 6300  # 5400 + 900
    assert ("demo-user-1", "+", 900, False) in backend.calls


def test_adjust_time_left_negative_delta(client: TestClient, auth_headers: dict, backend: FakeTimekpr):
    response = client.post(
        "/api/v1/users/demo-user-1/time-left", headers=auth_headers, json={"delta_seconds": -600}
    )
    assert response.status_code == 200
    assert response.json()["time_left_seconds"] == 4800
    assert ("demo-user-1", "-", 600, False) in backend.calls


def test_adjust_time_left_absolute(client: TestClient, auth_headers: dict, backend: FakeTimekpr):
    response = client.post(
        "/api/v1/users/demo-user-2/time-left", headers=auth_headers, json={"value_seconds": 1800}
    )
    assert response.status_code == 200
    assert response.json()["time_left_seconds"] == 1800
    assert ("demo-user-2", "=", 1800, False) in backend.calls


def test_adjust_playtime_left(client: TestClient, auth_headers: dict, backend: FakeTimekpr):
    response = client.post(
        "/api/v1/users/demo-user-3/playtime-left", headers=auth_headers, json={"delta_seconds": 300}
    )
    assert response.status_code == 200
    assert response.json()["playtime_left_seconds"] == 480  # 180 + 300
    assert ("demo-user-3", "+", 300, True) in backend.calls


def test_adjust_playtime_waits_for_daemon_poll_cycle(settings, auth_headers, monkeypatch):
    """Online user's playtime-left lags behind the set call (timekprd poll
    cycle): the API must re-read until the new value is visible, so the app
    UI shows the change instead of the stale pre-change value."""
    monkeypatch.setattr("app.main._SETTLE_DELAY_SECONDS", 0)  # no real sleeping
    backend = LaggyPlaytimeBackend(
        users={"demo-user-1": make_info(5400, 600, online=True)}, lag_reads=2
    )
    client = TestClient(create_app(settings, backend))
    response = client.post(
        "/api/v1/users/demo-user-1/playtime-left", headers=auth_headers, json={"delta_seconds": 300}
    )
    assert response.status_code == 200
    assert response.json()["playtime_left_seconds"] == 900  # 600 + 300, not the stale 600
    assert ("demo-user-1", "+", 300, True) in backend.calls


def test_adjust_validation(client: TestClient, auth_headers: dict):
    url = "/api/v1/users/demo-user-1/time-left"
    # neither field
    assert client.post(url, headers=auth_headers, json={}).status_code == 422
    # both fields
    assert client.post(
        url, headers=auth_headers, json={"delta_seconds": 60, "value_seconds": 60}
    ).status_code == 422
    # out of bounds
    assert client.post(url, headers=auth_headers, json={"delta_seconds": 10**9}).status_code == 422
    assert client.post(url, headers=auth_headers, json={"value_seconds": -5}).status_code == 422


def test_set_weekly_limit(client: TestClient, auth_headers: dict, backend: FakeTimekpr):
    response = client.put(
        "/api/v1/users/demo-user-1/weekly-limits/5",
        headers=auth_headers,
        json={"value_seconds": 1800},
    )
    assert response.status_code == 200
    limits = response.json()["limits_per_weekdays"]
    assert limits == [3600, 3600, 3600, 3600, 1800, 3600, 3600]  # only Friday changed
    assert ("demo-user-1", [3600, 3600, 3600, 3600, 1800, 3600, 3600], False) in backend.calls


def test_set_playtime_weekly_limit(client: TestClient, auth_headers: dict, backend: FakeTimekpr):
    response = client.put(
        "/api/v1/users/demo-user-2/playtime-weekly-limits/7",
        headers=auth_headers,
        json={"value_seconds": 600},
    )
    assert response.status_code == 200
    limits = response.json()["playtime_limits_per_weekdays"]
    assert limits == [900, 900, 900, 900, 900, 900, 600]  # only Sunday changed
    assert ("demo-user-2", [900, 900, 900, 900, 900, 900, 600], True) in backend.calls
    # screen-time limits untouched
    assert response.json()["limits_per_weekdays"] == [3600] * 7


def test_weekly_limit_validation(client: TestClient, auth_headers: dict):
    base = "/api/v1/users/demo-user-1/weekly-limits/"
    # weekday out of range (1 = Monday .. 7 = Sunday)
    assert client.put(base + "0", headers=auth_headers, json={"value_seconds": 60}).status_code == 422
    assert client.put(base + "8", headers=auth_headers, json={"value_seconds": 60}).status_code == 422
    # value out of bounds
    assert client.put(base + "3", headers=auth_headers, json={"value_seconds": -5}).status_code == 422
    assert client.put(base + "3", headers=auth_headers, json={"value_seconds": 10**9}).status_code == 422
    # not allowlisted -> 404 (same policy as every other user endpoint)
    response = client.put(
        "/api/v1/users/demo-user-4/weekly-limits/3",
        headers=auth_headers,
        json={"value_seconds": 60},
    )
    assert response.status_code == 404


def test_timekpr_rejection_maps_to_409(
    client: TestClient, auth_headers: dict, backend: FakeTimekpr, monkeypatch
):
    async def reject(username, operation, seconds):
        raise TimekprError("daemon says no")

    monkeypatch.setattr(backend, "set_time_left", reject)
    response = client.post(
        "/api/v1/users/demo-user-1/time-left", headers=auth_headers, json={"delta_seconds": 60}
    )
    assert response.status_code == 409
    assert "daemon says no" in response.json()["detail"]


def test_unexpected_backend_error_maps_to_503(
    client: TestClient, auth_headers: dict, backend: FakeTimekpr, monkeypatch
):
    async def broken(username):
        raise TypeError("some coding bug")

    monkeypatch.setattr(backend, "get_user", broken)
    response = client.get("/api/v1/users/demo-user-1", headers=auth_headers)
    assert response.status_code == 503
    assert "TypeError" in response.json()["detail"]


def test_status_endpoint(client: TestClient, auth_headers: dict):
    response = client.get("/api/v1/status", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["server"] == "wobbly-test"
    assert body["api_version"]
    assert "timekpr_version" in body
