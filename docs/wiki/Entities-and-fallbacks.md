# Entities and fallbacks

## Required (each can be met two ways)

| Need | First choice | Fallback |
|---|---|---|
| Indoor temperature | Indoor temperature sensors (averaged) | Thermostat current temperature |
| Outdoor temperature | Outdoor temperature sensor | Weather entity temperature |

## Optional

| Missing | What happens |
|---|---|
| Thermostat | Fallback comfort range (default 70 to 76 F). Heat/AC state unknown, treated as off. Mode follows the season |
| Indoor humidity | Thermostat humidity, then 50% |
| Outdoor humidity | Weather entity humidity, then 50% |
| Gust sensor | Wind speed sensor, then weather entity, then 0 |
| Rain sensors | Weather entity condition, otherwise no rain |
| Weather entity | No forecast look-ahead or rain soon. Season from the calendar |
| Door and window sensors | Cannot tell what is open: no close up advice, no fan-with-nothing-open advice |
| Whole house fan | Fan advice skipped |
| Away indicator | Nobody assumed away |

Unavailable entities are treated the same as missing ones. If no outdoor temperature can be found anywhere, the recommendation is `no_data` and nothing is announced.

The **Input health** sensor shows `ok`, `degraded` (fallbacks in use) or `limited` (indoor or outdoor temperature missing), and its `notes` attribute lists each fallback in use.
