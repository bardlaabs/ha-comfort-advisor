"""Runs the real coordinator inside a Home Assistant test instance."""
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.comfort_advisor.const import DOMAIN


async def _setup(hass, data, options=None):
    entry = MockConfigEntry(domain=DOMAIN, data=data, options=options or {}, title="Comfort Advisor")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _t(hass, eid, val, unit="°F"):
    hass.states.async_set(eid, val, {"unit_of_measurement": unit, "device_class": "temperature"})


async def test_minimal_setup_only_two_sensors(hass):
    """Only an indoor and an outdoor sensor: everything else must fall back quietly."""
    _t(hass, "sensor.in", "80"); _t(hass, "sensor.out", "70")
    await _setup(hass, {"indoor_temp_sensors": ["sensor.in"], "outdoor_temp": "sensor.out"})
    s = hass.states.get("sensor.comfort_advisor_recommendation")
    assert s is not None and s.state == "open_up"
    health = hass.states.get("sensor.comfort_advisor_input_health")
    assert health.state == "degraded"
    assert any("fallback comfort range" in n for n in health.attributes["notes"])


async def test_thermostat_only_and_weather_fallback(hass):
    """No sensors at all: thermostat gives indoor temp, weather entity gives outdoor temp."""
    hass.states.async_set("climate.t", "heat", {"current_temperature": 75, "temperature": 62,
                          "hvac_action": "idle", "temperature_unit": "°F", "current_humidity": 45})
    hass.states.async_set("weather.home", "sunny", {"temperature": 57, "temperature_unit": "°F", "humidity": 60})
    await _setup(hass, {"thermostat": "climate.t", "weather": "weather.home"},
                 {"comfort_band": 4})
    rec = hass.states.get("sensor.comfort_advisor_recommendation")
    # winter, house 75 (above 62-66 heat range) but below the 76 cooling point and not rising: hold
    assert rec.state == "hold"
    assert "cooling point" in rec.attributes["reason"]
    assert "HVAC" not in rec.attributes["system_state"]
    assert rec.attributes["system_state"] == "Heat is on (idle)."


async def test_winter_above_cooling_point_opens_up(hass):
    hass.states.async_set("climate.t", "heat", {"current_temperature": 80, "temperature": 62,
                          "hvac_action": "idle", "temperature_unit": "°F", "current_humidity": 45})
    hass.states.async_set("weather.home", "sunny", {"temperature": 57, "temperature_unit": "°F", "humidity": 60})
    await _setup(hass, {"thermostat": "climate.t", "weather": "weather.home"})
    assert hass.states.get("sensor.comfort_advisor_recommendation").state == "open_up"


async def test_missing_outdoor_gives_no_data_not_a_crash(hass):
    _t(hass, "sensor.in", "80")
    await _setup(hass, {"indoor_temp_sensors": ["sensor.in"], "outdoor_temp": "sensor.gone"})
    assert hass.states.get("sensor.comfort_advisor_recommendation").state == "no_data"
    assert hass.states.get("sensor.comfort_advisor_input_health").state == "limited"


async def test_unavailable_sensors_do_not_crash(hass):
    hass.states.async_set("sensor.in", "unavailable"); hass.states.async_set("sensor.out", "unknown")
    hass.states.async_set("binary_sensor.door", "unavailable")
    await _setup(hass, {"indoor_temp_sensors": ["sensor.in"], "outdoor_temp": "sensor.out",
                        "openings": ["binary_sensor.door"], "fan_low_switch": "switch.nope"})
    assert hass.states.get("sensor.comfort_advisor_recommendation").state == "no_data"


async def test_celsius_unit_system(hass):
    from homeassistant.util.unit_system import METRIC_SYSTEM
    hass.config.units = METRIC_SYSTEM
    _t(hass, "sensor.in", "26.7", "°C"); _t(hass, "sensor.out", "21", "°C")  # 80F / 70F
    await _setup(hass, {"indoor_temp_sensors": ["sensor.in"], "outdoor_temp": "sensor.out"})
    assert hass.states.get("sensor.comfort_advisor_recommendation").state == "open_up"


async def test_open_door_alert_wording_in_cool_mode(hass):
    hass.states.async_set("climate.t", "cool", {"current_temperature": 78, "temperature": 76,
                          "hvac_action": "cooling", "temperature_unit": "°F"})
    _t(hass, "sensor.out", "90")
    await _setup(hass, {"thermostat": "climate.t", "outdoor_temp": "sensor.out"})
    rec = hass.states.get("sensor.comfort_advisor_recommendation")
    assert rec.attributes["system_state"] == "AC is on and cooling."
    assert rec.attributes["system_label"] == "AC"
