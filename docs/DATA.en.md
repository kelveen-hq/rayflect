# Where the data come from

What Rayflect requests from public services, and the calendar and climate choices that follow. Every value in a study carries its mark: `[S]` read in a cited source, `[D]` derived from a value read, `[H]` assumption to be replaced. The summary is in the [README](../README.en.md#where-the-values-come-from).

Rayflect redistributes no data. It requests them from public services, checks them, and keeps them in a cache
outside the repository (`rayflect cache` says where).

| Data | Service | Module |
|---|---|---|
| Typical-year weather, hour by hour, anywhere in Europe, read in universal time and written in local standard time | [PVGIS](https://re.jrc.ec.europa.eu/pvg_tools/en/) 5.3 of the European Commission, through its API | `io/meteo` |
| Location of an address, municipality, altitude | [IGN](https://geoservices.ign.fr) geocoder and altimetry, France | `lieu` |
| Neighbouring buildings and their height | IGN's BD TOPO, France | `environnement` |
| The building at an address: footprint, height, storeys, use, date, party walls | IGN geocoder (BAN), [RNB](https://rnb.beta.gouv.fr), IGN's BD TOPO, CSTB's [BDNB](https://bdnb.io) open API, France | `io/depuis_adresse` |
| Electricity and gas prices | [Eurostat](https://ec.europa.eu/eurostat) | `energie` |
| Reference costs of a few measures, only when the study asks for them: quotations, not a database | 2 ADEME studies, read on 12/12/2026 (below) | `couts_de_reference` |
| Carbon of materials | ADEME's [Base Empreinte](https://base-empreinte.ademe.fr), and ICE V3 cited by the IStructE; insulation, per m² and per unit of thermal resistance, from the ministry's default environmental data (INIES); to be replaced by an EPD from the [INIES](https://www.base-inies.fr) database | `carbone` |
| A real year, hour by hour, since 1950 | ERA5-Land and ERA5 reanalyses from [Copernicus](https://climate.copernicus.eu), through the [Open-Meteo](https://open-meteo.com) archive API | `io/climats` |
| The climate of 2040 to 2049 | 7 CMIP6 HighResMIP models, through the [Open-Meteo](https://open-meteo.com) climate API | `io/climats` |
| A measured real year, hour by hour (`source_de_l_annee_reelle = "station"`) | [Météo-France](https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires/) basic hourly climatological data at the nearest station, completed by the [NASA POWER](https://power.larc.nasa.gov) hourly API (direct / diffuse split, sky radiation, cloud cover) | `io/annee_mesuree` |
| A typical year of 12 measured months, 2010-2024 (`climat = "type_mesuree"`) | The same Météo-France and NASA POWER data, months chosen by the Finkelstein-Schafer statistic (EN ISO 15927-4) | `io/annee_type_mesuree` |

**Reference costs are quotations, not a redistributed database.** Rayflect assumes no cost; a study may ask for
some, measure by measure, in `[scenario.cout] prix_de_reference = { measure = quantity }`, the quantity being the
study's own (m² of insulation laid, windows, installations, kWp). The studies they come from (ADEME studies and a 2021 ADEME brochure, a 2024 CSTB report, a 2013 Plante & Cité extract)
are not under an open licence: only a few values are taken, as short quotations (French intellectual property code, art. L122-5), each
with its title, publisher, year, table and page; no table is copied whole. They are listed in
[DONNEES.md](DONNEES.md) (in French): insulation, windows, ventilation, air-to-water heat pump (2018 prices, excluding
VAT, houses), rooftop and residential photovoltaics and a ground-source heat pump (2022 prices). The payback then
comes out as a range (lower quartile, median, upper quartile). Prices are not updated to another year: none of the
studies gives a coefficient, and Rayflect assumes none. A reference measured on dwellings, asked for another use, is accepted
and said to be borrowed [H]. Since the search of 16/12/2026, 6 single-value prices (never quartiles) can also be asked for: a green wall
(Plante & Cité, excl. VAT; its maintenance is read, not added), an extensive green roof and a planted tree (ADEME 2021,
public urban space, year and taxes not stated by the source), and the cool roof in 3 grades (CSTB 2024, excl. VAT:
supplier prices quoted by a public report, with 5, 8 and 20-year lifetimes). A year or taxes the source does not state
are reported as such, never assumed. No public source was found (search redone on 16/12/2026) for solar shading
(fixed hoods, louvres, blinds, roller shutters), attached greenhouses or verandas, triple glazing or
non-residential buildings measure by measure: for them, the cost must be given (`investissement_eur`).

A given weather file (`meteo = "file.epw"`) replaces PVGIS: a nearby station, an engineering firm's file. The limits
of a typical year are written in the roadmap, branch 0.

A typical year is a draw of 12 months: moving from PVGIS 5.2 to 5.3 (SARAH3, 2005 to 2023) shifted the heating of the
guide's study by 17 % in Bordeaux (20,941 to 17,436 kWh, measured on 01/12/2026) without changing the ranking of the
scenarios. Read absolute figures under the typical year as an order of magnitude and compare scenarios with each
other; playing real years (`climat = 2022`) gives the spread.

Air-conditioned (`climatisation = true`), the building holds 26 °C at all hours, nights and weekends included: this is
the default, and the report says so. The French regulatory calculation cools only during occupancy, at 30 °C the rest
of the time (Th-BCE 2020 method, p. 24 and 25): `[usage_regle] froid_reduit_c = "re2020"` plays it, on the occupants'
hours, or `froid_reduit_c = 28.0` another setpoint. On the guide's study, the cooling need of the year falls by 33 %;
on the cool roof example, the cooling avoided by a white roof is halved
([exemples/toit_frais](../exemples/toit_frais/LISEZMOI.md)).

The climate can also be chosen, under the `[lieu]` table: `climat = 2022` (a real year), `"ete_le_plus_chaud"` (the
hottest summer since 2000), `"futur"` (the typical year morphed towards 2040-2049 by Belcher's method, 2005:
temperature, humidity, sun and wind) or `"futur_chaud"` (the hottest summer since 2000, shifted towards 2040-2049: a
real heatwave, in the climate to come). A list, `climat = ["type", "futur", "futur_chaud"]`, plays the same study under
each and compares them: it is under a hot summer and the climate to come that night ventilation, thermal mass and
shading set themselves apart. Open-Meteo data are under the CC BY 4.0 licence, **free for non-commercial use**;
commercial use requires an Open-Meteo subscription. The free API also limits volume per hour: a future climate requests
the daily data of 7 models over 25 years, which uses a large share of it. Each response is cached; if the API refuses,
wait an hour.

A real year can also come from measurements, with no account or key: `[lieu] source_de_l_annee_reelle = "station"`
takes the year of `climat = 2022` from the Météo-France station nearest the place, in its département, within 25 km
[H], that measures temperature, humidity, wind and global radiation that year. These measurements are under the Licence
Ouverte 2.0 (Etalab). The split of global radiation into direct and diffuse, rescaled to the measured global, the sky
radiation and the cloud cover come from NASA POWER, under the CC BY 4.0 licence; POWER asks to be cited (the POWER
project of NASA's Langley Research Center, funded by the NASA Earth Science Division, with the data version and the
date) [S: power.larc.nasa.gov/docs/referencing, read on 12/12/2026]. **Not verified**: POWER does not state in so many
words that commercial use is allowed, nor the opposite. The report states the station, its distance, its altitude and
the place's, the nearer stations set aside and why, and the missing hours filled (interpolated over 3 h at most,
otherwise taken from POWER); above 2 % missing hours [H], the station is set aside. The Météo-France file (12 to 60 MB
per département and period) is found through the data.gouv.fr API and cached. This key only applies to a year given by
its number: `"ete_le_plus_chaud"`, `"futur"` and `"futur_chaud"` stay on Open-Meteo, free for non-commercial use only,
and the report says so. A station sees its own surroundings, often an airport: in 2022, the outdoor degree-hours above
26 °C are 3,537 °C.h at Mérignac against 3,448 from Open-Meteo for Bordeaux, 2,250 at Entzheim against 1,102 for
Strasbourg, 5,073 at Marignane against 3,094 for Marseille, where the Marseille-Observatoire station, without
radiation, measures 3,746 [M: `verification/annee_mesuree.py`, 12/12/2026].

By default since 16/12/2026 with `source_de_l_annee_reelle = "station"` (the key
`[lieu] temperature_a_la_station_la_plus_proche = true`, refused with another source), the study takes the air temperature from the nearest Météo-France station that measures it, even
without radiation, in the same département and within 25 km; the rest (humidity, wind, pressure, radiation) still
comes from the complete station. The complete station's dew point is kept and the relative humidity recalculated (at
most 100 %); NASA POWER's sky radiation is not rescaled. A temperature station missing more than 10 % of the year's
hours [H] is set aside and the next one taken; its gaps are filled from the complete station shifted by the mean
difference at the same hour. The report states the station, its distance, its altitude, the altitude difference with
the place and its built share in the km² around it (BD TOPO, cached), and recalls that a city-centre station may stand
in a park and that the building's own heat island is not corrected. `temperature_a_la_station_la_plus_proche = false` takes the temperature from the complete
station as well. Measured in 6
cities from 2020 to 2024, the city-centre station is 0.7 to 1.2 °C warmer than the outlying one on summer nights; by
day, the difference depends on its site (park, garden, sea breeze): from +26 % to -25 % of degree-hours above 26 °C.
In Bordeaux in 2022, the temperature of Bordeaux-Paulin instead of Mérignac gives 23 to 25 % more summer discomfort, 18 %
more cooling and 8 % less heating in `exemples/volets_roulants` [M: `verification/ilot_de_chaleur/LISEZMOI.md`,
24/12/2026].

`[lieu] climat = "type_mesuree"` replaces the PVGIS typical year with a typical year made of 12 real measured months,
as an option: no existing study changes. The months are chosen at the nearest complete station (same department,
within 25 km) among its full years from 2010 to 2024 (at most 2 % missing hours per quantity [H]), with the
Finkelstein-Schafer statistic on daily temperature, humidity and radiation, ranks added, wind breaking the tie among
the best 3: the EN ISO 15927-4 method as its public summaries describe it. **The standard's text was not read**
(paid); 10 years at least, the 8 h smoothing at month joins and relative humidity as the variable are choices [H].
City-centre stations do not measure long enough to choose months themselves: the temperature comes from the nearest
station that measures it when it measured the chosen month, otherwise from the complete station shifted by the mean
difference between the 2 stations, by month and hour. The report states the stations, the full years, the chosen
months and the hours measured or shifted. Without a complete station with 10 full years [H] the study is refused:
keep `climat = "type"`. The first run downloads the department's 2 files (23 MB in Paris to 107 MB in Marseille) and
one POWER year per chosen year (1.8 MB, 12 at most), then takes 96 to 279 s with the Météo-France files already cached
[M, 17/12/2026]. The months are more recent than PVGIS's (2005 to 2023); summers are mostly recent (Bordeaux June
2018, July 2016, August 2017): the climate of the last 15 years, not of 2040, and an ordinary year, not a heat wave.
Against the mean of the measured years 2010-2024 in 6 cities (degree-hours above 26 °C, nights above 20 °C, heating
degree-days at 18 °C), the mean absolute deviation is 16 % for the measured typical year and 42 % for PVGIS; the
measured year still underestimates degree-hours in 4 cities out of 6 (7 to 18 %) and overestimates them by 66 % in
Nantes [M: `verification/annee_type_mesuree.py`, 17/12/2026; table in `docs/DONNEES.md`].
