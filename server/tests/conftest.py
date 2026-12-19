"""Shared fixtures: test settings, a controlled fake backend, and a TestClient."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.fake_backend import FakeTimekpr
from app.main import create_app

TEST_PASSWORD = "test-pw"


def make_info(time_left: int, playtime_left: int, online: bool) -> dict:
    """getUserInformation('F')-shaped dict with weekday-independent limits."""
    info = {
        "LIMITS_PER_WEEKDAYS": [3600] * 7,
        "PLAYTIME_LIMITS_PER_WEEKDAYS": [900] * 7,
        "ALLOWED_WEEKDAYS": [1, 2, 3, 4, 5, 6, 7],
        "LOCKOUT_TYPE": "terminate",
        "PLAYTIME_ENABLED": True,
        "TIME_LEFT_DAY": time_left,
        "PLAYTIME_LEFT_DAY": playtime_left,
        "TIME_SPENT_DAY": 3600 - time_left,
        "PLAYTIME_SPENT_DAY": 900 - playtime_left,
    }
    if online:
        info["ACTUAL_TIME_LEFT_DAY"] = time_left
        info["ACTUAL_PLAYTIME_LEFT_DAY"] = playtime_left
    return info


@pytest.fixture
def settings() -> Settings:
    return Settings(
        password=TEST_PASSWORD,
        users=["demo-user-1", "demo-user-2", "demo-user-3", "demo-ghost"],  # demo-ghost: allowlisted, unknown to timekpr
        token_secret="test-secret",
        token_ttl_seconds=3600,
        server_name="wobbly-test",
    )


@pytest.fixture
def backend() -> FakeTimekpr:
    return FakeTimekpr(
        users={
            "demo-user-1": make_info(5400, 600, online=True),
            "demo-user-2": make_info(2700, 480, online=False),
            "demo-user-3": make_info(720, 180, online=True),
            "demo-user-4": make_info(1000, 100, online=True),  # known to timekpr, NOT allowlisted
        }
    )


@pytest.fixture
def client(settings: Settings, backend: FakeTimekpr) -> TestClient:
    return TestClient(create_app(settings, backend))


@pytest.fixture
def token(client: TestClient) -> str:
    response = client.post("/api/v1/auth/login", json={"password": TEST_PASSWORD})
    assert response.status_code == 200
    return response.json()["token"]


@pytest.fixture
def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
