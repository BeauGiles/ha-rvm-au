"""Test setup, entities, scheduling and migration."""

from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.return_and_earn.const import DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .conftest import DETAIL_URL, UUID

SENSOR = "sensor.moorebank_sports_club"
OPEN_NOW = "binary_sensor.moorebank_sports_club_open_now"


async def setup(hass, entry):
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def move_to(hass, freezer, when):
    freezer.move_to(when)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()


def respond(aioclient_mock, payload=None, **kwargs):
    aioclient_mock.clear_requests()
    aioclient_mock.get(DETAIL_URL, json=payload, **kwargs)


async def test_entities(hass, entry, machine, aioclient_mock, freezer):
    freezer.move_to("2026-12-21T12:00:00+11:00")
    respond(aioclient_mock, machine("OPEN", "CLOSED_FOR_SERVICE"))
    await setup(hass, entry)

    status = hass.states.get(f"{SENSOR}_status")
    assert status.state == "partly_available"
    assert status.attributes["address"] == "230 Heathcote Rd, Hammondville, NSW 2170"
    assert status.attributes["distance_km"] < 2
    assert hass.states.get(f"{SENSOR}_glass").state == "open"
    plastic = hass.states.get(f"{SENSOR}_plastic_cans")
    assert plastic.state == "temporarily_unavailable"
    assert plastic.name == "Moorebank Sports Club Plastic & cans"
    assert hass.states.get(OPEN_NOW).state == "on"
    closing = hass.states.get(f"{SENSOR}_next_closing").state
    assert closing == "2026-12-21T10:00:00+00:00"
    assert hass.states.get(f"{SENSOR}_glass_last_unavailable").state == "unknown"
    assert hass.states.get(f"{SENSOR}_plastic_cans_last_unavailable").state == (
        "2026-12-21T01:00:00+00:00"
    )


async def test_existing_entity_ids_are_kept(hass, entry, machine, aioclient_mock):
    registry = er.async_get(hass)
    old = {
        "sensor": ["overall_status", "glass_status", "plastic_cans_status"],
        "binary_sensor": ["open_now"],
    }
    ids = {
        key: registry.async_get_or_create(
            domain,
            DOMAIN,
            f"{UUID}_{key}",
            config_entry=entry,
            suggested_object_id=f"old_{key}",
        ).entity_id
        for domain, keys in old.items()
        for key in keys
    }
    respond(aioclient_mock, machine())
    await setup(hass, entry)
    for entity_id in ids.values():
        assert hass.states.get(entity_id).state not in ("unavailable", "unknown")


async def test_open_now_changes_on_time(hass, entry, machine, aioclient_mock, freezer):
    freezer.move_to("2026-12-21T20:58:00+11:00")
    respond(aioclient_mock, machine())
    await setup(hass, entry)
    assert hass.states.get(OPEN_NOW).state == "on"

    # Closes on schedule even though the API still says open
    respond(aioclient_mock, machine())
    await move_to(hass, freezer, "2026-12-21T21:00:01+11:00")
    assert hass.states.get(OPEN_NOW).state == "off"
    assert aioclient_mock.call_count == 1

    respond(aioclient_mock, machine("CLOSED", "CLOSED"))
    await move_to(hass, freezer, "2026-12-21T21:06:00+11:00")
    assert hass.states.get(OPEN_NOW).state == "off"

    respond(aioclient_mock, machine())
    await move_to(hass, freezer, "2026-12-22T07:00:01+11:00")
    assert hass.states.get(OPEN_NOW).state == "on"


async def test_all_closed_overrides_hours(
    hass, entry, machine, aioclient_mock, freezer
):
    freezer.move_to("2026-12-25T12:00:00+11:00")
    respond(aioclient_mock, machine("CLOSED", "CLOSED"))
    await setup(hass, entry)
    assert hass.states.get(OPEN_NOW).state == "off"


async def test_unreadable_hours_fall_back_and_warn(
    hass, entry, machine, aioclient_mock, caplog
):
    respond(aioclient_mock, machine(openingHours="MON 7-9"))
    await setup(hass, entry)
    assert hass.states.get(OPEN_NOW).state == "on"
    assert hass.states.get(f"{SENSOR}_next_opening").state == "unknown"
    await entry.runtime_data.async_refresh()
    assert caplog.text.count("unrecognised opening hours") == 1


