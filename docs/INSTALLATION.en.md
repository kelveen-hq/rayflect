# Installing Rayflect and running a first study

*Le guide en français est [INSTALLATION.md](INSTALLATION.md). The 2 files say the same thing.*

This guide starts from a blank machine and ends on a table of results. Allow 20 minutes, most of it spent downloading.
It was replayed from a new folder on 28/11/2026, on a machine where Python, Git and EnergyPlus were already present:
13 seconds to fetch the code, 6 minutes to install it, 75 seconds for the first study. The first study (section 4) and
the table of its results were replayed on 10/12/2026 on another Windows 11 machine: 2 minutes 54 for the study as
written, and the figures of the table found again identically.

Rayflect is run from the command line: it has no window and no buttons yet. It was run on Windows 11 with Python 3.13
and EnergyPlus 25.2. The commands for Linux and macOS are given where they differ; they have not been tried on those
systems.

## 1. What the machine needs

| Software | Version | Where to get it | What it is for |
|---|---|---|---|
| Python | 3.11 or newer; tried with 3.13 | [python.org](https://www.python.org/downloads/) | Running Rayflect |
| EnergyPlus | 25.2, not the most recent | [version 25.2.0](https://github.com/NREL/EnergyPlus/releases/tag/v25.2.0) | The thermal and daylight calculation |
| Git | any recent version | [git-scm.com](https://git-scm.com) | Fetching the code |

On Windows, prefer the Python from python.org. The Microsoft Store one works too (this guide was replayed with it), but
it keeps the cache in a folder of its own: the path returned by `rayflect cache` is then not the real one, which is under
`AppData\Local\Packages\PythonSoftwareFoundation...\LocalCache\Local\rayflect`.

Install EnergyPlus at its default location (`C:\EnergyPlusV25-2-0` on Windows). Rayflect finds it there without any
setting. The download page of energyplus.net offers a more recent version (26.2 on 01/12/2026): take 25.2 from the
link in the table, and choose the file for your system. If several versions are installed, the most recent is used.
Another version may work, but the results are only verified with 25.2: the report of a study says so.

## 2. Installing

In a terminal, from the folder where the code is to be kept:

```bash
git clone https://github.com/kelveen-hq/rayflect.git rayflect
```

```bash
cd rayflect
```

```bash
python -m venv .venv
```

On Windows:

```bash
.venv\Scripts\python -m pip install -e ".[essais,energyplus,maquette]"
```

On Linux and macOS:

```bash
.venv/bin/python -m pip install -e ".[essais,energyplus,maquette]"
```

The 3 groups in brackets: `energyplus` to calculate, `maquette` to read IFC and DXF files, `essais` to replay the
repository's tests. To get exactly the versions of the test machine:

```bash
.venv\Scripts\python -m pip install -r verrouillage.txt
```

## 3. Checking that everything is in place

On Windows, the command is `.venv\Scripts\rayflect`; elsewhere, `.venv/bin/rayflect`. The rest of the guide writes
plain `rayflect` (to write it that way, activate the environment: `.venv\Scripts\activate` on Windows,
`source .venv/bin/activate` elsewhere).

```bash
rayflect cache
```

returns the folder where the downloaded weather and maps are kept. If this line is printed, Rayflect is installed.

```bash
.venv\Scripts\python -m pytest
```

(elsewhere: `.venv/bin/python -m pytest`)

replays the repository's tests, in about 8 minutes; the first run fetches from the network the reference weather of the
test cases. About thirty tests reported as "skipped" is normal: they read test models that are not in the repository.
Without EnergyPlus, the tests that depend on it are skipped too: several hundred "skipped" tests mean that EnergyPlus
was not found.

If almost all the tests end in error with `PermissionError` on a `pytest-of-...` folder, pytest is not allowed to write
in its temporary folder: give it another one with `--basetemp a_folder_of_your_own`.

## 4. A first study, without a model

Create a file `essai.toml` with this content (the table of results further down needs 2 changes, given after the
command). It describes a 2-storey office building in Bordeaux by its figures, and
compares 4 ways of keeping it cool.

```toml
usage = "bureau"
periode = "1975_1988"
ombres_tous_les_n_jours = 30        # un calcul rapide pour un premier essai ; 1 par défaut

[lieu]
latitude = 44.841
longitude = -0.570

[batiment]
longueur_m = 30.0
largeur_m = 12.0
niveaux = 2
hauteur_d_etage_m = 3.0
vitrage_m2 = { S = 60.0, N = 40.0 }

[[scenario]]
nom = "tel quel"

[[scenario]]
nom = "casquettes"
[[scenario.element]]
type = "casquette"
profondeur_m = 1.0
orientations = ["S"]

[[scenario]]
nom = "nuit ouverte"
[[scenario.element]]
type = "ouvrants"
heures = [0, 24]
traversant = true

[[scenario]]
nom = "les 2"
[[scenario.element]]
type = "casquette"
profondeur_m = 1.0
orientations = ["S"]
[[scenario.element]]
type = "ouvrants"
heures = [0, 24]
traversant = true
```

Then:

```bash
rayflect etude essai.toml
```

The first run needs the network: the weather of the place is taken from PVGIS, the European Commission's service, then
kept in the cache. The command announces its steps, then a percentage and the time remaining. On the test machine,
this study takes 1 to 3 minutes, depending on the machine.

At the end are shown: what was assumed and where each value comes from, what is still to be asked, then the tables.
The same results are written to `sorties/essai/resultats.json`, next to the study file.

As written, this study does not air-condition: it returns the heating need and the summer discomfort degree-hours, not a
cooling need. To get the table below, add `climatisation = true` at the top of the file (before `[lieu]`) and remove the
`ombres_tous_les_n_jours` line; this calculation, with shading every day, is much longer (6 to 12 minutes for the 4
scenarios, depending on the machine). For the "during occupancy only" column, also add `[usage_regle]` and
`froid_reduit_c = "re2020"` (see below).

When air-conditioned (`climatisation = true`), the study holds 26 °C at every hour, nights and weekends included, and
the report says so. The regulatory calculation only cools during occupancy: `[usage_regle] froid_reduit_c = "re2020"`
raises the setpoint to 30 °C outside occupancy (Th-BCE 2020 method, p. 24). On this study, with shading calculated every
day, calculated on 19/12/2026 with EnergyPlus 25.2, thermal bridges and slab-on-grade ground floor counted (the
defaults), the cooling need in kWh per year:

| Scenario | Cooling at every hour | Cooling during occupancy only | Cooling peak, kW |
|---|---:|---:|---:|
| tel quel | 8 578 | 5 285 (−38 %) | 28.8 → 32.1 |
| casquettes | 6 046 | 3 929 (−35 %) | 26.0 → 28.1 |
| nuit ouverte | 4 106 | 3 334 (−19 %) | 26.7 → 27.6 |
| les 2 | 3 217 | 2 722 (−15 %) | 24.1 → 24.7 |

Heating is the same in both columns (20 357 kWh as is; 49.5 kW on the base day); the overhangs raise it to 22 776 kWh,
because they take sun away from November to April. A 1 m overhang is deep for a 1.40 m window: the report says so and
plays it as given. With 0.55 m, the same study returns 6 723 kWh of cooling at every hour and 21 748 kWh of heating.
The study as written above (shading every 30 days, no air conditioning) gives a slightly different heating: 21 687 kWh
as is, 49.6 kW on the base day. The cooling peak rises when cooling runs during occupancy only: a building that has
heated up at night keeps its heat. As is, it falls on 19/7 at 15:00, with 38.3 °C outside.

Since 19/12/2026, the slab-on-grade floor takes the Ue of the 3CL against the `air_amorti` law, instead of Upb
against 18 °C (rayflect.exterieur, `verification/plancher_bas`). The calculation of 16/12/2026 gave 6 463, 4 567, 3 625
and 2 854 kWh of cooling at every hour, 4 205, 3 195, 3 015 and 2 477 during occupancy only, 19 120 kWh of heating and
48.6 kW on the base day as is; a `[sol]` table with `loi = "constante"` brings it back. The figures published here up to
version 0.6.1 (6 988 kWh of cooling and 19 461 of heating as is) dated from before 0.6.0, when the floor between 2
heated storeys started conducting heat; `planchers_adiabatiques = true` returned them to the kWh before 19/12/2026 (not
checked since, with the `[sol]` table).

The thermal bridges (166 W/K, 14 % of the losses through the envelope, ψ values of the 3CL taken from dwellings [H])
raise heating by 19 % and the power on the base day by 9 %; cooling at every hour rises by 1 to 5 %, cooling during
occupancy only by −1 to +3 %. With `ponts_thermiques = false`, the same study returns: cooling at every hour 8 458,
5 883, 3 933 and 3 061 kWh, during occupancy only 5 315, 3 916, 3 257 and 2 655 kWh, heating 17 153 kWh and 45.6 kW on
the base day as is.

When air-conditioned, the study keeps the windows closed as long as it is hotter outside than the cooling setpoint of
the hour: they only let in air cooler than what the air conditioning holds (rayflect.aeration). Before 09/12/2026, they
opened according to the RE2020 rule alone, up to 3 °C warmer outside than inside [S], with the air conditioning running.
On this study, without thermal bridges, at every hour, the old rule gives 8 907, 6 331, 5 809 and 4 907 kWh of cooling,
and a peak of 73.1 kW for the open night (on 13/9 at 11:00; calculated on 19/12/2026). In detail, counted on 09/12/2026
with the old floor: 12.8 m³/s of air at 28.5 °C came in through cross-ventilated openings, which the air conditioning
cooled and dried. The hours with both windows open and cooling called for go from 340 to 231 as is, from 452 to 232 for
the open night: some remain, when the outside air, cooler than 26 °C, is not enough to hold the setpoint.
`fenetres_ouvertes_sous_climatisation = true` brings back the old rule.

## 5. With a real model

```bash
rayflect releve batiment.ifc
```

says what was read in the model, and what is missing from it. Then:

```bash
rayflect modele mon_etude.toml
```

writes a commented study file, to be filled in: the model, the address, the use, the scenarios. Everything a study can
set is described at the top of `src/rayflect/etude.py`.

## 6. The demonstration study

The repository holds a complete study to replay: an office building, 3 scenarios, 3 weather years, and the figure of the
README. It requires downloading a public model, and its calculation takes 4 minutes on the test machine:
[exemples/demonstration](../exemples/demonstration/LISEZMOI.md) (in French).

## 7. When it does not work

| What is shown | What it means | What to do |
|---|---|---|
| `ÉTUDE NON JOUÉE : ...` | The study file has a defect; the rest of the message says which | Correct the line named |
| `EnergyPlus est introuvable sur ce poste` | EnergyPlus is not installed, or not at its default location | Install it as in section 1 |
| `météo inutilisable` | The file returned by PVGIS has a defect that the check could not repair | Give a weather file with `meteo = "fichier.epw"` in `[lieu]` |
| `lieu à demander` | The address was not found | Give `latitude` and `longitude` |
| `EnergyPlus a rendu un calcul fautif` | EnergyPlus reported a severe error | Read the `eplusout.err` file of the scenario, whose path is given |
| `Open-Meteo refuse` | The free quota of the hour is used up (real and future climates) | Wait an hour; what has already been received is kept in the cache |
| A very long calculation | Shading is recalculated every day, and the building has many masks | `ombres_tous_les_n_jours = 7` in the study file |

The messages are quoted as the program prints them, in French.

## 8. What Rayflect fetches from the network

Nothing is sent other than the position of the building or the address typed. Everything received is kept in the cache
and is not requested again.

| Data | Service | When |
|---|---|---|
| Weather of a typical year | [PVGIS](https://re.jrc.ec.europa.eu/pvg_tools/fr/), European Commission | For each new place, unless a weather file is given |
| Position of an address | Geocoder of the [IGN](https://geoservices.ign.fr), France | If the place is given as an address |
| Municipality, altitude | IGN services | To complete the place; with no answer, the calculation goes on |
| Neighbouring buildings | BD TOPO of the IGN, France | If the study asks for `voisins = true` |
| Energy prices | Eurostat | If the study has an `[energie]` table without prices |
| A real year, the climate of 2040 to 2049 | [Open-Meteo](https://open-meteo.com) (ERA5, CMIP6) | If the study asks for a `climat` other than the typical year; free for non-commercial use only |
| A measured real year | [Météo-France](https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires/) through data.gouv.fr (a 12 to 60 MB file per département), [NASA POWER](https://power.larc.nasa.gov) | If the study asks for `source_de_l_annee_reelle = "station"`; no account |

Without a network, a study runs with coordinates, a weather file given and `voisins = false`.

## 9. Connecting an assistant through MCP

An assistant that speaks the MCP protocol (Model Context Protocol) can read a survey, write a study, run it and read
its report, in a single working folder of the machine. The server needs one more package: `pip install -e ".[mcp]"`.
It starts with `rayflect mcp <working folder>` and talks over the program's standard input and output (stdio): no port
is opened. The MCP client starts it; most are set up with a JSON file of this form (its name and place depend on the
client):

```json
{
  "mcpServers": {
    "rayflect": {
      "command": "C:/path/to/rayflect/.venv/Scripts/rayflect.exe",
      "args": ["mcp", "C:/path/to/my_studies_folder"]
    }
  }
}
```

4 tools: `releve` (reads an IFC model, DXF plans, a GeoJSON footprint or a common building file of the folder, and says
what is missing), `ecrire_etude` (writes a TOML study file, checked first: an unknown key is refused with the list of
known keys), `jouer_etude` (starts the calculation in the background and returns an identifier), `etat_ou_resultats`
(the progress; at the end, the report of `rayflect etude`: what is to be asked, the assumptions, then the figures).
The figures are those of `rayflect etude` on the same file.

Safeguards: only the folder given at start is read and written; any path that leaves it (through `..`, an absolute
path or a link) is refused, including the files a study points to; no existing file is replaced; one calculation at a
time; errors come back as plain text in French, never as a Python traceback; no tool calls the network by itself (the
calculation still fetches what section 8 lists when the study asks for it, starting with the PVGIS typical year when no
weather file is given). Limits: there is no resuming, and a calculation in progress is lost if the server stops.
