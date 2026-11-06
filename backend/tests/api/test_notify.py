"""Morning summary, push devices and the push sender (Phase 5D). Frozen at Wed 4 Nov 2026
12:00 IST (06:30 UTC); the cycle is 1–30 Nov, 27 days left including today."""

import json
from datetime import UTC, date, datetime

import httpx
import pytest
from sqlalchemy import select

from app.models import Device
from app.services import push
from tests.api.test_forecast import expense
from tests.conftest import BILLS, error_code

TOKEN = "ExponentPushToken[abcdefghijklmnop1234]"


def budget(api, paise=2_700_000):
    api.ok("PUT", "/budget-plans", json={"budget_paise": paise, "category_limits": []})


def test_requires_login(client):
    assert client.get("/api/v1/summary/morning").status_code == 401
    assert client.post("/api/v1/devices", json={}).status_code == 401


def test_without_a_budget(alice):
    s = alice.ok("GET", "/summary/morning")
    assert (s["has_budget"], s["safe_to_spend_paise"], s["title"]) == (
        False,
        None,
        "☀️ Good morning",
    )
    assert s["for_date"] == "2026-11-04"


def test_today_matches_home(alice):
    budget(alice)  # ₹27,000 over 27 days = ₹1,000 a day
    expense(alice, 50_000, date(2026, 11, 2))
    s = alice.ok("GET", "/summary/morning")
    home = alice.ok("GET", "/dashboard")["safe_to_spend"]
    assert s["safe_to_spend_paise"] == home["daily_allowance_paise"]
    assert s["title"] == f"☀️ ₹{s['safe_to_spend_paise'] // 100:,} is safe to spend today"
    assert s["body"] == "27 days left in this cycle." and s["days_left"] == 27
    assert s["rephrased"] is False


def test_tomorrow_counts_todays_spending_and_its_bills(alice):
    budget(alice)
    expense(alice, 160_000, date(2026, 11, 4))  # today
    alice.ok(
        "POST",
        "/recurring-expenses",
        201,
        json={"name": "WiFi", "amount_paise": 80_000, "category_id": BILLS, "due_day": 5},
    )
    t = alice.ok("GET", "/summary/morning", params={"day": "tomorrow"})
    # (27,000 − 1,600 spent − 800 WiFi) / 26 days = ₹946.15… → ₹946
    assert t["for_date"] == "2026-11-05" and t["days_left"] == 26
    assert t["safe_to_spend_paise"] == (2_700_000 - 160_000 - 80_000) // 26
    assert t["bills_due"] == [{"name": "WiFi", "amount_paise": 80_000, "bill_type": "bill"}]
    assert t["body"] == "WiFi (₹800) is due today."
    assert t["facts"]["bill_amount"] == "₹800"


def test_over_budget(alice):
    budget(alice, 100_000)
    expense(alice, 300_000, date(2026, 11, 3))
    s = alice.ok("GET", "/summary/morning")
    assert s["deficit_paise"] == 200_000 and s["safe_to_spend_paise"] == 0
    assert s["title"] == "☀️ Nothing extra is safe to spend today"


def test_wishlist_items_ready_by_that_day(alice, clock):
    budget(alice)
    alice.ok("POST", "/wishlist", 201, json={"name": "Shoes", "price_paise": 300_000})
    assert alice.ok("GET", "/summary/morning")["wishlist_ready"] == 0
    # added Wed 12:00, ready Fri 12:00: not by the end of Thursday
    assert alice.ok("GET", "/summary/morning", params={"day": "tomorrow"})["wishlist_ready"] == 0
    clock.advance(days=1)
    alice.relogin()
    t = alice.ok("GET", "/summary/morning", params={"day": "tomorrow"})
    assert t["wishlist_ready"] == 1 and "1 wishlist item is ready to decide." in t["body"]
    assert alice.get("/summary/morning", params={"day": "yesterday"}).status_code == 422


# ---------- devices ----------


def test_register_update_and_move_a_device(alice, bob, app):
    d = alice.ok(
        "POST",
        "/devices",
        json={
            "token": TOKEN,
            "platform": "android",
            "morning_hour": 8,
            "local_until": "2026-11-05",
        },
    )
    assert (d["morning_hour"], d["local_until"], d["last_sent_on"]) == (8, "2026-11-05", None)
    alice.ok("POST", "/devices", json={"token": TOKEN, "platform": "android", "morning_hour": None})
    bob.ok("POST", "/devices", json={"token": TOKEN, "platform": "android", "morning_hour": 7})
    with app.state.session_factory() as db:
        rows = db.scalars(select(Device)).all()
        assert len(rows) == 1 and str(rows[0].user_id) == bob.user["id"]
    alice.ok("DELETE", f"/devices/{TOKEN}", 204)  # not alice's any more: no-op
    bob.ok("DELETE", f"/devices/{TOKEN}", 204)
    with app.state.session_factory() as db:
        assert db.scalars(select(Device)).all() == []


