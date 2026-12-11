"""Calculé contre mesuré : des bâtiments réels de Gironde, leur gaz relevé, et ce que Rayflect en calcule.

La méthode et le critère sont dans `verification/consommations_mesurees/LISEZMOI.md`, écrits AVANT le premier calcul ;
ce module les applique à la lettre, et rien d'autre. Les bâtiments sont dans `verification/consommations_mesurees/
banc.json` (extrait de la BDNB, Licence Ouverte v2.0, par `consommations_mesurees_extraire.py`).

Pour chaque bâtiment : une étude Rayflect faite de ses seuls chiffres publics (`fiche`), calculée sur l'année réelle du
relevé (ERA5 par Open-Meteo, CC BY 4.0), son chauffage converti en gaz acheté en kWh PCS par `rayflect.energie`, puis
comparé à la part chauffage que le compteur autorise (`part_chauffage`). Le jugement (`juger`) dit la médiane du rapport
calculé / mesuré, sa dispersion et la part des bâtiments dans le critère.

Rien n'est réglé pour rapprocher le calcul du compteur : tout ce que la fiche ne donne pas est la valeur par défaut de
Rayflect. Le seul service appelé est la météo (Open-Meteo, et l'en-tête de l'année type par PVGIS), au point de la
commune arrondi au 0,05° ; la commune et le département sont pris dans le banc, sans géocodeur.

Usage :
    python verification/consommations_mesurees.py [dossier de sortie] [--seulement id1,id2] [--banc banc_44.json]
    -> <sortie>/resultats.json et <sortie>/tableau.txt (défaut : verification/sorties/consommations_mesurees)
    --banc : un autre banc tiré par les mêmes règles (la Loire-Atlantique, LISEZMOI partie 10).

Au plus 2 calculs EnergyPlus à la fois (CALCULS_A_LA_FOIS).
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

ICI = Path(__file__).resolve().parent
FICHIER_BANC = ICI / "consommations_mesurees" / "banc.json"
CALCULS_A_LA_FOIS = 2

# ── Le critère (LISEZMOI, partie 5), une seule fois ────────────────────────────────────────────────────────────────
DANS_LE_CRITERE = (2.0 / 3.0, 3.0 / 2.0)     # un bâtiment
MEDIANE_ADMISE = (0.80, 1.25)                # C1
PART_DANS_LE_CRITERE_MIN = 0.5               # C2
FACTEUR_2 = (0.5, 2.0)                       # rapporté
CLASSE_JUGEE_A_PARTIR_DE = 10

# ── La part chauffage du compteur (partie 4) : (basse, centrale, haute) ───────────────────────────────────────────
# Retrait d'eau chaude : la borne HAUTE du retrait donne la borne BASSE du chauffage.
# [H] par m² habitable et par an, production collective et boucle. Au m², et non par logement : amendement du 09/12/2026,
# écrit avant le premier calcul (LISEZMOI, partie 4) ; par logement, le retrait annulait le chauffage des petits logements.
EAU_CHAUDE_LOGEMENT_KWH_PCS_M2 = (40.0, 25.0, 15.0)
EAU_CHAUDE_BUREAU_KWH_PCS_M2 = (8.0, 3.0, 0.0)           # [H] par m² de la surface du DPE
UNITE_DES_FACTURES = (1.00, 1.055, 1.11)                 # [H] kWh « d'énergie finale » des factures : PCS (1) ou PCI (1,11)

# ── La fiche (partie 3) ────────────────────────────────────────────────────────────────────────────────────────────
PART_VITREE_LUE = (0.05, 0.60)       # [H] hors de ces bornes, la part vitrée du DPE est jugée fausse
PART_VITREE_PAR_DEFAUT = 0.20        # [H] sans source : à remplacer
PERIODES = ((1948, "avant_1948"), (1974, "1949_1974"), (1988, "1975_1988"), (2000, "1989_2000"), (2005, "2001_2005"),
            (2012, "2006_2012"), (2020, "2013_2020"), (9999, "2021_et_apres"))
SCENARIO = "tel quel"


def lire_banc(chemin: Path = FICHIER_BANC) -> Dict[str, Any]:
    return json.loads(Path(chemin).read_text(encoding="utf-8"))


def periode(annee: int) -> str:
    return next(nom for fin, nom in PERIODES if annee <= fin)


def chauffage(b: Dict[str, Any]) -> Tuple[str, str]:
    """Le système de chauffage de Rayflect (clé de energie.SYSTEMES_DE_CHAUFFAGE), et pourquoi."""
    generateur = ((b.get("dpe") or {}).get("generateur") or "").lower()
    if "condensation" in generateur:
        return "gaz", f"[D] « {generateur} » du DPE : chaudière gaz à condensation"
    if "standard" in generateur or "basse temperature" in generateur:
        return "gaz_ancien", f"[D] « {generateur} » du DPE : chaudière gaz ancienne, le plus proche des 2 systèmes au gaz"
    return "gaz", "[défaut] générateur inconnu : le système au gaz par défaut de Rayflect"


def part_vitree(b: Dict[str, Any]) -> Tuple[float, str]:
    lue = (b.get("dpe") or {}).get("part_vitree")
    if lue is not None and PART_VITREE_LUE[0] <= lue <= PART_VITREE_LUE[1]:
        return lue, "[S] part vitrée du DPE représentatif"
    dit = "absente du DPE" if lue is None else f"{lue:g} dans le DPE, jugée fausse"
    return PART_VITREE_PAR_DEFAUT, f"[H] {PART_VITREE_PAR_DEFAUT:g} : {dit}"


def fiche(b: Dict[str, Any]) -> Tuple[str, List[str]]:
    """L'étude Rayflect du bâtiment, en TOML, et la provenance de chaque valeur."""
    p = b["pave"]
    hauteur_d_etage = b["hauteur_m"] / b["niveaux"]
    part, d_ou_part = part_vitree(b)
    vitrage = {}
    for rang, secteur in enumerate(p["secteurs"]):
        if secteur in p["mitoyennes"]:
            continue
        cote = p["longueur_m"] if rang % 2 == 0 else p["largeur_m"]
        vitrage[secteur] = round(part * cote * b["hauteur_m"], 1)
    usage = "logement" if b["classe"] == "logement" else "bureau"
    lignes = [
        f'usage = "{usage}"',
        f'periode = "{periode(b["annee_construction"])}"',
        "calculs_en_meme_temps = 1",
        # Le premier passage s'est fait sans ponts thermiques : il les écarte, pour que son tableau garde son sens
        # (LISEZMOI, partie 8 ; la variante g les compte).
        "ponts_thermiques = false",
        "[lieu]",
        f"latitude = {b['point'][0]}",
        f"longitude = {b['point'][1]}",
        f"climat = {b['compteur']['annee']}",
        "[batiment]",
        f"longueur_m = {p['longueur_m']}",
        f"largeur_m = {p['largeur_m']}",
        f"niveaux = {b['niveaux']}",
        f"hauteur_d_etage_m = {round(hauteur_d_etage, 2)}",
        f"azimut_avant_deg = {p['azimut_avant_deg']}",
        "vitrage_m2 = { " + ", ".join(f"{s} = {a}" for s, a in vitrage.items()) + " }",
        "mitoyennes = [" + ", ".join(f'"{s}"' for s in p["mitoyennes"]) + "]",
        "[[scenario]]",
        f'nom = "{SCENARIO}"',
    ]
    systeme, d_ou_systeme = chauffage(b)
    provenances = [
        f"usage {usage} : [S] {'usage BDNB résidentiel collectif' if usage == 'logement' else 'type ERP de bureaux du DPE'}",
        f"période {periode(b['annee_construction'])} : [D] de l'année de construction {b['annee_construction']} [S]",
        f"lieu ({b['point'][0]}, {b['point'][1]}) : [D] point de la commune {b['commune_nom']}, arrondi au 0,05°",
        f"climat {b['compteur']['annee']} : [S] année du relevé, jouée réelle (ERA5)",
        f"pavé {p['longueur_m']} × {p['largeur_m']} m, avant à {p['azimut_avant_deg']}° : [D] du contour et de l'emprise [S]",
        f"niveaux {b['niveaux']} : [S] ; hauteur d'étage {hauteur_d_etage:.2f} m : [D] hauteur BD TOPO {b['hauteur_m']} m [S]",
        f"mitoyennes {p['mitoyennes'] or 'aucune'} : [D] des contours voisins",
        f"vitrage {vitrage} : [D] part vitrée {part:g} ({d_ou_part}) × façades non mitoyennes",
        f"chauffage {systeme} : {d_ou_systeme}",
        "le reste : valeurs par défaut de Rayflect (parois de la période, étanchéité, apports, consigne, horaires, "
        "ventilation, émetteur, fenêtres, tous les niveaux chauffés)",
    ]
    return "\n".join(lignes) + "\n", provenances


