"""Input validation shared by every DataMentor sign-in form."""

from __future__ import annotations

import re

# Mirrors the backend rule (pydantic EmailStr): a local part, a domain label,
# and at least one dotted suffix. "a@b" is rejected.
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s.]+(\.[^@\s.]+)+$")

EMAIL_HINT = "Please enter a valid email address, like you@example.com."


def is_valid_email(value: str) -> bool:
    return bool(EMAIL_PATTERN.match((value or "").strip()))
