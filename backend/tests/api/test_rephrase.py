"""Optional AI rewording (Phase 5D, D27). No real API calls: the Anthropic client is faked."""

import json
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from app.services.rephrase import ClaudeRephraser, Wording, accept, make_rephraser
from tests.api.test_forecast import seed

FACTS = {"safe": "₹612", "days_left": "12"}
REQ = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def reply(title, body, stop="end_turn"):
    text = SimpleNamespace(type="text", text=json.dumps({"title": title, "body": body}))
    return SimpleNamespace(stop_reason=stop, content=[text])


class FakeMessages:
    def __init__(self, outcome):
        self.outcome = outcome
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome(kwargs) if callable(self.outcome) else self.outcome


def claude(outcome):
    messages = FakeMessages(outcome)
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    return ClaudeRephraser(client, "claude-opus-5-5"), messages


def test_the_fact_check():
    ok = Wording("Good morning! ₹612 is yours to spend today", "Only 12 days to go this cycle.")
    assert accept(ok, FACTS) == ok
    assert accept(Wording("₹700 is safe today", "12 days left."), FACTS) is None  # invented
    assert accept(Wording("₹612 is safe", "About 2 weeks left."), FACTS) is None  # 2 not a fact
    assert accept(Wording("", "x"), FACTS) is None
    assert accept(Wording("x" * 91, "₹612"), FACTS) is None
    assert accept(Wording("  Hi  ", "  ₹612 today.  "), FACTS) == Wording("Hi", "₹612 today.")


def test_request_shape_and_accepted_rewording():
    r, messages = claude(reply("☀️ Morning! ₹612 to spend today", "12 days left in the cycle."))
    w = r.rephrase("☀️ ₹612 is safe to spend today", "12 days left in this cycle.", FACTS)
    assert w == Wording("☀️ Morning! ₹612 to spend today", "12 days left in the cycle.")
    [call] = messages.calls
    assert call["model"] == "claude-opus-5-5"
    assert call["output_config"]["effort"] == "low"
    assert call["output_config"]["format"]["schema"]["required"] == ["title", "body"]
    assert (call["fallbacks"], call["betas"]) == ("default", ["server-side-fallback-2026-07-01"])
    sent = json.loads(call["messages"][0]["content"])
    assert sent == {
        "title": "☀️ ₹612 is safe to spend today",
        "body": "12 days left in this cycle.",
        "facts": FACTS,
    }
    assert "do not add, change" in call["system"]


def test_answers_are_cached():
    r, messages = claude(reply("₹612 today", "12 days left."))
    for _ in range(3):
        r.rephrase("t", "b", FACTS)
    assert len(messages.calls) == 1


@pytest.mark.parametrize(
    "outcome",
    [
        reply("₹999 is safe", "12 days left."),  # invented number
        reply("₹612", "12 days left.", stop="refusal"),
        reply("₹612", "12 days left.", stop="max_tokens"),
        SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="no")]),
        SimpleNamespace(stop_reason="end_turn", content=[]),
        anthropic.RateLimitError("slow", response=httpx2.Response(429, request=REQ), body=None),
        anthropic.InternalServerError(
            "down", response=httpx2.Response(500, request=REQ), body=None
        ),
        anthropic.APIConnectionError(request=REQ),
        anthropic.APITimeoutError(request=REQ),
    ],
)
def test_anything_wrong_keeps_the_template(outcome):
    r, _ = claude(outcome)
    assert r.rephrase("t", "b", FACTS) is None


def test_switched_off_unless_configured():
    assert make_rephraser(False, "claude-opus-5-5", "k") is None
    r = make_rephraser(True, "claude-opus-5-5", "test-key")
    assert isinstance(r, ClaudeRephraser) and r.model == "claude-opus-5-5"


# ---------- through the API ----------


class Upbeat:
    """Rewords titles, but invents a number when the title mentions "on pace"."""

    def __init__(self):
        self.calls = 0

    def rephrase(self, title, body, facts):
        self.calls += 1
        candidate = Wording(f"✨ {title}", body if "pace" not in title else f"{body} 999")
        return accept(candidate, facts)


def test_features(client, app):
    assert client.get("/api/v1/features").json() == {"ai_rephrase": False}
    app.state.rephraser = Upbeat()
    assert client.get("/api/v1/features").json() == {"ai_rephrase": True}


def test_insights_friendly_only_when_asked_and_available(alice, app):
    seed(alice, months=3)  # realistic data → several insights
    plain = alice.ok("GET", "/insights", params={"wording": "friendly"})  # server has AI off
    assert plain["insights"] and all(i["body_source"] == "template" for i in plain["insights"])

    fake = Upbeat()
    app.state.rephraser = fake
    assert all(
        i["body_source"] == "template" for i in alice.ok("GET", "/insights")["insights"]
    )  # not asked
    assert fake.calls == 0
    friendly = alice.ok("GET", "/insights", params={"wording": "friendly"})["insights"]
    by_id = {i["id"]: i for i in plain["insights"]}
    for i in friendly:
        if i["body_source"] == "ai":
            assert (
                i["title"] == f"✨ {by_id[i['id']]['title']}"
                and i["facts"] == by_id[i["id"]]["facts"]
            )
        else:
            assert (i["title"], i["body"]) == (by_id[i["id"]]["title"], by_id[i["id"]]["body"])
    assert any(i["body_source"] == "ai" for i in friendly)


def test_morning_summary_friendly(alice, app):
    alice.ok("PUT", "/budget-plans", json={"budget_paise": 2_700_000})
    app.state.rephraser = Upbeat()
    s = alice.ok("GET", "/summary/morning", params={"wording": "friendly"})
    assert s["rephrased"] is True and s["title"].startswith("✨ ☀️")
    assert alice.ok("GET", "/summary/morning")["rephrased"] is False
