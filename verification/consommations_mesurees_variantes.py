"""Les causes de l'écart calculé contre mesuré, une à une : le même sous-banc, une hypothèse changée à la fois.

Le plan (sous-banc, variantes, valeurs, sources) est écrit AVANT le calcul dans les parties 7 et 8 de
`verification/consommations_mesurees/LISEZMOI.md` ; ce module l'applique, et rien d'autre. Chaque variante passe par
les clés d'étude de Rayflect ([usage_regle], [parois], [ponts_thermiques]) ; la variante e seule se fait à la main,
hors Rayflect, sur le gaz calculé. Rien n'est réglé pour rapprocher le calcul du compteur.

La base est le premier passage du banc (`consommations_mesurees.py`, même code, mêmes fiches), lu dans son
`resultats.json` : elle n'est pas rejouée.

Usage :
    python verification/consommations_mesurees_variantes.py [--seulement a,b] [--base chemin/resultats.json]
    -> verification/sorties/consommations_mesurees_variantes/resultats.json et tableau.txt

Au plus 2 calculs EnergyPlus à la fois.
"""

from __future__ import annotations

import json
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import consommations_mesurees as banc  # noqa: E402

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "sorties" / "consommations_mesurees_variantes"
BASE = ICI / "sorties" / "consommations_mesurees" / "resultats.json"

ANNEE_DE_COUPURE = 1975                 # avant 1975, et 1975 et après
PAR_GROUPE = (3, 2)                     # le groupe le plus nombreux de la classe en donne 3, l'autre 2
VARIANTES_JOUEES = ("a", "b", "c", "d", "f", "tout", "g", "tout_g")
VARIANTES = ("base", "a", "b", "c", "d", "e", "f", "tout", "g", "tout_g")
ENSEMBLES = {"tout": "abcdef", "tout_g": "abcdefg"}       # tout + g : partie 8

APPORTS_DIVISES_PAR = 2.0               # a : [H]
CONSIGNE_C = 21.0                       # b : [S] 3CL-DPE 2021, §6, p. 43, « comportement dépensier »
AIR_NEUF_VMC_1982_M3_H_M2_HAB = 1.97    # c : [S] 3CL-DPE 2021, §4, p. 40, VMC SF autoréglable < 1982
# e : [S] 3CL-DPE 2021, §12.1 à 12.3, p. 76 ; [H] le choix des lignes
RE = 0.95                               # « autres équipements » : radiateurs à eau
RD = {True: 0.90, False: 0.85}          # récent : collectif moyenne ou basse température isolé ; ancien : haute T, non isolé
RR = {True: 0.95, False: 0.90}          # récent : radiateur avec robinet thermostatique ; ancien : sans
GROUPES = (("logement", False), ("logement", True), ("bureau", False), ("bureau", True))


def lettres_de(variante: str) -> set:
    """Les hypothèses qu'une variante change : la sienne, ou toutes celles de l'ensemble."""
    return set(ENSEMBLES[variante]) if variante in ENSEMBLES else {variante}


def recent(b: Dict[str, Any]) -> bool:
    return b["annee_construction"] >= ANNEE_DE_COUPURE


def nom_du_groupe(classe: str, est_recent: bool) -> str:
    return f"{classe}, {'1975 et après' if est_recent else 'avant 1975'}"


