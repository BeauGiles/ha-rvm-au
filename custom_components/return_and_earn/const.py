"""Constants for Return and Earn AU."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "return_and_earn"

API_BASE = "https://api.au.prod.tomra.cloud/mytomra/v1.0/locations"
API_LOCATIONS_URL = f"{API_BASE}/AU?includeExternal=true"
API_DETAIL_URL = f"{API_BASE}/details/{{uuid}}"
# TOMRA's web app for each state has a page for every location
WEB_LOCATION_URL = "https://{host}/locations/{uuid}"
WEB_HOST_DEFAULT = "returnandearn-app.com"
WEB_HOSTS = {"VIC": "cdsvicwest-app.com", "TAS": "recyclerewards-app.com"}
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

API_HEADERS = {
    "Accept": "application/vnd.api+json",
    "Origin": "https://returnandearn-app.com",
    "Referer": "https://returnandearn-app.com/",
    "User-Agent": "HomeAssistant/return_and_earn",
    "tomra-app-context": "RETURNANDEARN",
}

NOMINATIM_HEADERS = {
    "User-Agent": "HomeAssistant/return_and_earn",
    "Accept-Language": "en",
}

CONF_LOCATION_UUID = "location_uuid"
CONF_LOCATION_NAME = "location_name"
CONF_POLL_INTERVAL = "poll_interval"
CONF_SEARCH_ADDRESS = "search_address"
CONF_INCLUDE_OTHERS = "include_others"

# Minutes between checks while a location is open.
DEFAULT_POLL_INTERVAL = 5
# The default before 1.1.0. Entries still on it move to the new default.
LEGACY_DEFAULT_POLL_INTERVAL = 15

# Checks slow down while a location is closed, but resume shortly before opening
# because machines often come online a few minutes early.
CLOSED_POLL_INTERVAL = timedelta(hours=1)
ACTIVE_MARGIN = timedelta(minutes=15)

NEARBY_RESULTS = 20

# Location categories that report a live status.
CATEGORY_RVM = "RVM"
CATEGORY_DEPOT = "DEPOT"
SUPPORTED_CATEGORIES = (CATEGORY_RVM, CATEGORY_DEPOT)
# Standalone self-service machines are "ACP" in NSW, "AUS_VIC_ACP" in Victoria and
# "AUS_TAS_ACP" in Tasmania. The API also puts shops, clubs and staffed centres in
# the machine category, under other types.
MACHINE_TYPE_SUFFIX = "ACP"
LOCATION_TYPE_CENTRE = "ACC"
