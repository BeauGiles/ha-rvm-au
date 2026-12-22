"""Test the config and options flows."""

import pytest

from custom_components.return_and_earn.const import (
    API_LOCATIONS_URL,
    DOMAIN,
    NOMINATIM_URL,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from .conftest import DETAIL_URL, UUID


async def choose(hass, step):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def submit(hass, result, **data):
    return await hass.config_entries.flow.async_configure(result["flow_id"], data)


def options_of(result):
    return next(iter(result["data_schema"].schema.values())).config["options"]


async def test_near_home(hass, aioclient_mock, locations, machine):
    aioclient_mock.get(API_LOCATIONS_URL, json=locations)
    aioclient_mock.get(DETAIL_URL, json=machine())
    result = await choose(hass, "near_home")
    options = options_of(result)
    assert options[0]["value"] == UUID
    assert options[0]["label"].startswith(
        "Moorebank Sports Club, 230 Heathcote Rd, Hammondville NSW ("
    )
    assert not any(option["value"].startswith("ext-") for option in options)
    assert any(" VIC" in option["label"] for option in options)
    assert any(" TAS" in option["label"] for option in options)

    result = await submit(hass, result, location_uuid=UUID)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Moorebank Sports Club"
    assert result["result"].unique_id == UUID
    assert result["options"] == {"poll_interval": 5}


def is_other(option):
    kinds = (", depot (", ", centre (", ", shop or venue (")
    return any(kind in option["label"] for kind in kinds)


async def test_others_places_are_opt_in(hass, aioclient_mock, locations):
    aioclient_mock.get(API_LOCATIONS_URL, json=locations)
    machines = options_of(await choose(hass, "near_home"))
    assert machines
    assert not any(is_other(option) for option in machines)
    types = {
        location["id"]: location["attributes"]["locationType"]
        for location in locations["data"]
    }
    assert {types[option["value"]] for option in machines} == {
        "ACP",
        "AUS_VIC_ACP",
        "AUS_TAS_ACP",
    }

    everything = options_of(await choose(hass, "near_home_all"))
    others = [option for option in everything if is_other(option)]
    assert any("depot" in option["label"] for option in others)
    assert any("shop or venue" in option["label"] for option in others)
    assert any("Centre Guildford" in option["label"] for option in others)
    assert len(everything) == len(machines) + len(others)


@pytest.mark.parametrize("include", [False, True])
async def test_address_can_include_others(hass, aioclient_mock, locations, include):
    aioclient_mock.get(API_LOCATIONS_URL, json=locations)
    aioclient_mock.get(NOMINATIM_URL, json=[{"lat": "-33.8", "lon": "151.0"}])
    result = await choose(hass, "address")
    result = await submit(
        hass, result, search_address="Parramatta", include_others=include
    )
    assert any(is_other(option) for option in options_of(result)) is include


async def test_configured_locations_are_not_offered(
    hass, entry, aioclient_mock, locations
):
    aioclient_mock.get(API_LOCATIONS_URL, json=locations)
    result = await choose(hass, "near_home")
    assert UUID not in [option["value"] for option in options_of(result)]


async def test_near_home_cannot_connect(hass, aioclient_mock):
    aioclient_mock.get(API_LOCATIONS_URL, status=503)
    result = await choose(hass, "near_home")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_connect"


async def test_address(hass, aioclient_mock, locations):
    aioclient_mock.get(API_LOCATIONS_URL, json=locations)
    aioclient_mock.get(NOMINATIM_URL, json=[])
    result = await choose(hass, "address")
    result = await submit(hass, result, search_address="Nowhere")
    assert result["errors"] == {"search_address": "address_not_found"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_LOCATIONS_URL, json=locations)
    aioclient_mock.get(NOMINATIM_URL, json=[{"lat": "-42.88", "lon": "147.33"}])
    result = await submit(hass, result, search_address="Hobart")
    assert result["step_id"] == "pick"
    assert " TAS" in options_of(result)[0]["label"]


@pytest.mark.parametrize(
    ("uuid", "status", "errors"),
    [
        ("nope", 200, {"location_uuid": "invalid_uuid"}),
        (UUID, 404, {"location_uuid": "location_not_found"}),
        (UUID, 500, {"base": "cannot_connect"}),
    ],
)
async def test_manual_errors(hass, aioclient_mock, uuid, status, errors):
    aioclient_mock.get(DETAIL_URL, status=status)
    result = await choose(hass, "manual_uuid")
    result = await submit(hass, result, location_uuid=uuid)
    assert result["errors"] == errors


async def test_manual_already_configured(hass, entry):
    result = await choose(hass, "manual_uuid")
    result = await submit(hass, result, location_uuid=UUID.upper())
    assert result["reason"] == "already_configured"


async def test_options(hass, entry, aioclient_mock, machine):
    aioclient_mock.get(DETAIL_URL, json=machine())
    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"poll_interval": 10}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"poll_interval": 10}
    assert entry.runtime_data.update_interval.total_seconds() == 600
