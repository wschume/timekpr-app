"""timekpr-next integration via the D-Bus admin interface.

Verified against timekpr-next 0.5.2 on wobbly (see docs/wobbly-recon.md):

- service `com.timekpr.server`, object `/com/timekpr/server`,
  interface `com.timekpr.server.user.admin` (root / group `timekpr` only)
- `getUserList() -> (result, message, [[username, full_name], ...])` — saved config files
- `getUserInformation(username, infoLvl) -> (result, message, a{sv})` with
  infoLvl "F" (full) / "S" (saved) / "R" (realtime); works for offline users
- `setTimeLeft(username, op, seconds)` / `setPlayTimeLeft(...)` with op "+" / "-" / "=";
  operate on saved state and apply instantly when the user is online
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol

DBUS_SERVICE = "com.timekpr.server"
DBUS_PATH = "/com/timekpr/server"
DBUS_ADMIN_IFACE = "com.timekpr.server.user.admin"

INFO_FULL = "F"


class TimekprError(Exception):
    """The timekpr daemon rejected a call or is unreachable."""


@dataclass
class UserStatus:
    username: str
    display_name: str = ""
    logged_in: bool = False
    time_left_seconds: int | None = None
    playtime_left_seconds: int | None = None
    daily_limit_seconds: int | None = None
    playtime_limit_seconds: int | None = None
    playtime_enabled: bool = False
    limits_per_weekdays: list[int] = field(default_factory=list)
    playtime_limits_per_weekdays: list[int] = field(default_factory=list)
    allowed_weekdays: list[int] = field(default_factory=list)
    lockout_type: str | None = None


class TimekprBackend(Protocol):
    async def list_users(self) -> list[tuple[str, str]]:
        """All users timekpr knows: (username, display_name)."""
        ...

    async def get_user(self, username: str) -> UserStatus | None:
        """Full status, or None if timekpr does not know this user."""
        ...

    async def set_time_left(self, username: str, operation: str, seconds: int) -> None:
        """operation is '+', '-' or '='; raises TimekprError on rejection."""
        ...

    async def set_playtime_left(self, username: str, operation: str, seconds: int) -> None:
        ...

    async def set_time_limits_for_days(self, username: str, limits: list[int]) -> None:
        """All 7 weekday limits in seconds, Monday first; raises TimekprError on rejection."""
        ...

    async def set_playtime_limits_for_days(self, username: str, limits: list[int]) -> None:
        """All 7 weekday playtime limits in seconds, Monday first."""
        ...


def status_from_info(username: str, display_name: str, info: dict[str, Any]) -> UserStatus:
    """Map the getUserInformation("F") result dict to a UserStatus."""
    online = "ACTUAL_TIME_LEFT_DAY" in info
    limits = _int_list(info.get("LIMITS_PER_WEEKDAYS"))
    playtime_limits = _int_list(info.get("PLAYTIME_LIMITS_PER_WEEKDAYS"))
    today_idx = date.today().isoweekday() - 1  # 0 = Monday

    def _today(values: list[int]) -> int | None:
        return values[today_idx] if len(values) > today_idx else None

    return UserStatus(
        username=username,
        display_name=display_name,
        logged_in=online,
        time_left_seconds=_opt_int(info.get("ACTUAL_TIME_LEFT_DAY") if online else info.get("TIME_LEFT_DAY")),
        playtime_left_seconds=_opt_int(info.get("ACTUAL_PLAYTIME_LEFT_DAY") if online else info.get("PLAYTIME_LEFT_DAY")),
        daily_limit_seconds=_today(limits),
        playtime_limit_seconds=_today(playtime_limits),
        playtime_enabled=bool(info.get("PLAYTIME_ENABLED", False)),
        limits_per_weekdays=limits,
        playtime_limits_per_weekdays=playtime_limits,
        allowed_weekdays=_int_list(info.get("ALLOWED_WEEKDAYS")),
        lockout_type=(str(info["LOCKOUT_TYPE"]) if info.get("LOCKOUT_TYPE") is not None else None),
    )


def _opt_int(value: Any) -> int | None:
    return int(value) if value is not None else None


def _int_list(value: Any) -> list[int]:
    if not value:
        return []
    return [int(v) for v in value]


def _unwrap(value: Any) -> Any:
    """Recursively unwrap dbus-next Variants."""
    from dbus_next import Variant  # imported lazily; only needed for the real backend

    if isinstance(value, Variant):
        return _unwrap(value.value)
    if isinstance(value, dict):
        return {k: _unwrap(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_unwrap(v) for v in value]
    return value


class DBusTimekpr:
    """Production backend: talks to timekprd over the system bus (run as root)."""

    def __init__(self) -> None:
        self._iface: Any = None
        self._lock = asyncio.Lock()

    async def _get_iface(self) -> Any:
        from dbus_next import DBusError

        async with self._lock:
            if self._iface is None:
                try:
                    from dbus_next.aio import MessageBus
                    from dbus_next import BusType

                    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
                    introspection = await bus.introspect(DBUS_SERVICE, DBUS_PATH)
                    proxy = bus.get_proxy_object(DBUS_SERVICE, DBUS_PATH, introspection)
                    self._iface = proxy.get_interface(DBUS_ADMIN_IFACE)
                except DBusError as e:
                    raise TimekprError(f"cannot connect to timekprd: {e}")
                except Exception as e:
                    raise TimekprError(f"cannot connect to timekprd: {type(e).__name__}: {e}")
            return self._iface

    async def _call(self, method: str, *args: Any) -> Any:
        """Call an admin-interface method, converting D-Bus errors to TimekprError."""
        from dbus_next import DBusError

        iface = await self._get_iface()
        try:
            return await getattr(iface, method)(*args)
        except DBusError as e:
            raise TimekprError(f"D-Bus call {method} failed: {e}")

    async def list_users(self) -> list[tuple[str, str]]:
        result, message, users = await self._call("call_get_user_list")
        if result != 0:
            raise TimekprError(f"getUserList failed: {message}")
        return [(str(u[0]), str(u[1])) for u in _unwrap(users)]

    async def get_user(self, username: str) -> UserStatus | None:
        result, message, info = await self._call("call_get_user_information", username, INFO_FULL)
        if result != 0:
            return None  # timekpr does not know this user
        info = _unwrap(info)
        display_name = ""
        try:
            for name, full_name in await self.list_users():
                if name == username:
                    display_name = full_name
                    break
        except TimekprError:
            pass
        return status_from_info(username, display_name, info)

    async def set_time_left(self, username: str, operation: str, seconds: int) -> None:
        result, message = await self._call("call_set_time_left", username, operation, int(seconds))
        if result != 0:
            raise TimekprError(message or "setTimeLeft rejected")

    async def set_playtime_left(self, username: str, operation: str, seconds: int) -> None:
        result, message = await self._call("call_set_play_time_left", username, operation, int(seconds))
        if result != 0:
            raise TimekprError(message or "setPlayTimeLeft rejected")

    async def set_time_limits_for_days(self, username: str, limits: list[int]) -> None:
        # D-Bus setTimeLimitForDays(s username, ai limits) — always 7 values, Monday first.
        result, message = await self._call(
            "call_set_time_limit_for_days", username, [int(v) for v in limits]
        )
        if result != 0:
            raise TimekprError(message or "setTimeLimitForDays rejected")

    async def set_playtime_limits_for_days(self, username: str, limits: list[int]) -> None:
        # D-Bus setPlayTimeLimitsForDays(s username, ai limits) — always 7 values, Monday first.
        result, message = await self._call(
            "call_set_play_time_limits_for_days", username, [int(v) for v in limits]
        )
        if result != 0:
            raise TimekprError(message or "setPlayTimeLimitsForDays rejected")
