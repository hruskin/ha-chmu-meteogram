"""Překlad ČHMÚ ikonového kódu na Home Assistant weather condition.

Číselník ČHMÚ podle oficiální sady ikon, kterou web ČHMÚ kreslí meteogram
(https://www.chmi.cz/o/chmu-theme/images/icon/<kód>.svg):
  desítky  = obloha: 1 jasno, 2 skoro jasno, 4 polojasno,
             6 oblačno, 7 skoro zataženo, 8 zataženo, 9 mlha
  jednotky = jev: 0 nic, 1 déšť, 2 mrznoucí déšť, 3 déšť se sněhem,
             4 sněžení, 5 sněhové přeháňky, 6 bouřka, 9 bouřka s kroupami
  +100     = noční varianta (mlha a zataženo ji nemají)

HA condition slugs viz https://www.home-assistant.io/integrations/weather/
"""
from __future__ import annotations

# práh mm/h, nad kterým je z „rainy" „pouring"
_POURING_MM = 2.0
# minimální množství sněhu, aby se srážka počítala jako sníh / břečka
_SNOW_MIN = 0.02


# jednotky kódu, které znamenají bouřku (9 = s kroupami; HA takovou kombinaci nemá)
_THUNDER = {6, 9}
# jednotky kódu → druh srážek; mrznoucí déšť HA nezná, nejblíž je snowy-rainy
_PRECIP_KINDS = {1: "rain", 2: "sleet", 3: "sleet", 4: "snow", 5: "snow"}


def _precip_kind(units: int, prec: float, snow: float) -> str:
    """rain | snow | sleet podle kódu; u neznámého kódu podle množství."""
    if units in _PRECIP_KINDS:
        return _PRECIP_KINDS[units]
    if snow > _SNOW_MIN and prec > snow * 2:
        return "sleet"
    if snow > _SNOW_MIN:
        return "snow"
    return "rain"


def is_thunder(icon: int | None) -> bool:
    return icon is not None and icon % 10 in _THUNDER


def is_freezing(icon: int | None) -> bool:
    """Mrznoucí déšť nebo mrholení."""
    return icon is not None and icon % 10 == 2


def is_fog(icon: int | None) -> bool:
    return icon is not None and icon % 100 // 10 == 9


def precip_kind(icon: int | None, prec: float, snow: float) -> str:
    """rain | snow | sleet; bez kódu srážek se druh odhadne z množství."""
    return _precip_kind((icon or 0) % 10, prec, snow)


def day_sky(icon: int | None) -> str | None:
    """Jen obloha — bez srážek a vždy v denní variantě."""
    return None if icon is None else condition(icon % 100 // 10 * 10)


def condition(icon: int | None, prec: float | None = None, snow: float | None = None) -> str | None:
    """Vrátí HA weather condition, nebo None když ikona chybí."""
    if icon is None:
        return None
    prec = prec or 0.0
    snow = snow or 0.0

    night = icon >= 100
    base = icon % 100
    tens = base // 10
    units = base % 10

    # bouřka má přednost před vším ostatním
    if units in _THUNDER:
        return "lightning-rainy"

    # srážky mají přednost před oblohou, i před mlhou
    if units:
        kind = _precip_kind(units, prec, snow)
        if kind == "snow":
            return "snowy"
        if kind == "sleet":
            return "snowy-rainy"
        return "pouring" if prec >= _POURING_MM else "rainy"

    # beze srážek — jen obloha
    if tens == 9:
        return "fog"
    if tens <= 1:
        return "clear-night" if night else "sunny"
    if tens <= 4:
        return "partlycloudy"
    return "cloudy"


# Český popisek pro atributy / karty
_LABELS = {
    "sunny": "Jasno",
    "clear-night": "Jasná noc",
    "partlycloudy": "Polojasno",
    "cloudy": "Oblačno",
    "rainy": "Déšť",
    "pouring": "Vydatný déšť",
    "snowy": "Sněžení",
    "snowy-rainy": "Smíšené srážky",
    "lightning-rainy": "Bouřky s deštěm",
    "fog": "Mlha",
}


def label(icon: int | None, prec: float | None = None, snow: float | None = None) -> str | None:
    cond = condition(icon, prec, snow)
    return _LABELS.get(cond) if cond else None
