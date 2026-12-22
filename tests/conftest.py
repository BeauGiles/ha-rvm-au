"""Shared fixtures. The JSON files are trimmed real API responses."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.return_and_earn.const import API_DETAIL_URL, DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"
UUID = "2b87725b-3273-38a2-96e6-8c4f2438b317"
DETAIL_URL = API_DETAIL_URL.format(uuid=UUID)


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    """Load the integration from this repository."""


@pytest.fixture(autouse=True)
async def _sydney(hass):
    await hass.config.async_update(
        time_zone="Australia/Sydney", latitude=-33.95, longitude=150.95
    )


@pytest.fixture
def machine():
    """Build a details response with the given stream statuses."""
    payload = json.loads((FIXTURES / "machine.json").read_text())

    def build(glass="OPEN", plastic="OPEN", *, status=None, **attributes):
        result = copy.deepcopy(payload)
        result["meta"]["status"] = status or {
            "glass": glass,
            "plasticAndCans": plastic,
        }
        result["data"]["attributes"].update(attributes)
        return result

    return build


@pytest.fixture
def locations():
    """Return the location list."""
    return json.loads((FIXTURES / "locations.json").read_text())


@pytest.fixture
def entry(hass):
    """Return an entry for the machine."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Moorebank Sports Club",
        unique_id=UUID,
        data={"location_uuid": UUID, "location_name": "Moorebank Sports Club"},
        options={"poll_interval": 5},
        minor_version=2,
    )
    entry.add_to_hass(hass)
    return entry
