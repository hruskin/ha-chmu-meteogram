"""Pravidla pro sestavení denní předpovědi.

Meteogram je řada 73 hodin od svého vydání, takže krajní dny jsou neúplné:

* **první** je oříznutý zepředu — začíná hodinou vydání
* **poslední** je oříznutý zezadu — začíná o půlnoci a končí předčasně

Model se vydává čtyřikrát denně, takže poslední den vyjde na 3, 9, 15 nebo
21 hodin. Denní maximum nastává odpoledne, obvykle mezi 14. a 16. hodinou,
takže i patnáctihodinový den (do 14:00) by ho podcenil. Bereme proto jen dny
prakticky celé.

Rozhodnutí drží stranou od Home Assistantu, aby šlo testovat samostatně.
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from . import icons

# Kolik hodin musí den mít, aby se z něj daly počítat denní extrémy.
# Odpovídá poslednímu dni při vydání ve 20:00 (00:00–20:00).
MIN_MODEL_HOURS = 21


def use_model_day(index: int, hours: set[int]) -> bool:
    """Má se pro tento den použít meteogram, nebo ho přenechat výhledu?

    První den bereme i osekaný — ukazuje, co ze dne ještě zbývá, a to je
    užitečnější než celodenní hodnota odjinud.
    """
    return index == 0 or len(hours) >= MIN_MODEL_HOURS


# Prahy pro ikonu dne v mm. Jsou to naše odhady, ne pravidla ČHMÚ: sníh
# a mrznoucí srážky vadí i v množství, které by se u deště přehlédlo.
_THUNDER_MM = 0.5
_THUNDER_HOURS = 2
_FREEZING_MM = 0.2
_SNOW_MM = 0.3
_RAIN_MM = 1.0
# když ze dne zbývá jen pár hodin, 1 mm by skryl i vytrvalý déšť
_SHORT_DAY_HOURS = 6
_RAIN_SHORT_MM = 0.3
_POURING_DAY_MM = 15.0
_POURING_HOUR_MM = 4.0
# podíl deště i sněhu, od kterého jde o smíšené srážky
_MIXED_SHARE = 0.25


class _Point(Protocol):
    icon: int | None
    precipitation: float | None
    snow: float | None


def remaining_hours(
    items: Sequence[tuple[datetime, _Point]], now: datetime
) -> list[tuple[datetime, _Point]]:
    """Hodiny, které ještě neskončily; u úplně prošlého dne ta poslední."""
    # přes timestamp, aby seděla i zdvojená hodina při přechodu na zimní čas
    end = now.timestamp() - 3600
    left = [it for it in items if it[0].timestamp() > end]
    return left or list(items[-1:])


def midday(items: Sequence[tuple[datetime, _Point]]) -> _Point:
    """Bod nejblíž 13:00."""
    return min(items, key=lambda it: abs(it[0].hour - 13))[1]


def day_condition(items: Sequence[tuple[datetime, _Point]]) -> str | None:
    """Jeden stav pro celý den: bouřka, pak srážky, pak mlha, pak obloha.

    Rozhodovat jen podle poledne nestačí — odpolední bouřka by zmizela.
    """
    points = [p for _, p in items]

    thunder = [p for p in points if icons.is_thunder(p.icon)]
    if (
        len(thunder) >= _THUNDER_HOURS
        or sum(p.precipitation or 0.0 for p in thunder) >= _THUNDER_MM
    ):
        return "lightning-rainy"

    amounts = {"rain": 0.0, "snow": 0.0, "sleet": 0.0}
    freezing = heaviest = 0.0
    for p in points:
        prec = p.precipitation or 0.0
        kind = icons.precip_kind(p.icon, prec, p.snow or 0.0)
        amounts[kind] += prec
        if icons.is_freezing(p.icon):
            freezing += prec
        if kind == "rain":
            heaviest = max(heaviest, prec)
    # součty desetin nesmí o práh zakopnout kvůli zaokrouhlení
    freezing = round(freezing, 3)
    amounts = {kind: round(mm, 3) for kind, mm in amounts.items()}
    total = round(sum(amounts.values()), 3)

    if freezing >= _FREEZING_MM:
        return "snowy-rainy"
    rain_limit = _RAIN_SHORT_MM if len(items) <= _SHORT_DAY_HOURS else _RAIN_MM
    frozen = round(amounts["snow"] + amounts["sleet"], 3)
    if frozen >= _SNOW_MM or total >= rain_limit:
        if min(amounts["rain"], frozen) >= total * _MIXED_SHARE:
            return "snowy-rainy"
        if frozen > amounts["rain"]:
            return "snowy" if amounts["snow"] >= amounts["sleet"] else "snowy-rainy"
        if amounts["rain"] >= _POURING_DAY_MM or heaviest >= _POURING_HOUR_MM:
            return "pouring"
        return "rainy"

    known = [it for it in items if it[1].icon is not None]
    if not known:
        return None
    daytime = [p for t, p in known if 8 <= t.hour <= 18]
    if len(items) <= _SHORT_DAY_HOURS or not daytime:
        daytime = [p for _, p in known]
    if sum(icons.is_fog(p.icon) for p in daytime) * 2 > len(daytime):
        return "fog"
    # krátká mlha kolem poledne nesmí přebít jinak jasný den
    clear = [it for it in known if not icons.is_fog(it[1].icon)]
    return icons.day_sky(midday(clear or known).icon)
