"""Binary sensor for whether a location is open."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import ReturnAndEarnConfigEntry, ReturnAndEarnCoordinator
from .entity import ReturnAndEarnEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ReturnAndEarnConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensor."""
    async_add_entities([OpenNowBinarySensor(entry.runtime_data)])


class OpenNowBinarySensor(ReturnAndEarnEntity, BinarySensorEntity):
    """Whether the location is open right now."""

    _attr_translation_key = "open_now"
    _attr_device_class = BinarySensorDeviceClass.OPENING
    _unrecorded_attributes = frozenset({"opening_hours"})

    def __init__(self, coordinator: ReturnAndEarnCoordinator) -> None:
        """Set up the entity."""
        super().__init__(coordinator, "open_now")

    @property
    def is_on(self) -> bool | None:
        """Return whether the location is open."""
        return self.coordinator.data.is_open(dt_util.utcnow())

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Return the opening hours as written by the operator."""
        attributes = self.coordinator.data.attributes
        return {"opening_hours": attributes.get("readableOpeningHours")}
