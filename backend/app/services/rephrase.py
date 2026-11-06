"""Optional AI rewording of insight and morning-summary text (Phase 5D, D27).

The rules from the master prompt: an LLM may only rephrase verified facts, and never produces
numbers. So:
- the model gets the template text and the `facts` it was built from, nothing else (no names,
  emails, ids);
- the reply must be `{"title", "body"}` (structured output);
- every number in the reply must appear in the facts (`unverified_numbers`), and length limits
  hold; otherwise the template is kept;
- any refusal, timeout or API error also keeps the template. The app works the same without AI.

Off unless the server sets SPENDAHEAD_AI_REPHRASE=true and the user also asks for it.
"""

import hashlib
import json
import logging
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Protocol

import anthropic

from app.domain.insights import unverified_numbers

log = logging.getLogger(__name__)

MAX_TITLE, MAX_BODY = 90, 260
CACHE_SIZE = 512

SYSTEM = (
    "You reword short messages for a personal-finance app used by students and young "
    "professionals in India. Make the given title and body warmer and easier to read, in plain "
    "Indian English. Keep the meaning exactly. Use only the facts given: do not add, change, "
    "round or compute any number, amount, date or name, and do not add advice. Rupee amounts must "
    "be written exactly as they appear in the facts. Keep the title under 80 characters and the "
    "body under 240 characters."
)

SCHEMA = {
    "type": "object",
    "properties": {"title": {"type": "string"}, "body": {"type": "string"}},
    "required": ["title", "body"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Wording:
    title: str
    body: str


class Rephraser(Protocol):
    def rephrase(self, title: str, body: str, facts: dict[str, str]) -> Wording | None: ...


def accept(candidate: Wording, facts: dict[str, str]) -> Wording | None:
    """The fact check: the reworded text may only contain numbers that are in `facts`."""
    title, body = candidate.title.strip(), candidate.body.strip()
    if not title or not body or len(title) > MAX_TITLE or len(body) > MAX_BODY:
        return None
    if unverified_numbers(f"{title} {body}", facts):
        return None
    return Wording(title, body)


class ClaudeRephraser:
    def __init__(self, client: anthropic.Anthropic, model: str):
        self.client = client
        self.model = model
        self._cache: OrderedDict[str, Wording | None] = OrderedDict()

    def _key(self, title: str, body: str, facts: dict[str, str]) -> str:
        raw = json.dumps([self.model, title, body, sorted(facts.items())], ensure_ascii=False)
        return hashlib.sha256(raw.encode()).hexdigest()

    def rephrase(self, title: str, body: str, facts: dict[str, str]) -> Wording | None:
        key = self._key(title, body, facts)
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        result = self._call(title, body, facts)
        self._cache[key] = result
        if len(self._cache) > CACHE_SIZE:
            self._cache.popitem(last=False)
        return result

    def _call(self, title: str, body: str, facts: dict[str, str]) -> Wording | None:
        prompt = json.dumps({"title": title, "body": body, "facts": facts}, ensure_ascii=False)
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=2048,
                system=SYSTEM,
                messages=[{"role": "user", "content": prompt}],
                output_config={
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": SCHEMA},
                },
                # A safety decline is re-run server-side on Anthropic's recommended model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.RateLimitError:
            log.warning("AI rewording rate-limited; using the template")
            return None
        except anthropic.APIStatusError as exc:
            log.warning("AI rewording failed (%s); using the template", exc.status_code)
            return None
        except anthropic.APIConnectionError:  # includes timeouts
            log.warning("AI rewording unreachable; using the template")
            return None
        if response.stop_reason != "end_turn":  # refusal, max_tokens, …
            return None
        text = next((b.text for b in response.content if b.type == "text"), None)
        try:
            data = json.loads(text or "")
            candidate = Wording(str(data["title"]), str(data["body"]))
        except (ValueError, KeyError, TypeError):
            return None
        return accept(candidate, facts)


def rephrase_many(
    rephraser: Rephraser, items: list[tuple[str, str, dict[str, str]]]
) -> list[Wording | None]:
    """A few calls in parallel (one screen's worth of insights), order kept."""
    if not items:
        return []
    with ThreadPoolExecutor(max_workers=min(4, len(items))) as pool:
        return list(pool.map(lambda it: rephraser.rephrase(*it), items))


def make_rephraser(enabled: bool, model: str, api_key: str | None) -> Rephraser | None:
    if not enabled:
        return None
    client = anthropic.Anthropic(
        api_key=api_key or None,  # None: the SDK reads ANTHROPIC_API_KEY or an `ant` profile
        timeout=10.0,
        max_retries=1,
    )
    return ClaudeRephraser(client, model)
