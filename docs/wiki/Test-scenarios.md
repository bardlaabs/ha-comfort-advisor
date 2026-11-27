# Test scenarios

Defined in `tests/test_engine.py` and run on every push. Common inputs unless stated: margin 3, deadband 1, fan high delta 8, max gust 20, cool mode, cooling season, AC enabled, fan off, nothing open, 12 openings tracked, no rain, range 75 to 79 feels like, indoor 85, outdoor 90.

Cases 1 to 34 are the original scenarios from the Home Assistant template version, rebuilt for the integration. Case 17 changed on purpose (see the winter rule), and 35 to 39 are new winter cases.

| # | Scenario | Expected advice |
|---|---|---|
| 1 | hot afternoon, AC running | hold |
| 2 | humid, outdoor above range | hold |
| 3 | outdoor much cooler but above range | hold |
| 4 | night flush, AC on, closed | off_open_up |
| 5 | night flush, AC on, open | ac_off |
| 6 | night, no AC, closed | open_up |
| 7 | open, fan off, big gap | fan_on |
| 8 | open, fan off, small gap | fan_on |
| 9 | fan low, big gap | fan_high |
| 10 | fan high, in range | hold |
| 11 | morning, outdoor warmer | close_up |
| 12 | rain, open | close_up |
| 13 | gusts, open | close_up |
| 14 | rain soon, closed | hold |
| 15 | fan, nothing open | fan_no_vent |
| 16 | winter, heat running, cold | hold |
| 17 | winter, 74 inside, cooling point 76, mild outside (NEW: hold) | hold |
| 17b | winter, 80 inside, above cooling point | open_up |
| 18 | cooler air within 2h, above range | hold |
| 19 | away, open | close_up |
| 20 | outdoor missing | no_data |
| 21 | shoulder, in range, outdoor cooler | off_open_up |
| 22 | over-cooled, outdoor warm | ac_off |
| 23 | heat_cool, hot day | hold |
| 24 | door sensors missing, fan on, in range | hold |
| 25 | dusk, outdoor just inside range | off_open_up |
| 26 | outdoor 0.5 above range top | hold |
| 27 | hot day ahead, AC off | hold |
| 28 | hot day ahead, past slack | ac_on |
| 29 | no hot day ahead | ac_on |
| 30 | cooler air in ~3h | hold |
| 31 | past the peak | hold |
| 33 | hot day ahead, windows open | fan_on |
| 34 | AC needed, no forecast help | ac_on |
| 38 | warming slowly | hold |

Run them with `python -m pytest tests`.
