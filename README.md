# Return and Earn AU

A Home Assistant integration that shows whether your local container return point is open, almost full or temporarily unavailable. It covers machines and depots run by TOMRA in **New South Wales, Victoria and Tasmania**.

Queensland, South Australia, Western Australia, the ACT and the Northern Territory are not covered, because TOMRA's service has no locations there. If it adds any, they will appear in the search automatically.

This is an unofficial project. It is not affiliated with TOMRA, Return and Earn, CDS Vic or Recycle Rewards.

## Installation

### HACS (recommended)
1. In HACS, open the menu and choose **Custom repositories**.
2. Add `https://github.com/BeauGiles/ha-rvm-au` as an **Integration**.
3. Download **Return and Earn AU**, then restart Home Assistant.

### Manual
Copy `custom_components/return_and_earn` into `config/custom_components/`, then restart Home Assistant.

Requires Home Assistant 2025.8 or later.

## Setup

Go to **Settings → Devices & services → Add integration** and search for **Return and Earn AU**. You can choose from the 20 return points nearest to your home or to an address, or enter a location's UUID.

Each location is its own device. Add as many as you like.

## Entities

| Entity | Shows |
|---|---|
| Status | Open, Almost full, Partly available, Temporarily unavailable, Full or Closed |
| Glass, Plastic & cans | Open, Almost full, Temporarily unavailable, Full or Closed |
| Open now | Whether the location is open, updated at the scheduled opening and closing times |
| Next opening, Next closing | The next scheduled times |
| … unavailable today | Minutes that stream has been full or temporarily unavailable today |
| … last unavailable | When that stream was last seen full or temporarily unavailable |

Depots report a single **Recycling centre** stream instead of glass and plastic.

**Partly available** means you can return some materials but not others.

The status sensor's attributes include the address, access notes, coordinates (so it works on a map card), distance from home, item limit and payout options.

Home Assistant deletes old states after 10 days by default. The "unavailable today" sensors are numeric, so their long-term statistics are kept.

## Updates

Locations are checked every 5 minutes while open and hourly while closed, resuming 15 minutes before opening. You can change the 5 minutes in the integration's options.

Opening times come from the weekly schedule. On public holidays, "Next opening" may be wrong, but "Open now" stays off if the location reports that it is closed.

## Upgrading from 1.0.0

Your devices, entity IDs and history are kept, but status values are now lowercase, such as `open` instead of `OPEN` or `Open`. Update any automations or templates that compare them:

| 1.0.0 | 1.1.0 |
|---|---|
| `OPEN`, `Open` | `open` |
| `SEMI_FULL`, `Almost Full` | `almost_full` |
| `CLOSED_FOR_SERVICE`, `Unknown` | `temporarily_unavailable` or `partly_available` |
| `FULL`, `Full` | `full` |
| `CLOSED`, `Closed` | `closed` |

If your locations used the old default of 15 minutes, they move to 5 minutes. To monitor a different location, add it and delete the old one.
