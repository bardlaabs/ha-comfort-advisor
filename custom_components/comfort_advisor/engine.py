"""Pure decision engine for Comfort Advisor.

No Home Assistant imports here, so the whole thing can be unit tested.
All temperatures are in degrees Fahrenheit and all deltas are Fahrenheit deltas;
the coordinator converts from and to the user's unit system.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------- feels like


def f_to_c(f: float) -> float:
    return (f - 32.0) * 5.0 / 9.0


def c_to_f(c: float) -> float:
    return c * 9.0 / 5.0 + 32.0


def feels_like_f(temp_f: float, humidity: float = 50.0, wind_mph: float = 0.0) -> float:
    """Steadman apparent temperature: AT = T + 0.33 e - 0.70 ws - 4.0 (deg C, m/s)."""
    t = f_to_c(temp_f)
    rh = min(max(humidity, 0.0), 100.0)
    e = rh / 100.0 * 6.105 * math.exp(17.27 * t / (237.7 + t))
    ws = wind_mph * 0.44704
    return c_to_f(t + 0.33 * e - 0.70 * ws - 4.0)


# ---------------------------------------------------------------- data classes


@dataclass
class Inputs:
    """Everything the engine needs. None means "not available"."""

    ifl: Optional[float] = None  # indoor feels like
    ofl: Optional[float] = None  # outdoor air feels like WITHOUT wind
    flo: float = 70.0  # comfort range, feels-like low
    fhi: float = 76.0  # comfort range, feels-like high
    # "heat" = only a heating setpoint (no cooling setpoint exists),
    # "cool" = cooling setpoint (or no thermostat), "heat_cool" = both setpoints
    mode: str = "cool"
    hv_en: bool = False  # thermostat is not off
    hvac_action: str = "idle"  # idle / heating / cooling / off
    cool_thr: Optional[float] = None  # feels-like point where you would want the AC (heat mode only)
    trend: Optional[float] = None  # indoor feels-like change, F per hour
    fan: str = "off"  # off / low / high
    fan_available: bool = True
    nopen: int = 0
    tracked: int = 0  # number of openings we can see (0 = unknown)
    rain: bool = False
    rain_soon: bool = False
    gust: float = 0.0
    away: bool = False
    season: str = "shoulder"  # cooling / heating / shoulder
    d2: float = 0.0  # outdoor change over the next 2 hours
    # tuning
    M: float = 3.0  # margin
    D: float = 1.0  # deadband
    hiD: float = 8.0  # fan high delta
    maxg: float = 20.0  # max gust
    slack: float = 3.0
    wait_h: int = 3
    hot_rise: float = 8.0
    rise_fast: float = 1.0  # indoor trend (F/h) that counts as "rising"
    vent_h: int = 3  # hours to project the indoor trend when deciding about venting
    # forecast (all optional)
    deltas: list = field(default_factory=list)  # change from now at +0h, +1h, ...
    pk_rise: Optional[float] = None
    pk_in: Optional[float] = None
    pk_temp: Optional[float] = None
    pk_time: str = ""


@dataclass
class Decision:
    action: str
    text: str
    reason: str
    spoken: str
    fan_speed: str = ""

    def as_dict(self) -> dict:
        return self.__dict__.copy()


# ---------------------------------------------------------------- text

TEXT = {
    "hold": "Hold, no change needed",
    "open_up": "Open windows and doors",
    "off_open_up": "Turn the AC off and open windows and doors",
    "fan_on": "Turn on the whole house fan",
    "fan_high": "Turn the whole house fan to high",
    "fan_off": "Turn the whole house fan off",
    "close_up": "Close windows and doors",
    "ac_on": "Turn the AC on",
    "ac_off": "Turn the AC off",
    "heat_on": "Turn the heat on",
    "fan_no_vent": "Open a window or turn the whole house fan off",
    "no_data": "Not enough data",
}

ICON = {
    "hold": "mdi:check-circle-outline",
    "open_up": "mdi:window-open-variant",
    "off_open_up": "mdi:window-open-variant",
    "fan_on": "mdi:fan",
    "fan_high": "mdi:fan-speed-3",
    "fan_off": "mdi:fan-off",
    "close_up": "mdi:window-closed-variant",
    "ac_on": "mdi:snowflake",
    "ac_off": "mdi:snowflake-off",
    "heat_on": "mdi:fire",
    "fan_no_vent": "mdi:fan-alert",
    "no_data": "mdi:help-circle-outline",
}

COLOR = {
    "hold": "#43A047",
    "open_up": "#1E88E5",
    "off_open_up": "#1E88E5",
    "fan_on": "#1E88E5",
    "fan_high": "#1E88E5",
    "fan_off": "#FB8C00",
    "close_up": "#FB8C00",
    "ac_on": "#00ACC1",
    "ac_off": "#FB8C00",
    "heat_on": "#E53935",
    "fan_no_vent": "#FB8C00",
    "no_data": "#9E9E9E",
}


def _n(x: float) -> str:
    return str(int(round(x)))


def _dec(action, reason, spoken=None, text=None, fan_speed="") -> Decision:
    return Decision(
        action=action,
        text=text or TEXT[action],
        reason=reason,
        spoken=spoken if spoken is not None else (text or TEXT[action]),
        fan_speed=fan_speed,
    )


def _cooler_air_coming(i: Inputs, margin: float) -> Optional[int]:
    """Hours until forecast outdoor air gets at least `margin` below indoor."""
    for h in range(1, i.wait_h + 1):
        if h < len(i.deltas) and i.ofl + i.deltas[h] <= i.ifl - margin:
            return h
    return None


def _warmer_air_coming(i: Inputs, margin: float) -> Optional[int]:
    for h in range(1, i.wait_h + 1):
        if h < len(i.deltas) and i.ofl + i.deltas[h] >= i.ifl + margin:
            return h
    return None


def _vent_cooling_allowed(i: Inputs) -> tuple[bool, str]:
    """Winter gate: should we ventilate to COOL the house at all?

    Only matters when the thermostat is in heat-only mode, where the comfort
    range top is just "setpoint plus a band" and says nothing about when you
    would actually want cooling. Then we need one of:
      * the house is at or above your cooling point (where you'd turn the AC on), or
      * it is heading there: the indoor trend is clearly rising, it would reach the
        cooling point within the look-ahead, and the outdoor air is not about to fall.
    """
    if i.mode != "heat" or i.cool_thr is None:
        return True, ""
    if i.ifl >= i.cool_thr:
        return True, ""
    out_chg = None
    if i.deltas:
        out_chg = i.deltas[min(i.vent_h, len(i.deltas) - 1)]
    out_falling = out_chg is not None and out_chg <= -1.0
    trend = i.trend if i.trend is not None else 0.0
    projected = i.ifl + max(trend, 0.0) * i.vent_h
    if trend >= i.rise_fast and projected >= i.cool_thr and not out_falling:
        return True, ""
    if trend >= i.rise_fast and projected >= i.cool_thr and out_falling:
        why = "it is warming up but the outdoor air is forecast to fall"
    elif trend > 0:
        why = "it is not warming up fast enough to reach it"
    else:
        why = "it is not warming up"
    return False, (
        f"The house feels {_n(i.ifl)}, above the heating range but below your cooling "
        f"point of {_n(i.cool_thr)}, and {why}, so there is no reason to open up."
    )


def decide(i: Inputs) -> Decision:
    if i.ifl is None or i.ofl is None:
        return _dec("no_data", "Missing the indoor or outdoor temperature.")

    open_ = i.nopen > 0
    fan_on = i.fan != "off"
    too_hot = i.ifl > i.fhi
    too_cold = i.ifl < i.flo
    in_range = not too_hot and not too_cold
    mid = (i.flo + i.fhi) / 2.0
    cooling_mode = i.mode in ("cool", "heat_cool")
    heating_mode = i.mode in ("heat", "heat_cool")

    margin = i.M - (i.D if open_ else 0.0)
    cool_help = (i.ofl + 0.5 * i.d2) <= i.ifl - margin
    heat_help = (i.ofl + 0.5 * i.d2) >= i.ifl + margin
    gap = i.ifl - i.ofl

    # ---- urgent: close up
    if open_ and (i.rain or i.gust > i.maxg or i.away):
        if i.rain:
            why = "It is raining."
        elif i.gust > i.maxg:
            why = f"Gusts are {_n(i.gust)}, above your limit of {_n(i.maxg)}."
        else:
            why = "Everyone is away."
        return _dec("close_up", why + " Close up.", spoken="Close windows and doors. " + why)

    # ---- urgent: fan with nothing open (only if we can see the openings)
    if fan_on and i.tracked > 0 and not open_:
        return _dec(
            "fan_no_vent",
            "The whole house fan is running but nothing is open.",
            spoken="The fan is on but nothing is open.",
        )

    # ---- close up when the outdoor air is working against you
    if open_ and not fan_on:
        if cooling_mode and not too_cold and i.ofl > i.fhi and i.ofl > i.ifl:
            return _dec(
                "close_up",
                f"Outdoor air ({_n(i.ofl)}) is warmer than inside ({_n(i.ifl)}) and above your range.",
                spoken=f"Close windows and doors. {_n(i.ofl - i.ifl)} degrees warmer outside.",
            )
        if i.mode == "heat" and not too_hot and i.ofl < i.flo and i.ofl < i.ifl:
            return _dec(
                "close_up",
                f"Outdoor air ({_n(i.ofl)}) is colder than inside ({_n(i.ifl)}) and below your heating range.",
                spoken=f"Close windows and doors. {_n(i.ifl - i.ofl)} degrees colder outside.",
            )

    # ================================================================ too hot
    wants_cooling = too_hot or (
        cooling_mode and i.hv_en and in_range and i.ifl >= mid and i.mode != "heat"
    )
    if wants_cooling:
        # With an AC enabled, ventilating only replaces it if the outdoor air is inside the range.
        outdoor_ok = (not i.hv_en) or i.ofl <= i.fhi
        if cool_help and outdoor_ok:
            allowed, why_not = _vent_cooling_allowed(i)
            if not allowed:
                return _dec("hold", why_not, spoken="No change needed.")
            if i.rain_soon or i.away or i.rain or i.gust > i.maxg:
                return _dec(
                    "hold",
                    "Cooler air outside, but rain, wind or an empty house means it is not a good time to open up.",
                    spoken="No change needed.",
                )
            cooler = f"{_n(gap)} degrees cooler outside."
            reason = (
                f"Outdoor air feels {_n(gap)} degrees cooler than inside "
                f"({_n(i.ofl)} vs {_n(i.ifl)}) and the house is above your "
                f"{_n(i.flo)} to {_n(i.fhi)} range."
                if too_hot
                else f"Outdoor air feels {_n(gap)} degrees cooler than inside ({_n(i.ofl)} vs {_n(i.ifl)})."
            )
            if open_:
                if i.hv_en and i.mode != "heat":
                    return _dec("ac_off", reason + " Windows are open, so the AC can go off.",
                                spoken="Turn the AC off. " + cooler)
                if not i.fan_available:
                    return _dec("hold", reason + " Keep venting.", spoken="No change needed.")
                if not fan_on:
                    if gap >= i.hiD:
                        return _dec("fan_on", reason + " Run the whole house fan on high.",
                                    spoken="Turn on the fan, high. " + cooler,
                                    text=TEXT["fan_on"] + " (high)", fan_speed="high")
                    return _dec("fan_on", reason + " Run the whole house fan on low.",
                                spoken="Turn on the fan, low. " + cooler,
                                text=TEXT["fan_on"] + " (low)", fan_speed="low")
                if i.fan == "low" and gap >= i.hiD:
                    return _dec("fan_high", reason + " The gap is big enough for high.",
                                spoken="Turn the fan to high. " + cooler, fan_speed="high")
                return _dec("hold", "The house is venting and still cooling.", spoken="No change needed.")
            if i.hv_en and i.mode != "heat":
                return _dec("off_open_up", reason, spoken="Turn the AC off and open windows and doors. " + cooler)
            return _dec("open_up", reason, spoken="Open windows and doors. " + cooler)

        # outdoor air does not help
        if fan_on and open_:
            return _dec("fan_off", "The outdoor air no longer helps cool the house.",
                        spoken="Turn the fan off.")
        if i.hv_en or not too_hot:
            return _dec("hold", "The AC handles it." if cooling_mode else "No change needed.",
                        spoken="No change needed.")
        if i.mode == "heat" or i.season == "heating":
            return _dec("hold", "The house is above the heating range but this is the heating season, "
                        "so no AC is needed.", spoken="No change needed.")
        # AC is off and the house is too hot: forecast look-ahead, then AC on
        if i.ifl <= i.fhi + i.slack:
            h = _cooler_air_coming(i, i.M)
            if h is not None:
                return _dec("hold", f"Cooler air is forecast within about {h} hours, so the AC can wait.",
                            spoken="Cooler air is coming. Hold off on the AC.")
            if i.pk_rise is not None and i.pk_rise >= i.hot_rise and (i.pk_in or 0) > 0:
                peak = f"Peak {_n(i.pk_temp)} at {i.pk_time}." if i.pk_temp is not None else ""
                return _dec(
                    "hold",
                    f"Hot day ahead: it will be {_n(i.pk_rise)} degrees hotter by {i.pk_time}. "
                    f"Keep the house closed. The AC can wait until the house passes {_n(i.fhi + i.slack)}.",
                    spoken=f"Hot day ahead. Keep the house closed. {peak}".strip(),
                    text="Hot day ahead, keep the house closed",
                )
        return _dec("ac_on", f"The house feels {_n(i.ifl)} and outdoor air is {_n(i.ofl)}, above your "
                    f"range of {_n(i.flo)} to {_n(i.fhi)}.",
                    spoken=f"Turn the AC on. {_n(i.ifl)} inside, {_n(i.ofl)} outside.")

    # ================================================================ too cold
    if too_cold:
        if fan_on and open_:
            return _dec("fan_off", "The house is below your range.", spoken="Turn the fan off.")
        if (
            cooling_mode and i.hv_en and heat_help and i.flo <= i.ofl <= i.fhi
            and not (i.rain or i.rain_soon or i.away or i.gust > i.maxg) and not open_
        ):
            return _dec("off_open_up", f"The house is below your range and outdoor air ({_n(i.ofl)}) is warmer.",
                        spoken=f"Turn the AC off and open windows and doors. {_n(i.ofl - i.ifl)} degrees warmer outside.")
        if cooling_mode and i.hv_en and i.mode == "cool":
            return _dec("ac_off", f"The house ({_n(i.ifl)}) is below your range and the outdoor air is not warmer.",
                        spoken="Turn the AC off.")
        if heating_mode and i.hv_en:
            return _dec("hold", "The heat handles it.", spoken="No change needed.")
        if i.season == "cooling" and i.mode == "cool":
            return _dec("hold", "Below the range, but it is the cooling season.", spoken="No change needed.")
        if i.ifl >= i.flo - i.slack:
            h = _warmer_air_coming(i, i.M)
            if h is not None:
                return _dec("hold", f"Warmer air is forecast within about {h} hours, so the heat can wait.",
                            spoken="Warmer air is coming. Hold off on the heat.")
            if i.pk_rise is not None and i.pk_rise >= i.hot_rise and (i.pk_in or 0) > 0:
                return _dec(
                    "hold",
                    f"Warmer day ahead: it will be {_n(i.pk_rise)} degrees warmer by {i.pk_time}. "
                    "Hold off on the heat.",
                    spoken="Warmer day ahead. Hold off on the heat.",
                    text="Warmer day ahead, hold off on the heat",
                )
        return _dec("heat_on", f"The house feels {_n(i.ifl)}, below your range of {_n(i.flo)} to {_n(i.fhi)}.",
                    spoken=f"Turn the heat on. {_n(i.ifl)} inside.")

    # ================================================================ in range
    if fan_on and open_ and not cool_help:
        return _dec("fan_off", "The house is comfortable and outdoor air no longer helps.",
                    spoken="Turn the fan off.")
    return _dec("hold", f"The house ({_n(i.ifl)}) is inside your {_n(i.flo)} to {_n(i.fhi)} range.",
                spoken="No change needed.")
