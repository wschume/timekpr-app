"""Fake timekpr backend for local development and tests.

Used when `timekpr_backend: "fake"` is set in the config — lets the web UI be
developed without a timekpr installation. Tests instantiate it with their own data.
"""

from __future__ import annotations

from datetime import date

from .timekpr import TimekprError, UserStatus, status_from_info


def _demo_info(time_left: int, playtime_left: int, online: bool) -> dict:
    """Build a getUserInformation('F')-shaped dict for the fake backend."""
    today_idx = date.today().isoweekday() - 1
    limits = [0, 0, 0, 0, 2700, 3600, 3600]
    playtime_limits = [0, 0, 0, 0, 900, 900, 900]
    info = {
        "LIMITS_PER_WEEKDAYS": limits,
        "PLAYTIME_LIMITS_PER_WEEKDAYS": playtime_limits,
        "ALLOWED_WEEKDAYS": [1, 2, 3, 4, 5, 6, 7],
        "LOCKOUT_TYPE": "terminate",
        "PLAYTIME_ENABLED": True,
        "TIME_LEFT_DAY": time_left,
        "PLAYTIME_LEFT_DAY": playtime_left,
        "TIME_SPENT_DAY": limits[today_idx] - time_left,
        "PLAYTIME_SPENT_DAY": playtime_limits[today_idx] - playtime_left,
    }
    if online:
        info["ACTUAL_TIME_LEFT_DAY"] = time_left
        info["ACTUAL_PLAYTIME_LEFT_DAY"] = playtime_left
    return info


class FakeTimekpr:
    """In-memory backend mimicking the D-Bus admin interface."""

    def __init__(self, users: dict[str, dict] | None = None):
        # users: username -> getUserInformation('F')-shaped dict
        self._users: dict[str, dict] = users or {
            "demo-user-1": _demo_info(5400, 600, online=True),
            "demo-user-2": _demo_info(2700, 480, online=False),
            "demo-user-3": _demo_info(720, 180, online=True),
        }
        self._display_names: dict[str, str] = {}
        self.calls: list[tuple] = []  # record of mutating calls (for tests)

    async def list_users(self) -> list[tuple[str, str]]:
        return [(name, self._display_names.get(name, "")) for name in sorted(self._users)]

    async def get_user(self, username: str) -> UserStatus | None:
        if username not in self._users:
            return None
        return status_from_info(username, self._display_names.get(username, ""), self._users[username])

    async def set_time_left(self, username: str, operation: str, seconds: int) -> None:
        self._apply(username, operation, seconds, playtime=False)

    async def set_playtime_left(self, username: str, operation: str, seconds: int) -> None:
        self._apply(username, operation, seconds, playtime=True)

    async def set_time_limits_for_days(self, username: str, limits: list[int]) -> None:
        self._apply_limits(username, limits, playtime=False)

    async def set_playtime_limits_for_days(self, username: str, limits: list[int]) -> None:
        self._apply_limits(username, limits, playtime=True)

    def _apply_limits(self, username: str, limits: list[int], playtime: bool) -> None:
        if username not in self._users:
            raise TimekprError(f'User "{username}" is not found')
        key = "PLAYTIME_LIMITS_PER_WEEKDAYS" if playtime else "LIMITS_PER_WEEKDAYS"
        self._users[username][key] = [int(v) for v in limits]
        self.calls.append((username, [int(v) for v in limits], playtime))

    def _apply(self, username: str, operation: str, seconds: int, playtime: bool) -> None:
        if username not in self._users:
            raise TimekprError(f'User "{username}" is not found')
        self.calls.append((username, operation, seconds, playtime))
        info = self._users[username]
        left_key = "PLAYTIME_LEFT_DAY" if playtime else "TIME_LEFT_DAY"
        actual_key = "ACTUAL_PLAYTIME_LEFT_DAY" if playtime else "ACTUAL_TIME_LEFT_DAY"
        current = info.get(actual_key, info.get(left_key, 0))
        if operation == "+":
            new = current + seconds
        elif operation == "-":
            new = current - seconds
        else:
            new = seconds
        new = max(new, 0)
        info[left_key] = new
        if actual_key in info:
            info[actual_key] = new
