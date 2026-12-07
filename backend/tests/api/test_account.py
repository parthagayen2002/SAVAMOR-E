"""Signed-in account changes: password, a new recovery key, and the lock on their password checks.
Frozen at Wed 4 Nov 2026 12:00 IST."""

import re

from sqlalchemy import select

from app.models import User
from tests.conftest import Api, error_code

KEY = re.compile(r"^[0-9A-HJKMNP-TV-Z]{4}(-[0-9A-HJKMNP-TV-Z]{4}){2}$")
OLD = "correct horse 1"


def login(client, password, email="alice@example.com"):
    return Api(client).post("/auth/login", json={"email": email, "password": password})


def test_change_password_keeps_this_device_and_signs_out_the_others(client, alice):
    other = Api(client)
    body = login(client, OLD).json()
    other.refresh_token = body["refresh_token"]

    r = alice.post("/me/password", json={"current_password": OLD, "new_password": "new pass 123"})
    assert r.status_code == 200, r.text
    alice.token = r.json()["access_token"]
    assert alice.get("/me").status_code == 200

    for token in (alice.refresh_token, other.refresh_token):
        assert Api(client).post("/auth/refresh", json={"refresh_token": token}).status_code == 401
    assert login(client, "new pass 123").status_code == 200
    assert login(client, OLD).status_code == 401


def test_change_password_this_device_stays_signed_in_when_another_device_refreshes(client, alice):
    other = login(client, OLD).json()["refresh_token"]
    r = alice.post("/me/password", json={"current_password": OLD, "new_password": "new pass 123"})
    mine = r.json()["refresh_token"]

    api = Api(client)
    stale = api.post("/auth/refresh", json={"refresh_token": other})
    assert stale.status_code == 401 and error_code(stale) == "refresh_revoked"
    assert api.post("/auth/refresh", json={"refresh_token": mine}).status_code == 200


def test_change_password_wrong_current(client, alice):
    for _ in range(5):
        r = alice.post("/me/password", json={"current_password": "nope", "new_password": "x" * 8})
        assert r.status_code == 401 and error_code(r) == "invalid_credentials"
    assert login(client, OLD).status_code == 429


def test_change_password_same_password(alice):
    r = alice.post("/me/password", json={"current_password": OLD, "new_password": OLD})
    assert r.status_code == 422
    assert r.json()["error"] == {"code": "same_password", "message": "Choose a different password."}


def test_new_recovery_key(client):
    first = Api(client).post("/auth/register", json={"email": "a@example.com", "password": OLD})
    old_key = first.json()["recovery_key"]
    api = Api(client, first.json()["access_token"])

    assert api.post("/me/recovery-key", json={"password": "nope"}).status_code == 401
    r = api.post("/me/recovery-key", json={"password": OLD})
    assert r.status_code == 200
    new_key = r.json()["recovery_key"]
    assert KEY.match(new_key) and new_key != old_key

    def recover(key):
        body = {"email": "a@example.com", "recovery_key": key, "new_password": "brand new pass"}
        return Api(client).post("/auth/recover", json=body)

    assert recover(old_key).status_code == 401
    assert recover(new_key).status_code == 200


def test_new_key_for_an_account_that_had_none(app, alice):
    with app.state.session_factory() as db:
        db.scalar(select(User)).recovery_key_hash = None
        db.commit()
    assert alice.ok("GET", "/me")["has_recovery_key"] is False
    alice.ok("POST", "/me/recovery-key", json={"password": OLD})
    assert alice.ok("GET", "/me")["has_recovery_key"] is True


def test_delete_is_refused_while_login_is_locked(alice):
    for _ in range(5):
        assert alice.post("/me/delete", json={"password": "nope"}).status_code == 401
    r = alice.post("/me/delete", json={"password": OLD})
    assert r.status_code == 429 and error_code(r) == "too_many_attempts"
    assert alice.get("/me").status_code == 200
