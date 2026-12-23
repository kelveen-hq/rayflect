# What this repository contains

The detail of what Rayflect does and how it is used, what is verified, what is not there yet, and what the files at the root are for. The summary is in the [README](../README.en.md). The module list, with the role of each, is in the [French page](CONTENU.md#les-modules).

## What it does, in detail

**What it does.** Rayflect compares low-tech design choices on a building, hour by hour: solar shading, trees and
green walls, openable windows, night ventilation, walls, Trombe walls, geothermal boreholes. It prepares the building
and the occupancy assumptions, then hands the calculation to verified engines (EnergyPlus, through Honeybee and
Ladybug). It returns overheating hours and degree-hours, heating and cooling needs, where heat comes from and where it
goes, daylight, its excess and glare, the carbon of the materials added, and a planting year by year. The same study
can be replayed under a real year, a typical year of 12 measured months (`io/annee_type_mesuree`, EN ISO 15927-4), the
hottest summer or the climate of the 2040s; `rayflect proposer` starts from the
goals and looks for the measures that meet them.

**What it brings.** Open, checkable reference physics for architects and engineering firms at sketch and early design
stage: every figure carries the proof behind it, and a heavy assumption taken by default states its weight. A tool to
choose, not to certify: it does not replace regulatory calculations.

**Where it stops.** It calculates the building, not a product: a specific device only enters through its hour-by-hour
effect. It does not price any device; given a target payback (`[energie] retour_vise_ans`), it states the highest price
at which each scenario pays back through the energy it saves alone, without assuming any cost.

**What it talks to.** It reads a TOML study file, an IFC model, DXF plans, a few figures, or a building in the
"common building" format, version 1 (`io/lecture_batiment_commun.py`, provenance kept field by field). An external
program can give it the effect of a product, hour by hour, in watts (the `apport_horaire` element, a CSV). Hourly
measurements from an on-site weather station become a full EPW file, completed outside the measured dates by the real
year of ERA5, with the hour stamping checked against solar noon (`io/meteo_mesuree.py`, `ecrire`); a study cites it
with `[lieu] meteo = "file.epw"`, like any weather file it is given. It returns
`resultats.json`, described by `resultats.schema.json`. It requests its data from public services (PVGIS, IGN and
BD TOPO, Eurostat, Open-Meteo, Météo-France, NASA POWER) and keeps them in a cache outside the repository; its carbon factors, read from ADEME's
Base Empreinte and from ICE, are written in the code with their source.

**The carbon of what you build counts too.** Each scenario states the carbon of the materials it adds (an aluminium,
timber or concrete overhang, an insulation layer, panels) and in how many years the CO2 it avoids pays it back. The
factors come from public sources and can be changed in the study file, for a low-carbon, reused or bio-based material
(`[carbone]` table, or `carbone_kg` taken from an EPD).

**Start from the need.** Instead of writing the scenarios, you can give your goals (no more than 350 degree-hours,
enough daylight, no more than 5 % extra heating, a carbon ceiling): `rayflect proposer` tries the passive measures of a
palette, alone then combined, and returns those that meet them, with what each one costs on the other criteria.

**A tool to choose, not to certify.** Rayflect gives the order of magnitude of the French RE2020 indicators (discomfort
degree-hours, for example), on the weather and assumptions of the study. It is meant to compare choices at sketch and
early design stage. It never replaces the regulatory calculation, which alone is valid for certification.

**Status: public, under construction.** Everything runs from the command line; there is no interface yet.

## The principle

Rayflect does not recompute building physics. It prepares the building, places the solar shading and the occupancy
assumptions, then hands the calculation to existing, verified engines:

- [EnergyPlus](https://energyplus.net) for heat, air, ground and daylight;
- [Honeybee](https://www.ladybug.tools/honeybee.html) to describe the building;
- [Ladybug](https://www.ladybug.tools) to read the weather and follow the sun's path;
- [IfcOpenShell](https://ifcopenshell.org) to read models;
- [ezdxf](https://ezdxf.mozman.at) to read DXF plans.

## Using it

```bash
rayflect modele my_study.toml     # writes a study file to fill in: model, address, use, scenarios
rayflect etude my_study.toml      # runs the study and compares the scenarios
rayflect etude my_study.toml --climats type,ete_le_plus_chaud,futur    # the same under 3 climates
rayflect proposer my_study.toml   # looks for the measures that meet the study's goals ([objectifs])
rayflect releve building.ifc      # says what was read in the model, and what is missing
rayflect releve ground_floor.dxf --dessin check.svg    # the same from a plan, with a drawing to check by eye
rayflect releve --adresse "1 place X, Ville" --sortie batiment.json   # rebuilds the building at a French address
rayflect releve footprint.geojson --sortie batiment.json   # the same from a polygon and its attributes, offline
rayflect mcp my_folder            # serves an assistant through MCP on this folder only (INSTALLATION.en.md, section 9)
```

A study fits in a TOML file that can be replayed and shared. Its format is described at the top of
`src/rayflect/etude.py`. Each scenario in the file changes the building and is compared with the building as it is:

| A scenario can... | Element type |
|---|---|
| add solar shading | `casquette` (overhang; depth played as given, or `"regle"`: the noon shadow at summer solstice, south windows; more than 25 % beyond the rule is reported; `au_dessus_m`), `joues` (fins), `lames_horizontales`, `lames_verticales`, `lames_saisonnieres`, `lames_pilotees` (louvres), `bso` (external venetian blinds), `balcon` (and, on request, the thermal bridge of its slab), `store_toile` (fabric awning or vertical fabric blind) |
| account for the shutters and blinds the building already has, closed at night or on hot days by the occupants (roller or hinged shutters, louvred shutters, external venetian or internal blinds; [exemples/volets_roulants](../exemples/volets_roulants/LISEZMOI.md), in French) | `fermeture` |
| plant | `arbre` (tree), `pergola`, `grimpante` (climber: the wall behind it sees the leaves, not the sky), `mur_vegetal` (planted modules in front of solid walls); evaporative cooling of trees, pergolas and climbers is not counted, its computed bound is reported; winter diffuse sky behind a bare plant stays hidden as in summer (heating overstated by 2 to 4 %, measured and reported) |
| change the roof | `toit` (cool roof: solar absorptance, emissivity, new, aged or maintained state; the cooling avoided, the extra heating and the net over the year, [exemples/toit_frais](../exemples/toit_frais/LISEZMOI.md), in French), `photovoltaique` (flat, in tilted rows or east-west; hourly production, share used on site and surplus), `toiture_vegetalisee` (extensive sedum green roof laid on the existing roof, EnergyPlus model; dry, under given rain or irrigated; saturated load flagged) |
| change a facade's glazing or the walls | `facade`, and the `[scenario.parois]` table; walls, roof and floors can also be described layer by layer (`[[parois.paroi]]`), for the whole building or by orientation and level; windows can be given one by one (`[[batiment.baie]]`), and shading devices placed by level or by window; a building described by its numbers takes one height per level, a pitched roof over a heated attic (`[batiment.toit]`) and roof windows |
| open the windows differently, every day or 1 night out of 2 (`assiduite`), as measured occupants do (`part_des_occupants`), with their window type (`type_d_ouvrant`); `loi`, experimental: the share found open by outdoor temperature, turned into an open area, overstates winter air | `ouvrants` |
| change mechanical ventilation | `ventilation` |
| let air pass between 2 levels: a given flow, or a stair opening or hatch whose flow follows the temperature difference (Cooper 1989) | `air_entre_niveaux` |
| preheat the fresh air with an unglazed solar air collector on a facade, perforated sheet, or plain sheet on trial (its heat-exchange effectiveness is assumed, no independent measurement read: give it from a test) (computed hour by hour after the building simulation: heating avoided, share of the need, unused heat, fan; compared with heat-recovery ventilation in [exemples/capteur_solaire_a_air](../exemples/capteur_solaire_a_air/LISEZMOI.md), in French) | `capteur_solaire_a_air` |
| turn a spandrel into a Trombe wall | `mur_trombe` |
| attach an unheated sunspace to a facade: heating avoided, sunspace temperature, opening above a threshold (all year or given months), summer blind; sunspace air as an upper bound (`echange = "prechauffage"`) | `serre` |
| size a geothermal borehole field on its needs | `sondes` |
| receive heat from a calculation made elsewhere, or the measured heating power (`niveau`, `part_radiative`) | `apport_horaire` |
| replay a measured temperature: the heating setpoint hour by hour, read from a file, per level if needed | `consigne_horaire` |
| switch on an appliance at set hours: an oven in the evening, machines during the day | `appareil` |
| add ceiling fans: they do not cool the air; their heat enters the simulation, their electricity the energy bill, and the degree-hours "with moving air" raise the discomfort threshold during their running hours (EN 16798-1: 1.2 K from 0.6 m/s), next to those without them | `ventilateur_de_plafond` |

## What is verified

`verification/` replays through this chain cases whose result is known elsewhere:

| File | What it replays | Reference | Measured gap |
|---|---|---|---|
| `bestest.py` | 8 cases of the ANSI/ASHRAE 140 standard, 4 of them with an overhang or fins | EnergyPlus on the NREL laboratory models | 0.05 % at most |
| `bestest_nuit.py` | The 4 night ventilation cases (650, 950, 650FF, 950FF) | likewise | 0.03 % at most |
| `bestest_serre.py` | Case 960, the attached sunspace, 2 rooms; written by hand, then by the `serre` element set like the case | likewise | 0.05 % at most; the element gives the same run (0.00 %) |
| `dalle.py` | The 16 slab-on-grade cases, with EnergyPlus's calculated ground | 3 verified numerical solutions | from -2.3 % to +3.5 % depending on the case |
| `ouvrants.py` | Airflow through open windows, single-sided then cross | The formulas of `rayflect.aeration`, recomputed by hand at each time step | 0.2 % at most over the year |
| `reponse_thermique.py` | A thermal response test on a single geothermal borehole, 3 soils | The given soil conductivity, to be found from the slope | from +2.6 % to +3.9 % |
| `maisons_jumelles.py`, `maisons_jumelles_phases.py` | The N2 house in Holzkirchen (IEA Annex 71), 2018-2019: 3 checks without EnergyPlus, then the coheating and the « user 1 » phase in 2 zones; the measurements are not in the repository | The measured heating and temperatures, criteria set beforehand in `verification/maisons_jumelles/LISEZMOI.md` | coheating: energy 0.925, passes, heat loss coefficient 0.875, fails; user 1: energy 0.925, passes, temperatures and hourly standard deviation fail |
| `etes_mesures.py`, `etes_mesures_calcul.py` | An unoccupied test house in Loughborough, 01/06 to 30/09/2021, no heating, windows closed; the measurements are not in the repository | The measured temperatures of each level, 7 criteria set beforehand in `verification/etes_mesures/LISEZMOI.md` | upper floor: 5 criteria out of 7, 165 °C.h above 26 °C against 307 measured; ground floor: 1 out of 7, fails |
| `trombe_los_alamos.py` | A closed-cavity Trombe wall, Los Alamos test cell, February 1982 | The measured temperatures of both wall faces; the measurements are not in the repository | 1 °C on average, flux through the wall +14 % |

The `ouvrants.py` and `reponse_thermique.py` rows check a set-up against its formula: they do not replace a
measurement. The first 8 cases run with the regular suite; the others with `pytest -m lent`. `prototype/` contains the
end-to-end test scripts.

The standard's weather file is not redistributed here: `verification/reference.py` fetches it from its publisher on
first run and checks its fingerprint.

## Not there yet

- Curtain walls, roof windows and roof shapes when reading models.
- An interface: everything runs through the `rayflect` command.
- A search beyond the palette: `rayflect proposer` tries 9 common passive measures and their combinations, not every
  overhang depth or every insulation.
- Stack airflow between floors through the airflow network (an opening or a given flow between 2 adjacent levels
  can be described, `[[air_entre_niveaux]]`, without pressure difference or wind), the ventilated cavity of a Trombe wall, the calculated ground under the building in a
  study (it is proven separately, in `verification/dalle.py`).
- Sources for several assumptions, marked `[H]` in the code.
- Point-by-point daylight and the glare of the EN 17037 standard (DGP probability): they require Radiance. EnergyPlus's
  index compares shading devices, not glazing ratios.

## The files at the root

| File or folder | What it is |
|---|---|
| `src/rayflect/` | The code of the `rayflect` package and the command of the same name. |
| `tests/` | The repository's tests, one per behaviour; those that need EnergyPlus are skipped when it is missing. |
| `exemples/` | Complete studies to replay, each with its own `LISEZMOI.md` and figures (in French). |
| `docs/` | The installation guide, the architecture, the roadmap, and these pages. |
| `verification/` | Cases whose result is known elsewhere (standards, measurements, open data), replayed through Rayflect; see above. |
| `outils/` | `controle_avant_commit.py`, which refuses data files, files over 300 kB and the machine's forbidden words; `exporter_pour_publication.py`, which prepares a copy of the repository without its history, ready to be published. |
| `verrouillage.txt` | The exact package versions the tests and verifications were run with (`pip install -r verrouillage.txt`). |
| `prototype/` | Old end-to-end test scripts, kept; its data subfolders are not versioned. See [prototype/LISEZMOI.md](../prototype/LISEZMOI.md). |
| `CONTRIBUER.md`, `CONTRIBUTING.md` | The same contribution guide, in French (the fuller one) and in English. |
| `CITATION.cff`, `LICENSE`, `CODE_OF_CONDUCT.md`, `SECURITY.md` | How to cite, the licence, the code of conduct, how to report a vulnerability. |
| `pyproject.toml`, `.githooks/`, `.github/` | Package and style configuration; the pre-commit check; issue and pull request templates and the automated tests. |
