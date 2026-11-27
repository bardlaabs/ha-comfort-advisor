"""Gathers inputs (with fallbacks), runs the engine, confirms recommendations."""
from __future__ import annotations

import logging
from collections import deque
from datetime import datetime, timedelta
from statistics import mean
from typing import Any, Optional

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import engine
from .const import (
    CONF_AWAY, CONF_FAN_HIGH, CONF_FAN_LOW, CONF_GUST, CONF_INDOOR_HUMIDITY, CONF_INDOOR_TEMPS,
    CONF_OPENINGS, CONF_OUTDOOR_HUMIDITY, CONF_OUTDOOR_TEMP, CONF_RAIN, CONF_THERMOSTAT,
    CONF_WEATHER, CONF_WIND, DOMAIN, ENTITY_KEYS, FORECAST_REFRESH_SECONDS, LIST_KEYS,
    TREND_WINDOW_SECONDS, TRIGGER_AND_REFRESH_SECONDS, URGENT_ACTIONS, tuning_default,
)

_LOGGER = logging.getLogger(__name__)
BAD = (STATE_UNAVAILABLE, STATE_UNKNOWN, None, "")
RAIN_CONDITIONS = {"rainy", "pouring", "lightning-rainy", "snowy-rainy", "hail"}


def _num(state: Optional[State]) -> Optional[float]:
    if state is None or state.state in BAD:
        return None
    try:
        return float(state.state)
    except (TypeError, ValueError):
        return None


