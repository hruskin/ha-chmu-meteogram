"""Hraniční případy denní ikony nalezené při oponentuře."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from chmu_meteogram.daily import day_condition, remaining_hours

TZ = ZoneInfo("Europe/Prague")


def _day(special, default=10, start=0):
    """Den po hodinách; special = {hodina: (ikona, mm)}."""
    out = []
    for hour in range(start, 24):
        icon, prec = special.get(hour, (default, 0.0))
        out.append((
            datetime(2026, 12, 22, hour, tzinfo=TZ),
            SimpleNamespace(icon=icon, precipitation=prec, snow=0.0),
        ))
    return out


def test_single_foggy_noon_does_not_win():
    assert day_condition(_day({13: (90, 0.0)})) == "sunny"


@pytest.mark.parametrize("start", [18, 19])
def test_single_foggy_evening_hour_does_not_win(start):
    assert day_condition(_day({start: (90, 0.0)}, default=110, start=start)) == "sunny"


@pytest.mark.parametrize("special,expected", [
    ({9: (81, 0.4), 10: (83, 0.3)}, "snowy-rainy"),
    ({9: (81, 0.3), 10: (83, 0.3)}, "snowy-rainy"),
    ({9: (81, 1.0), 10: (83, 0.7), 11: (84, 0.5)}, "snowy-rainy"),
    ({9: (81, 2.0), 10: (83, 1.9)}, "snowy-rainy"),
    ({9: (81, 5.0), 10: (83, 0.4)}, "pouring"),
    ({9: (81, 3.0), 10: (83, 0.4)}, "rainy"),
    ({9: (84, 3.0), 10: (83, 0.4)}, "snowy"),
    ({9: (83, 3.0), 10: (84, 0.4)}, "snowy-rainy"),
])
def test_sleet_counts_as_frozen(special, expected):
    assert day_condition(_day(special)) == expected


def test_remaining_hours_in_repeated_autumn_hour():
    """25. 10. 2026 se hodina 2:00 opakuje; první z nich už skončila."""
    base = datetime(2026, 10, 25, 0, tzinfo=timezone.utc)
    items = [((base + timedelta(hours=i)).astimezone(TZ), i) for i in range(3)]
    now = (base + timedelta(hours=1, minutes=30)).astimezone(TZ)
    assert [i for _, i in remaining_hours(items, now)] == [1, 2]
