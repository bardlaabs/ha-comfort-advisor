"""Scenario table for the decision engine. Run with: python -m pytest tests"""
import importlib.util
import pathlib
import sys

_p = pathlib.Path(__file__).parent.parent / "custom_components" / "comfort_advisor" / "engine.py"
_spec = importlib.util.spec_from_file_location("ca_engine", _p)
engine = importlib.util.module_from_spec(_spec)
sys.modules["ca_engine"] = engine
_spec.loader.exec_module(engine)
Inputs, decide = engine.Inputs, engine.decide

BASE = dict(M=3, D=1, hiD=8, maxg=20, hv_en=True, fan="off", nopen=0, tracked=12, rain=False,
            gust=3, season="cooling", d2=0, rain_soon=False, away=False, mode="cool",
            flo=75, fhi=79, ofl=90, ifl=85)
FC = dict(slack=3, wait_h=3, hot_rise=8)
HOT_DAY = dict(pk_rise=14, pk_in=6, pk_temp=94, pk_time="3 PM", deltas=[0, 2, 4, 6, 8, 10, 12])
HEAT = dict(mode="heat", season="heating", flo=66, fhi=70, cool_thr=76)

# (name, overrides, expected action)
CASES = [
    ("1 hot afternoon, AC running", dict(), "hold"),
    ("2 humid, outdoor above range", dict(ofl=90.3, ifl=92.8, flo=82.7, fhi=86.7), "hold"),
    ("3 outdoor much cooler but above range", dict(ofl=88, ifl=96, flo=82.7, fhi=86.7), "hold"),
    ("4 night flush, AC on, closed", dict(ofl=72, ifl=80), "off_open_up"),
    ("5 night flush, AC on, open", dict(ofl=72, ifl=80, nopen=2), "ac_off"),
    ("6 night, no AC, closed", dict(ofl=72, ifl=80, hv_en=False), "open_up"),
    ("7 open, fan off, big gap", dict(ofl=70, ifl=82, nopen=2, hv_en=False), "fan_on"),
    ("8 open, fan off, small gap", dict(ofl=76, ifl=81, nopen=2, hv_en=False), "fan_on"),
    ("9 fan low, big gap", dict(ofl=70, ifl=82, nopen=2, hv_en=False, fan="low"), "fan_high"),
    ("10 fan high, in range", dict(ofl=72, ifl=77, nopen=2, hv_en=False, fan="high"), "hold"),
    ("11 morning, outdoor warmer", dict(ofl=80, ifl=76, nopen=2, hv_en=False), "close_up"),
    ("12 rain, open", dict(nopen=2, rain=True), "close_up"),
    ("13 gusts, open", dict(nopen=2, gust=28), "close_up"),
    ("14 rain soon, closed", dict(ofl=72, ifl=80, rain_soon=True), "hold"),
    ("15 fan, nothing open", dict(fan="high", hv_en=False), "fan_no_vent"),
    ("16 winter, heat running, cold", dict(**HEAT, ofl=50, ifl=62), "hold"),
    ("17 winter, 74 inside, cooling point 76, mild outside (NEW: hold)", dict(**HEAT, ofl=60, ifl=74), "hold"),
    ("17b winter, 80 inside, above cooling point", dict(**HEAT, ofl=60, ifl=80), "open_up"),
    ("18 cooler air within 2h, above range", dict(ofl=84, ifl=86, d2=-8), "hold"),
    ("19 away, open", dict(nopen=2, away=True), "close_up"),
    ("20 outdoor missing", dict(ofl=None), "no_data"),
    ("21 shoulder, in range, outdoor cooler", dict(ofl=74, ifl=77), "off_open_up"),
    ("22 over-cooled, outdoor warm", dict(ofl=82, ifl=72), "ac_off"),
    ("23 heat_cool, hot day", dict(mode="heat_cool"), "hold"),
    ("24 door sensors missing, fan on, in range", dict(fan="high", tracked=0, hv_en=False, ofl=72, ifl=77), "hold"),
    ("25 dusk, outdoor just inside range", dict(ofl=84, ifl=92, flo=82.7, fhi=86.7), "off_open_up"),
    ("26 outdoor 0.5 above range top", dict(ofl=79.5, ifl=90), "hold"),
    ("27 hot day ahead, AC off", dict(hv_en=False, ofl=81, ifl=82, **HOT_DAY), "hold"),
    ("28 hot day ahead, past slack", dict(hv_en=False, ofl=86, ifl=84, **HOT_DAY), "ac_on"),
    ("29 no hot day ahead", dict(hv_en=False, ofl=80, ifl=82, pk_rise=3, pk_in=4, pk_time="2 PM"), "ac_on"),
    ("30 cooler air in ~3h", dict(hv_en=False, ofl=84, ifl=82, deltas=[0, -2, -4, -6, -8]), "hold"),
    ("31 past the peak", dict(hv_en=False, ofl=80, ifl=82, deltas=[0, -2, -4, -6, -8]), "hold"),
    ("32 winter, warm day ahead, heat off", dict(**HEAT, hv_en=False, ofl=50, ifl=65, pk_rise=12, pk_in=5,
                                                pk_time="2 PM", deltas=[0, 2, 4, 6]), "hold"),
    ("33 hot day ahead, windows open", dict(hv_en=False, ofl=80, ifl=82, nopen=2, **HOT_DAY), "fan_on"),
    ("34 AC needed, no forecast help", dict(hv_en=False, ofl=90, ifl=91), "ac_on"),
    # new winter cases
    ("35 live case: 75 inside, 57 outside, falling, cooling point 76",
     dict(HEAT, flo=64, fhi=68, ofl=57, ifl=75, trend=-1.27, deltas=[0, 0, 0, -1, -3, -4]), "hold"),
    ("36 warming fast toward cooling point, outdoor steady",
     dict(**HEAT, ofl=60, ifl=74, trend=1.5, deltas=[0, 0, 0, 0]), "open_up"),
    ("37 warming fast but outdoor falling",
     dict(**HEAT, ofl=60, ifl=74, trend=1.5, deltas=[0, -1, -2, -3]), "hold"),
    ("38 warming slowly", dict(**HEAT, ofl=60, ifl=74, trend=0.3), "hold"),
    ("39 winter, windows open, cold outside, house in heating range",
     dict(**HEAT, ofl=45, ifl=68, nopen=1, trend=0), "close_up"),
]


def run(overrides):
    d = dict(BASE, **FC)
    d.update(overrides)
    return decide(Inputs(**d))


def test_all_scenarios():
    bad = []
    for name, ov, want in CASES:
        got = run(ov).action
        if got != want:
            bad.append(f"{name}: wanted {want}, got {got}")
    assert not bad, "\n".join(bad)


def test_fan_speed():
    assert run(dict(ofl=70, ifl=82, nopen=2, hv_en=False)).fan_speed == "high"
    assert run(dict(ofl=76, ifl=81, nopen=2, hv_en=False)).fan_speed == "low"


def test_heat_never_called_hvac():
    for _, ov, _w in CASES:
        d = run(ov)
        assert "hvac" not in (d.text + d.reason + d.spoken).lower()


def test_feels_like_sane():
    assert 70 < engine.feels_like_f(75, 40) < 78
    assert engine.feels_like_f(75, 80) > engine.feels_like_f(75, 20)
