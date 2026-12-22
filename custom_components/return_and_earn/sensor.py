"""Sensors for Return and Earn AU."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    EntityCategory,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import distance_km
from .coordinator import ReturnAndEarnConfigEntry, ReturnAndEarnCoordinator
from .entity import ReturnAndEarnEntity
from .models import UNAVAILABLE, OverallStatus, StreamStatus

PARALLEL_UPDATES = 0

# API stream names and the keys used in unique IDs and translations. The first
# two keep the unique IDs from 1.0.0.
STREAMS = {
    "glass": "glass",
    "plasticAndCans": "plastic_cans",
    "centre": "centre",
    "PET": "pet",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ReturnAndEarnConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors, including for any streams that appear later."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            OverallStatusSensor(coordinator),
            ScheduleSensor(coordinator, "next_opening"),
            ScheduleSensor(coordinator, "next_closing"),
        ]
    )

    added: set[str] = set()

    @callback
    def add_streams() -> None:
        new = [
            stream
            for stream in coordinator.data.raw_statuses
            if stream in STREAMS and stream not in added
        ]
        added.update(new)
        async_add_entities(
            sensor(coordinator, stream)
            for stream in new
            for sensor in (
                StreamStatusSensor,
                UnavailableTodaySensor,
                LastUnavailableSensor,
            )
        )

    add_streams()
    entry.async_on_unload(coordinator.async_add_listener(add_streams))


class OverallStatusSensor(ReturnAndEarnEntity, SensorEntity):
    """Status across all streams, with details of the location."""

    _attr_translation_key = "status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(OverallStatus)
    _unrecorded_attributes = frozenset(
        {
            "access_notes",
            "address",
            "category",
            "distance_km",
            ATTR_LATITUDE,
            "location_type",
            ATTR_LONGITUDE,
            "max_items_per_session",
            "opening_hours",
            "organization",
            "payout_options",
        }
    )

    def __init__(self, coordinator: ReturnAndEarnCoordinator) -> None:
        """Set up the entity."""
        super().__init__(coordinator, "overall_status")

    @property
    def native_value(self) -> OverallStatus | None:
        """Return the overall status."""
        return self.coordinator.data.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return details of the location."""
        location = self.coordinator.data
        details = location.attributes
        latitude, longitude = details.get("latitude"), details.get("longitude")
        region = " ".join(filter(None, (details.get("state"), details.get("zipCode"))))
        address = (details.get("address"), details.get("city"), region)
        attributes = {
            "address": ", ".join(filter(None, address)),
            "access_notes": details.get("info"),
            "opening_hours": details.get("readableOpeningHours"),
            "organization": location.organization,
            "location_type": details.get("locationType"),
            "category": details.get("category"),
            "max_items_per_session": details.get("maxItemsPerSession"),
            "payout_options": location.payout_options,
        }
        if latitude is not None and longitude is not None:
            home = self.hass.config
            attributes[ATTR_LATITUDE] = latitude
            attributes[ATTR_LONGITUDE] = longitude
            attributes["distance_km"] = round(
                distance_km(home.latitude, home.longitude, latitude, longitude), 1
            )
        return attributes


class ScheduleSensor(ReturnAndEarnEntity, SensorEntity):
    """The next scheduled opening or closing time."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: ReturnAndEarnCoordinator, key: str) -> None:
        """Set up the entity."""
        super().__init__(coordinator, key)
        self._attr_translation_key = key
        self._key = key

    @property
    def native_value(self) -> datetime | None:
        """Return the scheduled time."""
        if (hours := self.coordinator.data.hours) is None:
            return None
        now = dt_util.utcnow()
        if self._key == "next_opening":
            return hours.next_opening(now)
        return hours.next_closing(now)


class StreamSensor(ReturnAndEarnEntity):
    """Base for sensors about one material stream."""

    def __init__(
        self, coordinator: ReturnAndEarnCoordinator, stream: str, suffix: str
    ) -> None:
        """Set up the entity."""
        key = f"{STREAMS[stream]}_{suffix}"
        super().__init__(coordinator, key)
        self._attr_translation_key = key
        self._stream = stream

    @property
    def stream_status(self) -> StreamStatus | None:
        """Return the stream's current status."""
        return self.coordinator.data.stream_status(self._stream)

    @property
    def stream_unavailable(self) -> bool:
        """Return whether the stream is known to be out of action right now."""
        return (
            self.coordinator.last_update_success and self.stream_status in UNAVAILABLE
        )


class StreamStatusSensor(StreamSensor, SensorEntity):
    """Status of one stream."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(StreamStatus)

    def __init__(self, coordinator: ReturnAndEarnCoordinator, stream: str) -> None:
        """Set up the entity."""
        super().__init__(coordinator, stream, "status")

    @property
    def native_value(self) -> StreamStatus | None:
        """Return the stream's status."""
        return self.stream_status


class UnavailableTodaySensor(StreamSensor, RestoreSensor):
    """Minutes a stream has been full or temporarily unavailable today.

    This is numeric so Home Assistant keeps it in long-term statistics, unlike
    the status itself. It is as precise as the polling interval.
    """

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: ReturnAndEarnCoordinator, stream: str) -> None:
        """Set up the entity."""
        super().__init__(coordinator, stream, "unavailable_today")
        self._minutes = 0.0
        self._day = dt_util.start_of_local_day()
        self._since: datetime | None = None

    async def async_added_to_hass(self) -> None:
        """Restore today's total."""
        await super().async_added_to_hass()
        state = await self.async_get_last_state()
        data = await self.async_get_last_sensor_data()
        if (
            state
            and data
            and isinstance(data.native_value, (int, float))
            and state.last_updated >= self._day
        ):
            self._minutes = float(data.native_value)
        self._count(dt_util.utcnow())

    @callback
    def _handle_coordinator_update(self) -> None:
        self._count(dt_util.utcnow())
        super()._handle_coordinator_update()

    def _count(self, now: datetime) -> None:
        """Add the time since the last update if the stream was unavailable."""
        today = dt_util.start_of_local_day(dt_util.as_local(now))
        if today != self._day:
            self._day = today
            self._minutes = 0.0
        if self._since is not None:
            elapsed = now - max(self._since, today)
            self._minutes += elapsed.total_seconds() / 60
        self._since = now if self.stream_unavailable else None

    @property
    def native_value(self) -> float:
        """Return the minutes so far today."""
        return round(self._minutes, 1)


class LastUnavailableSensor(StreamSensor, RestoreSensor):
    """When a stream was last seen full or temporarily unavailable."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: ReturnAndEarnCoordinator, stream: str) -> None:
        """Set up the entity."""
        super().__init__(coordinator, stream, "last_unavailable")

    async def async_added_to_hass(self) -> None:
        """Restore the last known time."""
        await super().async_added_to_hass()
        data = await self.async_get_last_sensor_data()
        if data and isinstance(data.native_value, datetime):
            self._attr_native_value = data.native_value
        self._note()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._note()
        super()._handle_coordinator_update()

    def _note(self) -> None:
        if self.stream_unavailable:
            self._attr_native_value = dt_util.utcnow().replace(microsecond=0)
