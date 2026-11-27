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

## Incidents that shaped the rules

- **October 8, 2026, "AC off, open up" at 82 F outside.** The setpoint was converted to feels-like using humid indoor air (74 percent), which inflated the top of the range to 86.7, and the outdoor feels-like included wind, which does not cool the inside of a house. Fixed by using wind-free outdoor air and, with the AC enabled, requiring the outdoor air to be inside the range before venting replaces cooling. Pinned by scenarios 2, 3, 25 and 26.
- **October 20, 2026, AC on at the start of a hot day.** The advisor recommended the AC because it was already warmer outside than the range, but the day was about to get much hotter. Now it says "hot day ahead, keep the house closed" with the peak and its time, and the AC waits until the house drifts past the range by the slack. Pinned by scenarios 27 to 34.
- **November 26, 2026, open windows in winter.** In heat mode the thermostat has no cooling setpoint, so the top of the range is just setpoint plus band, and a warm house looked "too hot". Fixed with the cooling point and trend check. Pinned by scenarios 17 and 35 to 39.

## More decisions

- Indoor feels like is computed with the Steadman formula, not humidex, which overstates in dry air.
- "Enabled" means the thermostat is not off, not that it is running.
- No solar or time-of-day logic (same buy and sell rate, no time-of-use billing), no cross-ventilation window advice, and no savings tracking (built, then removed because it was not needed).
- Spoken text is the action plus one fact; the notification carries the full reason.
- On arrival (alarm disarmed) the instant advice is used after a short settle delay, because the confirm delay is for riding out normal door and window use.
- The original house tracked 12 openings and excluded the main garage door, garage side door, dog doors and gates. Track whatever makes sense for yours.
- Before sharing changes, re-run the scenarios and check the fallbacks by pointing entities at ones that do not exist (the integration tests do this).

## Changes

- **November 26, 2026**: wording now says Heat or AC instead of HVAC. Added the winter rule (cooling point and trend check) so it stops telling you to open up in winter just because it is cooler outside. Packaged as a HACS integration with a setup screen, fallbacks, three blueprints and tests.
- Earlier history (October 2026): built as Home Assistant templates, then added the wind-free outdoor value, the AC range boundary, the forecast look-ahead and the alarm-disarm check.