@pytest.mark.parametrize(
    ("now", "status", "minutes"),
    [
        ("2026-12-21T12:00:00+11:00", "OPEN", 5),
        ("2026-12-21T12:00:00+11:00", "CLOSED", 5),
        ("2026-12-21T23:00:00+11:00", "CLOSED", 60),
        ("2026-12-21T21:05:00+11:00", "OPEN", 5),
        ("2026-12-21T06:30:00+11:00", "CLOSED", 15),
        ("2026-12-21T06:50:00+11:00", "CLOSED", 5),
    ],
)
async def test_poll_interval(
    hass, entry, machine, aioclient_mock, freezer, now, status, minutes
):
    freezer.move_to(now)
    respond(aioclient_mock, machine(status, status))
    await setup(hass, entry)
    assert entry.runtime_data.update_interval == timedelta(minutes=minutes)


async def test_unavailable_minutes(hass, entry, machine, aioclient_mock, freezer):
    total = f"{SENSOR}_plastic_cans_unavailable_today"
    freezer.move_to("2026-12-21T12:00:00+11:00")
    respond(aioclient_mock, machine("OPEN", "CLOSED_FOR_SERVICE"))
    await setup(hass, entry)
    assert float(hass.states.get(total).state) == 0

    respond(aioclient_mock, machine())
    freezer.move_to("2026-12-21T12:05:00+11:00")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(hass.states.get(total).state) == 5

    freezer.move_to("2026-12-21T12:30:00+11:00")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(hass.states.get(total).state) == 5
    assert float(hass.states.get(f"{SENSOR}_glass_unavailable_today").state) == 0

    # Kept over a reload, then reset the next day
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert float(hass.states.get(total).state) == 5
    freezer.move_to("2026-12-22T08:00:00+11:00")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(hass.states.get(total).state) == 0


async def test_depot_has_one_stream(hass, entry, machine, aioclient_mock):
    respond(aioclient_mock, machine(status={"centre": "OPEN"}, category="DEPOT"))
    await setup(hass, entry)
    assert hass.states.get(f"{SENSOR}_recycling_centre").state == "open"
    assert hass.states.get(f"{SENSOR}_glass") is None


async def test_stream_added_later(hass, entry, machine, aioclient_mock):
    respond(aioclient_mock, machine(status={"glass": "OPEN"}))
    await setup(hass, entry)
    assert hass.states.get(f"{SENSOR}_plastic_cans") is None
    respond(aioclient_mock, machine())
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(f"{SENSOR}_plastic_cans").state == "open"


@pytest.mark.parametrize("response", [{"status": 500}, {"text": "[]"}, {"text": "x"}])
async def test_bad_response_retries(hass, entry, aioclient_mock, response):
    aioclient_mock.get(DETAIL_URL, **response)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload(hass, entry, machine, aioclient_mock):
    respond(aioclient_mock, machine())
    await setup(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


@pytest.mark.parametrize(("old", "new"), [(15, 5), (30, 30)])
async def test_migration(hass, machine, aioclient_mock, old, new):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Moved",
        unique_id="previous-location",
        data={"location_uuid": UUID, "location_name": "Moved", "poll_interval": old},
    )
    entry.add_to_hass(hass)
    devices = dr.async_get(hass)
    stale = devices.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, "previous-location")}
    )
    respond(aioclient_mock, machine())
    await setup(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert entry.minor_version == 2
    assert entry.unique_id == UUID
    assert entry.options == {"poll_interval": new}
    assert "poll_interval" not in entry.data
    assert devices.async_get(stale.id) is None


@pytest.mark.parametrize(
    ("state", "host"),
    [
        ("NSW", "returnandearn-app.com"),
        ("VIC", "cdsvicwest-app.com"),
        ("TAS", "recyclerewards-app.com"),
    ],
)
async def test_device_link(hass, entry, machine, aioclient_mock, state, host):
    respond(aioclient_mock, machine(state=state))
    await setup(hass, entry)
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert device.configuration_url == f"https://{host}/locations/{UUID}"


async def test_listed_closure(hass, entry, machine, aioclient_mock, freezer, caplog):
    freezer.move_to("2026-12-24T22:00:00+11:00")
    text = "Monday to Sunday 7am to 9pm. Closed 25/12/2026. Maybe 31/12/2026."
    respond(aioclient_mock, machine("CLOSED", "CLOSED", readableOpeningHours=text))
    await setup(hass, entry)
    opening = hass.states.get(f"{SENSOR}_next_opening").state
    assert opening == "2026-12-25T20:00:00+00:00"  # 7am on 26 December
    assert "Maybe 31/12/2026" in caplog.text
