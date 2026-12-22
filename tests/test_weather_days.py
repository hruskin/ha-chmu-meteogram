"""Denní předpověď z meteogramu — skutečná `_aladin_days` z weather.py.

Home Assistant nahrazují stub moduly, vložené jen po dobu testu.
"""
import asyncio
import importlib.util
import sys
import time
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from chmu_meteogram.chmu_client import MeteogramPoint

PRAGUE = ZoneInfo("Europe/Prague")
TODAY = datetime(2026, 12, 22, tzinfo=PRAGUE)
_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components" / "chmu_meteogram" / "weather.py"
)


class _Any:
    """Zástupce za cokoli z HA, co se jen importuje nebo dědí."""

    def __class_getitem__(cls, item):
        return cls


@pytest.fixture
def aladin(monkeypatch):
    """Vrací funkci (body, teď) -> výstup `_aladin_days`."""
    clock = {}

    def module(name, **attrs):
        mod = types.ModuleType(name)
        mod.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, mod)
        return mod

    dt = module(
        "homeassistant.util.dt",
        now=lambda: clock["now"],
        parse_datetime=datetime.fromisoformat,
        as_local=lambda d: d.astimezone(PRAGUE),
        start_of_local_day=lambda d: d.astimezone(PRAGUE).replace(
            hour=0, minute=0, second=0, microsecond=0
        ),
    )
    module("homeassistant")
    module("homeassistant.components")
    module(
        "homeassistant.components.weather",
        Forecast=dict,
        WeatherEntity=type("WeatherEntity", (), {}),
        WeatherEntityFeature=types.SimpleNamespace(
            FORECAST_HOURLY=1, FORECAST_DAILY=2
        ),
    )
    module("homeassistant.config_entries", ConfigEntry=_Any)
    module(
        "homeassistant.const",
        **{
            f"UnitOf{n}": _Unit()
            for n in ("PrecipitationDepth", "Pressure", "Speed", "Temperature")
        },
    )
    module("homeassistant.core", HomeAssistant=_Any, callback=lambda f: f)
    module("homeassistant.helpers")
    module("homeassistant.helpers.entity", DeviceInfo=dict)
    module("homeassistant.helpers.entity_platform", AddEntitiesCallback=_Any)
    module("homeassistant.helpers.update_coordinator", CoordinatorEntity=_Any)
    module("homeassistant.util", dt=dt)
    module("chmu_meteogram.coordinator", ChmuCoordinator=_Any)
    module("chmu_meteogram.runtime", ChmuRuntime=_Any)

    spec = importlib.util.spec_from_file_location("chmu_meteogram.weather", _PATH)
    weather = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, weather)
    spec.loader.exec_module(weather)

    def run(points, now, outlook=None):
        clock["now"] = now
        entity = weather.ChmuForecastWeather.__new__(weather.ChmuForecastWeather)
        entity.coordinator = types.SimpleNamespace(
            data=types.SimpleNamespace(
                meteogram=types.SimpleNamespace(points=points)
            )
        )
        if outlook is None:
            return entity._aladin_days()
        entity._outlook = types.SimpleNamespace(data=outlook)
        return asyncio.run(entity.async_forecast_daily())

    return run


class _Unit:
    def __getattr__(self, name):
        return name


def _point(when: datetime, **values) -> MeteogramPoint:
    data = dict(
        temperature=2.0, humidity=80.0, precipitation=0.0, snow=0.0,
        wind_speed=1.0, wind_gust=2.0, wind_direction=90.0,
        pressure=1015.0, clouds=50.0, icon=10,
    )
    data.update(values)
    return MeteogramPoint(time=when.astimezone(timezone.utc), **data)


def _points(days=(0, 1), changes=None, last_hours=24):
    """Hodinové body; `changes` je {(den, hodina): hodnoty}."""
    changes = changes or {}
    out = []
    for day in days:
        hours = last_hours if day == days[-1] else 24
        for hour in range(hours):
            when = TODAY + timedelta(days=day, hours=hour)
            out.append(_point(when, **changes.get((day, hour), {})))
    return out


