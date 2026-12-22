"""Test opening hours."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from custom_components.return_and_earn.hours import OpeningHours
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
