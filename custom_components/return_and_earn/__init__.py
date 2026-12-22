"""Return and Earn AU integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_LOCATION_UUID,
    CONF_POLL_INTERVAL,
    DEFAULT_POLL_INTERVAL,
    DOMAIN,
    LEGACY_DEFAULT_POLL_INTERVAL,
)
from .coordinator import ReturnAndEarnConfigEntry, ReturnAndEarnCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(
    hass: HomeAssistant, entry: ReturnAndEarnConfigEntry
) -> bool:
    """Set up a location."""
    coordinator = ReturnAndEarnCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: ReturnAndEarnConfigEntry
) -> bool:
    """Unload a location."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(
    hass: HomeAssistant, entry: ReturnAndEarnConfigEntry
) -> bool:
    """Migrate entries from before 1.1.0."""
    if entry.version > 1:
        return False
    if entry.minor_version >= 2:
        return True

    data = dict(entry.data)
    uuid = data[CONF_LOCATION_UUID]
    interval = data.pop(CONF_POLL_INTERVAL, LEGACY_DEFAULT_POLL_INTERVAL)
    if interval == LEGACY_DEFAULT_POLL_INTERVAL:
        interval = DEFAULT_POLL_INTERVAL

    # The location could be changed in the options, which left the old unique ID
    # and the old location's device behind.
    unique_id = entry.unique_id
    if unique_id != uuid:
        other = hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, uuid)
        if other is None:
            unique_id = uuid
        devices = dr.async_get(hass)
        for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
            if (DOMAIN, uuid) not in device.identifiers:
                devices.async_update_device(
                    device.id, remove_config_entry_id=entry.entry_id
                )

    hass.config_entries.async_update_entry(
        entry,
        data=data,
        options={**entry.options, CONF_POLL_INTERVAL: interval},
        unique_id=unique_id,
        minor_version=2,
    )
    return True
