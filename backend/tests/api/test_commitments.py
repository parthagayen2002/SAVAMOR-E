"""Phase 5E: EMIs, insurance and savings plans. Frozen at Wed 4 Nov 2026 12:00 IST; the cycle is
1–30 Nov."""

import pytest

from tests.conftest import BILLS, error_code


def bill(api, **body):
    base = {"name": "Bill", "amount_paise": 100_000, "category_id": BILLS, "due_day": 5}
    return api.ok("POST", "/recurring-expenses", 201, json=base | body)


def bike_loan(api, **extra):
    return bill(
        api,
        name="Bike loan",
        amount_paise=450_000,
        bill_type="emi",
        provider="HDFC Bank",
        end_date="2027-04-05",
        loan_amount_paise=9_000_000,
        emi_total=24,
        **extra,
    )


def health_policy(api, **extra):
    return bill(
        api,
        name="Family floater",
        amount_paise=1_800_000,
        frequency="yearly",
        due_day=15,
        due_month=3,
        bill_type="insurance",
        provider="Star Health",
        cover_paise=50_000_000,
        **extra,
    )


def plan(api, **body):
    return api.ok("POST", "/savings-plans", 201, json={"name": "Plan", "kind": "sip"} | body)


def sip(api, **extra):
    return plan(
        api,
        name="Index fund SIP",
        kind="sip",
        provider="UTI",
        amount_paise=500_000,
        frequency="monthly",
        due_day=10,
        **extra,
    )


# ---------- EMIs and insurance (bills with details) ----------


@pytest.mark.parametrize(
    "body",
    [
        {"bill_type": "emi"},  # needs the last EMI date
        {"bill_type": "emi", "end_date": "2027-04-05", "frequency": "yearly", "due_month": 4},
        {"bill_type": "insurance", "frequency": "weekly", "due_day": 1},
        {"cover_paise": 100},  # a plain bill has no cover
        {"loan_amount_paise": 100},
        {"emi_total": 12},
        {"bill_type": "loan"},
    ],
)
def test_bill_type_rules(alice, body):
    base = {"name": "X", "amount_paise": 100, "category_id": BILLS, "due_day": 5}
    r = alice.post("/recurring-expenses", json=base | body)
    assert r.status_code == 422, r.text


def test_old_bills_are_plain_bills(alice):
    rent = bill(alice, name="Rent")
    assert (rent["bill_type"], rent["provider"], rent["cover_paise"]) == ("bill", None, None)
    assert alice.ok("GET", "/commitments")["emis"] == []


def test_emi_left_to_pay_and_progress(alice):
    loan = bike_loan(alice)
    assert (loan["bill_type"], loan["provider"], loan["emi_total"]) == ("emi", "HDFC Bank", 24)
    c = alice.ok("GET", "/commitments")
    [e] = c["emis"]
    # 5 Nov 2026 … 5 Apr 2027 = 6 EMIs left of 24
    assert (e["left"], e["done"], e["total"]) == (6, 18, 24)
    assert e["left_paise"] == 2_700_000 and e["loan_amount_paise"] == 9_000_000
    assert (e["next_due"], e["last_due"]) == ("2026-11-05", "2027-04-05")
    t = c["totals"]
    assert (t["emi_monthly_paise"], t["emi_left_paise"], t["debt_free_on"]) == (
        450_000,
        2_700_000,
        "2027-04-05",
    )
    assert "not your loan's outstanding principal" in c["note"]


def test_an_emi_is_a_bill_so_it_is_set_aside(alice):
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 3_000_000})
    before = alice.ok("GET", "/dashboard")["safe_to_spend"]["bills_reserved_paise"]
    bike_loan(alice)
    after = alice.ok("GET", "/dashboard")["safe_to_spend"]["bills_reserved_paise"]
    assert after - before == 450_000
    [occ] = alice.ok("GET", "/recurring-expenses/upcoming")["items"]
    assert (occ["bill_type"], occ["due_date"]) == ("emi", "2026-11-05")


def test_insurance_cover_and_renewal(alice):
    health_policy(alice)
    bill(alice, name="Term plan", amount_paise=100_000, bill_type="insurance", due_day=20)
    c = alice.ok("GET", "/commitments")
    first, second = c["insurance"]  # soonest renewal first
    assert (second["name"], second["next_due"], second["yearly_paise"]) == (
        "Family floater",
        "2027-03-15",
        1_800_000,
    )
    assert (second["monthly_paise"], second["cover_paise"]) == (150_000, 50_000_000)
    assert (first["name"], first["next_due"], first["yearly_paise"]) == (
        "Term plan",
        "2026-11-20",
        1_200_000,
    )
    t = c["totals"]
    assert (t["insurance_yearly_paise"], t["insurance_monthly_paise"], t["cover_paise"]) == (
        3_000_000,
        250_000,
        50_000_000,
    )


