"""Spoken numbers → digits: "chai twenty rupees" → "chai 20 rupees".

Phone speech-to-text sometimes writes small amounts as words. Each run of English number words
becomes its digits; "and" counts as part of a number only between two number words ("two hundred
and fifty" → 250, but "bread and butter" stays). Indian usage: "lakh" is 100,000, and
"three fifty" means 350.
"""

import re

_UNITS = {
    w: i
    for i, w in enumerate(
        [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
        ]
    )
}
_TENS = {
    w: 10 * i
    for i, w in enumerate(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"], 2
    )
}
_SCALES = {"thousand": 1_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000}

_WORD = "|".join([*_UNITS, *_TENS, "hundred", *_SCALES])
_RUN = re.compile(rf"\b(?:{_WORD})\b(?:(?:\s+and)?\s+\b(?:{_WORD})\b)*", re.I)


def _value(words: list[str]) -> int:
    total = current = 0
    prev = None
    for w in words:
        if w in _UNITS or w in _TENS:
            n = _UNITS[w] if w in _UNITS else _TENS[w]
            # Indian shorthand: a lone digit word before a teen or tens word counts hundreds
            # ("three fifty" = 350, "one fifteen" = 115).
            if n >= 10 and prev in _UNITS and 1 <= current <= 9:
                current *= 100
            current += n
        elif w == "hundred":
            current = (current or 1) * 100
        else:
            total += (current or 1) * _SCALES[w]
            current = 0
        prev = w
    return total + current


def spell_numbers(text: str) -> str:
    """`text` with each run of number words replaced by its digits; everything else unchanged."""
    return _RUN.sub(
        lambda m: str(_value([w for w in m.group(0).lower().split() if w != "and"])), text
    )
