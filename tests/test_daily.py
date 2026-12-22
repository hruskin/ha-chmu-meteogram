"""Kdy se dá věřit dennímu souhrnu z meteogramu a jakou dostane den ikonu."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from chmu_meteogram.daily import (
    MIN_MODEL_HOURS,
    day_condition,
    midday,
    remaining_hours,
    use_model_day,
)

PRAGUE = ZoneInfo("Europe/Prague")


@dataclass
class P:
    icon: int | None = 10
    precipitation: float | None = 0.0
    snow: float | None = 0.0


def _at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 22, hour, minute, tzinfo=PRAGUE)


def _day(changes: dict[int, P] | None = None, hours=range(24), base: P | None = None):
    """Den po hodinách; `changes` přepíše vybrané hodiny."""
    changes = changes or {}
    return [(_at(h), changes.get(h, base or P())) for h in hours]


def _same(hours, icon: int | None, mm: float | None) -> dict[int, P]:
    return {h: P(icon, mm) for h in hours}


def _hours(start: int, end: int) -> set[int]:
    return set(range(start, end))


@pytest.mark.parametrize("length,expected", [
    (3, False),   # vydání ve 02:00 — jen noc
    (9, False),   # vydání v 08:00 — chybí odpoledne
    (15, False),  # vydání ve 14:00 — končí před denním maximem
    (21, True),   # vydání ve 20:00
])
def test_real_last_day_shapes(length, expected):
    """Poslední den je oříznutý zezadu; model se vydává 4x denně."""
    assert use_model_day(1, _hours(0, length)) is expected


def test_full_day_is_used():
    assert use_model_day(1, _hours(0, 24))


def test_first_day_is_kept_even_when_truncated():
    """Dnešek ukazuje, co ze dne zbývá — bereme ho i osekaný."""
    assert use_model_day(0, {22, 23})
    assert use_model_day(0, set())


def test_threshold_boundary():
    assert not use_model_day(1, _hours(0, MIN_MODEL_HOURS - 1))
    assert use_model_day(1, _hours(0, MIN_MODEL_HOURS))


def test_applies_to_every_later_day():
    for index in (1, 2, 3):
        assert not use_model_day(index, {0, 1, 2})


# ---- ikona dne: bouřka ----

@pytest.mark.parametrize("changes,expected", [
    ({17: P(86, 15.0)}, "lightning-rainy"),   # odpolední bouřka nesmí zmizet
    ({17: P(89, 0.5)}, "lightning-rainy"),    # kroupy, práh 0,5 mm
    ({17: P(86, 0.4)}, "sunny"),
    ({17: P(86, 0.0)}, "sunny"),              # jediná hodina bez srážek
    ({17: P(86, None)}, "sunny"),
    ({16: P(86, 0.0), 17: P(166, 0.0)}, "lightning-rainy"),
])
def test_day_thunder(changes, expected):
    assert day_condition(_day(changes)) == expected


def test_day_thunder_beats_freezing_and_snow():
    changes = {6: P(82, 3.0), 7: P(84, 5.0), 17: P(86, 1.0)}
    assert day_condition(_day(changes)) == "lightning-rainy"


# ---- ikona dne: prahy srážek ----

@pytest.mark.parametrize("changes,expected", [
    ({9: P(61, 0.9)}, "sunny"),
    ({9: P(61, 1.0)}, "rainy"),
    (_same(range(10), 61, 0.1), "rainy"),      # 10× 0,1 mm = práh
    (_same(range(9), 61, 0.1), "sunny"),
    ({9: P(64, 0.2)}, "sunny"),
    ({9: P(64, 0.3)}, "snowy"),
    (_same(range(3), 65, 0.1), "snowy"),
    ({9: P(63, 0.2)}, "sunny"),
    ({9: P(63, 0.3)}, "snowy-rainy"),
    ({9: P(62, 0.1)}, "sunny"),                # mrznoucí déšť od 0,2 mm
    ({9: P(62, 0.2)}, "snowy-rainy"),
    (_same(range(2), 62, 0.1), "snowy-rainy"),
    ({3: P(62, 0.2), 15: P(61, 8.0)}, "snowy-rainy"),
])
def test_day_precip_thresholds(changes, expected):
    assert day_condition(_day(changes)) == expected


@pytest.mark.parametrize("hours,changes,expected", [
    (range(18, 24), {20: P(61, 0.3)}, "rainy"),
    (range(18, 24), {20: P(61, 0.2)}, "sunny"),
    (range(18, 24), _same(range(18, 21), 61, 0.1), "rainy"),
    (range(17, 24), {20: P(61, 0.3)}, "sunny"),   # 7 hodin už není krátký den
    (range(23, 24), {23: P(61, 0.3)}, "rainy"),
])
def test_day_short_remainder(hours, changes, expected):
    assert day_condition(_day(changes, hours=hours)) == expected


# slabá přeháňka v poledne nesmí přebít oblohu
@pytest.mark.parametrize("icon,expected", [
    (41, "partlycloudy"),
    (61, "cloudy"),
    (141, "partlycloudy"),
])
def test_day_light_shower_at_midday_shows_sky(icon, expected):
    assert day_condition(_day({13: P(icon, 0.3)})) == expected


# ---- ikona dne: druh srážek ----

@pytest.mark.parametrize("changes,expected", [
    # rozhodují milimetry, ne počet hodin
    ({**_same(range(5), 64, 0.1), 15: P(61, 3.0)}, "rainy"),
    ({**_same(range(10), 61, 0.1), 15: P(64, 5.0)}, "snowy"),
    # déšť i sníh aspoň po čtvrtině
    ({8: P(61, 1.0), 9: P(64, 3.0)}, "snowy-rainy"),
    ({8: P(61, 3.0), 9: P(65, 1.0)}, "snowy-rainy"),
    ({8: P(61, 0.9), 9: P(64, 3.1)}, "snowy"),
    ({8: P(61, 3.1), 9: P(64, 0.9)}, "rainy"),
    # převaha deště se sněhem
    ({8: P(63, 3.0), 9: P(61, 1.0)}, "snowy-rainy"),
])
def test_day_precip_kind(changes, expected):
    assert day_condition(_day(changes)) == expected


@pytest.mark.parametrize("changes,expected", [
    (_same(range(15), 81, 1.0), "pouring"),                        # 15 mm za den
    ({**_same(range(14), 81, 1.0), 14: P(81, 0.9)}, "rainy"),      # 14,9 mm
    (_same(range(150), 81, 0.1), "rainy"),                         # jen 2,4 mm
    ({15: P(81, 4.0)}, "pouring"),                                 # 4 mm/h
    ({15: P(81, 3.9)}, "rainy"),
    ({15: P(84, 20.0)}, "snowy"),                                  # sníh není pouring
])
def test_day_pouring(changes, expected):
    assert day_condition(_day(changes)) == expected


# ---- ikona dne: mlha a obloha ----

@pytest.mark.parametrize("hours,fog_hours,expected", [
    (range(24), [h for h in range(24) if h != 13], "fog"),   # v poledne oblačno
    (range(24), range(0, 11), "cloudy"),                     # ranní mlha
    (range(24), [*range(8), *range(19, 24)], "cloudy"),      # mlha jen mimo den
    (range(8, 18), range(8, 14), "fog"),                     # 6 z 10
    (range(8, 18), range(8, 13), "cloudy"),                  # přesně polovina
])
def test_day_fog(hours, fog_hours, expected):
    changes = _same(fog_hours, 90, 0.0)
    assert day_condition(_day(changes, hours=hours, base=P(60))) == expected


def test_day_sky_from_hour_nearest_13():
    changes = {12: P(80), 13: P(40), 14: P(80)}
    assert day_condition(_day(changes)) == "partlycloudy"


@pytest.mark.parametrize("icon,expected", [
    (110, "sunny"),
    (120, "partlycloudy"),
    (140, "partlycloudy"),
    (160, "cloudy"),
    (170, "cloudy"),
])
def test_day_night_codes_give_day_variant(icon, expected):
    """Večer zbývají jen noční kódy — měsíc se v denní předpovědi neukáže."""
    assert day_condition(_day(hours=range(21, 24), base=P(icon))) == expected


# ---- ikona dne: chybějící údaje ----

@pytest.mark.parametrize("changes,base,expected", [
    ({}, P(None, 0.0), None),
    ({}, P(None, None, None), None),
    ({13: P(None), 14: P(60)}, P(10), "sunny"),       # 12:00 je nejblíž ze známých
    ({9: P(60)}, P(None), "cloudy"),                  # jediný známý bod
    ({9: P(61, None, None)}, P(40, None, None), "partlycloudy"),
])
def test_day_missing_data(changes, base, expected):
    assert day_condition(_day(changes, base=base)) == expected


# ---- zbývající hodiny a poledne ----

def _hours_of(items) -> list[int]:
    return [t.hour for t, _ in items]


@pytest.mark.parametrize("now,expected", [
    (_at(0), list(range(24))),
    (_at(18, 30), list(range(18, 24))),    # běžící hodina zůstává
    (_at(18), list(range(18, 24))),        # 17:00 právě skončila
    (_at(23, 59), [23]),
    (_at(23) + timedelta(days=2), [23]),   # všechno prošlé -> poslední
])
def test_remaining_hours(now, expected):
    assert _hours_of(remaining_hours(_day(), now)) == expected


@pytest.mark.parametrize("tz", [
    timezone.utc, ZoneInfo("America/New_York"), ZoneInfo("Asia/Kolkata"),
])
def test_remaining_hours_across_timezones(tz):
    """Rozhoduje okamžik, ne číslo hodiny."""
    now = _at(18, 30).astimezone(tz)
    assert _hours_of(remaining_hours(_day(), now)) == list(range(18, 24))


@pytest.mark.parametrize("hours,expected", [
    (range(24), 13),
    (range(0, 9), 8),
    (range(18, 24), 18),
])
def test_midday(hours, expected):
    items = [(_at(h), P(precipitation=float(h))) for h in hours]
    assert midday(items).precipitation == expected
