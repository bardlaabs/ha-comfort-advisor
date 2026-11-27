"""Render the blueprint templates with the real Home Assistant template engine."""
from homeassistant.helpers.template import Template


async def _r(hass, tpl, **vars):
    return Template(tpl, hass).async_render(vars)


async def test_switch_gating_templates(hass):
    hass.states.async_set("input_boolean.v", "on")
    hass.states.async_set("input_boolean.q", "off")
    t = ("{{ (voice_sw | count == 0 or voice_sw | select('is_state', 'on') | list | count > 0)"
         " and (quiet | count == 0 or quiet | select('is_state', 'on') | list | count == 0) }}")
    assert await _r(hass, t, voice_sw=[], quiet=[]) is True
    assert await _r(hass, t, voice_sw=["input_boolean.v"], quiet=["input_boolean.q"]) is True
    hass.states.async_set("input_boolean.q", "on")
    assert await _r(hass, t, voice_sw=["input_boolean.v"], quiet=["input_boolean.q"]) is False


async def test_open_names_template(hass):
    hass.states.async_set("binary_sensor.a", "on", {"friendly_name": "Front door"})
    hass.states.async_set("binary_sensor.b", "on", {"friendly_name": "Guest window"})
    hass.states.async_set("binary_sensor.c", "off", {"friendly_name": "Slider"})
    t = "{{ openings | select('is_state', 'on') | map('state_attr', 'friendly_name') | list | join(', ') }}"
    out = await _r(hass, t, openings=["binary_sensor.a", "binary_sensor.b", "binary_sensor.c"])
    assert out == "Front door, Guest window"
