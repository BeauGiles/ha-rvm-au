<p align="center">
  <img src="custom_components/return_and_earn/brand/icon.png" alt="" width="120">
</p>

<h1 align="center">Return and Earn AU</h1>

<p align="center">Know whether your local container return point is open, almost full or out of action before you load the car.</p>

<p align="center">
  <a href="https://github.com/BeauGiles/ha-rvm-au/releases/latest"><img src="https://img.shields.io/github/v/release/BeauGiles/ha-rvm-au?label=release&color=2ea44f" alt="Latest release"></a>
  <a href="https://github.com/BeauGiles/ha-rvm-au/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/BeauGiles/ha-rvm-au/validate.yml?branch=main&label=checks" alt="Checks"></a>
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg" alt="HACS custom repository"></a>
  <a href="#requirements"><img src="https://img.shields.io/badge/Home%20Assistant-2025.8%2B-41BDF5.svg" alt="Home Assistant 2025.8 or newer"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-lightgrey.svg" alt="MIT license"></a>
</p>

## Quick install

**1. Add the repository and install it**

[![Open your Home Assistant instance and open this repository in the Marketplace (HACS on 2026.10 or older).](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=BeauGiles&repository=ha-rvm-au&category=integration)

**2. Add your first return point**

[![Open your Home Assistant instance and start setting up this integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=return_and_earn)

On Home Assistant 2026.10 or older, restart between the two steps. If a button doesn't work, see [Install step by step](#install-step-by-step).

> [!WARNING]
> **Unofficial.** This is a community project. It is **not made, endorsed or supported by TOMRA, Return and Earn, CDS Vic or Recycle Rewards**. It uses the same service as the Return and Earn app, which can change or stop working without notice.

## Where it works

| State or territory | Covered | Scheme |
| --- | :---: | --- |
| New South Wales | ✅ | Return and Earn |
| Victoria | ✅ | CDS Vic, locations run by TOMRA |
| Tasmania | ✅ | Recycle Rewards |
| Queensland, South Australia, Western Australia, ACT, Northern Territory | ❌ | No locations in TOMRA's service |

Searches show standalone self-service machines by default, and can include depots, centres, shops and venues. Over-the-counter and donation points are not available, because they don't report a live status.

> [!NOTE]
> If TOMRA adds locations in another state, they will appear in the search without an update.

## What the statuses mean

| Status | Meaning |
| --- | --- |
| 🟢 **Open** | Taking containers |
| 🟡 **Almost full** | Still taking containers, but may fill up soon |
| 🟠 **Partly available** | Some materials are accepted and others are not (overall status only) |
| 🔴 **Temporarily unavailable** | Not taking containers for now, even though the location may be open |
| 🔴 **Full** | Not taking containers until it is emptied |
| ⚫ **Closed** | Outside opening hours, or closed for the day |

## Entities

Each return point is its own device. Add as many as you like.

| Entity | What it shows |
| --- | --- |
| **Status** | The overall status. Its attributes include the address, access notes, opening hours, distance from home, item limit, payout options and coordinates |
| **Glass** | Status of the glass stream |
| **Plastic & cans** | Status of the plastic and cans stream |
| **Open now** | Whether the location is open. Changes at the scheduled opening and closing times |
| **Next opening**, **Next closing** | The next scheduled times |
| **Glass / Plastic & cans unavailable today** | Minutes that stream has been full or temporarily unavailable today |
| **Glass / Plastic & cans last unavailable** | When that stream was last seen full or temporarily unavailable |

Depots report one **Recycling centre** stream instead of glass and plastic.

The **Visit** button on the device page opens the location's official page, with its live status and directions.

> [!TIP]
> Home Assistant deletes old states after 10 days by default. The **unavailable today** sensors are kept in long-term statistics, so use those to see how reliable a location is over months.

## Examples

Replace `my_location` with your own location. Entity IDs are listed on the device's page.

<details>
<summary><b>Notify me when plastic and cans can be returned again</b></summary>

```yaml
alias: Bottle return is available again
triggers:
  - trigger: state
    entity_id: sensor.my_location_plastic_cans
    from:
      - temporarily_unavailable
      - full
    to:
      - open
      - almost_full
actions:
  - action: notify.notify
    data:
      message: You can return plastic and cans again.
```

</details>

<details>
<summary><b>Show return points on a map</b></summary>

```yaml
type: map
entities:
  - entity: sensor.my_location_status
```

</details>

## Install step by step

### Requirements

- Home Assistant 2025.8 or newer
- No account or API key

### Home Assistant 2026.11 or newer (Marketplace)

1. Go to **Settings → Marketplace**.
2. In the upper-right corner, select **Add from link**.
3. Enter `BeauGiles/ha-rvm-au` and select **Add**. If you're asked for a **Type**, choose **Integration**.
4. Open **Return and Earn AU** and select **Install**.
5. If setup doesn't start, go to **Settings → Devices & services → Add integration → Return and Earn AU**.

### Home Assistant 2026.10 or older (HACS)

Requires [HACS](https://hacs.xyz/).

1. In HACS, open **⋮ → Custom repositories**.
2. Add `https://github.com/BeauGiles/ha-rvm-au` with type **Integration**.
3. Find **Return and Earn AU** and select **Download**.
4. Restart Home Assistant.
5. Go to **Settings → Devices & services → Add integration → Return and Earn AU**.

<details>
<summary><b>Manual install</b></summary>

1. Download the source code of the [latest release](https://github.com/BeauGiles/ha-rvm-au/releases/latest) and unzip it.
2. Copy `custom_components/return_and_earn` into `config/custom_components/`.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → Return and Earn AU**.

</details>

### Choosing a return point

- **Machines nearest to home:** the 20 closest to your Home Assistant home location.
- **All return points nearest to home:** the same, with depots, centres, shops and venues included.
- **Nearest to an address:** the 20 closest machines to a suburb, address or landmark. Tick the box to include the other places.
- **Enter a location UUID:** for a specific location. The UUID is at the end of its page address in the [Return and Earn web app](https://returnandearn-app.com/locations).

> [!TIP]
> **Blank or odd labels after an update?** Your browser still has the old text. Reload the page.

> [!NOTE]
> **Privacy:** an address you search for is sent to [OpenStreetMap's Nominatim](https://nominatim.org/) to find its coordinates. Your home location is not sent anywhere: distances are worked out in Home Assistant.

## How often it updates

| When | Checks |
| --- | --- |
| Open | Every 5 minutes. Change this under **Configure** |
| Closed | Hourly, resuming 15 minutes before opening |

> [!IMPORTANT]
> **Public holidays:** closures and special hours are included when the operator lists the date, such as "Closed 25/12/2026". Otherwise the regular weekly hours are used, so next opening and closing times can be wrong. **Open now** stays off when the location reports that it is closed.

## Upgrading from 1.0.0

Your devices, entity IDs and history are kept.

> [!CAUTION]
> **Status values have changed.** Update any automations, templates or cards that compare them.

| 1.0.0 | 1.1.0 |
| --- | --- |
| `OPEN`, `Open` | `open` |
| `SEMI_FULL` | `almost_full` |
| `Almost Full` | `almost_full`, or `partly_available` if one stream is full |
| `CLOSED_FOR_SERVICE` | `temporarily_unavailable` |
| `Unknown` | Usually `temporarily_unavailable` or `partly_available` |
| `FULL`, `Full` | `full` |
| `CLOSED` | `closed` |
| `Closed` | `closed`, or `partly_available` / `temporarily_unavailable` if only one stream is closed |

- Locations on the old default of 15 minutes move to 5 minutes.
- The options now only set how often to check. To monitor a different location, add it and delete the old one.

See the [changelog](CHANGELOG.md) for everything that changed.

## Help

Found a problem, or a status that looks wrong? [Open an issue](https://github.com/BeauGiles/ha-rvm-au/issues) with the name of the location and what you expected to see.
