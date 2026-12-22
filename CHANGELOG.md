# Changelog

Formát vychází z [Keep a Changelog](https://keepachangelog.com/cs/1.1.0/),
verzování drží [SemVer](https://semver.org/lang/cs/). Do 1.0.0 se zásadní
(breaking) změny značí zvýšením podverze (0.X.0).

## 0.13.4 — 2026-12-22

### Opraveno

- **Denní předpověď už nezamlčí déšť ani bouřku.** Ikona dne se brala jen
  z hodiny kolem 13:00, takže den s bouřkou v 17:00 vyšel jako slunečný. Nově
  rozhoduje celý den: bouřka, pak převažující srážky, pak mlha, pak obloha.
- **Dnešek ukazuje, co ještě přijde.** Ikona a úhrn srážek platí pro zbývající
  hodiny, teploty a vítr zůstávají za celý den. Večer se už neukáže měsíc
  a po půlnoci nezůstává v předpovědi včerejšek.
- **Slovní popisy ve výhledu.** „Sněhové přeháňky“ ve složeném popisu a
  „mrznoucí déšť“ vycházely jako déšť, „polojasno až oblačno“ jako slunečno.

## 0.13.3 — 2026-12-22

### Opraveno

- **Mlha se už nehlásí jako bouřka.** Kódy ikon 90–94 znamenají u ČHMÚ mlhu,
  integrace je vykládala jako bouřky. Nově dávají `fog`, případně druh srážek.
- **Skutečné bouřky se ukážou.** ČHMÚ je značí poslední číslicí kódu (6, s
  kroupami 9), integrace z nich dělala déšť. Nově dávají `lightning-rainy`. Denní
  předpověď dál bere počasí z hodiny kolem 13:00, večerní bouřku nebo ranní
  mlhu tedy ukáže jen hodinová.
- Déšť, sníh a smíšené srážky se berou přímo z kódu ČHMÚ místo odhadu
  z množství sněhu. Mrznoucí déšť se hlásí jako `snowy-rainy`, vlastní stav
  pro něj Home Assistant nemá.

Stav `lightning` (bouřka bez deště) už meteogram nevrací. Automatizace na
bouřku mají sledovat `lightning-rainy`.

## 0.13.2 — 2026-10-26

### Opraveno

- Hranice ORP (`data/orp_boundaries.json`) se načítají při setupu mimo
  event loop. Při startu HA tak už nebude v logu varování
  „Detected blocking call to read_text … inside the event loop“.

## 0.13.1 — 2026-09-22

### Změněno

- Výběr zdroje lokality (Home / POI) v nastavení je nově dvojjazyčný (cs/en)
  přes překlady, místo natvrdo české volby. Zbytek UI a stavy entit už
  dvojjazyčné byly. Texty výstrah zůstávají česky — ČHMÚ je jen v češtině dává.

## 0.13.0 — 2026-09-22

### Zásadní změny (breaking)

- **Radarové entity sloučeny do jedné.** Místo pěti entit
  (`binary_sensor.*_raining`, `binary_sensor.*_rain_expected`,
  `sensor.*_rain_starts_in`, `sensor.*_rain_ends_in`,
  `sensor.*_radar_intensity`) je nově **jeden** `sensor.*_dest`
  (`translation_key: rain`, `device_class: enum`) se stavem
  `dry` / `rain_expected` / `raining`. Vše ostatní (intenzita mm/h, dbz,
  pokrytí, trend, minuty do začátku i konce deště, radarová předpověď
  +10…+60 min, prahy, čas snímku) je v atributech té jedné entity.

### Migrace

- Starých pět entit se přestane vytvářet a v registru zůstanou jako
  nedostupné — smažte je v Nastavení → Zařízení a služby → ČHMÚ.
- Automatizace a karty přepište na `sensor.<místo>_dest`:
  - prší: `is_state('sensor.<místo>_dest', 'raining')`
  - bude pršet: `is_state('sensor.<místo>_dest', 'rain_expected')`
  - intenzita: `state_attr('sensor.<místo>_dest', 'intensity_mm_h')`
  - minuty do deště: `state_attr('sensor.<místo>_dest', 'starts_in_minutes')`
  - minuty do konce: `state_attr('sensor.<místo>_dest', 'ends_in_minutes')`

### Změněno

- Stav dešťové entity je vícejazyčný (cs/en) přes překlady; klíče stavu jsou
  strojové, bez diakritiky (`dry` / `rain_expected` / `raining`), takže
  automatizace se píšou na klíč, ne na zobrazený text.

## Starší verze

Zásadní změna byla i v 0.12.0 (desetidenní výhled a rozdělené weather entity).
Kompletní historii verzí najdete v [GitHub Releases](https://github.com/hruskin/ha-chmu-meteogram/releases).