def test_turning_a_bill_into_an_emi_and_clearing_details(alice):
    b = bill(alice, name="Phone EMI")
    r = alice.patch(f"/recurring-expenses/{b['id']}", json={"bill_type": "emi"})
    assert r.status_code == 422  # still needs the last EMI date
    emi = alice.ok(
        "PATCH",
        f"/recurring-expenses/{b['id']}",
        json={"bill_type": "emi", "end_date": "2027-01-05", "provider": "Bajaj"},
    )
    assert (emi["bill_type"], emi["provider"]) == ("emi", "Bajaj")
    cleared = alice.ok("PATCH", f"/recurring-expenses/{b['id']}", json={"provider": None})
    assert cleared["provider"] is None
    assert alice.ok("GET", "/commitments")["emis"][0]["left"] == 3


def test_paused_and_finished_loans(alice):
    loan = bike_loan(alice)
    alice.ok("PATCH", f"/recurring-expenses/{loan['id']}", json={"is_active": False})
    assert alice.ok("GET", "/commitments")["emis"] == []
    bill(
        alice,
        name="Old loan",
        bill_type="emi",
        start_date="2025-01-05",
        end_date="2026-10-05",
    )
    c = alice.ok("GET", "/commitments")
    assert c["emis"][0]["left"] == 0
    assert c["totals"]["emi_monthly_paise"] == 0 and c["totals"]["debt_free_on"] is None


# ---------- savings and investments ----------


@pytest.mark.parametrize(
    "body",
    [
        {"amount_paise": 100},  # a regular amount needs frequency and day
        {"amount_paise": 100, "frequency": "monthly"},
        {"amount_paise": 100, "frequency": "yearly", "due_day": 1},  # needs month
        {"amount_paise": 100, "frequency": "monthly", "due_day": 1, "due_month": 3},
        {"kind": "crypto"},
        {"opening_paise": -1},
        {"start_date": "2026-11-04", "end_date": "2026-11-01"},
    ],
)
def test_plan_validation(alice, body):
    assert alice.post("/savings-plans", json={"name": "X", "kind": "sip"} | body).status_code == 422


def test_sip_due_this_cycle_and_ticking_it_off(alice):
    p = sip(alice, opening_paise=6_000_000)
    assert p["start_date"] == "2026-11-04" and p["monthly_equivalent_paise"] == 500_000
    assert p["due_this_cycle"] == [
        {"occurrence_date": "2026-11-10", "status": "upcoming", "entry_id": None}
    ]

    r = alice.post(f"/savings-plans/{p['id']}/entries", json={"occurrence_date": "2026-11-11"})
    assert r.status_code == 422 and error_code(r) == "not_an_occurrence"

    entry = alice.ok(
        "POST", f"/savings-plans/{p['id']}/entries", 201, json={"occurrence_date": "2026-11-10"}
    )
    assert (entry["amount_paise"], entry["saved_on"]) == (500_000, "2026-11-04")  # not in future
    r = alice.post(f"/savings-plans/{p['id']}/entries", json={"occurrence_date": "2026-11-10"})
    assert r.status_code == 409 and error_code(r) == "already_saved"

    got = alice.ok("GET", f"/savings-plans/{p['id']}")
    assert got["due_this_cycle"][0]["status"] == "saved"
    assert (got["put_in_paise"], got["this_cycle_paise"], got["this_fy_paise"]) == (
        6_500_000,
        500_000,
        500_000,
    )
    assert got["entries_count"] == 1 and got["recent_entries"][0]["id"] == entry["id"]


def test_one_off_holdings_need_an_amount_and_no_future_dates(alice):
    stocks = plan(alice, name="Zerodha stocks", kind="stocks", provider="Zerodha")
    assert stocks["due_this_cycle"] == [] and stocks["monthly_equivalent_paise"] == 0
    r = alice.post(f"/savings-plans/{stocks['id']}/entries", json={})
    assert r.status_code == 422 and error_code(r) == "amount_required"
    r = alice.post(
        f"/savings-plans/{stocks['id']}/entries",
        json={"amount_paise": 100, "saved_on": "2026-11-05"},
    )
    assert r.status_code == 422 and error_code(r) == "future_date"
    alice.ok(
        "POST",
        f"/savings-plans/{stocks['id']}/entries",
        201,
        json={"amount_paise": 250_000, "saved_on": "2026-05-02", "note": "Bought NIFTY ETF"},
    )
    got = alice.ok("GET", f"/savings-plans/{stocks['id']}")
    # May is this financial year (Apr–Mar) but not this cycle
    assert (got["this_cycle_paise"], got["this_fy_paise"], got["put_in_paise"]) == (
        0,
        250_000,
        250_000,
    )


