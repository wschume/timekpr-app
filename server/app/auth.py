"""Password login, signed session tokens, and login rate limiting."""

from __future__ import annotations

import hmac
import time
from collections import defaultdict, deque

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

_TOKEN_SALT = "timekpr-api-session"


class Auth:
    def __init__(self, token_secret: str, token_ttl_seconds: int):
        self._serializer = URLSafeTimedSerializer(token_secret, salt=_TOKEN_SALT)
        self._ttl = token_ttl_seconds

    def check_password(self, candidate: str, expected: str) -> bool:
        return hmac.compare_digest(candidate, expected)

    def create_token(self, session_id: str) -> str:
        return self._serializer.dumps({"sid": session_id})

    def verify_token(self, token: str) -> str | None:
        """Return the session id if the token is valid, else None."""
        try:
            data = self._serializer.loads(token, max_age=self._ttl)
        except (BadSignature, SignatureExpired):
            return None
        return str(data.get("sid", ""))


class LoginRateLimiter:
    """Simple in-memory sliding-window rate limiter for failed logins, per client IP."""

    def __init__(self, max_failures: int = 5, window_seconds: float = 60.0):
        self._max_failures = max_failures
        self._window = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def is_blocked(self, client_ip: str) -> bool:
        self._prune(client_ip)
        return len(self._failures[client_ip]) >= self._max_failures

    def register_failure(self, client_ip: str) -> None:
        self._prune(client_ip)
        self._failures[client_ip].append(time.monotonic())

    def register_success(self, client_ip: str) -> None:
        self._failures.pop(client_ip, None)

    def _prune(self, client_ip: str) -> None:
        cutoff = time.monotonic() - self._window
        q = self._failures[client_ip]
        while q and q[0] < cutoff:
            q.popleft()