def part_chauffage(b: Dict[str, Any]) -> Dict[str, Any]:
    """La part chauffage que le compteur autorise : (bas, central, haut), dans l'unité de comparaison de la classe.

    Logement : kWh PCS par an pour l'immeuble. Bureau : kWh PCS par an et par m² de la surface du DPE.
    """
    c = b["compteur"]
    if b["classe"] == "logement":
        retrait = EAU_CHAUDE_LOGEMENT_KWH_PCS_M2 if b["eau_chaude_au_gaz"] else (0.0, 0.0, 0.0)
        bornes = [max(0.0, c["kwh"] - r * b["dpe"]["surface_habitable_m2"]) for r in retrait]
        unite = "kWh PCS/an, immeuble"
    else:
        s = c["surface_m2"]
        retrait = EAU_CHAUDE_BUREAU_KWH_PCS_M2 if b["eau_chaude_au_gaz"] else (0.0, 0.0, 0.0)
        bornes = [max(0.0, u * c["kwh"] - r * s) / s for u, r in zip(UNITE_DES_FACTURES, retrait)]
        unite = "kWh PCS/an/m² (surface du DPE)"
    return {"bas": bornes[0], "central": bornes[1], "haut": bornes[2], "unite": unite}


def plancher_calcule(b: Dict[str, Any]) -> float:
    return b["pave"]["longueur_m"] * b["pave"]["largeur_m"] * b["niveaux"]


