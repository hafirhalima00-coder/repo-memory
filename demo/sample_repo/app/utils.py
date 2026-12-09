"""Small helpers with no dependencies of their own."""

import re

CURRENCY = re.compile(r"^-?\d+(\.\d{1,2})?$")


def format_cents(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"


def parse_cents(text: str) -> int:
    if not CURRENCY.match(text.strip()):
        raise ValueError(f"not an amount: {text!r}")
    whole, _, fraction = text.partition(".")
    return int(whole) * 100 + int((fraction or "0").ljust(2, "0"))


def chunk(seq, size):
    for start in range(0, len(seq), size):
        yield seq[start:start + size]
