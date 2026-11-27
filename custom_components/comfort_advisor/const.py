"""Constants for Comfort Advisor."""
from __future__ import annotations

DOMAIN = "comfort_advisor"

# ---- entity configuration (all optional except that an outdoor source is needed)
CONF_THERMOSTAT = "thermostat"
CONF_INDOOR_TEMPS = "indoor_temp_sensors"
CONF_INDOOR_HUMIDITY = "indoor_humidity_sensors"
CONF_OUTDOOR_TEMP = "outdoor_temp"
CONF_OUTDOOR_HUMIDITY = "outdoor_humidity"
CONF_WIND = "outdoor_wind"
CONF_GUST = "wind_gust"
CONF_RAIN = "rain_sensors"
CONF_WEATHER = "weather"
CONF_OPENINGS = "openings"
CONF_FAN_LOW = "fan_low_switch"
CONF_FAN_HIGH = "fan_high_switch"
CONF_AWAY = "away_entity"

ENTITY_KEYS = [
    CONF_THERMOSTAT, CONF_INDOOR_TEMPS, CONF_INDOOR_HUMIDITY, CONF_OUTDOOR_TEMP,
    CONF_OUTDOOR_HUMIDITY, CONF_WIND, CONF_GUST, CONF_RAIN, CONF_WEATHER,
    CONF_OPENINGS, CONF_FAN_LOW, CONF_FAN_HIGH, CONF_AWAY,
]
LIST_KEYS = {CONF_INDOOR_TEMPS, CONF_INDOOR_HUMIDITY, CONF_RAIN, CONF_OPENINGS}

# ---- tuning (stored in the user's unit system; deltas are deltas)
# key: (default in F / mph / minutes / hours, min, max, step, kind)
# kind: "temp" absolute temperature, "delta" temperature difference, "other"
TUNING = {
    "comfort_band": (4.0, 1, 10, 0.5, "delta"),
    "fallback_low": (70.0, 50, 85, 0.5, "temp"),
    "fallback_high": (76.0, 55, 95, 0.5, "temp"),
    "cooling_point": (76.0, 60, 95, 0.5, "temp"),
    "margin": (3.0, 0, 10, 0.5, "delta"),
    "deadband": (1.0, 0, 5, 0.5, "delta"),
    "confirm_delay": (5, 0, 60, 1, "other"),
    "min_gap": (15, 0, 240, 1, "other"),
    "fan_high_delta": (8.0, 2, 30, 0.5, "delta"),
    "season_cooling_above": (78.0, 50, 100, 1, "temp"),
    "season_heating_below": (68.0, 30, 90, 1, "temp"),
    "max_gust": (20, 5, 80, 1, "other"),
    "forecast_window": (14, 3, 24, 1, "other"),
    "hot_day_rise": (8.0, 2, 30, 0.5, "delta"),
    "forecast_slack": (3.0, 0, 10, 0.5, "delta"),
    "wait_hours": (3, 0, 6, 1, "other"),
    "rise_fast": (1.0, 0.2, 5, 0.1, "delta"),
    "vent_lookahead": (3, 1, 6, 1, "other"),
}

TRIGGER_AND_REFRESH_SECONDS = 60
FORECAST_REFRESH_SECONDS = 1800
TREND_WINDOW_SECONDS = 1800
URGENT_ACTIONS = {"close_up", "fan_no_vent"}


def convert_tuning(key: str, metric: bool, value: float) -> float:
    """Convert a built-in (Fahrenheit) default, minimum or maximum to the user's units."""
    kind = TUNING[key][4]
    if not metric or kind == "other":
        return value
    if kind == "temp":
        return round((value - 32.0) * 5.0 / 9.0 * 2) / 2
    return max(round(value / 1.8 * 10) / 10, 0.1) if value else 0.0


def tuning_default(key: str, metric: bool) -> float:
    return convert_tuning(key, metric, TUNING[key][0])
