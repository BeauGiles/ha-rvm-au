"""Opening hours parsing and scheduling."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta, tzinfo
import re

# Current format: "1=07:00-21:00,2=07:00-21:00" (1 is Monday).
# Before December 2026: "1:07:00:21:00,2:07:00:21:00".
_SEGMENT = re.compile(r"([1-7])[=:](\d{1,2}):(\d{2})[-:](\d{1,2}):(\d{2})")

_DAY = 24 * 60
# How the API writes a day that is closed
_CLOSED_ALL_DAY = (0, 15)
_LOOKAHEAD_DAYS = 8

# Dates in the operator's text, such as "Closed on 25/12/2026 to 27/12/2026" and
# "24/12/2026 and 31/12/2026 8.30am to 12pm".
_SENTENCE_END = re.compile(r"\.+(?=\s|[a-z]|$|\d{1,2}/)", re.IGNORECASE)
_DATE = r"\d{1,2}/\d{1,2}/\d{4}"
_DATE_RANGE = rf"{_DATE}(?:\s*(?:to|-|\u2013)\s*{_DATE})?"
_DATES = rf"(?P<dates>{_DATE_RANGE}(?:(?:\s*,\s*|\s+and\s+|\s+){_DATE_RANGE})*)"
_CLOSED = r"(?:temporar(?:y|ily)\s+)?closed"
_CLOSED_DATES = (
    re.compile(rf"{_CLOSED}(?:\s+(?:on|from))?\s+{_DATES}", re.IGNORECASE),
    re.compile(rf"{_DATES}\s+{_CLOSED}", re.IGNORECASE),
)
_CLOCK = r"(\d{1,2})(?:[.:](\d{2}))?\s*(am|pm)"
_SPECIAL_DATES = re.compile(
    rf"{_DATES}\s+{_CLOCK}\s*(?:to|-|\u2013)\s*{_CLOCK}", re.IGNORECASE
)
_MAX_RANGE_DAYS = 120

type _Periods = list[tuple[int, int]]


def _parse_dates(text: str) -> list[date]:
    """Expand dates and date ranges. Raises ValueError if any is not valid."""
    days: list[date] = []
    for item in re.findall(_DATE_RANGE, text):
        ends = [
            date(int(year), int(month), int(day))
            for day, month, year in re.findall(r"(\d+)/(\d+)/(\d+)", item)
        ]
        length = (ends[-1] - ends[0]).days
        if not 0 <= length <= _MAX_RANGE_DAYS:
            raise ValueError(f"Unlikely date range: {item}")
        days.extend(ends[0] + timedelta(days=offset) for offset in range(length + 1))
    return days


def _parse_clock(hour: str, minute: str | None, half: str) -> int:
    """Return minutes after midnight. Raises ValueError if not a valid time."""
    if not 1 <= int(hour) <= 12 or int(minute or 0) > 59:
        raise ValueError(f"Not a time: {hour}:{minute}")
    hours = int(hour) % 12 + (12 if half.lower() == "pm" else 0)
    return hours * 60 + int(minute or 0)


def parse_exceptions(text: str | None) -> tuple[dict[date, _Periods], list[str]]:
    """Read closures and special hours for particular dates.

    Returns the open periods for each date, empty when closed, and any sentences
    that mention a date but were not understood.
    """
    closed: dict[date, _Periods] = {}
    special: dict[date, _Periods] = {}
    unread: list[str] = []
    for sentence in map(str.strip, _SENTENCE_END.split(text or "")):
        if not re.search(r"\d/\d", sentence):
            continue
        try:
            if match := next(
                filter(None, (form.fullmatch(sentence) for form in _CLOSED_DATES)), None
            ):
                closed.update((day, []) for day in _parse_dates(match["dates"]))
            elif match := _SPECIAL_DATES.fullmatch(sentence):
                opens = _parse_clock(*match.groups()[1:4])
                closes = _parse_clock(*match.groups()[4:7])
                if closes <= opens:  # Closes after midnight
                    closes += _DAY
                special.update(
                    (day, [(opens, closes)]) for day in _parse_dates(match["dates"])
                )
            else:
                unread.append(sentence)
        except ValueError:
            unread.append(sentence)
    # If a date is listed both ways, trust the one that gives hours
    return closed | special, unread


class OpeningHours:
    """Opening hours in a location's own time zone."""

    def __init__(
        self,
        days: dict[int, _Periods],
        tz: tzinfo,
        exceptions: dict[date, _Periods] | None = None,
    ) -> None:
        """Store (open, close) minutes after midnight for each ISO weekday.

        Exceptions replace the weekly hours on particular dates.
        """
        self.days = days
        self.exceptions = exceptions or {}
        self._tz = tz

    @classmethod
    def parse(
        cls,
        raw: str | None,
        tz: tzinfo,
        exceptions: dict[date, _Periods] | None = None,
    ) -> OpeningHours | None:
        """Parse the API's hours, or return None if any part is not understood.

        A partly understood week would make some days look closed, so it is
        treated the same as no hours at all.
        """
        segments = [part.strip() for part in (raw or "").split(",") if part.strip()]
        if not segments:
            return None

        days: dict[int, _Periods] = {}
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
            if (opens, closes) == _CLOSED_ALL_DAY:
                continue
            if closes <= opens:  # Closes after midnight
                closes += _DAY
            days.setdefault(day, []).append((opens, closes))
        return cls(days, tz, exceptions)

    def _last_day(self, now: datetime) -> date:
        """Return how far ahead to look: a full week past any listed dates."""
        today = now.astimezone(self._tz).date()
        limit = today + timedelta(days=_MAX_RANGE_DAYS)
        listed = [day for day in self.exceptions if today <= day <= limit]
        return max([today, *listed]) + timedelta(days=_LOOKAHEAD_DAYS)

    def _periods(self, now: datetime) -> list[tuple[datetime, datetime]]:
        """Return the open periods around now in UTC, joining any that touch."""
        today = now.astimezone(self._tz).date()
        periods: list[tuple[datetime, datetime]] = []
        for offset in range(-1, (self._last_day(now) - today).days + 1):
            day = today + timedelta(days=offset)
            midnight = datetime.combine(day, time())
            for opens, closes in sorted(
                self.exceptions.get(day, self.days.get(day.isoweekday(), []))
            ):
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
        if end is None or end.astimezone(self._tz).date() > self._last_day(now):
            return None
        return end

    def next_change(self, now: datetime) -> datetime | None:
        """Return the next scheduled opening or closing."""
        times = (self.next_opening(now), self.next_closing(now))
        return min((when for when in times if when), default=None)