def gaz_calcule(b: Dict[str, Any], besoin_kwh: float) -> float:
    """Le gaz que Rayflect fait acheter pour ce besoin de chauffage, en kWh PCS, dans l'unité de la classe."""
    from rayflect import energie

    systeme, _ = chauffage(b)
    achete = energie.consommations(besoin_kwh, 0.0, energie.Energie(chauffage=systeme))["gaz"]
    pcs = achete * energie.PCS_SUR_PCI_DU_GAZ
    return pcs if b["classe"] == "logement" else pcs / plancher_calcule(b)


def comparer(b: Dict[str, Any], besoin_kwh: float) -> Dict[str, Any]:
    h = part_chauffage(b)
    e = gaz_calcule(b, besoin_kwh)
    r = e / h["central"] if h["central"] > 0 else math.inf
    return {"id": b["id"], "classe": b["classe"], "commune": b["commune_nom"], "annee_construction": b["annee_construction"],
            "annee_du_releve": b["compteur"]["annee"], "besoin_kwh": round(besoin_kwh),
            "calcule": e, "mesure": h["central"], "mesure_bas": h["bas"], "mesure_haut": h["haut"], "unite": h["unite"],
            "rapport": r, "dans_le_critere": DANS_LE_CRITERE[0] <= r <= DANS_LE_CRITERE[1],
            "dans_la_fourchette": h["bas"] <= e <= h["haut"]}


def _quartiles(valeurs: List[float]) -> Tuple[float, float]:
    if len(valeurs) < 2:
        return valeurs[0], valeurs[0]
    q = statistics.quantiles(valeurs, n=4, method="inclusive")
    return q[0], q[2]


