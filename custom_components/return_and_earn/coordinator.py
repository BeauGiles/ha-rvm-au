"""Update coordinator for Return and Earn AU."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import ReturnAndEarnError, fetch_location
from .const import (
    ACTIVE_MARGIN,
    CLOSED_POLL_INTERVAL,
    CONF_LOCATION_UUID,
    CONF_POLL_INTERVAL,
    DEFAULT_POLL_INTERVAL,
    DOMAIN,
)
from .models import API_STATUSES, Location, OverallStatus

_LOGGER = logging.getLogger(__name__)

type ReturnAndEarnConfigEntry = ConfigEntry[ReturnAndEarnCoordinator]


class ReturnAndEarnCoordinator(DataUpdateCoordinator[Location]):
    """Poll one location, often while it is open and rarely while it is closed."""

    config_entry: ReturnAndEarnConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ReturnAndEarnConfigEntry) -> None:
        """Set up polling for the entry's location."""
        self.uuid: str = entry.data[CONF_LOCATION_UUID]
        self._open_interval = timedelta(
            minutes=entry.options.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)
        )
        self._cancel_change: CALLBACK_TYPE | None = None
        self._warned: set[str] = set()
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{self.uuid}",
            update_interval=self._open_interval,
        )

    async def _async_update_data(self) -> Location:
        """Fetch the location and plan the next check."""
        try:
            location = await fetch_location(
                async_get_clientsession(self.hass), self.uuid
            )
        except ReturnAndEarnError as err:
            raise UpdateFailed(f"Could not update {self.uuid}: {err}") from err

        self._warn_about_unknown_values(location)
        now = dt_util.utcnow()
        self.update_interval = self._interval_for(location, now)
        self._track_next_change(location, now)
        return location

    def _interval_for(self, location: Location, now: datetime) -> timedelta:
        """Return how long to wait before the next check."""
        hours = location.hours
        if (
            hours is None
            or location.status is not OverallStatus.CLOSED
            or hours.is_open(now)
            or hours.is_open(now + ACTIVE_MARGIN)
        ):
            return self._open_interval

        interval = max(CLOSED_POLL_INTERVAL, self._open_interval)
        if opening := hours.next_opening(now):
            interval = min(interval, opening - ACTIVE_MARGIN - now)
        return max(interval, timedelta(minutes=1))

    @callback
    def _track_next_change(self, location: Location, now: datetime) -> None:
        """Update at the moment the location is due to open or close."""
        self._stop_tracking()
        if location.hours and (change := location.hours.next_change(now)):
            self._cancel_change = async_track_point_in_utc_time(
                self.hass, self._handle_change, change
            )

    async def _handle_change(self, now: datetime) -> None:
        """Handle a scheduled opening or closing."""
        self._cancel_change = None
        # Plan the one after now, in case the refresh below fails
        self._track_next_change(self.data, dt_util.utcnow())
        self.async_update_listeners()
        await self.async_request_refresh()

    @callback
    def _stop_tracking(self) -> None:
        if self._cancel_change:
            self._cancel_change()
            self._cancel_change = None

    async def async_shutdown(self) -> None:
        """Stop polling and tracking."""
        self._stop_tracking()
        await super().async_shutdown()

    def _warn_about_unknown_values(self, location: Location) -> None:
        """Log API values this version does not understand, once each."""
        raw_hours = location.attributes.get("openingHours")
        if raw_hours and location.hours is None:
            self._warn_once("opening hours", raw_hours)
        for sentence in location.unread_dates:
            self._warn_once("opening dates", sentence)
        for status in location.raw_statuses.values():
            if status not in API_STATUSES and status != "UNKNOWN":
                self._warn_once("status", str(status))

    def _warn_once(self, kind: str, value: str) -> None:
        if value not in self._warned:
            self._warned.add(value)
            _LOGGER.warning(
                "%s: unrecognised %s from the API, please report it: %s",
                self.config_entry.title,
                kind,
                value,
            )
