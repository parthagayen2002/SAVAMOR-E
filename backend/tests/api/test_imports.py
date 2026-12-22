"""Typed shorthand, SMS, CSV and bill-photo imports (Phase 5A, D34).
Frozen at Wed 4 Nov 2026 12:00 IST."""

from tests.conftest import ENTERTAINMENT, FOOD, OTHER, SHOPPING

SWIGGY = (
    "Sent Rs.250.00\nFrom HDFC Bank A/C *1234\nTo SWIGGY\nOn 03/11/26\nRef 631012345678\n"
    "Not You?\nCall 18002586161/SMS BLOCK UPI to 7308080808"
)
OTP = "123456 is your OTP for txn of INR 1,299.00 at AMAZON on HDFC Bank card 5678."
SALARY = "Rs.55,000.00 credited to your A/c XX1234 on 31-10-26 by NEFT from ACME. Avl Bal Rs.58,200"
CHAI = "Paid Rs.60 to Raju Tea Stall from Paytm Balance. Updated Balance: Rs 1,240."


def sms(api, *messages, status=201):
    return api.ok("POST", "/imports/sms", status, json={"text": "\n\n".join(messages)})


def expenses(api):
    return api.ok("GET", "/expenses")["items"]


def test_requires_login(client):
    assert client.post("/api/v1/parse/natural", json={"text": "chai 20"}).status_code == 401
    assert client.post("/api/v1/imports/sms", json={"text": "x"}).status_code == 401


def test_typed_shorthand_gives_drafts_and_learns_your_categories(alice):
    r = alice.ok("POST", "/parse/natural", json={"text": "chai 20, swiggy 250 yesterday"})
    chai, swiggy = r["drafts"]
    assert (chai["amount_paise"], chai["spent_on"], chai["note"]) == (2_000, "2026-11-04", "chai")
    assert (chai["category_id"], chai["category_source"]) == (FOOD, "guess")
    assert (swiggy["amount_paise"], swiggy["spent_on"]) == (25_000, "2026-11-03")
    assert "Nothing is saved" in r["note"] and expenses(alice) == []

    # The user files chai under Entertainment (their choice) and saves via the bulk endpoint.
    alice.ok(
        "POST",
        "/expenses/bulk",
        201,
        json={
            "source": "nl",
            "items": [
                {"amount_paise": 2_000, "category_id": ENTERTAINMENT, "note": "chai"},
                {"amount_paise": 25_000, "category_id": FOOD, "note": "swiggy"},
            ],
        },
    )
    [again] = alice.ok("POST", "/parse/natural", json={"text": "Chai 30"})["drafts"]
    assert (again["category_id"], again["category_source"]) == (ENTERTAINMENT, "rule")
    assert again["category_name"] == "Entertainment"

    [unknown] = alice.ok("POST", "/parse/natural", json={"text": "gift"})["drafts"]
    assert unknown["amount_paise"] is None and unknown["category_source"] == "none"
    assert unknown["problems"] == ["No amount found."]


def test_sms_review_then_confirm(alice):
    batch = sms(alice, SWIGGY, OTP, SALARY, CHAI)
    assert batch["source"] == "sms" and batch["status"] == "open"
    rows = batch["rows"]
    assert [(r["kind"], r["status"], r["reason"]) for r in rows] == [
        ("debit", "ready", None),
        ("not_transaction", "skipped", "otp"),
        ("credit", "skipped", "credit"),
        ("debit", "ready", None),
    ]
    assert rows[1]["explanation"] == "A one-time password, not a payment."
    assert rows[2]["explanation"] == "Money in, not an expense."
    assert (rows[0]["amount_paise"], rows[0]["spent_on"], rows[0]["merchant"]) == (
        25_000,
        "2026-11-03",
        "Swiggy",
    )
    assert (rows[0]["category_id"], rows[0]["category_source"]) == (FOOD, "guess")
    assert rows[3]["spent_on"] == "2026-11-04"  # no date in the SMS: the day it was pasted
    assert batch["counts"] == {
        "ready": 2,
        "needs_review": 0,
        "duplicate": 0,
        "skipped": 2,
        "imported": 0,
    }
    assert expenses(alice) == []  # nothing saved before confirming

    done = alice.ok("POST", f"/imports/{batch['id']}/confirm")
    assert done["imported"] == 2 and done["batch"]["status"] == "confirmed"
    saved = {e["merchant"]: e for e in expenses(alice)}
    assert set(saved) == {"Swiggy", "Raju Tea Stall"}
    assert saved["Swiggy"]["source"] == "sms" and saved["Swiggy"]["local_date"] == "2026-11-03"
    assert saved["Swiggy"]["time_known"] is False
    assert [r["expense_id"] is not None for r in done["batch"]["rows"]] == [
        True,
        False,
        False,
        True,
    ]

    # Confirming again creates nothing new.
    assert alice.ok("POST", f"/imports/{batch['id']}/confirm")["imported"] == 0
    assert len(expenses(alice)) == 2


