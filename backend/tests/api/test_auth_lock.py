"""Wrong-password lock: 5 failures for one email within 15 minutes lock it for 15 minutes.
Frozen at Wed 4 Nov 2026 12:00 IST."""

import pytest
from sqlalchemy import func, select

from app.models import AuthFailure
from app.services import auth as auth_service
from tests.conftest import Api, error_code

RIGHT = "correct horse 1"


def login(client, email, password):
    return Api(client).post("/auth/login", json={"email": email, "password": password})


def fail(client, email, times):
    for _ in range(times):
        assert login(client, email, "wrong password").status_code == 401


def test_five_wrong_passwords_lock_the_email_even_for_the_right_one(client, alice):
    fail(client, "alice@example.com", 5)
    r = login(client, "alice@example.com", RIGHT)
    assert r.status_code == 429
    assert error_code(r) == "too_many_attempts"
    assert r.headers["Retry-After"] == "900"
    assert r.json()["error"]["message"] == "Too many tries. Try again in 15 minutes"


def test_lock_ends_fifteen_minutes_after_the_oldest_of_the_five(client, clock, alice):
    fail(client, "alice@example.com", 5)
    clock.advance(minutes=14)
    r = login(client, "alice@example.com", RIGHT)
    assert r.status_code == 429
    assert r.headers["Retry-After"] == "60"
    assert r.json()["error"]["message"].endswith("in 1 minute")
    clock.advance(minutes=1)
    assert login(client, "alice@example.com", RIGHT).status_code == 200


def test_refused_attempts_are_not_counted(client, clock, alice):
    fail(client, "alice@example.com", 5)
    for _ in range(3):
        assert login(client, "alice@example.com", "wrong password").status_code == 429
    clock.advance(minutes=15)
    assert login(client, "alice@example.com", RIGHT).status_code == 200


def test_failures_older_than_fifteen_minutes_do_not_count(client, clock, alice):
    fail(client, "alice@example.com", 4)
    clock.advance(minutes=15)
    fail(client, "alice@example.com", 4)
    assert login(client, "alice@example.com", RIGHT).status_code == 200


def test_right_password_clears_the_count(client, alice):
    fail(client, "alice@example.com", 4)
    assert login(client, "alice@example.com", RIGHT).status_code == 200
    fail(client, "alice@example.com", 4)
    assert login(client, "alice@example.com", RIGHT).status_code == 200


def test_email_case_and_spaces_share_one_counter(client, alice):
    for email in ["alice@example.com", " ALICE@example.com ", "Alice@Example.COM"] * 2:
        if login(client, email, "wrong password").status_code == 429:
            break
    assert login(client, "alice@example.com", RIGHT).status_code == 429


def test_unknown_email_locks_like_a_real_one(client, alice):
    fail(client, "nobody@example.com", 5)
    unknown = login(client, "nobody@example.com", "wrong password")
    fail(client, "alice@example.com", 5)
    known = login(client, "alice@example.com", "wrong password")
    assert unknown.status_code == known.status_code == 429
    assert unknown.json() == known.json()
    assert unknown.headers["Retry-After"] == known.headers["Retry-After"]


def test_old_failures_are_deleted_as_new_ones_arrive(app, client, clock):
    fail(client, "a@example.com", 3)
    clock.advance(minutes=16)
    fail(client, "b@example.com", 1)
    with app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(AuthFailure)) == 1


def tries_seen_during_the_check(app, monkeypatch):
    """Spies on the password check: how many tries the database already holds while it runs,
    as a parallel request would see them."""
    seen = []
    real = auth_service.verify_password

    def spy(plain, hashed):
        with app.state.session_factory() as db:
            seen.append(db.scalar(select(func.count()).select_from(AuthFailure)))
        return real(plain, hashed)

    monkeypatch.setattr(auth_service, "verify_password", spy)
    return seen


@pytest.mark.parametrize(
    "path, body",
    [
        ("/auth/login", {"email": "alice@example.com", "password": "wrong password"}),
        (
            "/auth/recover",
            {
                "email": "alice@example.com",
                "recovery_key": "0000-0000-0000",
                "new_password": "new pass 123",
            },
        ),
        ("/me/delete", {"password": "wrong password"}),
    ],
)
def test_a_try_counts_before_the_password_is_checked(app, monkeypatch, alice, path, body):
    # So parallel tries see each other: 30 at once must not all pass the check of the lock.
    seen = tries_seen_during_the_check(app, monkeypatch)
    assert alice.post(path, json=body).status_code == 401
    assert seen == [1]


def test_right_password_with_the_same_new_password_still_clears_the_count(client, alice):
    for _ in range(4):
        assert alice.post("/me/delete", json={"password": "wrong password"}).status_code == 401
    same = alice.post("/me/password", json={"current_password": RIGHT, "new_password": RIGHT})
    assert same.status_code == 422
    assert alice.post("/me/delete", json={"password": "wrong password"}).status_code == 401
    assert alice.post("/me/recovery-key", json={"password": RIGHT}).status_code == 200
