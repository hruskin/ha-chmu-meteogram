"""Testy dekódování ČHMÚ ikonového kódu na HA condition.

Číselník: desítky = obloha, jednotky = jev (6 a 9 = bouřka), +100 = noc.
"""
import pytest

from chmu_meteogram import icons

# oficiální sada ikon ČHMÚ (kódy, které web ČHMÚ skutečně kreslí)
OFICIALNI_SADA = [
    10, 20, 40, 41, 43, 45, 46,
    *range(60, 67), 69,
    *range(70, 77), 79,
    *range(80, 87), 89,
    *range(90, 95),
    110, 120, 140, 141, 143, 145, 146,
    *range(160, 167), 169,
    *range(170, 177), 179,
]


@pytest.mark.parametrize(
    "icon,prec,snow,expected",
    [
        # potvrzeno na živých datech (Brno) — viz README
        (110, 0, 0, "clear-night"),   # jasná noc
        (10, 0, 0, "sunny"),          # jasno den
        (20, 0, 0, "partlycloudy"),   # skoro jasno
        (40, 0, 0, "partlycloudy"),   # polojasno
        (60, 0, 0, "cloudy"),         # oblačno
        (70, 0, 0, "cloudy"),         # skoro zataženo
        (80, 0, 0, "cloudy"),         # zataženo
        (120, 0, 0, "partlycloudy"),  # noční skoro jasno
        (140, 0, 0, "partlycloudy"),  # noční polojasno
        (160, 0, 0, "cloudy"),        # noční oblačno
        (170, 0, 0, "cloudy"),        # noční skoro zataženo
        # déšť (jednotka 1) — sníh na výsledek nemá vliv
        (91, 0, 0, "rainy"),
        (41, 0.5, 0, "rainy"),        # polojasno + déšť
        (171, 0.2, 0, "rainy"),       # noční skoro zataženo + slabý déšť
        (81, 1.0, 0.1, "rainy"),      # jednotka 1 je vždy déšť
        (81, 2.6, 0, "pouring"),      # zataženo + vydatný déšť
        (81, 2.6, 0.5, "pouring"),    # vydatný i když je sníh
        # břečka a sníh — jednotky 2–5 bez ohledu na množství sněhu
        (92, 0, 0, "snowy-rainy"),
        (93, 0.5, 0, "snowy-rainy"),
        (82, 1.0, 0.1, "snowy-rainy"),
        (94, 0, 0, "snowy"),
        (84, 0, 0, "snowy"),
        (85, 3.0, 0, "snowy"),
    ],
)
def test_condition(icon, prec, snow, expected):
    assert icons.condition(icon, prec, snow) == expected


# bouřka: jednotka 6 (s deštěm) a 9 (s kroupami), i při nulových srážkách
@pytest.mark.parametrize(
    "icon", [46, 66, 76, 86, 146, 166, 176, 69, 79, 89, 169, 179]
)
def test_bourka_bez_srazek(icon):
    assert icons.condition(icon, 0, 0) == "lightning-rainy"


# kódy 90 a 190 jsou mlha, ne bouřka, i bez údaje o srážkách
@pytest.mark.parametrize("icon", [90, 190])
def test_mlha_neni_bourka(icon):
    assert icons.condition(icon, None, None) == "fog"


@pytest.mark.parametrize(
    "icon,expected",
    [(91, "rainy"), (92, "snowy-rainy"), (93, "snowy-rainy"), (94, "snowy")],
)
def test_kody_90_az_94_bez_srazek(icon, expected):
    assert icons.condition(icon, None, None) == expected


# neznámé jednotky 7 a 8 — rozhodují množství srážek a sněhu
@pytest.mark.parametrize(
    "icon,prec,snow,expected",
    [
        (87, 1.0, 0.1, "snowy-rainy"),  # prec > 2*snow
        (87, 0.1, 0.1, "snowy"),        # sníh, srážek navíc málo
        (88, 0.1, 0.1, "snowy"),        # prec = 2*snow, ne větší
        (87, 3.0, 0, "pouring"),
        (87, 0.5, 0, "rainy"),
        (88, 0.1, 0.02, "rainy"),       # sníh na hranici, ještě ne sníh
    ],
)
def test_neznama_jednotka(icon, prec, snow, expected):
    assert icons.condition(icon, prec, snow) == expected


def test_condition_none():
    assert icons.condition(None) is None


def test_pouring_threshold():
    assert icons.condition(81, 1.9, 0) == "rainy"
    assert icons.condition(81, 2.0, 0) == "pouring"


# regresní test: bouřku smí značit jen jednotka 6 nebo 9
@pytest.mark.parametrize("icon", OFICIALNI_SADA)
def test_bourka_jen_pro_jednotky_6_a_9(icon):
    cond = icons.condition(icon, 5.0, 1.0)
    if icon % 10 in (6, 9):
        assert cond == "lightning-rainy"
    else:
        assert not cond.startswith("lightning")


def test_label_czech():
    assert icons.label(110) == "Jasná noc"
    assert icons.label(90) == "Mlha"
    assert icons.label(86) == "Bouřky s deštěm"
    assert icons.label(None) is None
