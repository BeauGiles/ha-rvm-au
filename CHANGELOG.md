# Changelog

## 1.3.0

### Added
- Closures and special hours on particular dates, such as Christmas Day, now count towards "Open now", "Next opening" and "Next closing". They are read from the operator's own opening hours text and notes, so a holiday that the operator has not listed with a date is still not known in advance.
- The device page has a **Visit** button that opens the location's page on the Return and Earn, CDS Vic West or Recycle Rewards web app.

### Fixed
- Some places in Victoria and Tasmania looked open for 15 minutes after midnight on days they are closed.

## 1.2.0

### Changed
- Searches show only standalone self-service machines by default. To include depots, centres, shops and venues, choose **All return points nearest to home**, or tick the box when searching by address. Places you already added are not affected.

If the setup screen has blank or odd labels after updating, reload the page in your browser.

## 1.1.0

Now called **Return and Earn AU**.

### Added
- Locations in Victoria and Tasmania, plus depots and staffed centres.
- Next opening and next closing sensors.
- Sensors for how long each stream has been unavailable today, and when it was last unavailable.
- "Partly available" status, for when only some materials are accepted.
- Coordinates, distance from home and access notes on the status sensor.

### Fixed
- "Open now" was always off after the service changed its opening hours format in December 2026.
- Machines that were temporarily unavailable showed as "Unknown".
- "Open now" could be up to 15 minutes late. It now changes at the scheduled time.
- Opening hours use the location's time zone.
- A location changed in the options kept its old ID and device.

### Changed
- **Breaking:** status values are now lowercase, such as `open` and `almost_full`. See the README for the full list.
- Locations are checked every 5 minutes while open and hourly while closed.
- The options now only set how often to check. To monitor a different location, add it and delete the old one.
- Requires Home Assistant 2025.8 or later.
