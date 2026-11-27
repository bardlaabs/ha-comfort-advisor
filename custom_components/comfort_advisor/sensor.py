"""Sensors for Comfort Advisor."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from homeassistant.components.sensor import (
    SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ComfortCoordinator
from .engine import ICON, COLOR


@dataclass(frozen=True, kw_only=True)
class CASensorDescription(SensorEntityDescription):
    value_fn: Callable[[dict], Any]
    attrs_fn: Optional[Callable[[dict], dict]] = None


def _decision_attrs(key: str):
    def fn(d: dict) -> dict:
        dec = d[key] or {}
        action = dec.get("action", "no_data")
        attrs = {
            "text": dec.get("text"), "reason": dec.get("reason"), "spoken": dec.get("spoken"),
            "fan_speed": dec.get("fan_speed"), "action_icon": ICON.get(action), "color": COLOR.get(action),
            "system_label": d["system_label"], "system_state": d["system_state"],
            "open_openings": d["open"],
        }
        if key == "confirmed":
            pend = d["pending"]
            attrs.update({
                "pending_action": pend["action"] if pend else None,
                "pending_text": pend["text"] if pend else None,
                "pending_minutes_left": d["pending_minutes_left"],
                "confirmed_at": d["confirmed_at"],
            })
        return attrs
    return fn


SENSORS: tuple[CASensorDescription, ...] = (
    CASensorDescription(
        key="recommendation", translation_key="recommendation", name="Recommendation",
        value_fn=lambda d: (d["confirmed"] or d["raw"])["action"], attrs_fn=_decision_attrs("confirmed"),
    ),
    CASensorDescription(
        key="raw", translation_key="raw", name="Instant recommendation", entity_registry_enabled_default=True,
        value_fn=lambda d: d["raw"]["action"], attrs_fn=_decision_attrs("raw"),
    ),
    CASensorDescription(
        key="indoor_feels_like", name="Indoor feels like", device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT, state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: None if d["ifl"] is None else round(d["ifl"], 1),
        attrs_fn=lambda d: {"source": d["indoor_source"]},
    ),
    CASensorDescription(
        key="outdoor_feels_like", name="Outdoor air feels like (no wind)",
        device_class=SensorDeviceClass.TEMPERATURE, native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: None if d["ofl"] is None else round(d["ofl"], 1),
        attrs_fn=lambda d: {"source": d["outdoor_source"]},
    ),
    CASensorDescription(
        key="range_low", name="Comfort range low", device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT, state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: round(d["flo"], 1), attrs_fn=lambda d: {"source": d["range_source"], "mode": d["mode"]},
    ),
    CASensorDescription(
        key="range_high", name="Comfort range high", device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT, state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: round(d["fhi"], 1), attrs_fn=lambda d: {"source": d["range_source"], "mode": d["mode"]},
    ),
    CASensorDescription(
        key="indoor_trend", name="Indoor trend", native_unit_of_measurement="°F/h",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: None if d["trend"] is None else round(d["trend"], 2),
    ),
    CASensorDescription(
        key="minutes_to_comfort", name="Minutes to comfort", native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda d: d["minutes_to_comfort"],
    ),
    CASensorDescription(
        key="season", name="Season", value_fn=lambda d: d["season"],
        attrs_fn=lambda d: {"source": d["season_source"]},
    ),
    CASensorDescription(
        key="input_health", name="Input health", value_fn=lambda d: d["status"],
        attrs_fn=lambda d: {"notes": d["health"], "open_openings": d["open"], "system_state": d["system_state"],
                            "system_label": d["system_label"], "hvac_action": d["hvac_action"]},
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator: ComfortCoordinator = hass.data[DOMAIN][entry.entry_id]
    add(ComfortSensor(coordinator, entry, desc) for desc in SENSORS)


class ComfortSensor(CoordinatorEntity[ComfortCoordinator], SensorEntity):
    _attr_has_entity_name = True
    entity_description: CASensorDescription

    def __init__(self, coordinator, entry, description) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name=entry.title, manufacturer="Comfort Advisor",
        )

    @property
    def native_value(self):
        data = self.coordinator.data
        return self.entity_description.value_fn(data) if data else None

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        fn = self.entity_description.attrs_fn
        return fn(data) if (data and fn) else None