def test_value_is_only_what_you_typed(alice, clock):
    p = sip(alice, opening_paise=1_000_000)
    assert p["current_value_paise"] is None and p["value_change_paise"] is None
    valued = alice.ok("PATCH", f"/savings-plans/{p['id']}", json={"current_value_paise": 1_120_000})
    assert (valued["value_change_paise"], valued["value_as_of"]) == (120_000, "2026-11-04")
    clock.advance(days=3)
    alice.relogin()
    renamed = alice.ok("PATCH", f"/savings-plans/{p['id']}", json={"name": "Nifty 50 SIP"})
    assert renamed["value_as_of"] == "2026-11-04"  # unchanged value keeps its date
    cleared = alice.ok("PATCH", f"/savings-plans/{p['id']}", json={"current_value_paise": None})
    assert cleared["value_as_of"] is None
    r = alice.patch(f"/savings-plans/{p['id']}", json={"frequency": "yearly"})
    assert r.status_code == 422  # merged result is re-validated (yearly needs a month)
    assert alice.patch(f"/savings-plans/{p['id']}", json={"name": None}).status_code == 422


def test_overview_totals(alice):
    sip(alice, opening_paise=1_000_000, current_value_paise=1_100_000)
    plan(
        alice,
        name="LIC Jeevan Anand",
        kind="lic",
        amount_paise=2_400_000,
        frequency="yearly",
        due_day=20,
        due_month=1,
        cover_paise=50_000_000,
    )
    off = plan(alice, name="Old RD", kind="rd", is_active=False, opening_paise=300_000)
    o = alice.ok("GET", "/savings-plans")
    t = o["totals"]
    assert t["regular_monthly_paise"] == 500_000 + 200_000  # LIC yearly ÷ 12
    assert (t["put_in_paise"], t["value_paise"], t["value_known_for"]) == (1_300_000, 1_100_000, 1)
    assert t["cover_paise"] == 50_000_000
    assert o["fy_label"] == "FY 2026–27" and "doesn't recommend" in o["note"]
    assert [p["name"] for p in o["plans"]][-1] == "Old RD"  # inactive last
    assert next(p for p in o["plans"] if p["id"] == off["id"])["due_this_cycle"] == []


def test_regular_savings_count_in_the_income_check(alice):
    alice.ok(
        "POST",
        "/income-sources",
        201,
        json={"name": "Salary", "amount_paise": 3_000_000, "pay_day": 1},
    )
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 2_600_000})
    assert alice.ok("GET", "/cycles/current")["warnings"] == []
    sip(alice)  # 30,000 − 26,000 = 4,000 < 5,000 SIP
    s = alice.ok("GET", "/cycles/current")
    assert s["savings_contributions_paise"] == 500_000
    [w] = s["warnings"]
    assert w["code"] == "savings_shortfall" and "regular savings" in w["message"]


def test_deleting(alice):
    p = sip(alice)
    e = alice.ok("POST", f"/savings-plans/{p['id']}/entries", 201, json={"amount_paise": 1_000})
    alice.ok("DELETE", f"/savings-plans/{p['id']}/entries/{e['id']}", 204)
    assert alice.delete(f"/savings-plans/{p['id']}/entries/{e['id']}").status_code == 404
    alice.ok("POST", f"/savings-plans/{p['id']}/entries", 201, json={"amount_paise": 1_000})
    alice.ok("DELETE", f"/savings-plans/{p['id']}", 204)
    assert alice.ok("GET", "/savings-plans")["plans"] == []
    assert alice.get(f"/savings-plans/{p['id']}").status_code == 404


def test_plans_are_private(alice, bob):
    p = sip(alice)
    assert bob.ok("GET", "/savings-plans")["plans"] == []
    assert bob.get(f"/savings-plans/{p['id']}").status_code == 404
    assert bob.patch(f"/savings-plans/{p['id']}", json={"name": "Mine"}).status_code == 404
    assert (
        bob.post(f"/savings-plans/{p['id']}/entries", json={"amount_paise": 1}).status_code == 404
    )
    assert bob.delete(f"/savings-plans/{p['id']}").status_code == 404
    bike_loan(alice)
    assert bob.ok("GET", "/commitments")["emis"] == []


def test_plan_limit(alice, monkeypatch):
    from app.services import savings_plans

    monkeypatch.setattr(savings_plans, "MAX_PLANS", 1)
    sip(alice)
    r = alice.post("/savings-plans", json={"name": "Two", "kind": "fd"})
    assert r.status_code == 409 and error_code(r) == "too_many_plans"
