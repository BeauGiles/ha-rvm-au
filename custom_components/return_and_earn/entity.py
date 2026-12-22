"""Base entity for Return and Earn AU."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CATEGORY_DEPOT, DOMAIN
from .coordinator import ReturnAndEarnCoordinator


class ReturnAndEarnEntity(CoordinatorEntity[ReturnAndEarnCoordinator]):
    """An entity belonging to one location."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ReturnAndEarnCoordinator, unique_key: str) -> None:
        """Set the unique ID and device."""
        super().__init__(coordinator)
        location = coordinator.data
        depot = location.attributes.get("category") == CATEGORY_DEPOT
        self._attr_unique_id = f"{coordinator.uuid}_{unique_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.uuid)},
            name=coordinator.config_entry.title,
            manufacturer=" / ".join(filter(None, ("TOMRA", location.organization))),
            model="Depot" if depot else "Reverse vending machine",
        )
