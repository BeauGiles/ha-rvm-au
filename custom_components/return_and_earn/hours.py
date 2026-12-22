"""Opening hours parsing and scheduling."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta, tzinfo
import re

# Current format: "1=07:00-21:00,2=07:00-21:00" (1 is Monday).
# Before December 2026: "1:07:00:21:00,2:07:00:21:00".
_SEGMENT = re.compile(r"([1-7])[=:](\d{1,2}):(\d{2})[-:](\d{1,2}):(\d{2})")

_DAY = 24 * 60
_LOOKAHEAD_DAYS = 8


class OpeningHours:
    """Weekly opening hours in a location's own time zone."""

    def __init__(self, days: dict[int, list[tuple[int, int]]], tz: tzinfo) -> None:
        """Store (open, close) minutes after midnight for each ISO weekday."""
        self.days = days
        self._tz = tz

    @classmethod
    def parse(cls, raw: str | None, tz: tzinfo) -> OpeningHours | None:
        """Parse the API's hours, or return None if any part is not understood.

        A partly understood week would make some days look closed, so it is
        treated the same as no hours at all.
        """
        segments = [part.strip() for part in (raw or "").split(",") if part.strip()]
        if not segments:
            return None

        days: dict[int, list[tuple[int, int]]] = {}
        for segment in segments:
            if not (match := _SEGMENT.fullmatch(segment)):
                return None
            day, open_h, open_m, close_h, close_m = map(int, match.groups())
            if open_m > 59 or close_m > 59:
                return None
            opens = open_h * 60 + open_m
            closes = close_h * 60 + close_m
            if opens >= _DAY or closes > _DAY:
                return None
            if closes <= opens:  # Closes after midnight
                closes += _DAY
            days.setdefault(day, []).append((opens, closes))
        return cls(days, tz)

    def _periods(self, now: datetime) -> list[tuple[datetime, datetime]]:
        """Return the open periods around now in UTC, joining any that touch."""
        today = now.astimezone(self._tz).date()
        periods: list[tuple[datetime, datetime]] = []
        for offset in range(-1, _LOOKAHEAD_DAYS + 1):
            day = today + timedelta(days=offset)
            midnight = datetime.combine(day, time())
            for opens, closes in sorted(self.days.get(day.isoweekday(), [])):
                start, end = (
                    (midnight + timedelta(minutes=minutes))
                    .replace(tzinfo=self._tz)
                    .astimezone(UTC)
                    for minutes in (opens, closes)
                )
                if periods and start <= periods[-1][1]:
                    periods[-1] = (periods[-1][0], max(end, periods[-1][1]))
                else:
                    periods.append((start, end))
        return periods

    def is_open(self, now: datetime) -> bool:
        """Return whether the location is scheduled to be open."""
        return any(start <= now < end for start, end in self._periods(now))

    def next_opening(self, now: datetime) -> datetime | None:
        """Return the next scheduled opening after now."""
        return next((start for start, _ in self._periods(now) if start > now), None)

    def next_closing(self, now: datetime) -> datetime | None:
        """Return the next scheduled closing, or None if it never closes."""
        end = next((end for _, end in self._periods(now) if end > now), None)
        if end is None or end - now > timedelta(days=_LOOKAHEAD_DAYS - 1):
            return None
        return end

    def next_change(self, now: datetime) -> datetime | None:
        """Return the next scheduled opening or closing."""
        times = (self.next_opening(now), self.next_closing(now))
        return min((when for when in times if when), default=None)
