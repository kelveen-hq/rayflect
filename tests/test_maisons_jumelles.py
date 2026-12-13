"""Les maisons jumelles de Holzkirchen : la lecture des classeurs et la description, sans les données ni EnergyPlus.

Les 3 contrôles se jouent par `python verification/maisons_jumelles.py` sur les données du dépôt Fordatis. Ces essais
gardent ce qui doit tenir sans elles : un classeur xlsx se lit par la bibliothèque standard (« NA » compris), une date
Excel tombe à la minute, et le coefficient de déperdition se calcule depuis la description, poste par poste.
"""

import math
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))

import maisons_jumelles as M  # noqa: E402

_WORKBOOK = """<?xml version="1.0" encoding="UTF-8"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets><sheet name="Meteo" sheetId="1" r:id="rId1"/></sheets></workbook>"""
_RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
 Target="worksheets/sheet1.xml"/></Relationships>"""
_PARTAGES = """<?xml version="1.0" encoding="UTF-8"?>
<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="3" uniqueCount="3">
<si><t>DATE</t></si><si><t>Radiation_Global</t></si><si><t>NA</t></si></sst>"""
_FEUILLE = """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>
<row r="1"><c r="B1" t="s"><v>0</v></c><c r="C1" t="s"><v>1</v></c></row>
<row r="2"><c r="A2"><v>1</v></c><c r="B2"><v>43441.791666666664</v></c><c r="C2"><v>12.5</v></c></row>
<row r="3"><c r="A3"><v>2</v></c><c r="B3"><v>43441.833333333336</v></c><c r="C3" t="s"><v>2</v></c></row>
<row r="4"><c r="A4"><v>3</v></c><c r="B4"><v>43441.875</v></c><c r="C4" t="inlineStr"><is><t>7</t></is></c></row>
</sheetData></worksheet>"""


@pytest.fixture
def classeur(tmp_path):
    chemin = tmp_path / "mini.xlsx"
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("xl/workbook.xml", _WORKBOOK)
        z.writestr("xl/_rels/workbook.xml.rels", _RELS)
        z.writestr("xl/sharedStrings.xml", _PARTAGES)
        z.writestr("xl/worksheets/sheet1.xml", _FEUILLE)
    return chemin


def test_un_classeur_se_lit_sans_openpyxl(classeur):
    t = M.tableau(classeur, ["Radiation_Global"])
    assert t["DATE"] == [datetime(2018, 12, 7, 19), datetime(2018, 12, 7, 20), datetime(2018, 12, 7, 21)]
    assert t["Radiation_Global"] == [12.5, None, 7.0]


def test_une_colonne_absente_se_dit(classeur):
    with pytest.raises(KeyError):
        M.tableau(classeur, ["Radiation_South"])


def test_les_dates_excel_tombent_a_la_minute():
    assert M.date_excel(43441.791666666664) == datetime(2018, 12, 7, 19, 0)
    assert M.date_excel("43525") == datetime(2019, 3, 1)
    assert M.date_excel(43441.75694444445) == datetime(2018, 12, 7, 18, 10)


def test_une_heure_appartient_a_la_phase_ou_elle_finit():
    assert M.phase_de(datetime(2018, 12, 7, 18)) is None
    assert M.phase_de(datetime(2018, 12, 7, 19)) == "chauffe constante"
    assert M.phase_de(datetime(2018, 12, 19, 9)) == "chauffe constante"
    assert M.phase_de(datetime(2018, 12, 19, 10)) == "occupants 1"
    assert M.phase_de(datetime(2019, 3, 1)) == "occupants 2"


def test_le_coefficient_se_calcule_poste_par_poste():
    postes = M.description()
    assert all(p[5].startswith("[") for p in postes), "chaque poste porte sa source"
    r = M.coefficient_deperdition(postes, 0.5)
    assert math.isclose(r["total"], sum(r["groupes"].values()))
    assert math.isclose(r["total"], sum(w for _, _, w in r["postes"]))
    assert math.isclose(r["groupes"]["infiltration"], 0.061 * 337.0 * 0.34)
    assert math.isclose(r["groupes"]["plancher"], 0.29 * 10.242 * 10.296 * 0.5)
    # la cave ne pèse que par b
    ecart = M.coefficient_deperdition(postes, 1.0)["total"] - M.coefficient_deperdition(postes, 0.0)["total"]
    vers_cave = sum(q * v for _, _, q, _, v, _, cave in postes if cave)
    assert math.isclose(ecart, vers_cave)


def test_les_baies_redonnent_le_uw_de_la_specification():
    for type_, (largeur, hauteur, verre, bord, cadre) in M.BAIES.items():
        assert math.isclose(verre + cadre, largeur * hauteur, abs_tol=0.01), f"type {type_} : vitrage + cadre = baie"
        uw = (verre * M.UG + cadre * M.UF + bord * M.PSI_G) / (largeur * hauteur)
        assert abs(uw - 1.20) < 0.03, f"type {type_} : Uw {uw:.3f} contre 1,20 [spéc. §3.5]"


def test_les_aires_tiennent_dans_l_emprise():
    postes = M.description()
    murs = sum(q for g, libelle, q, *_ in postes if g in ("murs", "fenêtres", "porte") and not libelle.endswith("toit"))
    pignons = 2 * 10.296 * (10.296 / 2 * math.tan(math.radians(30))) / 2
    hauteur = M.H_RDC + M.H_EGOUT
    assert math.isclose(murs, 2 * (10.242 + 10.296) * hauteur + pignons, rel_tol=1e-9)
    toit = sum(q for g, libelle, q, *_ in postes if g == "toit" or libelle.endswith("toit"))
    assert math.isclose(toit, 10.242 * 10.296 / math.cos(math.radians(30)))


def test_des_donnees_absentes_se_disent(tmp_path):
    with pytest.raises(SystemExit) as fin:
        M.main(["maisons_jumelles.py", str(tmp_path)])
    assert "fordatis.fraunhofer.de" in str(fin.value)
