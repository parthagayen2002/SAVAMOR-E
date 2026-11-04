import csv
import io

import pytest

from tests.conftest import FOOD, SHOPPING, TRANSPORT, error_code


def add(api, amount=18000, category=FOOD, **extra):
    return api.ok(
        "POST", "/expenses", 201, json={"amount_paise": amount, "category_id": category, **extra}
    )


def ids(page):
    return [e["id"] for e in page["items"]]


# ---------- create ----------


def test_create_with_exact_time(alice):
    e = add(
        alice,
        spent_at="2026-11-03T13:15:00+05:30",
        merchant="Swiggy",
        note="lunch",
        tags=["Delivery", "delivery", " work "],
    )
    assert e["amount_paise"] == 18000
    assert e["spent_at"].startswith("2026-11-03T07:45:00")
    assert e["local_date"] == "2026-11-03"
    assert e["time_known"] is True
    assert e["category_name"] == "Food"
    assert e["tags"] == ["delivery", "work"]
    assert (e["kind"], e["source"]) == ("variable", "manual")


def test_create_date_only_is_time_unknown(alice):
    e = add(alice, spent_on="2026-11-02")
    assert e["local_date"] == "2026-11-02"
    assert e["time_known"] is False


def test_naive_time_is_read_in_user_timezone(alice):
    e = add(alice, spent_at="2026-11-04T00:30:00")  # 00:30 IST = previous day 19:00 UTC
    assert e["spent_at"].startswith("2026-11-03T19:00:00")
    assert e["local_date"] == "2026-11-04"


def test_default_time_is_now(alice):
    e = add(alice)
    assert e["spent_at"].startswith("2026-11-04T06:30:00")
    assert e["local_date"] == "2026-11-04"


def test_later_today_is_allowed_but_tomorrow_is_not(alice):
    add(alice, spent_at="2026-11-04T23:59:00+05:30")
    r = alice.post(
        "/expenses", json={"amount_paise": 1, "category_id": FOOD, "spent_on": "2026-11-05"}
    )
    assert r.status_code == 422
    assert error_code(r) == "future_date"


@pytest.mark.parametrize(
    "body",
    [
        {"amount_paise": 0, "category_id": FOOD},
        {"amount_paise": -100, "category_id": FOOD},
        {"amount_paise": 10_000_000_001, "category_id": FOOD},
        {"amount_paise": 100},
        {"amount_paise": 100, "category_id": FOOD, "kind": "lavish"},
        {
            "amount_paise": 100,
            "category_id": FOOD,
            "spent_on": "2026-11-01",
            "spent_at": "2026-11-01T10:00:00Z",
        },
        {"amount_paise": 100, "category_id": FOOD, "tags": [f"t{i}" for i in range(11)]},
        {"amount_paise": 100, "category_id": FOOD, "note": "x" * 501},
    ],
)
def test_create_validation(alice, body):
    r = alice.post("/expenses", json=body)
    assert r.status_code == 422, r.text


def test_unknown_category(alice):
    r = alice.post(
        "/expenses", json={"amount_paise": 1, "category_id": "00000000-0000-0000-0000-000000000000"}
    )
    assert r.status_code == 422
    assert error_code(r) == "category_unknown"


# ---------- list, filters, pagination ----------


def test_list_newest_first_with_cursor_pagination(alice):
    created = [add(alice, spent_at=f"2026-11-0{d}T10:00:00+05:30")["id"] for d in (1, 2, 3, 4)]
    created.append(add(alice, spent_on="2026-10-30")["id"])

    seen, cursor, pages = [], None, 0
    while True:
        params = {"limit": 2} | ({"cursor": cursor} if cursor else {})
        page = alice.ok("GET", "/expenses", params=params)
        seen += ids(page)
        pages += 1
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert pages == 3
    assert seen == [created[3], created[2], created[1], created[0], created[4]]


def test_pagination_breaks_ties_on_identical_timestamps(alice):
    created = {add(alice, spent_at="2026-11-01T10:00:00Z")["id"] for _ in range(3)}
    seen, cursor = [], None
    for _ in range(5):
        page = alice.ok(
            "GET", "/expenses", params={"limit": 1} | ({"cursor": cursor} if cursor else {})
        )
        seen += ids(page)
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert len(seen) == 3 and set(seen) == created


