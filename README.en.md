# Rayflect

Rayflect compares low-tech design choices on a building, hour by hour, for architects and engineering firms at sketch
and early design stage: it prepares the building, then hands the calculation to EnergyPlus.

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24728036.svg)](https://doi.org/10.5281/zenodo.24728036)
[![Licence AGPL-3.0](https://img.shields.io/badge/licence-AGPL--3.0-blue.svg)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/kelveen-hq/rayflect?label=release)](https://github.com/kelveen-hq/rayflect/releases/latest)

*[Version française](README.md)* · **Language.** The code, the commands and most of the documentation are in French. This page, the contribution guide,
the security policy and the issue templates are also in English; both languages are welcome.

![The same building, 3 scenarios, 3 weather years: discomfort degree-hours](exemples/demonstration/demonstration.svg)

An office building placed in Bordeaux for the exercise (the model is that of a building in Aachen), played as it is,
with adjustable external blinds, then with the windows open day and night; under the typical year, then under the year
2022 measured by Météo-France, at the airport and in town. Opening the windows does better than the blinds under all 3,
and neither is enough on its own in 2022. The study replays in 4 commands:
[exemples/demonstration](exemples/demonstration/LISEZMOI.md) (in French, as are the labels of the figure).

## Try it

The commands fit in a few lines; the guide counts 20 minutes from a blank machine, mostly downloads. You need Python
3.11 or later, Git and [EnergyPlus 25.2](https://github.com/NREL/EnergyPlus/releases/tag/v25.2.0), not the latest. In
a terminal, from the folder where the code will live:

```bash
git clone https://github.com/kelveen-hq/rayflect.git rayflect
cd rayflect
python -m venv .venv
```

On Windows, then on Linux and macOS:

```bash
.venv\Scripts\python -m pip install -e ".[essais,energyplus,maquette]"
.venv/bin/python -m pip install -e ".[essais,energyplus,maquette]"
```

Then `rayflect cache`: if a line is printed, Rayflect is installed (on Windows the command is
`.venv\Scripts\rayflect`; elsewhere, `.venv/bin/rayflect`). The first study, a 2-storey office building in Bordeaux
described by its figures and 4 ways of keeping it cool, is written out in full in the
[installation guide](docs/INSTALLATION.en.md#4-a-first-study-without-a-model). Once its `essai.toml` file
is created:

```bash
rayflect etude essai.toml
```

With an IFC model: `rayflect releve building.ifc` says what was read and what is missing, then
`rayflect modele my_study.toml` writes a study file to fill in.

## What you can compare

- **Solar shading:** overhangs, fins, fixed, seasonal or controlled louvres, adjustable external blinds operated by
  occupants, balconies, fabric awnings; and the shutters and blinds the building already has.
- **Vegetation:** trees, pergolas, climbers, green walls, with a planting year by year.
- **Envelope:** glazing, walls, thermal bridges of the French 3CL-DPE 2021 method, cool roof, Trombe wall, attached greenhouse, green roof.
- **Air:** openable windows, mechanical and night ventilation, unglazed solar air collector on a facade.
- **Energy:** hourly photovoltaics, heating and cooling systems, geothermal boreholes.
- **What you read:** discomfort degree-hours, heating and cooling needs, where heat comes from and where it goes,
  daylight and glare, carbon of the materials added, payback on the costs the study gives.
- **Under which climate:** the typical year, a real year, the hottest summer since 2000, the climate of the 2040s.
  `rayflect proposer` starts from the goals and looks for the measures that meet them.

The detail, the modules and the verifications: [docs/CONTENTS.en.md](docs/CONTENTS.en.md).
Which input is enough for which question (figures, footprint and height, model):
[docs/NIVEAU_DE_DETAIL.md](docs/NIVEAU_DE_DETAIL.md) (in French).
## A real report

Excerpt from [exemples/ponts_thermiques](exemples/ponts_thermiques/LISEZMOI.md) (in French): 16 dwellings on 4 storeys
in Bordeaux, built between 1989 and 2000, as they are then with the walls insulated by 12 cm on the outside
(calculated on 19/12/2026, EnergyPlus 25.2).

| | as is | walls insulated outside |
|---|---:|---:|
| thermal bridges, W/K | 370 | 130 |
| heating need without bridges, kWh | 31,019 | 26,103 |
| heating need with bridges, kWh | 40,553 | 29,723 |
| gain of external insulation, without bridges | | 4,916 kWh (16 %) |
| gain of external insulation, with bridges | | 10,830 kWh (27 %) |

Counting the bridges doubles the gain of external insulation in this building. The report also says what is assumed,
for example the position of the windows in the wall, marked `[H]`.

## What Rayflect does not do

- **It does not certify.** It is a tool to choose, not a regulatory calculation: it gives the order of magnitude of
  the French RE2020 indicators, never a certificate.
- **Its absolute calculation departs from measured consumption.** On the gas use of 30 buildings in Gironde and
  30 in Loire-Atlantique, the median of the calculated / measured ratio is 0.53 and 0.90; 27 % and 30 % of the buildings
  meet the criterion set before the calculation, against a target of 50 % (replayed on 24/12/2026): [verification/consommations_mesurees](verification/consommations_mesurees/LISEZMOI.md) (in French).
  Read absolute figures as an order of magnitude, and compare scenarios with each other.
- **Its default real years underestimate summer heat.** Open-Meteo years give 0.56 to 0.98 times the degree-hours
  above 26 °C of the nearby Météo-France station (8 cities, 2020 to 2024), mostly in the afternoon; in Strasbourg in
  2022, summer discomfort comes out 38 % higher under the station, with the same ranking of scenarios. For summer
  comfort, the `station` source is advised when a station is within 25 km. The urban heat island, about +1 °C on summer
  nights in city centres, is not corrected by default:
  [verification/chaleur_d_ete_des_sources](verification/chaleur_d_ete_des_sources/LISEZMOI.md),
  [verification/ilot_de_chaleur](verification/ilot_de_chaleur/LISEZMOI.md) (in French).
- **It assumes no cost.** Without a cost entered in the study, no payback in euros comes out. Reference costs
  published by ADEME, CSTB and Plante & Cité (insulation, windows, ventilation, heat pumps, photovoltaics, vegetation, cool
  roof; prices not updated)
  are available on request, measure by measure, and then give the payback as a range; never silently, and none for
  solar shading, for lack of a public source: [exemples/couts_de_reference](exemples/couts_de_reference/LISEZMOI.md) (in French).
- **It has known gaps:** no point-by-point daylight, no curtain walls or roof windows in models; the list:
  [docs/CONTENTS.en.md](docs/CONTENTS.en.md#not-there-yet), [roadmap](docs/FEUILLE_DE_ROUTE.md) (in French).
- **It has no interface:** everything runs through the `rayflect` command.

## Where the values come from

Every value in a study carries its mark: `[S]` read in a cited source, `[D]` derived from a value read, `[H]`
assumption to be replaced. A value without a mark is refused, and what is missing is asked for instead of guessed. A
heavy assumption taken by default states its weight in the report. This is Rayflect's argument: you can see what holds
the result up, and challenge it.

Rayflect redistributes no data: it requests them from public services (PVGIS, IGN and BD TOPO, RNB, BDNB, Eurostat,
Open-Meteo, Météo-France, NASA POWER, ADEME's Base Empreinte), checks them and keeps them in a cache outside the
repository. Open-Meteo data, used by default for real years, and always for the hottest summer and the 2040s climate,
are free for non-commercial use only; a real year can also come from the nearest Météo-France station and NASA POWER,
with no account (`source_de_l_annee_reelle = "station"`), and then takes by default the temperature of the nearest station,
often the city-centre one (`temperature_a_la_station_la_plus_proche = false` removes it). The full table, the licences and the
calendar choices are in [docs/DATA.en.md](docs/DATA.en.md).

## Taking part

- **A question, an idea, a study to share:** the [Discussions](https://github.com/kelveen-hq/rayflect/discussions).
- **An error, a crash:** an [issue](https://github.com/kelveen-hq/rayflect/issues/new/choose), with the study file.
- **A first step:** the [good first issue](https://github.com/kelveen-hq/rayflect/labels/good%20first%20issue) tickets
  (source a value, translate a guide); what comes next is in the [roadmap](docs/FEUILLE_DE_ROUTE.md).
- **A contribution:** read [CONTRIBUTING.md](CONTRIBUTING.md), then open a pull request.
- A security flaw: [SECURITY.md](SECURITY.md). Everyone follows the [code of conduct](CODE_OF_CONDUCT.md).
- **Releases:** the [changelog](CHANGELOG.md) (in French). What Rayflect needs most: architects and engineering firms
  to test it on real projects.

## Citing and licence

To cite Rayflect: [CITATION.cff](CITATION.cff), or the DOI
[10.5281/zenodo.24728036](https://doi.org/10.5281/zenodo.24728036), which points to every archived version.

Copyright (C) 2025-2026 Paul Trément. Free software under the GNU Affero General Public License, version 3 or later
(AGPL-3.0-or-later), with no warranty: [LICENSE](LICENSE). This choice follows from Honeybee, under AGPL-3.0, on which
Rayflect relies: modifications are redistributed under the same licence, including when offered as an online service.

This software is developed by Kelveen, in Bordeaux: [kelveen.com](https://kelveen.com).
