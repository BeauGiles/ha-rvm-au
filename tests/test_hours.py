"""Test opening hours."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from custom_components.return_and_earn.hours import OpeningHours, parse_exceptions
from custom_components.return_and_earn.models import location_time_zone

TZ = ZoneInfo("Australia/Sydney")
WEEK = ",".join(f"{day}=07:00-21:00" for day in range(1, 8))


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=TZ)


@pytest.mark.parametrize("raw", ["1=07:00-21:00", "1:07:00:21:00", " 1=7:00-21:00 "])
def test_formats(raw):
    assert OpeningHours.parse(raw, TZ).days == {1: [(420, 1260)]}


@pytest.mark.parametrize(
    "raw",
    [None, "", "Mon 7-9", "8=07:00-21:00", "1=25:00-26:00", "1=07:00-21:00,nonsense"],
)
def test_not_understood(raw):
    assert OpeningHours.parse(raw, TZ) is None


@pytest.mark.parametrize(
    ("when", "is_open"),
    [
        ("2026-12-21T06:59:59", False),
        ("2026-12-21T07:00:00", True),
        ("2026-12-21T20:59:59", True),
        ("2026-12-21T21:00:00", False),
    ],
)
def test_boundaries(when, is_open):
    assert OpeningHours.parse(WEEK, TZ).is_open(at(when)) is is_open


def test_next_times_skip_closed_days():
    hours = OpeningHours.parse("1=08:00-16:00,6=08:00-12:00", TZ)
    now = at("2026-12-19T13:00")  # Saturday, after closing
    assert hours.next_opening(now) == at("2026-12-21T08:00")
    assert hours.next_closing(now) == at("2026-12-21T16:00")
    assert hours.next_change(now) == at("2026-12-21T08:00")


def test_placeholder_for_a_closed_day():
    hours = OpeningHours.parse("6=08:00-16:00,7=00:00-00:15,1=08:00-16:00", TZ)
    assert not hours.is_open(at("2026-12-20T00:05"))
    assert hours.next_opening(at("2026-12-19T17:00")) == at("2026-12-21T08:00")


def test_en_dash_in_dates():
    exceptions, unread = parse_exceptions("26/12/2026 9am \u2013 5pm.")
    assert (exceptions, unread) == ({date(2026, 12, 26): [(540, 1020)]}, [])


def test_overnight_and_split_days():
    hours = OpeningHours.parse("5=20:00-02:00,6=09:00-12:00,6=13:00-17:00", TZ)
    assert hours.is_open(at("2026-12-19T01:30"))
    assert not hours.is_open(at("2026-12-19T12:30"))
    assert hours.is_open(at("2026-12-19T13:30"))


def test_always_open_never_closes():
    hours = OpeningHours.parse(
        ",".join(f"{day}=00:00-24:00" for day in range(1, 8)), TZ
    )
    now = at("2026-12-21T12:00")
    assert hours.is_open(now)
    assert hours.next_change(now) is None


def test_daylight_saving_keeps_wall_clock_times():
    hours = OpeningHours.parse(WEEK, TZ)
    # Clocks go back on 4 April 2027
    opening = hours.next_opening(at("2027-04-03T22:00"))
    assert opening.astimezone(TZ).hour == 7


def test_time_zones():
    assert location_time_zone("TAS", "7250").key == "Australia/Hobart"
    assert location_time_zone("VIC", "3000").key == "Australia/Melbourne"
    assert location_time_zone("NSW", "2170").key == "Australia/Sydney"
    assert location_time_zone("NSW", "2880").key == "Australia/Broken_Hill"


def hours_with(text, raw=WEEK):
    exceptions, unread = parse_exceptions(text)
    assert unread == []
    return OpeningHours.parse(raw, TZ, exceptions)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Monday to Sunday 8.30am to 6pm.", {}),
        ("Mon to Sun 7am to 9pm. Closed 25/12/2026.", {25: []}),
        ("Mon to Sun 7am to 9pm. 25/12/2026 closed.", {25: []}),
        ("Temporary closed 10/12/2026 to 12/12/2026.", {10: [], 11: [], 12: []}),
        ("Closed on 25/12/2026 26/12/2026 and 28/12/2026", {25: [], 26: [], 28: []}),
        ("Sun closed.Closed on 25/12/2026.26/12/2026 closed", {25: [], 26: []}),
        (
            "Closed on 25/12/2026. 26/12/2026 28/12/2026 9am to 3.30pm.",
            {25: [], 26: [(540, 930)], 28: [(540, 930)]},
        ),
        (
            "24/12/2026 and 29/12/2026 to 30/12/2026 8.30am to 12pm.",
            {24: [(510, 720)], 29: [(510, 720)], 30: [(510, 720)]},
        ),
        ("31/12/2026 6pm to 1am.", {31: [(1080, 1500)]}),
        # Listed as closed and with hours
        ("31/12/2026 9am to 5pm. Closed on 31/12/2026.", {31: [(540, 1020)]}),
    ],
)
def test_dates(text, expected):
    assert parse_exceptions(text) == (
        {date(2026, 12, day): periods for day, periods in expected.items()},
        [],
    )


@pytest.mark.parametrize(
    "sentence",
    [
        "Closed 31/02/2027",
        "Closed 27/12/2026 to 25/12/2026",
        "Closed 25/12/2026 to 25/12/2027",
        "25/12/2026 13pm to 14pm",
        "Closed 25/12",
        "Reduced hours 25/12/2026",
    ],
)
def test_unread_dates_are_reported_and_ignored(sentence):
    text = f"Closed 01/01/2027. {sentence}."
    assert parse_exceptions(text) == ({date(2027, 1, 1): []}, [sentence])


def test_closed_on_christmas_day():
    hours = hours_with("Closed 25/12/2026.")
    assert hours.next_opening(at("2026-12-24T22:00")) == at("2026-12-26T07:00")
    assert not hours.is_open(at("2026-12-25T12:00"))
    assert hours.next_opening(at("2026-12-25T12:00")) == at("2026-12-26T07:00")
    assert hours.is_open(at("2026-12-26T12:00"))


def test_long_closure_and_special_hours():
    hours = hours_with(
        "24/12/2026 8am to 12pm. Closed on 25/12/2026 to 10/01/2027.",
    )
    assert hours.next_closing(at("2026-12-24T09:00")) == at("2026-12-24T12:00")
    assert not hours.is_open(at("2026-12-24T13:00"))
    assert hours.next_opening(at("2026-12-24T13:00")) == at("2027-01-11T07:00")


def test_always_open_except_christmas():
    hours = hours_with(
        "Closed 25/12/2026.",
        ",".join(f"{day}=00:00-24:00" for day in range(1, 8)),
    )
    assert hours.next_closing(at("2026-12-10T12:00")) == at("2026-12-25T00:00")
    assert hours.next_change(at("2026-12-25T12:00")) == at("2026-12-26T00:00")
    assert hours.next_change(at("2026-12-26T12:00")) is None
