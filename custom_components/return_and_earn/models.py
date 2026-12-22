"""Data models for Return and Earn AU."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, tzinfo
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from .hours import OpeningHours, parse_exceptions


class StreamStatus(StrEnum):
    """Status of one material stream, such as glass."""

    OPEN = "open"
    ALMOST_FULL = "almost_full"
    FULL = "full"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"
    CLOSED = "closed"


class OverallStatus(StrEnum):
    """Status of a location across all of its streams."""

    OPEN = "open"
    ALMOST_FULL = "almost_full"
    PARTLY_AVAILABLE = "partly_available"
    FULL = "full"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"
    CLOSED = "closed"


API_STATUSES = {
    "OPEN": StreamStatus.OPEN,
    "SEMI_FULL": StreamStatus.ALMOST_FULL,
    "FULL": StreamStatus.FULL,
    "CLOSED_FOR_SERVICE": StreamStatus.TEMPORARILY_UNAVAILABLE,
    "CLOSED": StreamStatus.CLOSED,
}

USABLE = frozenset({StreamStatus.OPEN, StreamStatus.ALMOST_FULL})
# Not usable even though the location itself is open.
UNAVAILABLE = frozenset({StreamStatus.FULL, StreamStatus.TEMPORARILY_UNAVAILABLE})


def overall_status(statuses: list[StreamStatus | None]) -> OverallStatus | None:
    """Combine stream statuses into one status for the location."""
    if not statuses or None in statuses:
        return None
    present = set(statuses)
    if present <= USABLE:
        if StreamStatus.ALMOST_FULL in present:
            return OverallStatus.ALMOST_FULL
        return OverallStatus.OPEN
    if present & USABLE:
        return OverallStatus.PARTLY_AVAILABLE
    if present == {StreamStatus.CLOSED}:
        return OverallStatus.CLOSED
    if present == {StreamStatus.FULL}:
        return OverallStatus.FULL
    return OverallStatus.TEMPORARILY_UNAVAILABLE


def location_time_zone(state: str | None, postcode: str | None) -> tzinfo:
    """Return the time zone a location's opening hours are written in."""
    if postcode == "2880":
        return ZoneInfo("Australia/Broken_Hill")
    return ZoneInfo(
        {"VIC": "Australia/Melbourne", "TAS": "Australia/Hobart"}.get(
            state or "", "Australia/Sydney"
        )
    )


@dataclass(frozen=True, slots=True)
class Location:
    """A return point and its live status."""

    uuid: str
    name: str
    attributes: dict[str, Any]
    organization: str | None
    payout_options: list[str]
    raw_statuses: dict[str, str]
    hours: OpeningHours | None
    unread_dates: list[str]

    @classmethod
    def from_detail(cls, uuid: str, payload: dict[str, Any]) -> Location:
        """Build a location from a details response."""
        attributes = payload["data"]["attributes"]
        meta = payload.get("meta") or {}
        # Operators list closures in the hours text or in the notes
        exceptions, unread_dates = parse_exceptions(
            ". ".join(
                attributes.get(key) or "" for key in ("readableOpeningHours", "info")
            )
        )
        return cls(
            uuid=uuid,
            name=attributes.get("name") or uuid,
            attributes=attributes,
            organization=(meta.get("organization") or {}).get("name"),
            # The API repeats some options
            payout_options=list(dict.fromkeys(meta.get("payoutOptions") or [])),
            raw_statuses=meta.get("status") or {},
            hours=OpeningHours.parse(
                attributes.get("openingHours"),
                location_time_zone(attributes.get("state"), attributes.get("zipCode")),
                exceptions,
            ),
            unread_dates=unread_dates,
        )

    def stream_status(self, stream: str) -> StreamStatus | None:
        """Return the status of one stream, or None if it is not recognised."""
        return API_STATUSES.get(self.raw_statuses.get(stream, ""))

    @property
    def status(self) -> OverallStatus | None:
        """Return the status across all streams."""
        return overall_status([self.stream_status(key) for key in self.raw_statuses])

    def is_open(self, now: datetime) -> bool | None:
        """Return whether the location is open, or None if that is not known.

        The live status wins when everything is closed, which covers
        closures that the operator has not listed.
        """
        status = self.status
        if status is OverallStatus.CLOSED:
            return False
        if self.hours is not None:
            return self.hours.is_open(now)
        return None if status is None else True