def sous_banc(batiments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Par classe et par groupe de période, les plus petits planchers modélisés : 3 du groupe le plus nombreux, 2 de
    l'autre (à égalité de nombre, 3 des récents). Le rapport du premier passage n'entre pas dans le choix."""
    choisis: List[Dict[str, Any]] = []
    for classe in ("logement", "bureau"):
        groupes = {g: sorted((b for b in batiments if b["classe"] == classe and recent(b) == g),
                             key=lambda b: (banc.plancher_calcule(b), b["id"])) for g in (False, True)}
        grand = True if len(groupes[True]) >= len(groupes[False]) else False
        choisis += groupes[grand][:PAR_GROUPE[0]] + groupes[not grand][:PAR_GROUPE[1]]
    return choisis


def surface_utile(b: Dict[str, Any]) -> float:
    """La surface où vivent les occupants : habitable (logement) ou celle du DPE (bureau), en m² [S]."""
    return b["dpe"]["surface_habitable_m2"] if b["classe"] == "logement" else b["compteur"]["surface_m2"]


def periode_voisine(b: Dict[str, Any]) -> str:
    """d : la période précédente pour le bâti de 1975 et après, 1975-1988 pour le bâti d'avant."""
    ordre = [p for _, p in banc.PERIODES]
    la_sienne = banc.periode(b["annee_construction"])
    return ordre[max(0, ordre.index(la_sienne) - 1)] if recent(b) else "1975_1988"


def n50_de_la_periode_precedente(b: Dict[str, Any]) -> Tuple[float, str]:
    """c : la perméabilité sous 4 Pa de la période précédente (avant 1948 garde la sienne), en n50 du bâtiment entier,
    par la formule de Rayflect : n50 V = Q4Pa × A / (4/50)^(2/3), A les murs exposés et le toit (rayflect.hypotheses)."""
    from rayflect import hypotheses

    ordre = [p for _, p in banc.PERIODES]
    la_sienne = banc.periode(b["annee_construction"])
    precedente = ordre[max(0, ordre.index(la_sienne) - 1)]
    q4pa = hypotheses.Q4PA_PAR_PERIODE[precedente]
    p = b["pave"]
    murs = sum((p["longueur_m"] if rang % 2 == 0 else p["largeur_m"]) * b["hauteur_m"]
               for rang, s in enumerate(p["secteurs"]) if s not in p["mitoyennes"])
    toit = p["longueur_m"] * p["largeur_m"]
    volume = toit * b["hauteur_m"]
    n50 = q4pa * (murs + toit) / ((4.0 / 50.0) ** hypotheses.EXPOSANT_DE_FUITE * volume)
    return round(n50, 3), f"Q4Pa {q4pa:g} m³/h.m² de la période {precedente} [S 3CL §4 ; H la période]"


def reglages(b: Dict[str, Any], variante: str) -> Tuple[Dict[str, Dict[str, float]], List[str]]:
    """Les tables d'étude que la variante ajoute à la fiche du bâtiment, et ce qu'il faut en dire."""
    from rayflect import hypotheses

    usage = hypotheses.USAGES["logement" if b["classe"] == "logement" else "bureau"]
    lettres = lettres_de(variante)
    usage_regle: Dict[str, float] = {}
    parois: Dict[str, float] = {}
    dits: List[str] = []
    part = surface_utile(b) / banc.plancher_calcule(b)
    apports = usage.apports_w_m2
    if "a" in lettres:
        apports /= APPORTS_DIVISES_PAR
        dits.append(f"a : apports {usage.apports_w_m2:g} / {APPORTS_DIVISES_PAR:g} [H]")
    if "f" in lettres:
        apports *= part
        dits.append(f"f : apports et air neuf × {part:.3f} (surface {surface_utile(b):g} m² [S] / plancher "
                    f"{banc.plancher_calcule(b):.0f} m² [D])")
    if lettres & {"a", "f"}:
        usage_regle["apports_w_m2"] = round(apports, 3)
    if "c" in lettres and b["classe"] == "logement":
        usage_regle["air_neuf_m3_h_m2"] = round(AIR_NEUF_VMC_1982_M3_H_M2_HAB * part, 3)
        dits.append(f"c : air neuf {AIR_NEUF_VMC_1982_M3_H_M2_HAB:g} m³/h par m² habitable × {part:.3f} [S 3CL §4]")
    elif "f" in lettres:
        usage_regle["air_neuf_m3_h_m2"] = round(usage.air_neuf_m3_h_m2 * part, 3)
    if "b" in lettres:
        usage_regle["chauffage_c"] = CONSIGNE_C
        dits.append(f"b : consigne {CONSIGNE_C:g} °C [S 3CL, comportement dépensier]")
    if "c" in lettres:
        parois["n50"], dit = n50_de_la_periode_precedente(b)
        dits.append(f"c : n50 {parois['n50']:g} /h, {dit}")
    if "d" in lettres:
        voisine = periode_voisine(b)
        valeurs = hypotheses.parois_de_la_periode(voisine)
        for cle in ("u_mur", "u_toit", "u_plancher", "u_vitrage", "g_vitrage"):
            parois[cle] = valeurs[cle]
        dits.append(f"d : parois de la période {voisine} (zone H2) [S 3CL ; H le décalage]")
    tables: Dict[str, Dict[str, Any]] = {}
    if "g" in lettres:
        tables["ponts_thermiques"] = {"logements": b["logements"]} if b["classe"] == "logement" else {}
        dits.append("g : ponts thermiques de la 3CL" + (f", {b['logements']} logements [S BDNB]"
                                                         if b["classe"] == "logement" else ""))
    if usage_regle:
        tables["usage_regle"] = usage_regle
    if parois:
        tables["parois"] = parois
    return tables, dits


def fiche(b: Dict[str, Any], variante: str) -> Tuple[str, List[str]]:
    """La fiche du premier passage, et les tables de la variante, posées avant le scénario."""
    texte, provenances = banc.fiche(b)
    tables, dits = reglages(b, variante)
    ajout = "".join(f"[{nom}]\n" + "".join(f"{cle} = {valeur!r}\n" for cle, valeur in valeurs.items())
                    for nom, valeurs in tables.items())
    debut, fin = texte.split("[[scenario]]", 1)
    if "ponts_thermiques" in tables:            # g : la table remplace le « false » du premier passage
        debut = debut.replace("ponts_thermiques = false\n", "")
    return debut + ajout + "[[scenario]]" + fin, provenances + dits


def facteur_e(b: Dict[str, Any]) -> float:
    """e : Re × Rd × Rr d'une chaufferie collective (logement) ; 1 pour un bureau."""
    if b["classe"] != "logement":
        return 1.0
    return RE * RD[recent(b)] * RR[recent(b)]


def gaz(b: Dict[str, Any], besoin_kwh: float, variante: str) -> float:
    """Le gaz calculé, dans l'unité de comparaison de la classe, avec e et la surface de f quand la variante les a."""
    valeur = banc.gaz_calcule(b, besoin_kwh)
    lettres = lettres_de(variante)
    if "e" in lettres:
        valeur /= facteur_e(b)
    if "f" in lettres and b["classe"] == "bureau":
        valeur *= banc.plancher_calcule(b) / surface_utile(b)
    return valeur


def calculer(arguments: Tuple[Dict[str, Any], str, str]) -> Dict[str, Any]:
    """Un bâtiment dans une variante : son étude écrite, jouée, et son besoin de chauffage lu."""
    b, variante, sortie = arguments
    try:
        from rayflect import etude, lieu

        def sans_geocodeur(un_lieu, *_a, **_k):
            un_lieu.commune, un_lieu.code_commune, un_lieu.departement = b["commune_nom"], b["commune"], b["commune"][:2]
            return un_lieu

        lieu.completer = sans_geocodeur
        dossier = Path(sortie) / variante / b["id"]
        dossier.mkdir(parents=True, exist_ok=True)
        texte, provenances = fiche(b, variante)
        (dossier / "etude.toml").write_text(texte, encoding="utf-8")
        bilan = etude.calculer(etude.lire(dossier / "etude.toml"), dossier / "calcul", dire=lambda *_: None)
        postes: Dict[str, int] = {}
        for poste in bilan["bilan_de_chaleur"][banc.SCENARIO]["postes"]:
            postes[poste["poste"]] = postes.get(poste["poste"], 0) + poste["kwh"]
        duree = bilan["duree_s"]
        ponts = [ligne for ligne in bilan.get("changements", {}).get(banc.SCENARIO, [])
                 if ligne.lstrip().startswith(("ponts thermiques", "plancher", "refend", "menuiserie", "isolation"))]
        return {"id": b["id"], "variante": variante, "besoin_kwh": bilan["chauffage_kwh"][banc.SCENARIO],
                "provenances": provenances, "bilan_de_chaleur_kwh": postes, "ponts_thermiques": ponts,
                "duree_s": round(sum(duree.values()) if isinstance(duree, dict) else duree)}
    except Exception as erreur:  # noqa: BLE001  un calcul en échec se dit, il n'arrête pas les autres
        return {"id": b["id"], "variante": variante, "erreur": f"{type(erreur).__name__}: {erreur}"[:500]}


def resumer(batiments: List[Dict[str, Any]], besoins: Dict[Tuple[str, str], float]) -> Dict[str, Any]:
    """Par variante : le rapport de chaque bâtiment, la médiane de chaque groupe, la part dans le critère."""
    rendu: Dict[str, Any] = {}
    for variante in VARIANTES:
        jouee = "base" if variante == "e" else variante
        rapports: Dict[str, Optional[float]] = {}
        for b in batiments:
            besoin = besoins.get((jouee, b["id"]))
            if besoin is None:
                rapports[b["id"]] = None
                continue
            rapports[b["id"]] = gaz(b, besoin, variante) / banc.part_chauffage(b)["central"]
        medianes = {}
        for classe, est_recent in GROUPES:
            valeurs = [rapports[b["id"]] for b in batiments if b["classe"] == classe and recent(b) == est_recent
                       and rapports[b["id"]] is not None]
            medianes[nom_du_groupe(classe, est_recent)] = statistics.median(valeurs) if valeurs else None
        connus = [r for r in rapports.values() if r is not None]
        dedans = sum(banc.DANS_LE_CRITERE[0] <= r <= banc.DANS_LE_CRITERE[1] for r in connus)
        rendu[variante] = {"rapports": rapports, "medianes": medianes, "dans_le_critere": dedans, "sur": len(connus)}
    return rendu


def tableau(batiments: List[Dict[str, Any]], resume: Dict[str, Any]) -> str:
    groupes = [nom_du_groupe(c, r) for c, r in GROUPES]
    lignes = ["variante  " + "  ".join(f"{g:>26}" for g in groupes) + "   dans le critère"]
    for variante, r in resume.items():
        cases = [f"{r['medianes'][g]:26.2f}" if r["medianes"][g] is not None else f"{'?':>26}" for g in groupes]
        lignes.append(f"{variante:8}  " + "  ".join(cases) + f"   {r['dans_le_critere']} sur {r['sur']}")
    lignes += ["", "rapport calculé / mesuré, bâtiment par bâtiment :",
               "bâtiment                  " + " ".join(f"{v:>6}" for v in resume)]
    for b in batiments:
        cases = [f"{resume[v]['rapports'][b['id']]:6.2f}" if resume[v]["rapports"][b["id"]] is not None else f"{'?':>6}"
                 for v in resume]
        lignes.append(f"{b['id']:24}  " + " ".join(cases))
    return "\n".join(lignes) + "\n"


def main(argv: List[str]) -> int:
    variantes = VARIANTES_JOUEES
    if "--seulement" in argv:
        variantes = tuple(v for v in argv[argv.index("--seulement") + 1].split(",") if v in VARIANTES_JOUEES)
    chemin_base = Path(argv[argv.index("--base") + 1]) if "--base" in argv else BASE
    batiments = sous_banc(banc.lire_banc()["batiments"])
    base = json.loads(chemin_base.read_text(encoding="utf-8"))
    besoins: Dict[Tuple[str, str], float] = {("base", c["id"]): c["besoin_kwh"] for c in base["calculs"] if "besoin_kwh" in c}
    SORTIE.mkdir(parents=True, exist_ok=True)
    deja = SORTIE / "calculs.json"
    calculs: List[Dict[str, Any]] = json.loads(deja.read_text(encoding="utf-8")) if deja.exists() else []
    faits = {(c["variante"], c["id"]) for c in calculs if "besoin_kwh" in c}
    calculs = [c for c in calculs if "besoin_kwh" in c]
    banc.preparer_la_meteo(batiments)
    # Les plus longs d'abord (les logements, les plus grands planchers) : les 2 calculs finissent ensemble.
    a_faire = sorted(((b, v, str(SORTIE)) for v in variantes for b in batiments if (v, b["id"]) not in faits),
                     key=lambda t: -banc.plancher_calcule(t[0]) * (10 if t[0]["classe"] == "logement" else 1))
    with ProcessPoolExecutor(max_workers=banc.CALCULS_A_LA_FOIS) as file:
        for c in file.map(calculer, a_faire):
            calculs.append(c)
            deja.write_text(json.dumps(calculs, ensure_ascii=False, indent=1), encoding="utf-8")
            print(c["variante"], c["id"], c.get("besoin_kwh", c.get("erreur")), c.get("duree_s", ""), flush=True)
    for c in calculs:
        if "besoin_kwh" in c:
            besoins[(c["variante"], c["id"])] = c["besoin_kwh"]
    resume = resumer(batiments, besoins)
    (SORTIE / "resultats.json").write_text(json.dumps(
        {"sous_banc": [b["id"] for b in batiments], "resume": resume,
         "erreurs": [c for c in calculs if "erreur" in c]}, ensure_ascii=False, indent=1), encoding="utf-8")
    texte = tableau(batiments, resume)
    (SORTIE / "tableau.txt").write_text(texte, encoding="utf-8")
    print(texte)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
