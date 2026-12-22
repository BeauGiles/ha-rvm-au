"""API client for Return and Earn AU."""

from __future__ import annotations

import math
from typing import Any
from urllib.parse import quote

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import (
    API_DETAIL_URL,
    API_HEADERS,
    API_LOCATIONS_URL,
    CATEGORY_DEPOT,
    LOCATION_TYPE_CENTRE,
    MACHINE_TYPE_SUFFIX,
    NEARBY_RESULTS,
    NOMINATIM_HEADERS,
    NOMINATIM_URL,
    SUPPORTED_CATEGORIES,
)
from .models import Location

_TIMEOUT = ClientTimeout(total=15)


class ReturnAndEarnError(Exception):
    """The API could not be reached or gave an unexpected response."""


class LocationNotFoundError(ReturnAndEarnError):
    """The API does not know this location."""


async def _get_json(
    session: ClientSession,
    url: str,
    headers: dict[str, str],
    params: dict[str, str] | None = None,
) -> Any:
    try:
        async with session.get(
            url, headers=headers, params=params, timeout=_TIMEOUT
        ) as response:
            if response.status == 404:
                raise LocationNotFoundError("Not found")
            if response.status != 200:
                raise ReturnAndEarnError(f"HTTP {response.status}")
            return await response.json(content_type=None)
    except (ClientError, TimeoutError, ValueError) as err:
        raise ReturnAndEarnError(str(err) or type(err).__name__) from err


async def fetch_locations(session: ClientSession) -> list[dict[str, Any]]:
    """Fetch every location in Australia that reports a live status."""
    payload = await _get_json(session, API_LOCATIONS_URL, API_HEADERS)
    try:
        return [
            location
            for location in payload["data"]
            if location["attributes"].get("category") in SUPPORTED_CATEGORIES
        ]
    except (KeyError, TypeError, AttributeError) as err:
        raise ReturnAndEarnError("Unexpected location list") from err


async def fetch_location(session: ClientSession, uuid: str) -> Location:
    """Fetch one location with its live status."""
    url = API_DETAIL_URL.format(uuid=quote(uuid, safe=""))
    payload = await _get_json(session, url, API_HEADERS)
    try:
        return Location.from_detail(uuid, payload)
    except (KeyError, TypeError, AttributeError) as err:
        raise ReturnAndEarnError("Unexpected location details") from err


async def geocode_address(
    session: ClientSession, address: str
) -> tuple[float, float] | None:
    """Return the coordinates of an Australian address, or None if not found."""
    params = {"q": address, "format": "json", "countrycodes": "au", "limit": "1"}
    results = await _get_json(session, NOMINATIM_URL, NOMINATIM_HEADERS, params)
    try:
        if not results:
            return None
        return float(results[0]["lat"]), float(results[0]["lon"])
    except (KeyError, TypeError, ValueError) as err:
        raise ReturnAndEarnError("Unexpected geocoding response") from err


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance between two points."""
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def other_kind(attributes: dict[str, Any]) -> str | None:
    """Return what a place is if it is not a standalone machine."""
    if attributes.get("category") == CATEGORY_DEPOT:
        return "depot"
    location_type = attributes.get("locationType") or ""
    if location_type.endswith(MACHINE_TYPE_SUFFIX):
        return None
    if location_type == LOCATION_TYPE_CENTRE:
        return "centre"
    return "shop or venue"


def nearest_choices(
    locations: list[dict[str, Any]],
    latitude: float,
    longitude: float,
    exclude: set[str | None],
    include_others: bool = False,
) -> dict[str, str]:
    """Return {uuid: label} for the nearest machines, and other places if asked."""
    scored = []
    for location in locations:
        attributes = location["attributes"]
        lat, lon = attributes.get("latitude"), attributes.get("longitude")
        if lat is None or lon is None or location["id"] in exclude:
            continue
        if other_kind(attributes) and not include_others:
            continue
        distance = distance_km(latitude, longitude, lat, lon)
        scored.append((distance, location["id"], attributes))
    scored.sort(key=lambda item: item[:2])

    choices = {}
    for distance, uuid, attributes in scored[:NEARBY_RESULTS]:
        place = " ".join(
            part for part in (attributes.get("city"), attributes.get("state")) if part
        )
        parts = [attributes.get("name") or uuid, attributes.get("address"), place]
        parts.append(other_kind(attributes))
        label = ", ".join(part for part in parts if part)
        choices[uuid] = f"{label} ({distance:.1f} km)"
    return choices
