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
| Carbon of materials | ADEME's [Base Empreinte](https://base-empreinte.ademe.fr), and ICE V3 cited by the IStructE; insulation, per m² and per unit of thermal resistance, from the ministry's default environmental data (INIES); to be replaced by an EPD from the [INIES](https://www.base-inies.fr) database | `carbone` |
| A real year, hour by hour, since 1950 | ERA5-Land and ERA5 reanalyses from [Copernicus](https://climate.copernicus.eu), through the [Open-Meteo](https://open-meteo.com) archive API | `io/climats` |
| The climate of 2040 to 2049 | 7 CMIP6 HighResMIP models, through the [Open-Meteo](https://open-meteo.com) climate API | `io/climats` |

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
