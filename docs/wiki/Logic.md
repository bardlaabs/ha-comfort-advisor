# Logic

The engine is a pure function in `custom_components/comfort_advisor/engine.py`. It takes numbers and returns one action with a reason. The coordinator gathers inputs (with fallbacks), calls it, then applies the confirm delay and minimum gap (urgent advice skips both).

## Feels like

Steadman apparent temperature, wind ignored indoors and for ventilation decisions. Thermostat setpoints are dry-bulb, so the range is shifted by the current indoor feels-like offset.

## Helpful outdoor air

Cooling helps when outdoor air plus half of the forecast 2 hour change is at least the margin below indoors. Heating is the mirror. While venting, the margin is lowered by the deadband.

## Order

1. Close up for rain, gusts or away (if something is open).
2. Fan running with nothing open.
3. Close up when the outdoor air works against you.
4. House too hot: open up, fan, or AC off if outdoor air helps (and, with an AC enabled, is within the range). Otherwise hold if the AC is enabled, or look ahead and then recommend the AC.
5. House too cold: mirror image.
6. In range: hold (or AC off and open up when the AC is enabled in the upper half of the range and it is cooler outside).

## Forecast look-ahead

Only when the AC or heat is not running and the house is within the slack of the range edge: wait for cooler air due within a few hours, else say "hot day ahead, keep the house closed", else recommend the AC.

## Winter rule (added November 26, 2026)

In heat mode the thermostat has no cooling setpoint, so the top of the range is only setpoint plus band. Ventilating to cool the house is allowed only if the house is at or above the **cooling point**, or is clearly heading there (indoor trend rising fast enough, projected to reach it within the look-ahead, and the outdoor air not forecast to fall). Otherwise: hold, with the reason. If something is open while it is colder outside than inside and below the heating range, close up.

## Wording

Messages name what is actually on ("Heat is on and heating", "AC is on (idle)"), never a generic HVAC. See [Test scenarios](Test-scenarios) for every case covered.
