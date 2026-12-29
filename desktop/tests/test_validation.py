"""Rules for the shared desktop email validator."""

from __future__ import annotations

import pytest

from app.validation import is_valid_email


@pytest.mark.parametrize(
    "address",
    [
        "ujwal@example.com",
        "ujwal.tikhe@datamentor.ai",
        "support+alerts@sub.domain.co.in",
    ],
)
def test_accepts_real_addresses(address: str) -> None:
    assert is_valid_email(address)


@pytest.mark.parametrize(
    "address",
    [
        "",
        "ujwal",
        "ujwal@",
        "@example.com",
        "a@b",
        "a@b..com",
        "a b@example.com",
        "a@b c.com",
    ],
)
def test_rejects_non_addresses(address: str) -> None:
    assert not is_valid_email(address)


def test_ignores_surrounding_whitespace() -> None:
    assert is_valid_email("  ujwal@example.com  ")
