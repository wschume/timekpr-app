"""Request/response models for the REST API."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

MAX_ABSOLUTE_SECONDS = 24 * 3600   # set-absolute: up to 24 h
MAX_DELTA_SECONDS = 24 * 3600       # add/remove: up to ±24 h


class LoginRequest(BaseModel):
    password: str


class LoginResponse(BaseModel):
    token: str
    expires_in: int


class StatusResponse(BaseModel):
    server: str
    api_version: str
    timekpr_version: str


class UserSummary(BaseModel):
    username: str
    display_name: str
    logged_in: bool
    time_left_seconds: int | None
    playtime_left_seconds: int | None
    daily_limit_seconds: int | None


class UserStatus(UserSummary):
    playtime_enabled: bool
    playtime_limit_seconds: int | None
    limits_per_weekdays: list[int]
    playtime_limits_per_weekdays: list[int]
    allowed_weekdays: list[int]
    lockout_type: str | None


class TimeAdjustRequest(BaseModel):
    """Exactly one of delta_seconds (add/remove) or value_seconds (set absolute)."""

    delta_seconds: int | None = None
    value_seconds: int | None = None

    @model_validator(mode="after")
    def _check_exactly_one_and_bounds(self) -> "TimeAdjustRequest":
        if (self.delta_seconds is None) == (self.value_seconds is None):
            raise ValueError("provide exactly one of delta_seconds or value_seconds")
        if self.delta_seconds is not None and abs(self.delta_seconds) > MAX_DELTA_SECONDS:
            raise ValueError(f"delta_seconds must be within ±{MAX_DELTA_SECONDS}")
        if self.value_seconds is not None and not 0 <= self.value_seconds <= MAX_ABSOLUTE_SECONDS:
            raise ValueError(f"value_seconds must be within 0..{MAX_ABSOLUTE_SECONDS}")
        return self

    def to_operation(self) -> tuple[str, int]:
        """Map to the timekpr D-Bus operation: '+' / '-' / '='."""
        if self.value_seconds is not None:
            return "=", self.value_seconds
        assert self.delta_seconds is not None
        if self.delta_seconds >= 0:
            return "+", self.delta_seconds
        return "-", -self.delta_seconds


class WeeklyLimitRequest(BaseModel):
    """Absolute limit for a single weekday (0 = no limit that day)."""

    value_seconds: int

    @model_validator(mode="after")
    def _check_bounds(self) -> "WeeklyLimitRequest":
        if not 0 <= self.value_seconds <= MAX_ABSOLUTE_SECONDS:
            raise ValueError(f"value_seconds must be within 0..{MAX_ABSOLUTE_SECONDS}")
        return self


class NotifyRequest(BaseModel):
    """A message to pop up on the machine for whoever is logged in."""

    message: str = Field(min_length=1, max_length=500)
    title: str = Field(default="Timekpr Remote", min_length=1, max_length=100)
    important: bool = False  # critical urgency, stays until dismissed, with icon


class NotifyResponse(BaseModel):
    sent_to: list[str]
    failed: list[str]
