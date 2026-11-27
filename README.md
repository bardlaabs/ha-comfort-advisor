# Comfort Advisor for Home Assistant

[![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bardlaabs&repository=ha-comfort-advisor&category=integration)
[![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=comfort_advisor)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Comfort Advisor tells you, on a dashboard card, by voice and by notification, when to **open or close up the house, run the whole house fan, and turn the heat or AC on or off**, so the house stays in your comfort range using the least energy.

> **A personal project.** I built this for my own house, with my own equipment and my own requirements (a Southern California house with a thermostat, a whole house fan, a weather station and a lot of door and window sensors). It is shared as is, without any promise of support. It may not fit your home, but it may serve as inspiration for your own version. Fork it, change the rules, take the parts you like. It is released under the [MIT license](LICENSE).

It is a HACS custom **integration** with a setup screen (not a Home Assistant app/add-on, because it only needs to read entities and publish sensors, not run its own container).

## Contents

- [What it does](#what-it-does)
- [Installation](#installation)
- [Setup: choosing your entities](#setup-choosing-your-entities)
- [Required entities, optional entities and fallbacks](#required-entities-optional-entities-and-fallbacks)
- [Settings (tuning)](#settings-tuning)
- [Entities it creates](#entities-it-creates)
- [The logic](#the-logic)
- [Voice, notifications and door alerts (blueprints)](#voice-notifications-and-door-alerts-blueprints)
- [Dashboard card](#dashboard-card)
- [Testing](#testing)
- [Limitations](#limitations)
- [License](#license)

## What it does

- Compares the indoor and outdoor "feels like" temperatures against a **comfort range taken from your thermostat's setpoints**.
- Recommends one action at a time: hold, open up, close up, whole house fan on (low or high), fan off, AC on or off, heat on, or combined actions such as "AC off and open up".
- Waits a few minutes before it confirms a recommendation (so normal door and window use does not trigger it) and enforces a minimum gap between changes. Urgent advice (close up, fan running with nothing open) skips the wait.
- Looks at the season, the indoor trend and the hourly forecast. On a day that will get much hotter it says to keep the house closed instead of turning the AC on early, and it waits when cooler air is due within a few hours.
- **Winter aware.** In heating weather it does not tell you to open the house just because it is cooler outside than inside. See [The logic](#the-logic).
- Says what is actually on: "Heat is on and heating", "AC is on (idle)", never a generic "HVAC".
- Closes up for rain, rain soon, strong gusts, or when everyone is away.
- Works with whatever you have. Every entity except an indoor source and an outdoor source is optional, and missing or unavailable entities degrade the advice instead of breaking it. See [fallbacks](#required-entities-optional-entities-and-fallbacks).

## Installation

### HACS (recommended)

1. Click the button, or add the repository by hand: HACS, three-dot menu, **Custom repositories**, URL `https://github.com/bardlaabs/ha-comfort-advisor`, type **Integration**.

   [![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bardlaabs&repository=ha-comfort-advisor&category=integration)

2. Download **Comfort Advisor** and restart Home Assistant.
3. Add the integration:

   [![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=comfort_advisor)

   or go to **Settings, Devices & services, Add integration, Comfort Advisor**.
4. Choose your entities (next section).

### Manual

Copy the `custom_components/comfort_advisor` folder into your Home Assistant `config/custom_components/` folder, restart, and add the integration as above.

### Blueprints (optional, for voice, notifications and door alerts)

[![Import announce blueprint.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbardlaabs%2Fha-comfort-advisor%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fcomfort_advisor%2Fannounce_recommendation.yaml) Announce recommendation

[![Import door alert blueprint.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbardlaabs%2Fha-comfort-advisor%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fcomfort_advisor%2Fopen_while_system_on.yaml) Door or window open while heat/AC is on

[![Import arrival check blueprint.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbardlaabs%2Fha-comfort-advisor%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fcomfort_advisor%2Fcheck_on_arrival.yaml) Check status when the alarm is disarmed

## Setup: choosing your entities

The setup screen has an entity picker for each input. Nothing is hard coded. You can change them later under **Settings, Devices & services, Comfort Advisor, Configure, Change entities**, and the integration reloads itself.

| Setting | What to pick | Used for |
|---|---|---|
| Thermostat | A `climate` entity | The comfort range (setpoints), whether heat or AC is on, and a fallback indoor temperature |
| Indoor temperature sensors | One or more temperature sensors | Averaged into the indoor temperature |
| Indoor humidity sensors | One or more humidity sensors | Indoor feels like |
| Outdoor temperature sensor | A temperature sensor | Outdoor temperature |
| Outdoor humidity sensor | A humidity sensor | Outdoor feels like |
| Wind speed sensor | A wind speed sensor | Gust fallback |
| Wind gust sensor | A wind gust sensor | Close up when gusty |
| Rain sensors | One or more binary sensors (on = raining) | Close up for rain |
| Weather entity | A `weather` entity | Hourly and daily forecast, season, rain soon, outdoor fallbacks |
| Doors and windows | Binary sensors (on = open) | What is open, close up advice, door alerts |
| Whole house fan (low or only switch) | A switch, fan or input boolean | Fan advice |
| Whole house fan (high switch) | A switch, fan or input boolean | Fans with a separate high speed |
| Away indicator | A person, group, alarm panel or on/off helper | Close up when away. Away means `not_home`, `away`, `armed_away` or `on` |

## Required entities, optional entities and fallbacks

Only two things are required, and each can be satisfied two ways:

| Need | Satisfied by (first available wins) |
|---|---|
| **Indoor temperature** | Indoor temperature sensors (averaged), then the thermostat's current temperature |
| **Outdoor temperature** | Outdoor temperature sensor, then the weather entity's temperature |

The setup screen refuses to save without one of each. Everything else is optional. Here is what happens without it:

| Missing | Fallback or behavior | Shown in the Input health sensor |
|---|---|---|
| Thermostat (or it is unavailable) | Comfort range comes from the **Fallback range low/high** settings (default 70 to 76 °F). Heat or AC state is unknown, so advice assumes the system is off. Mode follows the season (heat in heating season, otherwise cool) | "no thermostat chosen, using the fallback comfort range" |
| Thermostat is switched off | Same fallback range | |
| Some indoor sensors unavailable | The rest are averaged. If all are unavailable, the thermostat's temperature is used | "indoor sensors unavailable, using the thermostat's temperature" |
| Outdoor sensor unavailable | Weather entity temperature | "outdoor sensor unavailable, using the weather entity" |
| No indoor or outdoor humidity | 50 % is assumed (the weather entity's humidity is tried first for outdoors, and the thermostat's for indoors) | "no indoor humidity, assuming 50%" |
| No gust sensor | Wind speed sensor, then the weather entity's gust or wind speed, then 0 | |
| No rain sensor | The weather entity's condition (rainy, pouring and so on). Otherwise no rain is assumed | |
| No weather entity | No forecast look-ahead, no "rain soon", and the season comes from the calendar (northern hemisphere: November to March heating, June to September cooling; flipped in the southern hemisphere, using your Home Assistant latitude) | "no weather entity, forecast look-ahead and rain-soon are off" |
| Weather entity has no hourly forecast | Forecast look-ahead is skipped, the rest keeps working | "weather entity gives no hourly forecast..." |
| No door and window sensors | The advisor cannot tell what is open. It never says "close up" or "fan running with nothing open", and open-up advice is still given | "no opening sensors, cannot tell what is open" |
| Some door or window sensors unavailable | The available ones are used, and the count is reported | "N opening sensor(s) unavailable" |
| No whole house fan | Fan advice is skipped. Open-up advice still works | |
| No away indicator | Nobody is assumed to be away | |
| No outdoor temperature from any source | Recommendation is `no_data` (the Input health sensor says `limited`). Nothing crashes and nothing is announced | "no outdoor temperature from any source" |

Input health is `ok` when nothing is missing, `degraded` when fallbacks are in use, and `limited` when the indoor or outdoor temperature is missing.

## Settings (tuning)

**Settings, Devices & services, Comfort Advisor, Configure, Tuning.** The defaults below are in °F (and mph); on a metric system they are shown and stored in °C (temperature differences are converted too). All of them can be changed at any time.

| Setting | Default | Meaning |
|---|---|---|
| Comfort band | 4 °F | Range width around a single heat or cool setpoint. Heat mode: setpoint to setpoint plus band. Cool mode: setpoint minus band to setpoint |
| Fallback range low / high | 70 / 76 °F | Comfort range when there is no thermostat or it is off |
| Cooling point | 76 °F | **The temperature where you would want the AC.** Used in heat mode, where the thermostat has no cooling setpoint (see [winter](#winter-the-cooling-point-and-the-trend-check)) |
| Margin | 3 °F | How much cooler (or warmer) outdoor air must be to count as helpful |
| Deadband | 1 °F | Hysteresis so it does not flip-flop. Lowers the margin while the house is already venting |
| Confirm delay | 5 min | A new recommendation must hold this long before it is confirmed |
| Minimum gap | 15 min | Minimum time between confirmed changes (urgent advice ignores it) |
| Fan high delta | 8 °F | Indoor minus outdoor gap that justifies the fan on high |
| Season cooling above / heating below | 78 / 68 °F | Season from the 5-day average of daily highs |
| Max wind gust | 20 | Above this with something open, close up |
| Forecast window | 14 h | How far ahead to look for today's peak |
| Hot day rise | 8 °F | Forecast rise from now to the peak that counts as a hot (or warm) day ahead |
| Forecast slack | 3 °F | How far past the range edge the house may drift while waiting on the forecast |
| Wait for cooler or warmer air | 3 h | Wait this long for forecast cooler (or warmer) air before turning the AC (or heat) on |
| Indoor rise that counts as heating up | 1 °F/h | Winter check: how fast the house must be warming to justify opening up early |
| Look-ahead for the indoor trend | 3 h | Winter check: how far to project the indoor trend |

## Entities it creates

One device, **Comfort Advisor**, with these sensors:

| Entity | State | Notes |
|---|---|---|
| `sensor.comfort_advisor_recommendation` | The confirmed action: `hold`, `open_up`, `off_open_up`, `fan_on`, `fan_high`, `fan_off`, `close_up`, `ac_on`, `ac_off`, `heat_on`, `fan_no_vent`, `no_data` | Attributes: `text`, `reason`, `spoken` (short, for voice), `fan_speed`, `action_icon`, `color`, `pending_action`, `pending_text`, `pending_minutes_left`, `confirmed_at`, `system_state` ("Heat is on (idle)."), `system_label` (heat, AC or heat/AC), `open_openings` |
| `sensor.comfort_advisor_instant_recommendation` | The same, before the confirm delay | Handy for "I just got home" checks |
| `sensor.comfort_advisor_indoor_feels_like` | Indoor feels like | |
| `sensor.comfort_advisor_outdoor_air_feels_like_no_wind` | Outdoor air feels like, wind ignored | Wind cools a person outside but not the inside of the house |
| `sensor.comfort_advisor_comfort_range_low` / `_high` | The range in feels-like terms | Attributes: `source`, `mode` |
| `sensor.comfort_advisor_indoor_trend` | Indoor feels like change per hour | 30 minute window |
| `sensor.comfort_advisor_minutes_to_comfort` | Estimated minutes until the house is back in range | 0 when in range, unknown when it is not heading there |
| `sensor.comfort_advisor_season` | `cooling`, `heating` or `shoulder` | Attribute `source` says whether it came from the forecast or the calendar |
| `sensor.comfort_advisor_input_health` | `ok`, `degraded` or `limited` | Attribute `notes` lists every fallback in use |

Temperature sensors report in your Home Assistant unit system.

## The logic

The decision is made by a pure function (`custom_components/comfort_advisor/engine.py`) that reads only numbers, so it is fully unit tested. The coordinator gathers the inputs (with the fallbacks above), runs the function, and then applies the confirm delay and minimum gap.

### Feels like

Steadman apparent temperature: `AT = T + 0.33 e - 0.70 wind - 4.0` (°C, m/s), with `e` the vapor pressure from the humidity. Indoors the wind term is zero. Thermostat setpoints are dry-bulb temperatures, so the comfort range is shifted by the current indoor feels-like offset. Ventilation decisions use the outdoor air's feels-like **without wind**.

### Comfort range

From the thermostat: heat/cool setpoints in `heat_cool` mode, or a single setpoint plus or minus the comfort band in `heat` or `cool` mode. Without a thermostat, or when it is off, the fallback range.

### Is the outdoor air helpful?

Cooling is helpful when the outdoor air (plus half of the forecast 2 hour change) is at least the **margin** below indoors. Heating is the mirror image. If the house is already venting, the margin is lowered by the deadband.

### Order of decisions

1. **Close up** if something is open and it is raining, gusts are above the limit, or everyone is away.
2. **Fan running with nothing open**: open a window or turn the fan off (only if opening sensors are configured).
3. **Close up** if something is open and the outdoor air is working against you (hotter than the range and than indoors while cooling, colder than the range and than indoors while heating).
4. **House too hot**
   - Outdoor air helpful, and (with the AC enabled) at or below the top of the range: open up, run the fan (low, or high when the gap is at least the fan high delta), or turn the AC off, depending on what is open and enabled. Blocked by rain soon, rain, gusts or an empty house.
   - Not helpful: hold if the AC is enabled. If the AC is off, look ahead (below), then recommend the AC.
5. **House too cold**: mirror image. Hold when the heat is enabled, otherwise look ahead, then recommend the heat. In cool mode with the AC over-cooling the house, recommend the AC off.
6. **In range**: hold, except that with the AC enabled in the upper half of the range and cooler air outside, it recommends turning the AC off and opening up.

### Forecast look-ahead

Used only when the AC (or heat) is not already running and the house is within the **forecast slack** of the range edge:

1. If cooler (or warmer) air is forecast within **wait for cooler air** hours, hold and say it is coming.
2. Otherwise, if the rest-of-day peak is at least **hot day rise** above now and has not happened yet, say "Hot day ahead, keep the house closed" with the peak and its time. The AC waits until the house passes the range top plus the slack.
3. Otherwise recommend the AC (or heat).

The forecast is used as **changes from now**, because forecast sources often run cooler or warmer than your own station.

### Winter: the cooling point and the trend check

In `heat` mode the thermostat has only a heating setpoint, so "the top of the comfort range" is just the setpoint plus a band. A house at 75 °F on a night with a 62 °F heating setpoint is "above range", but you obviously do not want the windows open.

So in heat mode, ventilating to **cool** the house is only recommended when one of these is true:

- the house is at or above your **cooling point** (the temperature at which you would turn the AC on), or
- the house is **heading there**: the indoor trend is rising at least the "heating up" rate, it would reach the cooling point within the look-ahead, **and** the outdoor air is not forecast to fall.

Otherwise it holds, with a reason such as "The house feels 75, above the heating range but below your cooling point of 76, and it is not warming up, so there is no reason to open up." And if something is open in heat mode while it is colder outside than inside and below your heating range, it says to close up.

In `cool` and `heat_cool` mode the cooling setpoint is the cooling point, so summer behavior is unchanged.

### Wording

Messages say what is on: "Heat is on and heating", "AC is on (idle)", "The thermostat is off". The door alert blueprint uses the same label ("... open while the heat is on").

## Voice, notifications and door alerts (blueprints)

The integration only publishes sensors. Announcing is done with three blueprints so you can use any speaker, TTS or notify service.

- **Announce recommendation**: triggers when the confirmed recommendation changes (never for `hold`). Give it a voice action (it gets `message`, a short sentence) and/or a notification action (it gets `title` and `reason`). Optional switches: a quiet switch such as night mode that mutes voice, and voice/notification enable switches.
- **Door or window open while heat/AC is on**: alerts after a delay (default 3 minutes) when a door or window is open and the thermostat is not off, naming what is open and what is on, and repeats until closed.

- **Check status when the alarm is disarmed**: when someone arrives and disarms the alarm, waits a settle time (default 45 seconds, so sensors and the thermostat preset catch up), then tells you what the advisor wants done, using the *instant* recommendation (the confirm delay does not matter when someone has just walked in). Stays quiet when the advice is hold.

### Spoken and notification text

Spoken text is deliberately short: the action plus one fact, for example "Turn the AC off and open windows and doors. 8 degrees cooler outside." or "Hot day ahead. Keep the house closed. Peak 94 at 3 PM." The notification carries the full reason, for example "Outdoor air feels 19 degrees cooler than inside (57 vs 75) and the house is above your 64 to 68 range."

### Tips

- **Run it silent first.** Set the blueprints up without the voice and notification actions (or with the enable switches off) for a few days, compare the card to what you would have done, then turn them on. That is how it was introduced in the original house.
- **Use the enable switches.** The announce blueprint accepts switches for voice and notifications and a quiet switch (night mode) so you can mute it without editing the automation.
- **Notifications have no action buttons.** There is no "I did it" button, and none is needed: it only announces when the confirmed advice changes.
- **Tune with the numbers visible.** The `reason` text includes the temperatures it used, which makes it easy to see which setting to change.

## Dashboard card

Any card works. For example a Markdown card:

```yaml
type: markdown
content: >
  {% set r = 'sensor.comfort_advisor_recommendation' %}
  **{{ state_attr(r, 'text') }}**

  {{ state_attr(r, 'reason') }}

  {% if state_attr(r, 'pending_action') %}Pending: {{ state_attr(r, 'pending_text') }}
  ({{ state_attr(r, 'pending_minutes_left') }} min){% endif %}

  {{ state_attr(r, 'system_state') }}
```

The `color` and `action_icon` attributes can drive a Mushroom template card.

## Background and design decisions

This started in October 2026 as Home Assistant template sensors in my own configuration, before it became an integration. A few decisions and incidents shaped the rules:

- **Wind-free outdoor air.** One October day it said "AC off, open up" at 82 °F outside (86 feels like) with a 77 °F setpoint. Two causes: the setpoint was converted to feels-like using humid indoor air, which inflated the top of the range, and the outdoor feels-like included wind, which cools a person outside but not the inside of a house. Ventilation decisions now use the outdoor air without wind, and with the AC enabled the outdoor air must be inside the comfort range before it recommends ventilating instead of cooling.
- **Hot day ahead.** On another morning it recommended the AC because it was already warmer outside than the range, even though the day was about to get much hotter. I wanted the AC to wait and wanted to be told the plan, so it now says "hot day ahead, keep the house closed" and lets the AC wait until the house drifts past the range by the forecast slack.
- **Forecast as changes from now.** My forecast source runs cooler than my own weather station, so absolute forecast values were misleading.
- **Indoor feels like is computed, not humidex.** Humidex sensors overstate in dry air.
- **"Enabled" means the thermostat is not off**, not that it is actively running.
- **No solar or time-of-day logic, no savings tracking, no cross-ventilation window advice.** Electricity here is bought and sold at the same rate with no time-of-use billing, and savings tracking was built and then removed because it was not needed.
- **Instant advice on arrival.** The confirm delay is for riding out normal door and window use; it does not matter when someone has just arrived.
- **Winter.** In heat mode the thermostat has no cooling setpoint, so "above range" only means above the heating setpoint plus a band. See [the winter rule](#winter-the-cooling-point-and-the-trend-check).

## Testing

```bash
pip install pytest pytest-homeassistant-custom-component
python -m pytest tests
```

- `tests/test_engine.py` is the scenario table (originally 34 hand-reviewed scenarios from the template version, now 39): 39 situations (hot afternoon with the AC running, night flush, rain, gusts, hot day ahead, winter cases and so on) with the expected advice.
- `tests/test_integration.py` runs the real coordinator inside a Home Assistant test instance with minimal setups, missing and unavailable entities, thermostat-only and weather-only setups, and a Celsius system.
- `tests/test_blueprint_templates.py` renders the blueprint templates with Home Assistant's template engine.

## Limitations

- Built around one house. The rules (for example "do not open the house in winter unless it is warmer than your cooling point") are my preferences, not universal truths.
- Advice only. It never switches your thermostat, fan or windows.
- Needs a thermostat (or the fallback range) for a meaningful comfort range, and benefits a lot from door and window sensors and a weather entity with an hourly forecast.
- English only.

## License

[MIT](LICENSE). This is a personal project shared as inspiration, with no warranty and no promise of support.
