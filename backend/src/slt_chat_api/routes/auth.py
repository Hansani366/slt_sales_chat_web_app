"""Login and logout and password reset (FR-001 and FR-005 and FR-006)."""

import logging
from datetime import timedelta

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    Response,
)
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config, emailer
from ..db import get_db
from ..models import PasswordReset, User, utcnow
from ..schemas import UserOut, as_aware
from ..security import (
    check_password,
    clear_session_cookie,
    current_user,
    hash_password,
    limiter,
    new_reset_token,
    set_session_cookie,
    sha256,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
log = logging.getLogger("slt_chat_api.auth")

# bcrypt reads at most 72 bytes. So the limit is 72 characters.
Password = Field(min_length=10, max_length=72)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Password


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    key = f"login:{body.email.lower()}:{request.client.host if request.client else ''}"
    if not limiter.allow(key, config.LOGIN_TRIES_PER_MINUTE):
        raise HTTPException(429, "too_many_tries")
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not check_password(body.password, user.password_hash):
        raise HTTPException(401, "wrong_email_or_password")
    if not user.is_active:
        raise HTTPException(403, "account_disabled")  # FR-004
    set_session_cookie(response, user)
    return user


@router.post("/logout")
def logout(response: Response):
    clear_session_cookie(response)
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.post("/forgot")
def forgot(body: ForgotIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    """Always answer the same. So nobody can test which emails have an account."""
    if not limiter.allow(f"forgot:{request.client.host if request.client else ''}", 5):
        raise HTTPException(429, "too_many_tries")
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is not None and user.is_active:
        token = new_reset_token()
        db.add(
            PasswordReset(
                user_id=user.id,
                token_hash=sha256(token),
                expires_at=utcnow() + timedelta(minutes=config.RESET_TOKEN_MINUTES),
            )
        )
        db.commit()
        link = f"{config.APP_URL.rstrip('/')}/reset-password?token={token}"
        body_text = (
            "Hello.\n\nOpen this link to set a new password for SLT Sales Chat:\n"
            f"{link}\n\nThe link works for {config.RESET_TOKEN_MINUTES} minutes and only once.\n"
            "If you did not ask for it you can ignore this email.\n"
        )
        background.add_task(_send_quietly, user.email, "Reset your SLT Sales Chat password", body_text)
    return {"ok": True}


def _send_quietly(to: str, subject: str, body: str) -> None:
    try:
        emailer.send(to, subject, body)
    except Exception as exc:
        log.error("Password reset email failed: %s", exc.__class__.__name__)


@router.post("/reset")
def reset(body: ResetIn, db: Session = Depends(get_db)):
    row = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == sha256(body.token)))
    if row is None or row.used_at is not None or as_aware(row.expires_at) < utcnow():
        raise HTTPException(400, "reset_link_expired")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(400, "reset_link_expired")
    user.password_hash = hash_password(body.password)
    row.used_at = utcnow()
    db.commit()
    return {"ok": True}
