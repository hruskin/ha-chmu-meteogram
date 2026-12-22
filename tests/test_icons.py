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


@pytest.mark.parametrize("icon,expected", [
    (43, "snowy-rainy"), (45, "snowy"),
    (61, "rainy"), (62, "snowy-rainy"), (63, "snowy-rainy"),
    (64, "snowy"), (65, "snowy"),
    (71, "rainy"), (72, "snowy-rainy"), (73, "snowy-rainy"),
    (74, "snowy"), (75, "snowy"),
    (83, "snowy-rainy"),
    (141, "rainy"), (143, "snowy-rainy"), (145, "snowy"),
    (161, "rainy"), (162, "snowy-rainy"), (163, "snowy-rainy"),
    (164, "snowy"), (165, "snowy"),
    (172, "snowy-rainy"), (173, "snowy-rainy"), (174, "snowy"), (175, "snowy"),
])
def test_kody_se_srazkami(icon, expected):
    assert icons.condition(icon, 0.5, 0) == expected


# ---- pomocné funkce pro ikonu dne ----

@pytest.mark.parametrize("icon,thunder,freezing,fog", [
    (None, False, False, False),
    (10, False, False, False),
    (46, True, False, False),
    (179, True, False, False),
    (62, False, True, False),
    (172, False, True, False),
    (63, False, False, False),
    (90, False, False, True),
    (190, False, False, True),
    (92, False, True, True),
])
def test_druh_jevu(icon, thunder, freezing, fog):
    assert icons.is_thunder(icon) is thunder
    assert icons.is_freezing(icon) is freezing
    assert icons.is_fog(icon) is fog


@pytest.mark.parametrize("icon,prec,snow,expected", [
    (61, 1.0, 0.5, "rain"),     # kód má přednost před množstvím
    (162, 1.0, 0, "sleet"),
    (43, 1.0, 0, "sleet"),
    (74, 1.0, 0, "snow"),
    (185, 1.0, 0, "snow"),
    (None, 1.0, 0, "rain"),     # bez kódu rozhodne množství
    (None, 0.1, 0.1, "snow"),
    (80, 1.0, 0.1, "sleet"),
])
def test_precip_kind(icon, prec, snow, expected):
    assert icons.precip_kind(icon, prec, snow) == expected


@pytest.mark.parametrize("icon,expected", [
    (None, None),
    (10, "sunny"), (110, "sunny"),
    (20, "partlycloudy"), (141, "partlycloudy"),
    (66, "cloudy"), (184, "cloudy"), (175, "cloudy"),
    (92, "fog"), (190, "fog"),
])
def test_day_sky(icon, expected):
    assert icons.day_sky(icon) == expected
