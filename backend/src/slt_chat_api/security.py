"""Passwords and login sessions and role checks.

The session is a JWT in an httpOnly cookie. It lasts SESSION_IDLE_MINUTES and
every request renews it. So a user who does nothing for 30 minutes is logged
out (FR-006). Every request also reads the user row. So a disabled user is
logged out at once (FR-004). The diary of week 12 records why.
"""

import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from . import config
from .db import get_db
from .models import ROLES, User

COOKIE_NAME = "slt_session"
ROLE_RANK = {role: rank for rank, role in enumerate(ROLES)}


# ---------- Passwords (NFR-010) ----------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def check_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def new_reset_token() -> str:
    return secrets.token_urlsafe(32)


# ---------- Session cookie ----------
def _secret() -> str:
    if not config.JWT_SECRET:
        raise RuntimeError("Set JWT_SECRET in .env")
    return config.JWT_SECRET


def set_session_cookie(response: Response, user: User) -> None:
    expires = datetime.now(timezone.utc) + timedelta(minutes=config.SESSION_IDLE_MINUTES)
    token = jwt.encode({"sub": str(user.id), "exp": expires}, _secret(), algorithm="HS256")
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=config.SESSION_IDLE_MINUTES * 60,
        httponly=True,
        secure=config.COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


def current_user(request: Request, response: Response, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(401, "not_logged_in")
    try:
        data = jwt.decode(token, _secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "session_expired") from None
    user = db.get(User, int(data["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(401, "account_disabled")
    set_session_cookie(response, user)  # sliding idle timeout
    return user


def require_role(minimum: str):
    """sales_person < sales_manager < admin. Each role can do what the roles before it can."""

    def check(user: User = Depends(current_user)) -> User:
        if ROLE_RANK[user.role] < ROLE_RANK[minimum]:
            raise HTTPException(403, "not_allowed")
        return user

    return check


# ---------- Simple rate limit (ISD-012) ----------
class RateLimiter:
    """Counts hits per key in a sliding window. It lives in memory, so run one API worker."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_s: float = 60.0) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > window_s:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()
