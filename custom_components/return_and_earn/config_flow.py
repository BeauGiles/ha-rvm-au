"""Config flow for Return and Earn AU."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import (
    LocationNotFoundError,
    ReturnAndEarnError,
    fetch_location,
    fetch_locations,
    geocode_address,
    nearest_choices,
)
from .const import (
    CONF_INCLUDE_OTHERS,
    CONF_LOCATION_NAME,
    CONF_LOCATION_UUID,
    CONF_POLL_INTERVAL,
    CONF_SEARCH_ADDRESS,
    DEFAULT_POLL_INTERVAL,
    DOMAIN,
)


class ReturnAndEarnConfigFlow(ConfigFlow, domain=DOMAIN):
    """Find a location near home, near an address, or by UUID."""

    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Initialise the flow."""
        self._choices: dict[str, str] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose how to find a location."""
        return self.async_show_menu(
            step_id="user",
            menu_options=["near_home", "near_home_all", "address", "manual_uuid"],
        )

    async def async_step_near_home(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """List the machines nearest to home."""
        return await self._pick_near_home(include_others=False)

    async def async_step_near_home_all(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """List the machines and other places nearest to home."""
        return await self._pick_near_home(include_others=True)

    async def _pick_near_home(self, include_others: bool) -> ConfigFlowResult:
        home = self.hass.config
        try:
            await self._find_near(home.latitude, home.longitude, include_others)
        except ReturnAndEarnError:
            return self.async_abort(reason="cannot_connect")
        return await self.async_step_pick()

    async def async_step_address(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """List the locations nearest to an address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            session = async_get_clientsession(self.hass)
            try:
                coordinates = await geocode_address(
                    session, user_input[CONF_SEARCH_ADDRESS]
                )
                if coordinates:
                    await self._find_near(*coordinates, user_input[CONF_INCLUDE_OTHERS])
                    return await self.async_step_pick()
                errors[CONF_SEARCH_ADDRESS] = "address_not_found"
            except ReturnAndEarnError:
                errors["base"] = "cannot_connect"

        schema = vol.Schema(
            {
                vol.Required(CONF_SEARCH_ADDRESS): str,
                vol.Required(CONF_INCLUDE_OTHERS, default=False): BooleanSelector(),
            }
        )
        return self.async_show_form(
            step_id="address",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_pick(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one of the locations found."""
        if not self._choices:
            return self.async_abort(reason="no_locations")

        errors: dict[str, str] = {}
        if user_input is not None:
            result = await self._create(user_input[CONF_LOCATION_UUID], errors)
            if result:
                return result

        options = [
            SelectOptionDict(value=uuid, label=label)
            for uuid, label in self._choices.items()
        ]
        selector = SelectSelector(
            SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
        )
        return self.async_show_form(
            step_id="pick",
            data_schema=vol.Schema({vol.Required(CONF_LOCATION_UUID): selector}),
            errors=errors,
        )

    async def async_step_manual_uuid(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter a location's UUID."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                uuid = str(UUID(user_input[CONF_LOCATION_UUID].strip()))
            except ValueError:
                errors[CONF_LOCATION_UUID] = "invalid_uuid"
            else:
                if result := await self._create(uuid, errors):
                    return result

        schema = vol.Schema({vol.Required(CONF_LOCATION_UUID): str})
        return self.async_show_form(
            step_id="manual_uuid",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def _find_near(
        self, latitude: float, longitude: float, include_others: bool
    ) -> None:
        locations = await fetch_locations(async_get_clientsession(self.hass))
        configured = {
            entry.data.get(CONF_LOCATION_UUID)
            for entry in self._async_current_entries(include_ignore=False)
        }
        self._choices = nearest_choices(
            locations, latitude, longitude, configured, include_others
        )

    async def _create(
        self, uuid: str, errors: dict[str, str]
    ) -> ConfigFlowResult | None:
        """Check the location and create its entry, or fill in errors."""
        await self.async_set_unique_id(uuid)
        self._abort_if_unique_id_configured()
        try:
            location = await fetch_location(async_get_clientsession(self.hass), uuid)
        except LocationNotFoundError:
            errors[CONF_LOCATION_UUID] = "location_not_found"
        except ReturnAndEarnError:
            errors["base"] = "cannot_connect"
        else:
            return self.async_create_entry(
                title=location.name,
                data={CONF_LOCATION_UUID: uuid, CONF_LOCATION_NAME: location.name},
                options={CONF_POLL_INTERVAL: DEFAULT_POLL_INTERVAL},
            )
        return None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ReturnAndEarnOptionsFlow:
        """Return the options flow."""
        return ReturnAndEarnOptionsFlow()


class ReturnAndEarnOptionsFlow(OptionsFlowWithReload):
    """Change how often a location is checked."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set the polling interval."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_POLL_INTERVAL: int(user_input[CONF_POLL_INTERVAL])}
            )

        current = self.config_entry.options.get(
            CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL
        )
        selector = NumberSelector(
            NumberSelectorConfig(
                min=1,
                max=1440,
                step=1,
                mode=NumberSelectorMode.BOX,
                unit_of_measurement="min",
            )
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {vol.Required(CONF_POLL_INTERVAL, default=current): selector}
            ),
        )