class ComfortCoordinator(DataUpdateCoordinator[dict]):
    """One coordinator per config entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, name=DOMAIN,
            update_interval=timedelta(seconds=TRIGGER_AND_REFRESH_SECONDS),
        )
        self.entry = entry
        self._unsub = None
        self._history: deque = deque()  # (timestamp, indoor feels like F)
        self._forecast: dict = {}
        self._forecast_at: Optional[datetime] = None
        self._confirmed: Optional[str] = None
        self._confirmed_dec: Optional[dict] = None
        self._confirmed_at: Optional[datetime] = None
        self._pending: Optional[str] = None
        self._pending_dec: Optional[dict] = None
        self._pending_since: Optional[datetime] = None

    # ------------------------------------------------------------ config helpers
    def cfg(self, key: str):
        val = self.entry.options.get(key, self.entry.data.get(key))
        if key in LIST_KEYS:
            return list(val) if val else []
        return val or None

    def tune(self, key: str) -> float:
        return self.entry.options.get(key, tuning_default(key, self.metric))

    @property
    def metric(self) -> bool:
        return self.hass.config.units.temperature_unit != "°F"

    def _to_f(self, value: float, unit: Optional[str] = None) -> float:
        unit = unit or self.hass.config.units.temperature_unit
        return engine.c_to_f(value) if unit in ("°C", "C") else value

    def _from_f(self, value_f: Optional[float]) -> Optional[float]:
        if value_f is None:
            return None
        return round(engine.f_to_c(value_f), 1) if self.metric else round(value_f, 1)

    def _delta_f(self, key: str) -> float:
        v = self.tune(key)
        return v * 1.8 if self.metric else v

    def _abs_f(self, key: str) -> float:
        v = self.tune(key)
        return engine.c_to_f(v) if self.metric else v

    def _state(self, entity_id: Optional[str]) -> Optional[State]:
        return self.hass.states.get(entity_id) if entity_id else None

    def _temp_f(self, state: Optional[State]) -> Optional[float]:
        v = _num(state)
        if v is None:
            return None
        return self._to_f(v, state.attributes.get("unit_of_measurement"))

    # ------------------------------------------------------------ lifecycle
    async def async_setup(self) -> None:
        ids = []
        for key in ENTITY_KEYS:
            v = self.cfg(key)
            ids.extend(v if isinstance(v, list) else ([v] if v else []))
        if ids:
            self._unsub = async_track_state_change_event(self.hass, ids, self._on_change)

    @callback
    def _on_change(self, event: Event) -> None:
        self.hass.async_create_task(self.async_request_refresh())

    @callback
    def async_shutdown_listeners(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    # ------------------------------------------------------------ forecast
    async def _refresh_forecast(self) -> None:
        weather = self.cfg(CONF_WEATHER)
        now = dt_util.utcnow()
        if not weather or self.hass.states.get(weather) is None:
            self._forecast = {}
            return
        if self._forecast_at and (now - self._forecast_at).total_seconds() < FORECAST_REFRESH_SECONDS:
            return
        self._forecast_at = now
        out: dict = {}
        for ftype in ("hourly", "daily"):
            try:
                resp = await self.hass.services.async_call(
                    "weather", "get_forecasts", {"type": ftype, "entity_id": weather},
                    blocking=True, return_response=True,
                )
                out[ftype] = (resp or {}).get(weather, {}).get("forecast", [])
            except Exception as err:  # noqa: BLE001 - weather providers vary a lot
                _LOGGER.debug("No %s forecast from %s: %s", ftype, weather, err)
                out[ftype] = []
        out["unit"] = (self.hass.states.get(weather).attributes.get("temperature_unit")
                       or self.hass.config.units.temperature_unit)
        self._forecast = out

    def _forecast_summary(self, now_f: Optional[float]) -> dict:
        """Hourly deltas from now, rest-of-window peak, 5-day average high."""
        res: dict = {"deltas": [], "pk_rise": None, "pk_in": None, "pk_temp": None, "pk_time": "",
                     "avg_high": None, "available": False}
        unit = self._forecast.get("unit")
        hourly = self._forecast.get("hourly") or []
        pts = []
        for p in hourly:
            t, dt = p.get("temperature"), p.get("datetime")
            if t is None or dt is None:
                continue
            when = dt_util.parse_datetime(dt) if isinstance(dt, str) else dt
            if when is None:
                continue
            pts.append((when, self._to_f(float(t), unit)))
        pts.sort(key=lambda x: x[0])
        now = dt_util.utcnow()
        pts = [p for p in pts if p[0] >= now - timedelta(minutes=45)]
        if pts:
            base = pts[0][1]
            res["available"] = True
            for h in range(0, 7):
                tgt = now + timedelta(hours=h)
                near = min(pts, key=lambda p: abs((p[0] - tgt).total_seconds()))
                res["deltas"].append(round(near[1] - base, 2))
            window = [p for p in pts if p[0] <= now + timedelta(hours=self.tune("forecast_window"))]
            if window:
                pk = max(window, key=lambda p: p[1])
                res["pk_rise"] = round(pk[1] - base, 1)
                res["pk_in"] = round((pk[0] - now).total_seconds() / 3600.0)
                res["pk_temp"] = pk[1]
                res["pk_time"] = dt_util.as_local(pk[0]).strftime("%-I %p")
        daily = self._forecast.get("daily") or []
        highs = [self._to_f(float(d["temperature"]), unit) for d in daily[:5] if d.get("temperature") is not None]
        if highs:
            res["avg_high"] = mean(highs)
        rain_soon = False
        for p in hourly[:4]:
            cond = p.get("condition")
            prob = p.get("precipitation_probability")
            if cond in RAIN_CONDITIONS or (prob is not None and prob >= 60):
                rain_soon = True
        res["rain_soon"] = rain_soon
        return res

    # ------------------------------------------------------------ the update
    async def _async_update_data(self) -> dict:
        await self._refresh_forecast()
        health: list[str] = []
        now = dt_util.utcnow()

        # ---- indoor temperature and humidity
        therm = self._state(self.cfg(CONF_THERMOSTAT))
        temps = [t for t in (self._temp_f(self._state(e)) for e in self.cfg(CONF_INDOOR_TEMPS)) if t is not None]
        itemp, isrc = None, "none"
        if temps:
            itemp, isrc = mean(temps), f"room sensors ({len(temps)})"
        elif therm is not None and therm.attributes.get("current_temperature") is not None:
            itemp = self._to_f(float(therm.attributes["current_temperature"]),
                               therm.attributes.get("temperature_unit"))
            isrc = "thermostat"
            if self.cfg(CONF_INDOOR_TEMPS):
                health.append("indoor sensors unavailable, using the thermostat's temperature")
        hums = [h for h in (_num(self._state(e)) for e in self.cfg(CONF_INDOOR_HUMIDITY)) if h is not None]
        ihum = mean(hums) if hums else None
        if ihum is None and therm is not None and therm.attributes.get("current_humidity") is not None:
            ihum = float(therm.attributes["current_humidity"])
        if ihum is None:
            ihum = 50.0
            health.append("no indoor humidity, assuming 50%")
        ifl = engine.feels_like_f(itemp, ihum, 0.0) if itemp is not None else None

        # ---- outdoor
        weather = self._state(self.cfg(CONF_WEATHER))
        otemp, osrc = None, "none"
        s = self._state(self.cfg(CONF_OUTDOOR_TEMP))
        if self._temp_f(s) is not None:
            otemp, osrc = self._temp_f(s), "outdoor sensor"
        elif weather is not None and weather.attributes.get("temperature") is not None:
            otemp = self._to_f(float(weather.attributes["temperature"]),
                               weather.attributes.get("temperature_unit"))
            osrc = "weather entity"
            if self.cfg(CONF_OUTDOOR_TEMP):
                health.append("outdoor sensor unavailable, using the weather entity")
        ohum = _num(self._state(self.cfg(CONF_OUTDOOR_HUMIDITY)))
        if ohum is None and weather is not None and weather.attributes.get("humidity") is not None:
            ohum = float(weather.attributes["humidity"])
        if ohum is None:
            ohum = 50.0
            health.append("no outdoor humidity, assuming 50%")
        ofl = engine.feels_like_f(otemp, ohum, 0.0) if otemp is not None else None

        # ---- wind, gusts, rain
        gust = _num(self._state(self.cfg(CONF_GUST)))
        if gust is None:
            gust = _num(self._state(self.cfg(CONF_WIND)))
        if gust is None and weather is not None:
            gust = weather.attributes.get("wind_gust_speed") or weather.attributes.get("wind_speed")
            gust = float(gust) if gust is not None else None
        gust = gust or 0.0
        rain = any((self._state(e) and self._state(e).state == STATE_ON) for e in self.cfg(CONF_RAIN))
        if not rain and weather is not None and weather.state in RAIN_CONDITIONS:
            rain = True
        fc = self._forecast_summary(otemp)

        # ---- openings and fan
        op_states = [self._state(e) for e in self.cfg(CONF_OPENINGS)]
        valid = [o for o in op_states if o is not None and o.state in (STATE_ON, STATE_OFF)]
        open_names = [o.attributes.get("friendly_name", o.entity_id) for o in valid if o.state == STATE_ON]
        if self.cfg(CONF_OPENINGS) and len(valid) < len(op_states):
            health.append(f"{len(op_states) - len(valid)} opening sensor(s) unavailable")
        fl, fh = self._state(self.cfg(CONF_FAN_LOW)), self._state(self.cfg(CONF_FAN_HIGH))
        fan = "high" if fh is not None and fh.state == STATE_ON else (
            "low" if fl is not None and fl.state == STATE_ON else "off")
        fan_available = bool(self.cfg(CONF_FAN_LOW) or self.cfg(CONF_FAN_HIGH))
        away_s = self._state(self.cfg(CONF_AWAY))
        away = bool(away_s and away_s.state in ("not_home", "away", "armed_away", STATE_ON))

        # ---- season
        avg_high = fc["avg_high"]
        if avg_high is not None:
            ssrc = "5-day forecast of daily highs"
        else:
            ssrc = "calendar"
            north = self.hass.config.latitude >= 0
            month = dt_util.now().month
            summer = {6, 7, 8, 9} if north else {12, 1, 2, 3}
            winter = {11, 12, 1, 2, 3} if north else {5, 6, 7, 8, 9}
            season = "cooling" if month in summer else ("heating" if month in winter else "shoulder")
        if avg_high is not None:
            season = ("cooling" if avg_high > self._abs_f("season_cooling_above")
                      else "heating" if avg_high < self._abs_f("season_heating_below") else "shoulder")

        # ---- comfort range from the thermostat, else fallback
        band = self._delta_f("comfort_band")
        mode, hv_en, action_state = "cool", False, "off"
        dlo = dhi = None
        cool_dry = self._abs_f("cooling_point")
        rsrc = "fallback range"
        if therm is not None and therm.state not in BAD:
            hv_en = therm.state != "off"
            action_state = therm.attributes.get("hvac_action") or "idle"
            tu = therm.attributes.get("temperature_unit")
            sp = therm.attributes.get("temperature")
            lo, hi = therm.attributes.get("target_temp_low"), therm.attributes.get("target_temp_high")
            if therm.state in ("heat_cool", "auto") and lo is not None and hi is not None:
                mode, dlo, dhi, rsrc = "heat_cool", self._to_f(float(lo), tu), self._to_f(float(hi), tu), "thermostat setpoints"
                cool_dry = dhi
            elif therm.state == "heat" and sp is not None:
                mode, rsrc = "heat", "thermostat setpoint with band"
                dlo = self._to_f(float(sp), tu)
                dhi = dlo + band
            elif therm.state == "cool" and sp is not None:
                mode, rsrc = "cool", "thermostat setpoint with band"
                dhi = self._to_f(float(sp), tu)
                dlo = dhi - band
        if dlo is None:
            dlo, dhi = self._abs_f("fallback_low"), self._abs_f("fallback_high")
            mode = "heat" if season == "heating" else "cool"
            if self.cfg(CONF_THERMOSTAT) and therm is None:
                health.append("thermostat unavailable, using the fallback comfort range")
            elif not self.cfg(CONF_THERMOSTAT):
                health.append("no thermostat chosen, using the fallback comfort range")
        shift = (ifl - itemp) if (ifl is not None and itemp is not None) else 0.0
        flo, fhi, cthr = dlo + shift, dhi + shift, cool_dry + shift

        # ---- trend
        if ifl is not None:
            self._history.append((now, ifl))
        while self._history and (now - self._history[0][0]).total_seconds() > TREND_WINDOW_SECONDS:
            self._history.popleft()
        trend = None
        if len(self._history) >= 2:
            span = (self._history[-1][0] - self._history[0][0]).total_seconds()
            if span >= 300:
                trend = (self._history[-1][1] - self._history[0][1]) / (span / 3600.0)

        deltas = fc["deltas"]
        i = engine.Inputs(
            ifl=ifl, ofl=ofl, flo=flo, fhi=fhi, mode=mode, hv_en=hv_en, hvac_action=action_state,
            cool_thr=cthr, trend=trend, fan=fan, fan_available=fan_available, nopen=len(open_names),
            tracked=len(valid), rain=rain, rain_soon=fc["rain_soon"], gust=gust, away=away, season=season,
            d2=deltas[2] if len(deltas) > 2 else 0.0,
            M=self._delta_f("margin"), D=self._delta_f("deadband"), hiD=self._delta_f("fan_high_delta"),
            maxg=self.tune("max_gust"), slack=self._delta_f("forecast_slack"),
            wait_h=int(self.tune("wait_hours")), hot_rise=self._delta_f("hot_day_rise"),
            rise_fast=self._delta_f("rise_fast"), vent_h=int(self.tune("vent_lookahead")),
            deltas=deltas, pk_rise=fc["pk_rise"], pk_in=fc["pk_in"], pk_temp=fc["pk_temp"],
            pk_time=fc["pk_time"],
        )
        raw = engine.decide(i)
        if otemp is None:
            health.append("no outdoor temperature from any source")
        if not fc["available"] and self.cfg(CONF_WEATHER):
            health.append("weather entity gives no hourly forecast, forecast look-ahead is off")
        if not self.cfg(CONF_WEATHER):
            health.append("no weather entity, forecast look-ahead and rain-soon are off")
        if not self.cfg(CONF_OPENINGS):
            health.append("no opening sensors, cannot tell what is open")

        self._confirm(raw, now)
        status = "ok" if not health else ("limited" if (ifl is None or ofl is None) else "degraded")
        label = {"heat": "heat", "cool": "AC", "heat_cool": "heat/AC"}[mode] if hv_en else "heat/AC"

        # system state wording: say what is actually on, never just "HVAC"
        if not hv_en:
            system = "The thermostat is off."
        else:
            what = {"heating": "heating", "cooling": "cooling"}.get(action_state)
            nm = {"heat": "Heat", "cool": "AC", "heat_cool": "Heat/AC"}[mode]
            system = f"{nm} is on and {what}." if what else f"{nm} is on (idle)."

        return {
            "raw": raw.as_dict(), "confirmed": self._confirmed_dec, "pending": self._pending_dec,
            "pending_minutes_left": self._pending_minutes_left(now),
            "confirmed_at": self._confirmed_at.isoformat() if self._confirmed_at else None,
            "ifl": ifl, "ofl": ofl, "itemp": itemp, "otemp": otemp, "flo": flo, "fhi": fhi,
            "range_source": rsrc, "indoor_source": isrc, "outdoor_source": osrc,
            "mode": mode, "hvac_enabled": hv_en, "hvac_action": action_state, "system_label": label,
            "system_state": system, "season": season, "season_source": ssrc, "trend": trend,
            "open": open_names, "fan": fan, "forecast": fc, "health": health, "status": status,
            "minutes_to_comfort": self._eta(ifl, flo, fhi, trend), "cool_thr": cthr,
        }

    # ------------------------------------------------------------ confirmation
    def _key(self, d) -> str:
        return f"{d.action}:{d.fan_speed}"

    def _confirm(self, raw: engine.Decision, now: datetime) -> None:
        key = self._key(raw)
        if self._confirmed is None:
            self._confirmed, self._confirmed_dec, self._confirmed_at = key, raw.as_dict(), now
            return
        if key == self._confirmed:
            self._confirmed_dec = raw.as_dict()  # keep the text fresh
            self._pending = self._pending_dec = self._pending_since = None
            return
        if raw.action in URGENT_ACTIONS:
            self._set_confirmed(key, raw, now)
            return
        if self._pending != key:
            self._pending, self._pending_dec, self._pending_since = key, raw.as_dict(), now
            return
        self._pending_dec = raw.as_dict()
        waited = (now - self._pending_since).total_seconds() / 60.0
        since_change = (now - self._confirmed_at).total_seconds() / 60.0
        if waited >= self.tune("confirm_delay") and since_change >= self.tune("min_gap"):
            self._set_confirmed(key, raw, now)

    def _set_confirmed(self, key: str, raw: engine.Decision, now: datetime) -> None:
        self._confirmed, self._confirmed_dec, self._confirmed_at = key, raw.as_dict(), now
        self._pending = self._pending_dec = self._pending_since = None

    def _pending_minutes_left(self, now: datetime) -> Optional[int]:
        if not self._pending or not self._pending_since or not self._confirmed_at:
            return None
        a = self.tune("confirm_delay") - (now - self._pending_since).total_seconds() / 60.0
        b = self.tune("min_gap") - (now - self._confirmed_at).total_seconds() / 60.0
        return max(0, int(round(max(a, b))))

    @staticmethod
    def _eta(ifl, flo, fhi, trend) -> Optional[float]:
        if ifl is None:
            return None
        if flo <= ifl <= fhi:
            return 0.0
        if trend is None or abs(trend) < 0.1:
            return None
        gap = ifl - fhi if ifl > fhi else ifl - flo  # signed: positive above range
        if (gap > 0 and trend >= 0) or (gap < 0 and trend <= 0):
            return None
        return round(abs(gap / trend) * 60.0)
