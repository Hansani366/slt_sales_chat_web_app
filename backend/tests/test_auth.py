"""Login and roles and accounts (FR-001 to FR-006, NFR-010)."""

from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from slt_chat_api import config, emailer
from slt_chat_api.db import SessionLocal
from slt_chat_api.main import app
from slt_chat_api.models import User
from slt_chat_api.security import COOKIE_NAME

from .conftest import PASSWORD, login, make_user


def test_login_and_me():  # TC-001
    client = login("ann@example.lk")
    res = client.get("/api/auth/me")
    assert res.status_code == 200
    assert res.json()["role"] == "sales_person"
    cookie = res.headers["set-cookie"]
    assert "HttpOnly" in cookie and f"Max-Age={config.SESSION_IDLE_MINUTES * 60}" in cookie


def test_wrong_password_and_hash_only():  # NFR-010
    make_user("bob@example.lk")
    res = TestClient(app).post("/api/auth/login", json={"email": "bob@example.lk", "password": "wrong-password"})
    assert res.status_code == 401
    with SessionLocal() as db:
        stored = db.query(User).filter_by(email="bob@example.lk").one().password_hash
    assert PASSWORD not in stored and stored.startswith("$2")


def test_each_role_sees_only_its_own_pages():  # TC-002
    sales = login("s@example.lk", "sales_person")
    manager = login("m@example.lk", "sales_manager")
    admin = login("a@example.lk", "admin")
    assert sales.get("/api/reports/summary").status_code == 403
    assert sales.get("/api/admin/users").status_code == 403
    assert manager.get("/api/reports/summary").status_code == 200
    assert manager.get("/api/admin/users").status_code == 403
    assert admin.get("/api/reports/summary").status_code == 200
    assert admin.get("/api/admin/users").status_code == 200


def test_admin_creates_user_who_logs_in():  # TC-003
    admin = login("a@example.lk", "admin")
    res = admin.post(
        "/api/admin/users",
        json={"email": "New@Example.lk", "full_name": "New Person", "role": "sales_person", "password": "a-long-password"},
    )
    assert res.status_code == 201
    assert admin.post("/api/admin/users", json={**res.json(), "password": "a-long-password"}).status_code == 409
    res = TestClient(app).post("/api/auth/login", json={"email": "new@example.lk", "password": "a-long-password"})
    assert res.status_code == 200


def test_disabled_user_is_logged_out_at_once():  # TC-004 and the week 12 fix
    admin = login("a@example.lk", "admin")
    user = login("leaver@example.lk")
    assert user.get("/api/chats").status_code == 200
    user_id = user.get("/api/auth/me").json()["id"]
    assert admin.patch(f"/api/admin/users/{user_id}", json={"is_active": False}).status_code == 200
    assert user.get("/api/chats").status_code == 401  # the old cookie no longer works
    res = TestClient(app).post("/api/auth/login", json={"email": "leaver@example.lk", "password": PASSWORD})
    assert res.status_code == 403


def test_admin_cannot_disable_self():
    admin = login("a@example.lk", "admin")
    me = admin.get("/api/auth/me").json()
    assert admin.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}).status_code == 400


def test_password_reset(monkeypatch):  # TC-005
    sent = []
    monkeypatch.setattr(emailer, "send", lambda to, subject, body: sent.append(body))
    make_user("forgot@example.lk")
    client = TestClient(app)
    assert client.post("/api/auth/forgot", json={"email": "forgot@example.lk"}).status_code == 200
    assert client.post("/api/auth/forgot", json={"email": "nobody@example.lk"}).status_code == 200  # same answer
    assert len(sent) == 1
    token = sent[0].split("token=")[1].split()[0]
    assert client.post("/api/auth/reset", json={"token": token, "password": "my-new-password"}).status_code == 200
    assert client.post("/api/auth/reset", json={"token": token, "password": "another-password"}).status_code == 400
    res = client.post("/api/auth/login", json={"email": "forgot@example.lk", "password": "my-new-password"})
    assert res.status_code == 200


def test_expired_session_is_refused():  # TC-006
    user = make_user("idle@example.lk")
    old = datetime.now(timezone.utc) - timedelta(minutes=1)
    token = jwt.encode({"sub": str(user.id), "exp": old}, config.JWT_SECRET, algorithm="HS256")
    client = TestClient(app, cookies={COOKIE_NAME: token})
    assert client.get("/api/auth/me").json()["detail"] == "session_expired"


def test_logout():
    client = login("out@example.lk")
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