@pytest.mark.parametrize(
    "body",
    [
        {"token": "not-a-token", "platform": "android"},
        {"token": TOKEN, "platform": "windows"},
        {"token": TOKEN, "platform": "ios", "morning_hour": 24},
    ],
)
def test_device_validation(alice, body):
    r = alice.post("/devices", json=body)
    assert r.status_code == 422 and error_code(r) == "validation_error"


# ---------- the sender ----------


def add_device(app, user_id, token, hour, local_until=None, last_sent_on=None):
    import uuid

    with app.state.session_factory() as db:
        db.add(
            Device(
                user_id=uuid.UUID(user_id),
                token=token,
                platform="android",
                morning_hour=hour,
                local_until=local_until,
                last_sent_on=last_sent_on,
            )
        )
        db.commit()


def expo(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


AT_8_IST = datetime(2026, 11, 4, 2, 30, tzinfo=UTC)  # 08:00 in India


def test_only_due_phones_get_the_generic_push(alice, bob, app):
    add_device(app, alice.user["id"], "ExponentPushToken[due-aaaaaaaaaa]", 8)
    add_device(app, alice.user["id"], "ExponentPushToken[otherhour-aaaa]", 9)
    add_device(
        app, bob.user["id"], "ExponentPushToken[covered-bbbbbb]", 8, local_until=date(2026, 11, 4)
    )
    add_device(
        app, bob.user["id"], "ExponentPushToken[sent-cccccccccc]", 8, last_sent_on=date(2026, 11, 4)
    )
    add_device(
        app, bob.user["id"], "ExponentPushToken[stale-ddddddddd]", 8, local_until=date(2026, 11, 3)
    )
    add_device(app, bob.user["id"], "ExponentPushToken[off-eeeeeeeeeee]", None)
    seen = []

    def handler(request):
        seen.extend(json.loads(request.read()))
        return httpx.Response(200, json={"data": [{"status": "ok", "id": "x"}] * 2})

    with app.state.session_factory() as db:
        result = push.send_morning(db, AT_8_IST, expo(handler))
    assert (result.sent, result.failed, result.removed) == (2, 0, 0)
    assert sorted(m["to"] for m in seen) == [
        "ExponentPushToken[due-aaaaaaaaaa]",
        "ExponentPushToken[stale-ddddddddd]",
    ]
    assert all(m["title"] == "☀️ Good morning" and "₹" not in m["body"] for m in seen)
    with app.state.session_factory() as db:
        # sent once per day
        assert push.due_devices(db, AT_8_IST) == []


def test_unregistered_tokens_are_removed_and_errors_counted(alice, app):
    add_device(app, alice.user["id"], "ExponentPushToken[gone-aaaaaaaaa]", 8)
    add_device(app, alice.user["id"], "ExponentPushToken[flaky-aaaaaaaa]", 8)

    def handler(request):
        return httpx.Response(
            200,
            json={
                "data": [
                    {"status": "error", "details": {"error": "DeviceNotRegistered"}},
                    {"status": "error", "details": {"error": "MessageRateExceeded"}},
                ]
            },
        )

    with app.state.session_factory() as db:
        result = push.send_morning(db, AT_8_IST, expo(handler))
        assert (result.sent, result.failed, result.removed) == (0, 1, 1)
        assert [d.token for d in db.scalars(select(Device))] == [
            "ExponentPushToken[flaky-aaaaaaaa]"
        ]


def test_a_failed_request_sends_nothing_and_retries_next_run(alice, app):
    add_device(app, alice.user["id"], "ExponentPushToken[retry-aaaaaaaa]", 8)
    with app.state.session_factory() as db:
        result = push.send_morning(db, AT_8_IST, expo(lambda r: httpx.Response(503)))
        assert (result.sent, result.failed) == (0, 1)
        assert len(push.due_devices(db, AT_8_IST)) == 1


def test_cli_send_morning_push(db_url, capsys, monkeypatch):
    from app import cli
    from app.config import Settings

    settings = Settings(_env_file=None, database_url=db_url, jwt_secret="x" * 40, bcrypt_rounds=4)
    real_client = httpx.Client
    fake = httpx.MockTransport(lambda r: httpx.Response(200, json={"data": []}))
    monkeypatch.setattr("httpx.Client", lambda *a, **kw: real_client(transport=fake))
    assert cli.main(["send-morning-push"], settings) == 0
    assert "Morning push: {'sent': 0, 'failed': 0, 'removed': 0}" in capsys.readouterr().out
