import re

from sqlalchemy import func, select

from app.models import Expense, RefreshToken, User
from tests.conftest import FOOD, Api, error_code, register


def test_register_returns_tokens_and_normalised_user(client):
    api = Api(client)
    r = api.post("/auth/register", json={"email": "  Priya@Example.COM ", "password": "longenough"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 15 * 60
    assert body["access_token"] and body["refresh_token"]
    assert body["user"]["email"] == "priya@example.com"
    assert body["user"]["timezone"] == "Asia/Kolkata"
    assert body["user"]["currency"] == "INR"
    assert body["user"]["cycle_start_day"] == 1
    assert "password_hash" not in body["user"]
    assert re.match(r"^[0-9A-HJKMNP-TV-Z]{4}(-[0-9A-HJKMNP-TV-Z]{4}){2}$", body["recovery_key"])
    assert body["user"]["has_recovery_key"] is True
    assert "recovery_key_hash" not in body["user"]


def test_duplicate_email_is_case_insensitive(client, alice):
    r = Api(client).post("/auth/register", json={"email": "ALICE@example.com", "password": "x" * 8})
    assert r.status_code == 409
    assert error_code(r) == "email_taken"


def test_register_validation(client):
    api = Api(client)
    short = api.post("/auth/register", json={"email": "a@example.com", "password": "short"})
    assert short.status_code == 422
    assert short.json()["error"]["code"] == "validation_error"
    # 40 characters but 80 bytes: bcrypt would silently truncate, so we reject.
    too_long = api.post("/auth/register", json={"email": "a@example.com", "password": "é" * 40})
    assert too_long.status_code == 422
    bad_tz = api.post(
        "/auth/register",
        json={"email": "a@example.com", "password": "x" * 8, "timezone": "Mars/Olympus"},
    )
    assert bad_tz.status_code == 422
    bad_email = api.post("/auth/register", json={"email": "not-an-email", "password": "x" * 8})
    assert bad_email.status_code == 422


def test_login_success_and_failures_share_one_error(client, alice):
    api = Api(client)
    ok = api.post("/auth/login", json={"email": "Alice@Example.com", "password": "correct horse 1"})
    assert ok.status_code == 200
    assert ok.json()["user"]["id"] == alice.user["id"]

    wrong = api.post("/auth/login", json={"email": "alice@example.com", "password": "nope"})
    unknown = api.post("/auth/login", json={"email": "ghost@example.com", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert error_code(wrong) == error_code(unknown) == "invalid_credentials"
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_protected_routes_need_a_valid_token(client, alice):
    anonymous = Api(client).get("/me")
    assert anonymous.status_code == 401
    assert anonymous.headers["www-authenticate"] == "Bearer"
    assert Api(client, token="garbage").get("/me").status_code == 401
    assert alice.get("/me").json()["email"] == "alice@example.com"


def test_access_token_expires(clock, alice):
    clock.advance(minutes=14, seconds=59)
    assert alice.get("/me").status_code == 200
    clock.advance(seconds=1)
    r = alice.get("/me")
    assert r.status_code == 401
    assert error_code(r) == "token_invalid"


def test_refresh_token_is_not_accepted_as_access_token(client, alice):
    assert Api(client, token=alice.refresh_token).get("/me").status_code == 401


def test_refresh_rotates_and_reuse_revokes_every_session(client, clock, alice):
    api = Api(client)
    first = alice.refresh_token
    clock.advance(minutes=20)
    r = api.post("/auth/refresh", json={"refresh_token": first})
    assert r.status_code == 200, r.text
    second = r.json()["refresh_token"]
    assert second != first
    assert Api(client, r.json()["access_token"]).get("/me").status_code == 200

    reused = api.post("/auth/refresh", json={"refresh_token": first})
    assert reused.status_code == 401
    assert error_code(reused) == "refresh_reused"
    # The legitimate newer token is revoked too: theft response signs everyone out.
    assert api.post("/auth/refresh", json={"refresh_token": second}).status_code == 401


def test_refresh_token_expires(client, clock, alice):
    clock.advance(days=30)
    r = Api(client).post("/auth/refresh", json={"refresh_token": alice.refresh_token})
    assert r.status_code == 401
    assert error_code(r) == "refresh_expired"


def test_unknown_refresh_token(client):
    r = Api(client).post("/auth/refresh", json={"refresh_token": "x" * 43})
    assert r.status_code == 401
    assert error_code(r) == "refresh_invalid"


def test_logout_revokes_refresh_token_and_is_idempotent(client, alice):
    api = Api(client)
    assert api.post("/auth/logout", json={"refresh_token": alice.refresh_token}).status_code == 204
    assert api.post("/auth/logout", json={"refresh_token": alice.refresh_token}).status_code == 204
    assert api.post("/auth/refresh", json={"refresh_token": alice.refresh_token}).status_code == 401


def test_refresh_tokens_are_stored_hashed(app, alice):
    with app.state.session_factory() as db:
        stored = db.scalars(select(RefreshToken.token_hash)).all()
    assert alice.refresh_token not in stored
    assert all(len(h) == 64 for h in stored)


def test_patch_me(alice):
    body = alice.ok(
        "PATCH", "/me", json={"timezone": "Asia/Dubai", "cycle_start_day": 25, "display_name": "A"}
    )
    assert (body["timezone"], body["cycle_start_day"], body["display_name"]) == (
        "Asia/Dubai",
        25,
        "A",
    )
    assert alice.patch("/me", json={"cycle_start_day": 32}).status_code == 422
    assert alice.patch("/me", json={"timezone": "Nowhere/Land"}).status_code == 422
    null = alice.patch("/me", json={"cycle_start_day": None})
    assert null.status_code == 422
    assert error_code(null) == "null_not_allowed"
    assert alice.ok("PATCH", "/me", json={"display_name": None})["display_name"] is None


def test_delete_account_requires_password_and_removes_all_data(app, client, alice):
    alice.ok("POST", "/expenses", 201, json={"amount_paise": 5000, "category_id": FOOD})
    alice.ok("POST", "/categories", 201, json={"name": "Chai"})

    wrong = alice.post("/me/delete", json={"password": "wrong"})
    assert wrong.status_code == 401

    assert alice.post("/me/delete", json={"password": "correct horse 1"}).status_code == 204
    assert alice.get("/me").status_code == 401
    login = Api(client).post(
        "/auth/login", json={"email": "alice@example.com", "password": "correct horse 1"}
    )
    assert login.status_code == 401
    with app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0
        assert db.scalar(select(func.count()).select_from(Expense)) == 0
        assert db.scalar(select(func.count()).select_from(RefreshToken)) == 0


def test_two_users_can_register(client):
    a = register(client, "one@example.com")
    b = register(client, "two@example.com")
    assert a.user["id"] != b.user["id"]
