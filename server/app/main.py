"""FastAPI application: auth, user status, time adjustments, static web build.

Run in production (as root on wobbly):

    uvicorn app.main:create_app_from_env --factory \
        --host 0.0.0.0 --port 443 \
        --ssl-certfile /etc/timekpr-api/cert.pem \
        --ssl-keyfile /etc/timekpr-api/key.pem

Config file path is read from TIMEKPR_API_CONFIG (default /etc/timekpr-api/config.yaml).
"""

from __future__ import annotations

import asyncio
import secrets
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi import Path as FastAPIPath  # aliased: pathlib.Path is used below
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from .auth import Auth, LoginRateLimiter
from .config import Settings, load_settings
from .fake_backend import FakeTimekpr
from .models import (
    LoginRequest,
    LoginResponse,
    NotifyRequest,
    NotifyResponse,
    StatusResponse,
    TimeAdjustRequest,
    UserStatus,
    UserSummary,
    WeeklyLimitRequest,
)
from .notify import NotifyError, logged_in_desktop_users, send_desktop_notification
from .timekpr import DBusTimekpr, TimekprBackend, TimekprError, UserStatus as TkUserStatus

API_VERSION = "0.1.0"
_api_prefix = "/api/v1"

# timekprd recomputes some in-memory values — notably the playtime-left of
# ONLINE users — only on its poll cycle (~3 s, /etc/timekpr/timekpr.conf):
# setPlayTimeLeft refreshes the spent balance immediately, but the "left"
# value is recalculated later by the daemon's poll loop (recalculateTimeLeft,
# daemon.py). A re-read immediately after a change can therefore return the
# pre-change value. After a mutation we re-read briefly until the adjusted
# value moves (bounded to ~2 poll cycles), so the API response — and thus
# the app UI — reflects the daemon-confirmed new state. Backends that apply
# changes synchronously (fake backend, offline users) settle on the first
# re-read and pay no delay.
_SETTLE_MAX_ATTEMPTS = 7    # initial re-read + up to 6 retries
_SETTLE_DELAY_SECONDS = 1.0


def _to_summary(status: TkUserStatus) -> UserSummary:
    return UserSummary(
        username=status.username,
        display_name=status.display_name,
        logged_in=status.logged_in,
        time_left_seconds=status.time_left_seconds,
        playtime_left_seconds=status.playtime_left_seconds,
        daily_limit_seconds=status.daily_limit_seconds,
    )


def _to_status(status: TkUserStatus) -> UserStatus:
    return UserStatus(
        **_to_summary(status).model_dump(),
        playtime_enabled=status.playtime_enabled,
        playtime_limit_seconds=status.playtime_limit_seconds,
        limits_per_weekdays=status.limits_per_weekdays,
        playtime_limits_per_weekdays=status.playtime_limits_per_weekdays,
        allowed_weekdays=status.allowed_weekdays,
        lockout_type=status.lockout_type,
    )