def test_duplicates_are_flagged_and_can_be_overridden(alice):
    first = sms(alice, SWIGGY)
    alice.ok("POST", f"/imports/{first['id']}/confirm")

    # The same SMS again (same bank reference), and twice within one paste.
    again = sms(alice, SWIGGY, CHAI, CHAI)
    statuses = [(r["status"], r["reason"]) for r in again["rows"]]
    assert statuses == [("duplicate", "duplicate"), ("ready", None), ("duplicate", "duplicate")]
    assert "already have" in again["rows"][0]["explanation"]
    assert again["rows"][0]["duplicate_of_expense_id"] is not None  # matches the saved one

    # A purchase typed in by hand is spotted too.
    typed = alice.ok(
        "POST",
        "/expenses",
        201,
        json={
            "amount_paise": 9_900,
            "category_id": SHOPPING,
            "merchant": "Myntra",
            "spent_on": "2026-11-02",
        },
    )
    myntra = "INR 99.00 spent on ICICI Bank Card XX9012 on 02-Nov-26 at MYNTRA. Avl Lmt: INR 100"
    [row] = sms(alice, myntra)["rows"]
    assert row["status"] == "duplicate" and row["duplicate_of_expense_id"] == typed["id"]

    # "It's a different one": import it anyway.
    batch_id = again["id"]
    third = again["rows"][2]
    out = alice.ok("PATCH", f"/imports/{batch_id}/rows/{third['id']}", json={"status": "ready"})
    assert out["counts"]["ready"] == 2
    assert alice.ok("POST", f"/imports/{batch_id}/confirm")["imported"] == 2


