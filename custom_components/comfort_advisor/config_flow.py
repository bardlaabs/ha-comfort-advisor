"""Config and options flow. Every entity is optional except an outdoor source."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector as sel

from .const import (
    CONF_AWAY, CONF_FAN_HIGH, CONF_FAN_LOW, CONF_GUST, CONF_INDOOR_HUMIDITY, CONF_INDOOR_TEMPS,
    CONF_OPENINGS, CONF_OUTDOOR_HUMIDITY, CONF_OUTDOOR_TEMP, CONF_RAIN, CONF_THERMOSTAT,
    CONF_WEATHER, CONF_WIND, DOMAIN, ENTITY_KEYS, LIST_KEYS, TUNING, convert_tuning, tuning_default,
)

_ENTITY = {
    CONF_THERMOSTAT: sel.EntitySelectorConfig(domain="climate"),
    CONF_INDOOR_TEMPS: sel.EntitySelectorConfig(domain="sensor", device_class="temperature", multiple=True),
    CONF_INDOOR_HUMIDITY: sel.EntitySelectorConfig(domain="sensor", device_class="humidity", multiple=True),
    CONF_OUTDOOR_TEMP: sel.EntitySelectorConfig(domain="sensor", device_class="temperature"),
    CONF_OUTDOOR_HUMIDITY: sel.EntitySelectorConfig(domain="sensor", device_class="humidity"),
    CONF_WIND: sel.EntitySelectorConfig(domain="sensor"),
    CONF_GUST: sel.EntitySelectorConfig(domain="sensor"),
    CONF_RAIN: sel.EntitySelectorConfig(domain="binary_sensor", multiple=True),
    CONF_WEATHER: sel.EntitySelectorConfig(domain="weather"),
    CONF_OPENINGS: sel.EntitySelectorConfig(domain="binary_sensor", multiple=True),
    CONF_FAN_LOW: sel.EntitySelectorConfig(domain=["switch", "fan", "input_boolean"]),
    CONF_FAN_HIGH: sel.EntitySelectorConfig(domain=["switch", "fan", "input_boolean"]),
    CONF_AWAY: sel.EntitySelectorConfig(domain=["person", "group", "binary_sensor", "alarm_control_panel", "input_boolean"]),
}


def _entity_schema(defaults: dict) -> vol.Schema:
    fields: dict = {}
    for key in ENTITY_KEYS:
        default = defaults.get(key)
        marker = (vol.Optional(key, description={"suggested_value": default})
                  if default else vol.Optional(key))
        fields[marker] = sel.EntitySelector(_ENTITY[key])
    return vol.Schema(fields)


def _tuning_schema(defaults: dict, metric: bool = False) -> vol.Schema:
    fields: dict = {}
    for key, (_d, lo, hi, step, kind) in TUNING.items():
        step = 0.1 if (metric and kind != "other") else step
        fields[vol.Optional(key, default=defaults.get(key, tuning_default(key, metric)))] = sel.NumberSelector(
            sel.NumberSelectorConfig(
                min=convert_tuning(key, metric, lo), max=convert_tuning(key, metric, hi), step=step,
                mode=sel.NumberSelectorMode.BOX,
            )
        )
    return vol.Schema(fields)


def _validate(user_input: dict) -> dict:
    errors = {}
    if not user_input.get(CONF_OUTDOOR_TEMP) and not user_input.get(CONF_WEATHER):
        errors["base"] = "need_outdoor_source"
    if not user_input.get(CONF_INDOOR_TEMPS) and not user_input.get(CONF_THERMOSTAT):
        errors["base"] = "need_indoor_source"
    return errors


class ComfortAdvisorFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                await self.async_set_unique_id(DOMAIN)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Comfort Advisor", data=user_input)
        return self.async_show_form(
            step_id="user", data_schema=_entity_schema(user_input or {}), errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return ComfortAdvisorOptions(entry)


class ComfortAdvisorOptions(OptionsFlow):
    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._opts: dict = {}

    def _current(self) -> dict:
        return {**self._entry.data, **self._entry.options}

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        return self.async_show_menu(step_id="init", menu_options=["entities", "tuning"])

    async def async_step_entities(self, user_input: dict[str, Any] | None = None):
        errors: dict = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                merged = {**self._entry.options, **{k: user_input.get(k) for k in ENTITY_KEYS}}
                merged = {k: v for k, v in merged.items() if v not in (None, [], "")}
                return self.async_create_entry(title="", data=merged)
        return self.async_show_form(
            step_id="entities", data_schema=_entity_schema(user_input or self._current()), errors=errors,
        )

    async def async_step_tuning(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data={**self._entry.options, **user_input})
        return self.async_show_form(step_id="tuning",
            data_schema=_tuning_schema(self._current(), self.hass.config.units.temperature_unit != "°F"))