def _timekpr_version() -> str:
    try:
        out = subprocess.run(
            ["dpkg-query", "-W", "-f=${Version}", "timekpr-next"],
            capture_output=True, text=True, timeout=5,
        )
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def create_app(settings: Settings, backend: TimekprBackend) -> FastAPI:
    auth = Auth(settings.token_secret or "", settings.token_ttl_seconds)
    rate_limiter = LoginRateLimiter()
    bearer = HTTPBearer(auto_error=False)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield  # backend connects lazily on first use

    app = FastAPI(title="timekpr-api", version=API_VERSION, lifespan=lifespan)

    # The Android app (Capacitor WebView) serves its page from https://localhost,
    # making its API calls cross-origin. Allow those origins explicitly; the web
    # dashboard is served same-origin and needs no CORS. Auth still requires the
    # bearer token — CORS is not an auth mechanism.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "https://localhost",  # Capacitor WebView origin (Android app)
            "http://localhost",
            "capacitor://localhost",
            "ionic://localhost",
        ],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    def current_session(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    ) -> str:
        if credentials is None:
            raise HTTPException(status_code=401, detail="missing bearer token")
        sid = auth.verify_token(credentials.credentials)
        if sid is None:
            raise HTTPException(status_code=401, detail="invalid or expired token")
        return sid

    def allowed_username(username: str) -> str:
        if username not in settings.users:
            # Not in the API's allowlist — invisible, even if timekpr knows the user.
            raise HTTPException(status_code=404, detail="user not found")
        return username

    async def get_status_or_404(username: str) -> TkUserStatus:
        try:
            status = await backend.get_user(username)
        except TimekprError as e:
            raise HTTPException(status_code=503, detail=f"timekpr error: {e}")
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"timekpr backend error: {type(e).__name__}: {e}")
        if status is None:
            raise HTTPException(status_code=404, detail="user not found in timekpr")
        return status

    async def settled_status(username: str, field: str, previous: object) -> TkUserStatus:
        """Re-read status until `field` moves away from `previous` (bounded).

        See _SETTLE_MAX_ATTEMPTS: works around timekprd applying some changes
        (online users' playtime-left) only on its next poll cycle.
        """
        status = await get_status_or_404(username)
        for _ in range(_SETTLE_MAX_ATTEMPTS - 1):
            if getattr(status, field) != previous:
                break
            await asyncio.sleep(_SETTLE_DELAY_SECONDS)
            status = await get_status_or_404(username)
        return status

    # ---------- auth ----------

    @app.post(f"{_api_prefix}/auth/login", response_model=LoginResponse)
    def login(body: LoginRequest, request: Request) -> LoginResponse:
        client_ip = request.client.host if request.client else "unknown"
        if rate_limiter.is_blocked(client_ip):
            raise HTTPException(status_code=429, detail="too many failed logins, try again later")
        if not auth.check_password(body.password, settings.password):
            rate_limiter.register_failure(client_ip)
            raise HTTPException(status_code=401, detail="wrong password")
        rate_limiter.register_success(client_ip)
        sid = secrets.token_urlsafe(16)
        return LoginResponse(
            token=auth.create_token(sid),
            expires_in=settings.token_ttl_seconds,
        )

    # ---------- status & users ----------

    @app.get(f"{_api_prefix}/status", response_model=StatusResponse)
    def status(_: str = Depends(current_session)) -> StatusResponse:
        return StatusResponse(
            server=settings.server_name,
            api_version=API_VERSION,
            timekpr_version=_timekpr_version(),
        )

    @app.get(f"{_api_prefix}/users", response_model=list[UserSummary])
    async def list_users(_: str = Depends(current_session)) -> list[UserSummary]:
        try:
            known = dict(await backend.list_users())
        except TimekprError as e:
            raise HTTPException(status_code=503, detail=f"timekpr error: {e}")
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"timekpr backend error: {type(e).__name__}: {e}")
        summaries: list[UserSummary] = []
        for username in settings.users:
            if username not in known:
                continue  # allowlist user not configured in timekpr — skip
            status = await get_status_or_404(username)
            summaries.append(_to_summary(status))
        return summaries

    @app.get(f"{_api_prefix}/users/{{username}}", response_model=UserStatus)
    async def get_user(username: str = Depends(allowed_username), _: str = Depends(current_session)) -> UserStatus:
        return _to_status(await get_status_or_404(username))

    # ---------- modifying time ----------

    async def _adjust(username: str, body: TimeAdjustRequest, playtime: bool) -> UserStatus:
        operation, seconds = body.to_operation()
        field = "playtime_left_seconds" if playtime else "time_left_seconds"
        previous = getattr(await get_status_or_404(username), field)
        try:
            if playtime:
                await backend.set_playtime_left(username, operation, seconds)
            else:
                await backend.set_time_left(username, operation, seconds)
        except TimekprError as e:
            raise HTTPException(status_code=409, detail=f"timekpr rejected the change: {e}")
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"timekpr backend error: {type(e).__name__}: {e}")
        # Re-read until the daemon-confirmed state reflects the change (the
        # daemon may apply it only on its next poll cycle — see module note).
        return _to_status(await settled_status(username, field, previous))

    @app.post(f"{_api_prefix}/users/{{username}}/time-left", response_model=UserStatus)
    async def adjust_time_left(
        body: TimeAdjustRequest,
        username: str = Depends(allowed_username),
        _: str = Depends(current_session),
    ) -> UserStatus:
        return await _adjust(username, body, playtime=False)

    @app.post(f"{_api_prefix}/users/{{username}}/playtime-left", response_model=UserStatus)
    async def adjust_playtime_left(
        body: TimeAdjustRequest,
        username: str = Depends(allowed_username),
        _: str = Depends(current_session),
    ) -> UserStatus:
        return await _adjust(username, body, playtime=True)

    # ---------- modifying weekly limits ----------

    async def _set_weekly_limit(
        username: str, weekday: int, body: WeeklyLimitRequest, playtime: bool
    ) -> UserStatus:
        """Set one weekday's limit; the daemon always expects all 7 days."""
        field = "playtime_limits_per_weekdays" if playtime else "limits_per_weekdays"
        current = await get_status_or_404(username)
        previous = list(getattr(current, field))
        limits = (previous + [0] * 7)[:7]  # pad/truncate to exactly 7 (Monday first)
        limits[weekday - 1] = body.value_seconds
        try:
            if playtime:
                await backend.set_playtime_limits_for_days(username, limits)
            else:
                await backend.set_time_limits_for_days(username, limits)
        except TimekprError as e:
            raise HTTPException(status_code=409, detail=f"timekpr rejected the change: {e}")
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"timekpr backend error: {type(e).__name__}: {e}")
        return _to_status(await settled_status(username, field, previous))

    @app.put(f"{_api_prefix}/users/{{username}}/weekly-limits/{{weekday}}", response_model=UserStatus)
    async def set_weekly_limit(
        body: WeeklyLimitRequest,
        username: str = Depends(allowed_username),
        weekday: int = FastAPIPath(ge=1, le=7),  # 1 = Monday ... 7 = Sunday
        _: str = Depends(current_session),
    ) -> UserStatus:
        return await _set_weekly_limit(username, weekday, body, playtime=False)

    @app.put(f"{_api_prefix}/users/{{username}}/playtime-weekly-limits/{{weekday}}", response_model=UserStatus)
    async def set_playtime_weekly_limit(
        body: WeeklyLimitRequest,
        username: str = Depends(allowed_username),
        weekday: int = FastAPIPath(ge=1, le=7),
        _: str = Depends(current_session),
    ) -> UserStatus:
        return await _set_weekly_limit(username, weekday, body, playtime=True)

    # ---------- desktop notifications ----------

    @app.post(f"{_api_prefix}/notify", response_model=NotifyResponse)
    async def notify(body: NotifyRequest, _: str = Depends(current_session)) -> NotifyResponse:
        """Pop up a message on the machine for whoever is graphically logged in."""
        try:
            targets = await asyncio.to_thread(logged_in_desktop_users)
        except NotifyError as e:
            raise HTTPException(status_code=503, detail=f"cannot list sessions: {e}")
        sent_to: list[str] = []
        failed: list[str] = []
        for username, uid in targets:
            try:
                await asyncio.to_thread(
                    send_desktop_notification,
                    username, uid, body.title, body.message, body.important,
                )
                sent_to.append(username)
            except NotifyError as e:
                failed.append(f"{username}: {e}")
        return NotifyResponse(sent_to=sent_to, failed=failed)

    # ---------- static web build (client/dist, Vite + React output) ----------

    static_dir = Path(settings.static_dir) if settings.static_dir else None
    if static_dir and static_dir.is_dir():
        index = static_dir / "index.html"

        @app.get("/", include_in_schema=False)
        def web_index() -> FileResponse:
            return FileResponse(index)

        @app.get("/{full_path:path}", include_in_schema=False)
        def web_spa(full_path: str) -> FileResponse:
            candidate = (static_dir / full_path).resolve()
            if candidate.is_file() and str(candidate).startswith(str(static_dir.resolve())):
                return FileResponse(candidate)
            return FileResponse(index)  # SPA route fallback

    return app


def create_app_from_env() -> FastAPI:
    """uvicorn --factory entry point (production)."""
    settings = load_settings()
    if settings.timekpr_backend == "fake":
        backend: TimekprBackend = FakeTimekpr()
    else:
        backend = DBusTimekpr()
    return create_app(settings, backend)
