"""Users: allowlist enforcement, status mapping, time adjustments."""

from fastapi.testclient import TestClient

from app.fake_backend import FakeTimekpr
from app.timekpr import TimekprError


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