# ranní déšť s maximem a silným větrem, večer slabé sněžení
_MORNING_RAIN = {
    (0, 8): dict(icon=81, precipitation=3.0, temperature=9.0,
                 wind_speed=12.0, wind_gust=20.0),
    (0, 9): dict(temperature=-4.0),
    (0, 13): dict(wind_direction=180.0, humidity=60.0),
    (0, 20): dict(icon=174, precipitation=0.4),
}


def test_today_in_the_evening(aladin):
    today = aladin(_points(changes=_MORNING_RAIN), TODAY.replace(hour=18))[0]
    # ikona a srážky jen ze zbytku dne
    assert today["condition"] == "snowy"
    assert today["native_precipitation"] == 0.4
    # teploty a vítr za celý den
    assert today["native_temperature"] == 9.0
    assert today["native_templow"] == -4.0
    assert today["native_wind_speed"] == 12.0
    assert today["native_wind_gust_speed"] == 20.0
    # směr větru a vlhkost z hodiny nejblíž 13:00 ze zbytku dne
    assert today["wind_bearing"] == 90.0
    assert today["humidity"] == 80.0


def test_today_in_the_morning_and_other_days_use_whole_day(aladin):
    changes = {**_MORNING_RAIN, (1, 8): dict(icon=81, precipitation=3.0)}
    today, tomorrow = aladin(_points(changes=changes), TODAY.replace(hour=7))
    assert (today["condition"], today["native_precipitation"]) == ("rainy", 3.4)
    assert (tomorrow["condition"], tomorrow["native_precipitation"]) == ("rainy", 3.0)


def test_today_survives_last_minute(aladin):
    changes = {(0, 8): dict(temperature=9.0), (0, 23): dict(icon=160)}
    out = aladin(_points(changes=changes), TODAY.replace(hour=23, minute=59))
    assert len(out) == 2
    assert out[0]["datetime"] == TODAY.isoformat()
    assert out[0]["condition"] == "cloudy"
    assert out[0]["native_temperature"] == 9.0


def test_yesterday_from_old_run_is_dropped(aladin):
    changes = {(0, 12): dict(temperature=30.0)}
    out = aladin(
        _points(days=(0, 1, 2), changes=changes),
        TODAY + timedelta(days=1, minutes=5),
    )
    assert [d["datetime"] for d in out] == [
        (TODAY + timedelta(days=n)).isoformat() for n in (1, 2)
    ]
    assert out[0]["native_temperature"] == 2.0


def test_truncated_last_day_is_skipped(aladin):
    out = aladin(
        _points(days=(0, 1, 2), last_hours=15), TODAY.replace(hour=10)
    )
    assert [d["datetime"] for d in out] == [
        "2026-12-22T00:00:00+01:00", "2026-12-23T00:00:00+01:00",
    ]


@pytest.mark.parametrize("zone", ["UTC", "Pacific/Auckland", "America/Los_Angeles"])
def test_independent_of_host_timezone(aladin, monkeypatch, zone):
    if not hasattr(time, "tzset"):
        pytest.skip("bez time.tzset")
    try:
        monkeypatch.setenv("TZ", zone)
        time.tzset()
        # po pražské půlnoci, v UTC ještě předchozí den
        out = aladin(
            _points(days=(0, 1, 2), changes={(1, 0): dict(temperature=7.0)}),
            (TODAY + timedelta(days=1, minutes=30)).astimezone(timezone.utc)
            .astimezone(PRAGUE),
        )
    finally:
        monkeypatch.undo()
        time.tzset()
    assert [d["datetime"][:10] for d in out] == ["2026-12-23", "2026-12-24"]
    assert out[0]["native_temperature"] == 7.0


@pytest.mark.parametrize("points", [[], _points()])
def test_outlook_never_adds_past_days(aladin, points):
    """Včerejšek z výhledu neprojde, ani když model žádný den nemá."""
    outlook = [
        types.SimpleNamespace(
            day=(TODAY + timedelta(days=shift)).date(),
            condition="cloudy", temp_max=5.0, temp_min=1.0,
        )
        for shift in (-1, 0, 1, 2)
    ]
    days = aladin(points, TODAY.replace(hour=10), outlook)
    assert [d["datetime"][:10] for d in days] == [
        "2026-12-22", "2026-12-23", "2026-12-24"
    ]