def test_date_filters_use_local_days(alice):
    late_oct = add(alice, spent_at="2026-10-31T23:30:00+05:30")  # 18:00 UTC on 31 Oct
    early_nov = add(alice, spent_at="2026-11-01T00:10:00+05:30")  # 18:40 UTC on 31 Oct
    assert ids(alice.ok("GET", "/expenses", params={"to": "2026-10-31"})) == [late_oct["id"]]
    assert ids(alice.ok("GET", "/expenses", params={"from": "2026-11-01"})) == [early_nov["id"]]
    both = alice.ok("GET", "/expenses", params={"from": "2026-10-31", "to": "2026-11-01"})
    assert len(both["items"]) == 2


def test_filters(alice):
    a = add(
        alice, amount=5000, category=FOOD, merchant="Swiggy", tags=["delivery"], note="50% off deal"
    )
    b = add(alice, amount=20000, category=TRANSPORT, merchant="Uber", kind="variable")
    c = add(alice, amount=99900, category=SHOPPING, merchant="swiggy instamart", kind="one_off")

    def q(**params):
        return set(ids(alice.ok("GET", "/expenses", params=params)))

    assert q(category_id=[FOOD, TRANSPORT]) == {a["id"], b["id"]}
    assert q(kind="one_off") == {c["id"]}
    assert q(tag="DELIVERY") == {a["id"]}
    assert q(merchant="SWIGGY") == {a["id"]}
    assert q(q="swiggy") == {a["id"], c["id"]}
    assert q(q="50%") == {a["id"]}  # % is matched literally, not as a wildcard
    assert q(q="%") == {a["id"]}
    assert q(min_amount_paise=10000, max_amount_paise=50000) == {b["id"]}


def test_list_errors(alice):
    assert error_code(alice.get("/expenses", params={"cursor": "not-a-cursor"})) == "bad_cursor"
    r = alice.get("/expenses", params={"from": "2026-11-05", "to": "2026-11-01"})
    assert error_code(r) == "bad_range"
    assert alice.get("/expenses", params={"limit": 201}).status_code == 422


# ---------- update / delete ----------


def test_patch_partial_update(alice):
    e = add(alice, merchant="Zomato", tags=["delivery"], note="dinner")
    out = alice.ok(
        "PATCH",
        f"/expenses/{e['id']}",
        json={"amount_paise": 25000, "tags": ["late-night"], "merchant": None},
    )
    assert out["amount_paise"] == 25000
    assert out["tags"] == ["late-night"]
    assert out["merchant"] is None
    assert out["note"] == "dinner"  # untouched
    moved = alice.ok("PATCH", f"/expenses/{e['id']}", json={"spent_on": "2026-11-01"})
    assert (moved["local_date"], moved["time_known"]) == ("2026-11-01", False)


def test_patch_rejects_bad_values(alice):
    e = add(alice)
    assert (
        error_code(alice.patch(f"/expenses/{e['id']}", json={"amount_paise": None}))
        == "null_not_allowed"
    )
    assert (
        alice.patch(
            f"/expenses/{e['id']}", json={"category_id": "00000000-0000-0000-0000-000000000000"}
        ).status_code
        == 422
    )
    assert (
        error_code(alice.patch(f"/expenses/{e['id']}", json={"spent_on": "2026-12-01"}))
        == "future_date"
    )


def test_soft_delete(alice):
    e = add(alice)
    assert alice.delete(f"/expenses/{e['id']}").status_code == 204
    assert alice.get(f"/expenses/{e['id']}").status_code == 404
    assert alice.ok("GET", "/expenses")["items"] == []
    assert alice.delete(f"/expenses/{e['id']}").status_code == 404


# ---------- bulk ----------