def test_fixing_a_row_and_learning_the_shop(alice):
    no_amount = "Your A/c XX1234 is debited towards PRINTO XEROX. Avl Bal INR 300"
    batch = sms(alice, no_amount, SWIGGY)
    fix, swiggy = batch["rows"]
    assert (fix["status"], fix["reason"], fix["amount_paise"]) == (
        "needs_review",
        "no_amount",
        None,
    )
    assert fix["explanation"].startswith("No amount found")
    bid = batch["id"]
    assert (
        alice.patch(f"/imports/{bid}/rows/{fix['id']}", json={"status": "ready"}).status_code == 422
    )

    out = alice.ok("PATCH", f"/imports/{bid}/rows/{fix['id']}", json={"amount_paise": 1_200})
    assert out["rows"][0]["status"] == "ready"
    # Swiggy goes under Shopping for this user.
    out = alice.ok("PATCH", f"/imports/{bid}/rows/{swiggy['id']}", json={"category_id": SHOPPING})
    assert (
        out["rows"][1]["category_source"] == "user"
        and out["rows"][1]["category_name"] == "Shopping"
    )
    bad = alice.patch(f"/imports/{bid}/rows/{swiggy['id']}", json={"spent_on": "2026-11-05"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "date_in_future"

    alice.ok("POST", f"/imports/{bid}/confirm")
    assert (
        alice.patch(f"/imports/{bid}/rows/{fix['id']}", json={"amount_paise": 5}).status_code == 409
    )

    # Next time, Swiggy is Shopping straight away.
    [row] = sms(alice, SWIGGY.replace("631012345678", "631099999999").replace("250.00", "300.00"))[
        "rows"
    ]
    assert (row["category_id"], row["category_source"]) == (SHOPPING, "rule")


def test_unknown_shop_defaults_to_other_on_confirm(alice):
    [row] = sms(
        alice, "Rs 70.00 sent to RAMESH KUMAR (ramesh.k@paytm) from A/c XX1234 on 03-11-26."
    )["rows"]
    assert row["category_id"] is None and row["category_source"] == "none"
    batch_id = alice.ok("GET", "/imports")[0]["id"]
    alice.ok("POST", f"/imports/{batch_id}/confirm")
    [saved] = expenses(alice)
    assert saved["category_id"] == OTHER and saved["merchant"] == "Ramesh Kumar"


def test_csv_statement(alice):
    content = (
        "Date,Narration,Chq./Ref.No.,Value Dt,Withdrawal Amt.,Deposit Amt.,Closing Balance\n"
        '01/11/26,UPI-ZOMATO-ZOMATO@HDFCBANK-HDFC0MERUPI-631012340000-UPI,0001,01/11/26,"1,250.00",,"48,750.00"\n'
        '03/11/26,NEFT CR-ICIC0000123-ACME-N123,N123,03/11/26,,"55,000.00","1,03,750.00"\n'
    )
    batch = alice.ok("POST", "/imports/csv", 201, json={"filename": "nov.csv", "content": content})
    assert batch["filename"] == "nov.csv" and batch["source"] == "csv"
    assert [(r["kind"], r["status"], r["merchant"], r["amount_paise"]) for r in batch["rows"]] == [
        ("debit", "ready", "Zomato", 125_000),
        ("credit", "skipped", None, 5_500_000),
    ]
    alice.ok("POST", f"/imports/{batch['id']}/confirm")
    [saved] = expenses(alice)
    assert saved["source"] == "csv" and saved["category_id"] == FOOD

    bad = alice.post("/imports/csv", json={"content": "name,phone\nasha,1\n"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "statement_unreadable"
    assert (
        alice.post("/imports/sms", json={"text": "\n\n".join(["Rs 1 debited"] * 201)}).status_code
        == 422
    )


BILL = "CHAI POINT\nDate: 03/11/2026\nMasala Chai 2 60.00\nSamosa 1 25.00\nGrand Total 85.00"


def test_bill_photo_review_then_confirm(alice):
    batch = alice.ok("POST", "/imports/bill", 201, json={"text": BILL})
    assert (batch["source"], batch["filename"], batch["status"]) == ("bill", None, "open")
    [row] = batch["rows"]
    assert (row["kind"], row["status"], row["amount_paise"], row["merchant"]) == (
        "debit",
        "ready",
        8_500,
        "Chai Point",
    )
    assert (row["spent_on"], row["category_id"]) == ("2026-11-03", FOOD)
    assert row["raw_text"] == BILL and expenses(alice) == []

    assert alice.ok("POST", f"/imports/{batch['id']}/confirm")["imported"] == 1
    [saved] = expenses(alice)
    assert (saved["source"], saved["amount_paise"], saved["merchant"]) == (
        "bill",
        8_500,
        "Chai Point",
    )
    assert alice.ok("GET", "/imports")[0]["source"] == "bill"


def test_bill_without_a_total_waits_for_an_amount(alice):
    batch = alice.ok("POST", "/imports/bill", 201, json={"text": "Raju Stores\nThank you"})
    [row] = batch["rows"]
    assert (row["status"], row["reason"], row["amount_paise"]) == (
        "needs_review",
        "no_amount",
        None,
    )
    assert (row["merchant"], row["spent_on"]) == ("Raju Stores", "2026-11-04")
    row = alice.ok(
        "PATCH", f"/imports/{batch['id']}/rows/{row['id']}", json={"amount_paise": 4_000}
    )
    assert row["rows"][0]["status"] == "ready"


def test_a_photo_with_no_text_is_refused(alice):
    blank = alice.post("/imports/bill", json={"text": "  \n "})
    assert blank.status_code == 422 and blank.json()["error"]["code"] == "bill_unreadable"
    assert alice.post("/imports/bill", json={"text": "x" * 20_001}).status_code == 422


def test_imports_are_private_and_can_be_discarded(alice, bob):
    batch = sms(alice, SWIGGY)
    assert bob.get(f"/imports/{batch['id']}").status_code == 404
    assert bob.ok("GET", "/imports") == []
    summary = alice.ok("GET", "/imports")
    assert [s["id"] for s in summary] == [batch["id"]] and summary[0]["counts"]["ready"] == 1

    alice.ok("POST", f"/imports/{batch['id']}/confirm")
    assert alice.delete(f"/imports/{batch['id']}").status_code == 204
    assert alice.get(f"/imports/{batch['id']}").status_code == 404
    assert len(expenses(alice)) == 1  # the expense stays