def juger(lignes: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """C1 et C2 sur l'ensemble, et chaque classe rapportée (jugée seule à partir de 10 bâtiments)."""
    lignes = list(lignes)
    groupes = {"ensemble": lignes}
    for classe in sorted({ligne["classe"] for ligne in lignes}):
        groupes[classe] = [ligne for ligne in lignes if ligne["classe"] == classe]
    rendu = {}
    for nom, ls in groupes.items():
        if not ls:
            continue
        rapports = sorted(ligne["rapport"] for ligne in ls)
        mediane = statistics.median(rapports)
        q1, q3 = _quartiles(rapports)
        dans = sum(1 for ligne in ls if ligne["dans_le_critere"]) / len(ls)
        c1 = MEDIANE_ADMISE[0] <= mediane <= MEDIANE_ADMISE[1]
        c2 = dans >= PART_DANS_LE_CRITERE_MIN
        rendu[nom] = {
            "n": len(ls), "jugee": nom == "ensemble" or len(ls) >= CLASSE_JUGEE_A_PARTIR_DE,
            "mediane": mediane, "q1": q1, "q3": q3, "min": rapports[0], "max": rapports[-1],
            "ecart_interquartile_sur_mediane": (q3 - q1) / mediane if mediane else math.inf,
            "part_dans_le_critere": dans,
            "part_dans_la_fourchette": sum(1 for ligne in ls if ligne["dans_la_fourchette"]) / len(ls),
            "part_entre_x05_et_x2": sum(1 for r in rapports if FACTEUR_2[0] <= r <= FACTEUR_2[1]) / len(ls),
            "C1": c1, "C2": c2, "tient": c1 and c2,
        }
    return rendu


# ── Le calcul ──────────────────────────────────────────────────────────────────────────────────────────────────────
def preparer_la_meteo(batiments: List[Dict[str, Any]]) -> None:
    """Les météos, une fois chacune et l'une après l'autre, avant les calculs en parallèle (le cache est partagé)."""
    from rayflect import cache
    from rayflect.io import climats, meteo

    for lat, lon, annee in sorted({(b["point"][0], b["point"][1], b["compteur"]["annee"]) for b in batiments}):
        chemin, controle = meteo.preparer(lat, lon, cache.dossier("meteo"))
        if not controle.bon:
            raise RuntimeError(f"année type inutilisable en ({lat}, {lon}) : {controle.defauts}")
        climats.preparer(annee, lat, lon, chemin, cache.dossier("meteo"))


def calculer(b: Dict[str, Any], sortie: Path) -> Dict[str, Any]:
    """Un bâtiment : son étude écrite, jouée, et son besoin de chauffage lu."""
    from rayflect import etude, lieu

    def sans_geocodeur(un_lieu, *_a, **_k):
        # La commune et le département sont ceux du banc : aucun géocodeur n'est appelé. L'altitude reste inconnue :
        # elle ne sert qu'à la température de base, qui ne change pas le besoin de l'année.
        un_lieu.commune, un_lieu.code_commune, un_lieu.departement = b["commune_nom"], b["commune"], b["commune"][:2]
        return un_lieu

    lieu.completer = sans_geocodeur
    dossier = sortie / b["id"]
    dossier.mkdir(parents=True, exist_ok=True)
    texte, provenances = fiche(b)
    (dossier / "etude.toml").write_text(texte, encoding="utf-8")
    journal = []
    bilan = etude.calculer(etude.lire(dossier / "etude.toml"), dossier / "calcul", dire=journal.append)
    postes: Dict[str, int] = {}
    for poste in bilan["bilan_de_chaleur"][SCENARIO]["postes"]:
        postes[poste["poste"]] = postes.get(poste["poste"], 0) + poste["kwh"]
    return {"id": b["id"], "besoin_kwh": bilan["chauffage_kwh"][SCENARIO], "provenances": provenances,
            "bilan_de_chaleur_kwh": postes, "hypotheses": bilan["hypotheses"],
            "duree_s": round(sum(bilan["duree_s"].values()) if isinstance(bilan["duree_s"], dict) else bilan["duree_s"])}


def _un(arguments: Tuple[Dict[str, Any], str]) -> Dict[str, Any]:
    b, sortie = arguments
    try:
        return calculer(b, Path(sortie))
    except Exception as erreur:  # noqa: BLE001  un bâtiment en échec se dit, il n'arrête pas le banc
        return {"id": b["id"], "erreur": f"{type(erreur).__name__}: {erreur}"[:500]}


def tableau(lignes: List[Dict[str, Any]], verdict: Dict[str, Dict[str, Any]]) -> str:
    sortie = [f"{'bâtiment':<24}{'classe':<10}{'commune':<26}{'construit':>10}{'relevé':>8}{'calculé':>11}"
              f"{'mesuré':>11}{'fourchette':>21}{'rapport':>9}  critère"]
    for ligne in lignes:
        forme = "{:>11.0f}" if ligne["classe"] == "logement" else "{:>11.1f}"
        sortie.append(f"{ligne['id']:<24}{ligne['classe']:<10}{ligne['commune'][:25]:<26}{ligne['annee_construction']:>10}"
                      f"{ligne['annee_du_releve']:>8}" + forme.format(ligne["calcule"]) + forme.format(ligne["mesure"])
                      + f"{ligne['mesure_bas']:>10.0f} à {ligne['mesure_haut']:<8.0f}{ligne['rapport']:>9.2f}  "
                      + ("oui" if ligne["dans_le_critere"] else "non"))
    sortie.append("logement : kWh PCS par an pour l'immeuble ; bureau : kWh PCS par an et par m²")
    for nom, v in verdict.items():
        sortie.append(f"\n{nom} ({v['n']} bâtiments{'' if v['jugee'] else ', rapporté, non jugé'}) : médiane {v['mediane']:.2f}"
                      f" (C1 {'tenu' if v['C1'] else 'NON TENU'}), quartiles {v['q1']:.2f} et {v['q3']:.2f}, de "
                      f"{v['min']:.2f} à {v['max']:.2f} ; dans le critère {100 * v['part_dans_le_critere']:.0f} % (C2 "
                      f"{'tenu' if v['C2'] else 'NON TENU'}) ; dans la fourchette du compteur "
                      f"{100 * v['part_dans_la_fourchette']:.0f} % ; entre ×0,5 et ×2 {100 * v['part_entre_x05_et_x2']:.0f} %")
    return "\n".join(sortie) + "\n"


def main(argv: List[str]) -> int:
    options = {"--seulement", "--banc"}
    arguments = [a for i, a in enumerate(argv[1:], 1) if not a.startswith("--") and argv[i - 1] not in options]
    sortie = Path(arguments[0]).resolve() if arguments else (ICI / "sorties" / "consommations_mesurees").resolve()
    banc = lire_banc(Path(argv[argv.index("--banc") + 1])) if "--banc" in argv else lire_banc()
    batiments = banc["batiments"]
    if "--seulement" in argv:
        voulus = set(argv[argv.index("--seulement") + 1].split(","))
        batiments = [b for b in batiments if b["id"] in voulus]
    sortie.mkdir(parents=True, exist_ok=True)
    preparer_la_meteo(batiments)
    with ProcessPoolExecutor(max_workers=CALCULS_A_LA_FOIS) as file:
        calcules = list(file.map(_un, [(b, str(sortie)) for b in batiments]))
    par_id = {c["id"]: c for c in calcules}
    erreurs = {i: c["erreur"] for i, c in par_id.items() if "erreur" in c}
    lignes = [comparer(b, par_id[b["id"]]["besoin_kwh"]) for b in batiments if b["id"] not in erreurs]
    verdict = juger(lignes) if lignes else {}
    (sortie / "resultats.json").write_text(json.dumps(
        {"lignes": lignes, "verdict": verdict, "erreurs": erreurs, "calculs": calcules}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    texte = tableau(lignes, verdict)
    (sortie / "tableau.txt").write_text(texte, encoding="utf-8")
    print(texte)
    for i, e in erreurs.items():
        print(f"EN ÉCHEC {i} : {e}")
    return 0 if verdict.get("ensemble", {}).get("tient") and not erreurs else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
