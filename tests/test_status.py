"""Test combining stream statuses."""

from datetime import date

import pytest

from custom_components.return_and_earn.models import Location


@pytest.mark.parametrize(
    ("glass", "plastic", "expected"),
    [
        ("OPEN", "OPEN", "open"),
        ("OPEN", "SEMI_FULL", "almost_full"),
        ("OPEN", "FULL", "partly_available"),
        ("OPEN", "CLOSED", "partly_available"),
        ("SEMI_FULL", "CLOSED_FOR_SERVICE", "partly_available"),
        ("CLOSED_FOR_SERVICE", "CLOSED_FOR_SERVICE", "temporarily_unavailable"),
        ("CLOSED", "CLOSED_FOR_SERVICE", "temporarily_unavailable"),
        ("FULL", "FULL", "full"),
        ("CLOSED", "CLOSED", "closed"),
        ("OPEN", "SOMETHING_NEW", None),
    ],
)
def test_overall(machine, glass, plastic, expected):
    assert Location.from_detail("x", machine(glass, plastic)).status == expected


def test_single_stream(machine):
    location = Location.from_detail("x", machine(status={"centre": "OPEN"}))
    assert location.status == "open"


def test_missing_meta(machine):
    payload = machine()
    del payload["meta"]
    location = Location.from_detail("x", payload)
    assert location.status is None
    assert location.payout_options == []


def test_payouts_not_repeated(machine):
    options = Location.from_detail("x", machine()).payout_options
    assert options == ["PAYPAL", "DONATION", "BANK_TRANSFER", "E_VOUCHER"]


def test_closures_in_notes(machine):
    payload = machine(info="Entry via Hornby Road. Closed on 25/12/2026 and 01/01/2027")
    location = Location.from_detail("x", payload)
    assert location.hours.exceptions == {date(2026, 12, 25): [], date(2027, 1, 1): []}
    assert location.unread_dates == []
