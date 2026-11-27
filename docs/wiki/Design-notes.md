# Design notes

## Why an integration and not a Home Assistant app (add-on)

It only reads entities and publishes sensors. A custom integration gets a native setup screen with entity pickers, and installs through HACS.

## Decisions

- Comfort range comes from the thermostat, not from fixed numbers. Without a thermostat there is a fallback range.
- Outdoor feels like ignores wind for ventilation, because wind cools a person outside but not the inside of a house.
- With the AC enabled, outdoor air must be inside the comfort range before it recommends venting instead of cooling.
- Forecast values are used as changes from now, because forecast sources run cooler or warmer than a local station.
- On a hot day ahead it tells you the plan ("keep the house closed") instead of just "hold".
- No solar or time-of-day logic, and no savings tracking.
- Recommendations are confirmed after a delay and a minimum gap to ride out normal door and window use.

## Changes

- **November 26, 2026**: wording now says Heat or AC instead of HVAC. Added the winter rule (cooling point and trend check) so it stops telling you to open up in winter just because it is cooler outside. Packaged as a HACS integration with a setup screen, fallbacks, blueprints and tests.
- Earlier history (October 2026): built as Home Assistant templates, then added the wind-free outdoor value, the AC range boundary, the forecast look-ahead and the alarm-disarm check.
