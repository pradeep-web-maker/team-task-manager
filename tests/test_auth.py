import time
import jwt as pyjwt
import pytest
from bson import ObjectId


def test_register_success_and_no_password_leak(auth):
    resp = auth.register(email="  GoggiPradeep5@Gmail.COM ")
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["email"] == "goggipradeep5@gmail.com"
    assert "password" not in body and "password_hash" not in body


def test_register_stores_hash_not_plaintext(app, auth):
    auth.register()
    stored = app.db.users.find_one({"email": "goggipradeep5@gmail.com"})
    assert stored["password_hash"] != "Pradeep@000"
    assert "Pradeep@000" not in stored["password_hash"]


def test_duplicate_email_returns_409(auth):
    assert auth.register().status_code == 201
    assert auth.register(email="GOGGIPRADEEP5@gmail.com").status_code == 409


@pytest.mark.parametrize("payload", [
    {},
    {"name": "Pradeep", "email": "goggipradeep5@gmail.com"},
    {"name": "Pradeep", "email": "goggipradeep5@gmail.com", "password": "short"},
    {"name": "", "email": "goggipradeep5@gmail.com", "password": "Pradeep@000"},
    {"name": "Pradeep", "email": "not-an-email", "password": "Pradeep@000"},
    {"name": 123, "email": "goggipradeep5@gmail.com", "password": "Pradeep@000"},
    {"name": "Pradeep", "email": "goggipradeep5@gmail.com", "password": 12345678},
])
def test_register_validation_errors(client, payload):
    resp = client.post("/api/auth/register", json=payload)
    assert resp.status_code == 400
    assert "error" in resp.get_json()


def test_register_non_object_body(client):
    assert client.post("/api/auth/register", json=["x"]).status_code == 400
    assert client.post("/api/auth/register", data="garbage").status_code == 400


def test_login_success_returns_jwt(auth):
    auth.register()
    resp = auth.login()
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["token_type"] == "Bearer" and body["access_token"]


def test_login_email_is_case_insensitive(auth):
    auth.register()
    assert auth.login(email="GOGGIPRADEEP5@GMAIL.COM").status_code == 200


def test_login_wrong_password_and_unknown_user_return_401(auth):
    auth.register()
    assert auth.login(password="WrongPassword1").status_code == 401
    assert auth.login(email="nobody@pradeep.test").status_code == 401


def test_login_bad_types_return_401(client):
    resp = client.post("/api/auth/login", json={"email": 1, "password": None})
    assert resp.status_code == 401


def test_me_returns_profile_without_hash(client, user_a):
    headers, user_id = user_a
    resp = client.get("/api/auth/me", headers=headers)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["id"] == user_id
    assert body["email"] == "goggipradeep5@gmail.com"
    assert "password_hash" not in body


@pytest.mark.parametrize("path", [
    "/api/auth/me", "/api/projects", "/api/dashboard",
])
def test_protected_endpoints_reject_missing_token(client, path):
    resp = client.get(path)
    assert resp.status_code == 401
    assert "error" in resp.get_json()


def test_invalid_token_rejected(client):
    resp = client.get("/api/auth/me", headers={"Authorization": "Bearer not.a.token"})
    assert resp.status_code == 401
    assert "error" in resp.get_json()


def test_expired_token_rejected(app, client):
    now = int(time.time())
    token = pyjwt.encode(
        {"sub": str(ObjectId()), "iat": now - 7200, "nbf": now - 7200, "exp": now - 3600,
         "jti": "x", "type": "access", "fresh": False},
        app.config["JWT_SECRET_KEY"], algorithm="HS256",
    )
    resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401
    assert "expired" in resp.get_json()["error"].lower()


def test_token_signed_with_wrong_key_rejected(client):
    now = int(time.time())
    token = pyjwt.encode(
        {"sub": str(ObjectId()), "iat": now, "nbf": now, "exp": now + 600,
         "jti": "x", "type": "access", "fresh": False},
        "some-other-secret-key-that-is-long-enough-12345", algorithm="HS256",
    )
    resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401