def test_bulk_create_is_all_or_nothing(alice):
    good = [
        {"amount_paise": 18000, "category_id": FOOD, "note": "lunch"},
        {"amount_paise": 6000, "category_id": TRANSPORT, "note": "auto", "tags": ["auto"]},
    ]
    created = alice.ok("POST", "/expenses/bulk", 201, json={"items": good, "source": "nl"})
    assert [e["source"] for e in created] == ["nl", "nl"]

    bad = good + [{"amount_paise": 100, "category_id": "00000000-0000-0000-0000-000000000000"}]
    r = alice.post("/expenses/bulk", json={"items": bad})
    assert r.status_code == 422
    assert r.json()["error"]["data"]["index"] == 2
    assert len(alice.ok("GET", "/expenses")["items"]) == 2  # nothing from the failed batch


def test_bulk_reuses_new_tag_across_items(alice):
    items = [{"amount_paise": 100, "category_id": FOOD, "tags": ["chai"]}] * 2
    alice.ok("POST", "/expenses/bulk", 201, json={"items": items})
    assert alice.ok("GET", "/tags") == [{"name": "chai", "count": 2}]


def test_bulk_limits(alice):
    assert alice.post("/expenses/bulk", json={"items": []}).status_code == 422
    assert alice.post("/expenses/bulk", json={"items": [], "source": "sms"}).status_code == 422


# ---------- merchants / tags ----------


def test_merchant_autocomplete_and_tag_counts(alice):
    for m in ["Swiggy", "Swiggy", "Uber", "Swiggy Instamart"]:
        add(alice, merchant=m, tags=["x"] if m == "Uber" else [])
    gone = add(alice, merchant="Uber", tags=["x"])
    alice.ok("DELETE", f"/expenses/{gone['id']}", 204)

    assert alice.ok("GET", "/merchants", params={"q": "swi"}) == [
        {"name": "Swiggy", "count": 2},
        {"name": "Swiggy Instamart", "count": 1},
    ]
    assert alice.ok("GET", "/tags") == [{"name": "x", "count": 1}]  # deleted one not counted


# ---------- export ----------


def test_csv_export(alice):
    add(
        alice,
        amount=12345,
        spent_at="2026-11-03T21:05:00+05:30",
        merchant="Swiggy",
        tags=["b", "a"],
        note='=HYPERLINK("http://evil")',
    )
    add(alice, amount=500, spent_on="2026-11-02", category=TRANSPORT, note="auto, shared")
    r = alice.get("/expenses/export.csv", params={"from": "2026-11-01"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert 'filename="spendahead-expenses-20261104.csv"' in r.headers["content-disposition"]
    text = r.content.decode("utf-8")
    assert text.startswith("﻿")
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    assert rows[0] == [
        "date",
        "time",
        "amount_inr",
        "category",
        "merchant",
        "tags",
        "kind",
        "source",
        "note",
    ]
    assert rows[1] == [
        "2026-11-02",
        "",
        "5.00",
        "Transport",
        "",
        "",
        "variable",
        "manual",
        "auto, shared",
    ]
    assert rows[2][:6] == ["2026-11-03", "21:05", "123.45", "Food", "Swiggy", "a;b"]
    assert rows[2][8] == '\'=HYPERLINK("http://evil")'  # formula neutralised


def test_restore_undoes_delete(alice, bob):
    e = add(alice)
    alice.ok("DELETE", f"/expenses/{e['id']}", 204)
    restored = alice.ok("POST", f"/expenses/{e['id']}/restore")
    assert restored["id"] == e["id"]
    assert alice.ok("GET", f"/expenses/{e['id']}")["amount_paise"] == e["amount_paise"]
    assert alice.ok("POST", f"/expenses/{e['id']}/restore")["id"] == e["id"]  # idempotent
    assert bob.post(f"/expenses/{e['id']}/restore").status_code == 404


def test_restore_conflicts_when_bill_was_paid_again(alice):
    rule = alice.ok(
        "POST",
        "/recurring-expenses",
        201,
        json={"name": "Rent", "amount_paise": 100, "category_id": FOOD, "due_day": 5},
    )
    first = alice.ok(
        "POST",
        f"/recurring-expenses/{rule['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-05"},
    )
    alice.ok("DELETE", f"/expenses/{first['id']}", 204)
    alice.ok(
        "POST",
        f"/recurring-expenses/{rule['id']}/mark-paid",
        201,
        json={"occurrence_date": "2026-11-05"},
    )
    r = alice.post(f"/expenses/{first['id']}/restore")
    assert r.status_code == 409 and error_code(r) == "already_paid"
