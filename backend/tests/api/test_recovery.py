"""Recovery key: shown once at sign-up, the only way back in without email.
Frozen at Wed 4 Nov 2026 12:00 IST."""

import re

from sqlalchemy import select

from app.models import User
from tests.conftest import Api, error_code

KEY = re.compile(r"^[0-9A-HJKMNP-TV-Z]{4}(-[0-9A-HJKMNP-TV-Z]{4}){2}$")
NEW = "brand new pass"


def sign_up(client, email="alice@example.com", password="correct horse 1"):
    r = Api(client).post("/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()


def recover(client, email, key, new_password=NEW):
    return Api(client).post(
        "/auth/recover",
        json={"email": email, "recovery_key": key, "new_password": new_password},
    )


def login(client, email, password):
    return Api(client).post("/auth/login", json={"email": email, "password": password})


def test_key_is_stored_hashed(app, client):
    key = sign_up(client)["recovery_key"]
    with app.state.session_factory() as db:
        stored = db.scalar(select(User.recovery_key_hash))
    assert stored.startswith("$2")
    assert key.replace("-", "") not in stored


def test_recover_signs_in_with_a_new_password_and_a_new_key(client):
    key = sign_up(client)["recovery_key"]
    r = recover(client, "alice@example.com", key)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["access_token"]
    assert KEY.match(body["recovery_key"]) and body["recovery_key"] != key
    assert login(client, "alice@example.com", "correct horse 1").status_code == 401
    assert login(client, "alice@example.com", NEW).status_code == 200
    again = recover(client, "alice@example.com", key)
    assert again.status_code == 401 and error_code(again) == "invalid_recovery"


def test_recover_signs_out_other_devices(client):
    body = sign_up(client)
    assert recover(client, "alice@example.com", body["recovery_key"]).status_code == 200
    r = Api(client).post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert r.status_code == 401


def test_after_recovery_an_old_token_cant_sign_out_the_new_session(client):
    body = sign_up(client)
    mine = recover(client, "alice@example.com", body["recovery_key"]).json()["refresh_token"]
    api = Api(client)
    for _ in range(2):  # e.g. the old phone, or whoever holds its token, trying again
        stale = api.post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
        assert stale.status_code == 401 and error_code(stale) == "refresh_revoked"
    assert api.post("/auth/refresh", json={"refresh_token": mine}).status_code == 200


def test_key_is_accepted_as_people_type_it(client):
    key = sign_up(client)["recovery_key"]
    typed = key.lower().replace("-", " ").replace("0", "o").replace("1", "l")
    assert recover(client, " Alice@Example.COM ", typed).status_code == 200


def test_wrong_key_unknown_email_and_no_key_look_the_same(app, client):
    key = sign_up(client)["recovery_key"]
    wrong = "0000-0000-0000" if key != "0000-0000-0000" else "1111-1111-1111"
    expected = {"error": {"code": "invalid_recovery", "message": "Incorrect email or recovery key"}}
    bodies = [
        recover(client, "alice@example.com", wrong),
        recover(client, "nobody@example.com", key),
    ]
    with app.state.session_factory() as db:
        db.scalar(select(User)).recovery_key_hash = None
        db.commit()
    bodies.append(recover(client, "alice@example.com", key))
    for r in bodies:
        assert r.status_code == 401
        assert r.json() == expected


def test_recover_has_its_own_lock(client):
    key = sign_up(client)["recovery_key"]
    for _ in range(5):
        assert recover(client, "alice@example.com", "0000-0000-000X").status_code == 401
    r = recover(client, "alice@example.com", key)
    assert r.status_code == 429 and error_code(r) == "too_many_attempts"
    assert login(client, "alice@example.com", "correct horse 1").status_code == 200


def test_login_lock_does_not_block_recovery_and_recovery_clears_it(client):
    key = sign_up(client)["recovery_key"]
    for _ in range(5):
        assert login(client, "alice@example.com", "wrong password").status_code == 401
    assert login(client, "alice@example.com", "correct horse 1").status_code == 429
    assert recover(client, "alice@example.com", key).status_code == 200
    assert login(client, "alice@example.com", NEW).status_code == 200


def test_recover_validates_the_new_password(client):
    key = sign_up(client)["recovery_key"]
    assert recover(client, "alice@example.com", key, new_password="short").status_code == 422
