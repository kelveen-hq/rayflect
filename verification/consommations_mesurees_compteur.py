"""Ticket 7 : les logements récents restent 2 fois sous leur compteur. 3 pistes, côté compteur, mesurées une à une.

Le plan (le point de départ, les 3 pistes, leurs valeurs, leurs sources, le critère qui dira si une piste explique
quelque chose) est écrit AVANT le calcul dans la partie 9 de `verification/consommations_mesurees/LISEZMOI.md` ; ce
module l'applique, et rien d'autre. Aucune valeur de Rayflect ne change : les 3 pistes jouent sur ce que le compteur
mesure (eau chaude, périmètre, année), pas sur le calcul.

- Piste 1 : le retrait de l'eau chaude collective par la consommation conventionnelle de la 3CL-DPE 2021 (§11, §13.2.2,
  §14.1.2, §18.2), au lieu de la fourchette [H] de la partie 4.
- Piste 2 : le rattachement du point de livraison au groupe de bâtiments, « sûr » ou « douteux », par une règle écrite
  avant (l'adresse, la parcelle), dans l'export de la BDNB.
- Piste 3 : le gaz des mêmes immeubles de 2018 à 2025 (données locales de l'énergie du SDES, à l'adresse), corrigé des
  degrés-jours, contre 2020.

Les calculs de Rayflect sont ceux du banc : la base (`consommations_mesurees.py`, sans ponts thermiques), et ceux que
main a changés, rejoués par `--depart` : g (les ponts de la 3CL, le défaut d'aujourd'hui) sur les 8 logements de 1975 et
après, « tout + g » sur les 3 du sous-banc.

Usage :
    python verification/consommations_mesurees_compteur.py --depart [dossier court]    # les calculs de main (EnergyPlus)
    python verification/consommations_mesurees_compteur.py --telecharger               # SDES 2018 à 2025 et degrés-jours
    python verification/consommations_mesurees_compteur.py --bdnb <export_csv_dep33.zip>   # le rattachement (piste 2)
    python verification/consommations_mesurees_compteur.py                             # les 3 pistes, le tableau
    -> verification/sorties/consommations_mesurees_compteur/ (resultats.json, tableau.txt)

Ce qui se télécharge (avec `--telecharger`, une fois) : 5 communes × 8 années du fichier gaz à l'adresse du SDES, par
l'API de son catalogue, filtrées sur le nom de la commune ; une série de températures journalières d'Open-Meteo au
point de Bordeaux du banc. Ces fichiers portent des adresses : ils restent dans `verification/sorties/`, hors du dépôt.
"""

from __future__ import annotations

import csv
import io
import json
import math
import statistics
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import consommations_mesurees as banc  # noqa: E402
import consommations_mesurees_variantes as variantes  # noqa: E402

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "sorties" / "consommations_mesurees_compteur"
BASE = ICI / "sorties" / "consommations_mesurees" / "resultats.json"
ANNEE_DE_COUPURE = 1975

# ── Piste 1 : la consommation d'eau chaude de la 3CL-DPE 2021 (LISEZMOI, partie 9) ──────────────────────────────────
SOURCE_3CL = ("3CL-DPE 2021, annexe 1 de l'arrêté du 31 mars 2021, version consolidée d'octobre 2021 "
              "(rt-re-batiment.developpement-durable.gouv.fr), lue le 10/12/2026")
TEFS_H2C = (9.8, 9.5, 10.2, 11.3, 14.9, 17.5, 19.8, 19.8, 19.7, 17.7, 14.0, 9.8)    # [S] §18.2, p. 123, ≤ 400 m
TEFS_H2B = (9.0, 6.8, 8.7, 9.6, 12.9, 15.3, 17.8, 18.0, 18.1, 15.5, 12.4, 9.2)       # [S] §18.2, p. 123, ≤ 400 m
TEFS_PAR_ZONE = {"H2c": TEFS_H2C, "H2b": TEFS_H2B}
ZONE_DU_DEPARTEMENT = {"33": "H2c", "44": "H2b"}                                    # [S] zones climatiques de la RT
JOURS_OCCUPES = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 24)                   # [S] §11.1, p. 72
LITRES_PAR_JOUR = {"conventionnel": 56.0, "depensier": 79.0}                        # [S] §11.1, p. 71
RD_COLLECTIF = {"basse": 0.83, "centrale": 0.55, "haute": 0.28}   # [S] §11.5.2, p. 74 : avec traçage, isolé, non isolé
HEURES_ECS = 1790.0                     # [S] §14.1, p. 93 : heures annuelles de fonctionnement de l'ECS
PN_W_PAR_M2 = 60.0                      # [H] puissance de la chaudière par m² habitable
VS_LITRES_PAR_LOGEMENT = 25.0           # [H] volume de stockage
# Les 3 retraits joués : (litres par jour, ligne de Rd). « basse » retire le moins, donc laisse le plus de chauffage.
RETRAITS_3CL = {"basse": ("conventionnel", "basse"), "centrale": ("conventionnel", "centrale"),
                "haute": ("depensier", "haute")}


def nadeq_collectif(sh: float, logements: int) -> float:
    """Le nombre d'adultes équivalents d'un immeuble collectif [S : §11.1, p. 71]."""
    shmoy = sh / logements
    if shmoy < 10:
        nmax = 1.0
    elif shmoy < 50:
        nmax = 1.75 - 0.01875 * (50 - shmoy)
    else:
        nmax = 0.035 * shmoy
    return logements * nmax if nmax < 1.75 else logements * (1.75 + 0.3 * (nmax - 1.75))


def besoin_ecs_wh(sh: float, logements: int, litres: float, zone: str = "H2c") -> float:
    """Becs, en Wh par an [S : §11.1, p. 72], dans la zone climatique (H2c : Gironde ; H2b : Loire-Atlantique)."""
    n = nadeq_collectif(sh, logements)
    return sum(1.163 * n * litres * (40.0 - t) * j for t, j in zip(TEFS_PAR_ZONE[zone], JOURS_OCCUPES))


def chaudiere(generateur: str, annee: int, pn_kw: float) -> Tuple[float, float]:
    """(Rpn, QP0 en W) d'une chaudière gaz par défaut [S : §13.2.2, p. 86] ; l'âge est l'année de construction [H]."""
    g = (generateur or "").lower()
    lg = math.log10(pn_kw)

    def qp0_2016(e: float = 1.75, f: float = -0.55) -> float:      # « présence de ventilateur » [H]
        return pn_kw * (e + f * lg) / 100.0 * 1000.0

    if "condensation" in g:
        if annee < 2016:
            return (91.0 + lg) / 100.0, 0.01 * pn_kw * 1000.0
        if pn_kw <= 70:
            return (91.0 + 3 * lg) / 100.0, 0.005 * pn_kw * 1000.0
        if pn_kw <= 400:
            return (94.0 + lg) / 100.0, 0.003 * pn_kw * 1000.0
        return 0.966, 0.003 * pn_kw * 1000.0        # [H] QP0 au-delà de 400 kW : la case gaz est vide, 0,3 % du fioul
    if "basse temperature" in g:
        rpn = (87.5 + 1.5 * lg) / 100.0
        if annee < 2016:
            return rpn, (0.012 if annee <= 2000 else 0.01) * pn_kw * 1000.0
        return rpn, qp0_2016()
    rpn = (84.0 + 2 * lg) / 100.0                     # standard, classique, ou inconnu
    for jusqu_a, part in ((1980, 0.04), (1985, 0.02), (1990, 0.015), (2000, 0.012), (2015, 0.01)):
        if annee <= jusqu_a:
            return rpn, part * pn_kw * 1000.0
    return rpn, qp0_2016()


def retrait_3cl(b: Dict[str, Any], cas: str = "centrale") -> Dict[str, float]:
    """La consommation d'eau chaude conventionnelle de l'immeuble, en kWh PCS par an, et ses termes."""
    from rayflect import energie

    litres, ligne = RETRAITS_3CL[cas]
    sh, n = b["dpe"]["surface_habitable_m2"], b["logements"]
    becs = besoin_ecs_wh(sh, n, LITRES_PAR_JOUR[litres], ZONE_DU_DEPARTEMENT[b["commune"][:2]])
    pn_kw = PN_W_PAR_M2 * sh / 1000.0
    rpn, qp0_w = chaudiere(b["dpe"]["generateur"], b["annee_construction"], pn_kw)
    qgw = 67662.0 * (VS_LITRES_PAR_LOGEMENT * n) ** 0.55                 # [S] §11.6.1, p. 74
    rg_rs = 1.0 / (1.0 / rpn + (HEURES_ECS * qp0_w + qgw) / becs)          # [S] §14.1.2, p. 94
    rd = RD_COLLECTIF[ligne]
    cecs_pci = becs / (rd * rg_rs) / 1000.0
    return {"becs_kwh": becs / 1000.0, "rd": rd, "rg_rs": rg_rs, "kwh_pcs": cecs_pci * energie.PCS_SUR_PCI_DU_GAZ}


def mesure(b: Dict[str, Any], retrait: str = "partie_4", kwh: Optional[float] = None) -> float:
    """La part chauffage centrale du compteur : retrait de la partie 4 (25 kWh PCS/m² habitable) ou de la 3CL."""
    m = b["compteur"]["kwh"] if kwh is None else kwh
    if not b["eau_chaude_au_gaz"]:
        return m
    if retrait == "partie_4":
        return m - banc.EAU_CHAUDE_LOGEMENT_KWH_PCS_M2[1] * b["dpe"]["surface_habitable_m2"]
    return m - retrait_3cl(b, retrait)["kwh_pcs"]


def recent(b: Dict[str, Any]) -> bool:
    return b["annee_construction"] >= ANNEE_DE_COUPURE


# ── Les calculs de Rayflect : la base, et ce que main a changé ────────────────────────────────────────────────────
CHEMIN_BANC = banc.FICHIER_BANC         # `--banc` : un autre banc (la Loire-Atlantique, partie 10)


def logements() -> List[Dict[str, Any]]:
    return [b for b in banc.lire_banc(CHEMIN_BANC)["batiments"] if b["classe"] == "logement"]


def depart(dossier: Path) -> int:
    """g sur les 8 logements récents et « tout + g » sur les 3 du sous-banc, rejoués sur main (au plus 2 à la fois)."""
    batiments = banc.lire_banc(CHEMIN_BANC)["batiments"]
    recents = [b for b in batiments if b["classe"] == "logement" and recent(b)]
    # « tout + g » sur le sous-banc de la Gironde seulement ; un autre banc ne joue que g (partie 10).
    sous = {b["id"] for b in variantes.sous_banc(batiments)} if CHEMIN_BANC == banc.FICHIER_BANC else set()
    travaux = [(b, "tout_g", str(dossier)) for b in recents if b["id"] in sous] + [(b, "g", str(dossier)) for b in recents]
    travaux.sort(key=lambda t: banc.plancher_calcule(t[0]))
    dossier.mkdir(parents=True, exist_ok=True)
    fait = dossier / "calculs.json"
    calculs = json.loads(fait.read_text(encoding="utf-8")) if fait.exists() else []
    faits = {(c["variante"], c["id"]) for c in calculs if "besoin_kwh" in c}
    calculs = [c for c in calculs if "besoin_kwh" in c]
    travaux = [t for t in travaux if (t[1], t[0]["id"]) not in faits]
    banc.preparer_la_meteo(recents)
    with ProcessPoolExecutor(max_workers=banc.CALCULS_A_LA_FOIS) as file:
        for c in file.map(variantes.calculer, travaux):
            calculs.append(c)
            fait.write_text(json.dumps(calculs, ensure_ascii=False, indent=1), encoding="utf-8")
            print(c["variante"], c["id"], c.get("besoin_kwh", c.get("erreur")), c.get("duree_s"), flush=True)
    (SORTIE / "depart").mkdir(parents=True, exist_ok=True)
    (SORTIE / "depart" / "calculs.json").write_text(json.dumps(calculs, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def jeux_de_calculs() -> Dict[str, Dict[str, float]]:
    """Le besoin de chauffage de chaque logement, par jeu : base, g, tout_g."""
    jeux: Dict[str, Dict[str, float]] = {"base": {}, "g": {}, "tout_g": {}}
    for c in json.loads(BASE.read_text(encoding="utf-8"))["calculs"]:
        if "besoin_kwh" in c:
            jeux["base"][c["id"]] = c["besoin_kwh"]
    chemin = SORTIE / "depart" / "calculs.json"
    if chemin.exists():
        for c in json.loads(chemin.read_text(encoding="utf-8")):
            if "besoin_kwh" in c:
                jeux[c["variante"]][c["id"]] = c["besoin_kwh"]
    return jeux


def gaz(b: Dict[str, Any], jeu: str, besoin: float) -> float:
    """Le gaz calculé en kWh PCS : celui du banc, et pour « tout + g » le facteur e de la partie 7 en plus."""
    return variantes.gaz(b, besoin, "tout_g") if jeu == "tout_g" else banc.gaz_calcule(b, besoin)


# ── La part expliquée et le critère (partie 9) ──────────────────────────────────────────────────────────────────────
def part_expliquee(r0: float, r1: float) -> float:
    return math.log(r1 / r0) / math.log(1.0 / r0) if math.isfinite(r1) else math.inf


def mediane(valeurs: Iterable[Optional[float]]) -> Optional[float]:
    """La médiane ; un rapport infini (le retrait dépasse le compteur) y compte comme le plus grand, il n'est pas écarté."""
    v = [x for x in valeurs if x is not None]
    return statistics.median(v) if v else None


def juger_piste(recents0: float, recents1: float, temoin0: Optional[float], temoin1: Optional[float]) -> Dict[str, Any]:
    explique = abs(math.log(recents1 / recents0)) >= math.log(1.1)
    propre = None
    if temoin0 and temoin1 and math.isfinite(temoin1) and math.isfinite(recents1):
        ecart0 = abs(math.log(temoin0 / recents0))
        ecart1 = abs(math.log(temoin1 / recents1))
        propre = explique and ecart1 <= 0.9 * ecart0
    return {"r0": recents0, "r1": recents1, "part": part_expliquee(recents0, recents1), "explique": explique,
            "propre_aux_recents": propre, "temoin0": temoin0, "temoin1": temoin1}


# ── Les données du SDES et d'Open-Meteo (pistes 2 et 3) ────────────────────────────────────────────────────────────
DIDO = "https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/datafiles/"
# [S] jeu 6102466697d9291fc5ce2d70 du catalogue du SDES, fichiers « gaz naturel » à la maille adresse, lus le 10/12/2026
FICHIERS_GAZ = {
    2018: ("ccbdf5ca-638d-4a03-b827-db9c95e7ba3a", "2018-09"), 2019: ("e0811fc2-6ef6-4f64-8696-f6d272af3d6e", "2019-09"),
    2020: ("0ded317c-b17c-4384-8ddc-a0f6c6a96571", "2020-09"), 2021: ("412c3bc7-c190-4678-a6c8-9957412d5eba", "2021-09"),
    2022: ("59f446ec-0e33-4340-a807-cc8399ae8e14", "2022-09"), 2023: ("48a563c4-7dfc-41a3-88bd-ec2f34336a54", "2023-09"),
    2024: ("f68dee12-435f-40c8-bb4a-b869c598b046", "2024-09"), 2025: ("9c8cc2d0-73d2-45f9-b544-0cfba5b98f15", "2025-09")}
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
POINT_DJU = (44.85, -0.6)               # [D] le point de Bordeaux du banc
BASE_DJU_C = 18.0
ANNEES_VOISINES = (2018, 2019, 2021)    # 3a : 2020 contre elles
CLIENT = {"User-Agent": "rayflect-verification"}


def _lire_url(url: str) -> bytes:
    for essai in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=CLIENT), timeout=120) as r:
                return r.read()
        except OSError:
            if essai == 3:
                raise
            time.sleep(10 * (essai + 1))
    raise RuntimeError(url)


def telecharger() -> int:
    """Les fichiers gaz à l'adresse des communes des logements, 2018 à 2025, et les températures journalières."""
    dossier = SORTIE / "sdes"
    dossier.mkdir(parents=True, exist_ok=True)
    communes = sorted({b["commune_nom"] for b in logements()})
    for annee, (rid, millesime) in FICHIERS_GAZ.items():
        for commune in communes:
            chemin = dossier / f"gaz_{annee}_{commune}.csv"
            if chemin.exists():
                continue
            url = (f"{DIDO}{rid}/csv?millesime={millesime}&withColumnName=true&withColumnDescription=false"
                   f"&NOM_COMMUNE=eq:{urllib.parse.quote(commune)}")
            chemin.write_bytes(_lire_url(url))
            print(annee, commune, chemin.stat().st_size, flush=True)
            time.sleep(1.0)
    chemin = SORTIE / "temperatures.json"
    if not chemin.exists():
        url = (f"{ARCHIVE}?latitude={POINT_DJU[0]}&longitude={POINT_DJU[1]}&start_date=2017-01-01&end_date=2025-12-31"
               "&daily=temperature_2m_mean&timezone=Europe%2FParis&models=era5_seamless")
        chemin.write_bytes(_lire_url(url))
    return 0


def lignes_sdes(annee: int) -> List[Dict[str, str]]:
    lignes: List[Dict[str, str]] = []
    for chemin in sorted((SORTIE / "sdes").glob(f"gaz_{annee}_*.csv")):
        texte = chemin.read_bytes().decode("utf-8-sig")
        lignes += list(csv.DictReader(io.StringIO(texte), delimiter=";"))
    return lignes


def degres_jours() -> Dict[int, float]:
    """Les degrés-jours base 18 °C de chaque année, au point de Bordeaux (ERA5 par Open-Meteo)."""
    donnees = json.loads((SORTIE / "temperatures.json").read_text(encoding="utf-8"))["daily"]
    dju: Dict[int, float] = defaultdict(float)
    for jour, t in zip(donnees["time"], donnees["temperature_2m_mean"]):
        if t is not None:
            dju[int(jour[:4])] += max(0.0, BASE_DJU_C - t)
    return dict(dju)


# ── Piste 2 : ce que dit la BDNB du rattachement (lu une fois dans l'export, écrit dans sorties/) ─────────────────────
def lire_bdnb(chemin_export: Path) -> int:
    """Pour chaque logement du banc : ses adresses, les autres groupes qui les partagent, ses parcelles et leurs autres
    groupes (logements, gaz résidentiel de 2020), le RPLS. Écrit `bdnb.json` dans sorties/ (des identifiants BAN :
    hors du dépôt)."""
    import zipfile

    csv.field_size_limit(10 ** 8)
    z = zipfile.ZipFile(chemin_export)

    def lire(table: str):
        with z.open(f"csv/{table}.csv") as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", newline=""), delimiter=";")

    ids = {b["id"] for b in logements()}
    adresses: Dict[str, set] = defaultdict(set)
    for r in lire("rel_batiment_groupe_adresse"):
        if r["batiment_groupe_id"] in ids:
            adresses[r["batiment_groupe_id"]].add(r["cle_interop_adr"])
    toutes = set().union(*adresses.values()) if adresses else set()
    groupes_de_l_adresse: Dict[str, set] = defaultdict(set)
    for r in lire("rel_batiment_groupe_adresse"):
        if r["cle_interop_adr"] in toutes:
            groupes_de_l_adresse[r["cle_interop_adr"]].add(r["batiment_groupe_id"])
    parcelles: Dict[str, set] = defaultdict(set)
    for r in lire("rel_batiment_groupe_parcelle"):
        if r["batiment_groupe_id"] in ids:
            parcelles[r["batiment_groupe_id"]].add(r["parcelle_id"])
    toutes_p = set().union(*parcelles.values()) if parcelles else set()
    groupes_de_la_parcelle: Dict[str, set] = defaultdict(set)
    for r in lire("rel_batiment_groupe_parcelle"):
        if r["parcelle_id"] in toutes_p:
            groupes_de_la_parcelle[r["parcelle_id"]].add(r["batiment_groupe_id"])
    voisins = set().union(*groupes_de_la_parcelle.values(), *groupes_de_l_adresse.values()) - ids \
        if (groupes_de_la_parcelle or groupes_de_l_adresse) else set()
    utiles = ids | voisins
    nb_log = {r["batiment_groupe_id"]: banc_float(r.get("nb_log")) for r in lire("batiment_groupe_ffo_bat")
              if r["batiment_groupe_id"] in utiles}
    usage = {r["batiment_groupe_id"]: r.get("usage_niveau_1_txt") for r in lire("batiment_groupe_ffo_bat")
             if r["batiment_groupe_id"] in utiles}
    gaz_2020 = {r["batiment_groupe_id"] for r in lire("batiment_groupe_dle_gaz_multimillesime")
                if r["batiment_groupe_id"] in utiles and r["millesime"] == "2020" and (banc_float(r["conso_res"]) or 0) > 0}
    rpls = {r["batiment_groupe_id"]: banc_float(r.get("nb_log")) for r in lire("batiment_groupe_rpls")
            if r["batiment_groupe_id"] in ids}
    rendu = {}
    for gid in sorted(ids):
        autres_adresse = {a: sorted(groupes_de_l_adresse[a] - {gid}) for a in sorted(adresses[gid])}
        autres_parcelle = sorted(set().union(*(groupes_de_la_parcelle[p] for p in parcelles[gid])) - {gid}) \
            if parcelles[gid] else []
        rendu[gid] = {
            "adresses": autres_adresse,
            "parcelles": len(parcelles[gid]),
            "voisins_de_parcelle": [{"id": v, "logements": nb_log.get(v), "usage": usage.get(v), "gaz_2020": v in gaz_2020}
                                    for v in autres_parcelle],
            "logements_ffo": nb_log.get(gid), "logements_rpls": rpls.get(gid),
        }
    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / "bdnb.json").write_text(json.dumps(rendu, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"-> {SORTIE / 'bdnb.json'}")
    return 0


def banc_float(x) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def point_de_livraison(b: Dict[str, Any], bdnb: Dict[str, Any], lignes_2020: List[Dict[str, str]]) -> Optional[Dict]:
    """La ligne résidentielle du SDES de 2020 à une adresse du groupe, à 1 % du compteur du banc (R1)."""
    adresses = set(bdnb[b["id"]]["adresses"])
    for ligne in lignes_2020:
        if ligne["CODE_GRAND_SECTEUR"] == "R" and ligne["BAN_ID"] in adresses:
            kwh = float(ligne["CONSO"]) * 1000.0
            if abs(kwh - b["compteur"]["kwh"]) <= 0.01 * b["compteur"]["kwh"]:
                return {"ban_id": ligne["BAN_ID"], "kwh": kwh, "pdl": int(float(ligne["PDL"]))}
    return None


def rattachement(b: Dict[str, Any], bdnb: Dict[str, Any], pdl: Optional[Dict], sdes: bool = True) -> Dict[str, Any]:
    """R1, R2, et le classement sûr / douteux de la partie 9. Sans le fichier du SDES (`sdes` faux), R1 « à défaut »
    (note du 10/12/2026) : aucune adresse du groupe n'est rattachée à un autre groupe."""
    info = bdnb[b["id"]]
    if sdes:
        r1 = pdl is not None and not info["adresses"].get(pdl["ban_id"])
    else:
        r1 = not any(info["adresses"].values())
    sans_gaz = [v for v in info["voisins_de_parcelle"] if (v["logements"] or 0) >= 1 and not v["gaz_2020"]]
    r2 = not sans_gaz
    sh = b["dpe"]["surface_habitable_m2"]
    return {"R1": r1, "R2": r2, "sur": r1 and r2, "pdl_trouve": pdl is not None, "R1_a_defaut": not sdes,
            "adresses": len(info["adresses"]),
            "autres_groupes_a_l_adresse": (len(info["adresses"].get(pdl["ban_id"], [])) if pdl else None) if sdes
            else len(set().union(*info["adresses"].values())) if info["adresses"] else 0,
            "voisins_de_parcelle_avec_logements_sans_gaz": len(sans_gaz),
            "logements_voisins_sans_gaz": sum(v["logements"] or 0 for v in sans_gaz),
            "kwh_par_logement": b["compteur"]["kwh"] / b["logements"], "kwh_par_m2_habitable": b["compteur"]["kwh"] / sh,
            "releve_sur_dpe": b["dpe"]["releve_sur_dpe"], "logements_ffo": info["logements_ffo"],
            "logements_rpls": info["logements_rpls"]}


# ── Piste 3 : les autres années ────────────────────────────────────────────────────────────────────────────────────
def gaz_par_annee(ban_id: str) -> Dict[int, Dict[str, float]]:
    rendu = {}
    for annee in FICHIERS_GAZ:
        lignes = [x for x in lignes_sdes(annee) if x["BAN_ID"] == ban_id and x["CODE_GRAND_SECTEUR"] == "R"]
        if lignes:
            rendu[annee] = {"kwh": sum(float(x["CONSO"]) for x in lignes) * 1000.0,
                            "pdl": sum(int(float(x["PDL"])) for x in lignes)}
    return rendu


def droite(points: List[Tuple[float, float]]) -> Optional[Tuple[float, float]]:
    """(a, b) de y = a + b x par les moindres carrés ; None sous 4 points."""
    if len(points) < 4:
        return None
    mx = statistics.fmean(p[0] for p in points)
    my = statistics.fmean(p[1] for p in points)
    sxx = sum((p[0] - mx) ** 2 for p in points)
    if sxx == 0:
        return None
    pente = sum((p[0] - mx) * (p[1] - my) for p in points) / sxx
    return my - pente * mx, pente


def annees(b: Dict[str, Any], par_annee: Dict[int, Dict[str, float]], dju: Dict[int, float]) -> Dict[str, Any]:
    """3a et 3b pour un immeuble."""
    retrait = banc.EAU_CHAUDE_LOGEMENT_KWH_PCS_M2[1] * b["dpe"]["surface_habitable_m2"] if b["eau_chaude_au_gaz"] else 0.0
    corrige = {a: (v["kwh"] - retrait) * dju[2020] / dju[a] + retrait for a, v in par_annee.items() if a in dju}
    voisines = [corrige[a] for a in ANNEES_VOISINES if a in corrige]
    sh = b["dpe"]["surface_habitable_m2"]
    signatures = {}
    for nom, garde in (("2018_2021", range(2018, 2022)), ("toutes", FICHIERS_GAZ)):
        d = droite([(dju[a], par_annee[a]["kwh"]) for a in garde if a in par_annee and a in dju])
        if d:
            signatures[nom] = {"a_kwh_pcs_m2": d[0] / sh, "b_kwh_par_dju": d[1],
                               "part_fixe_2020": d[0] / (d[0] + d[1] * dju[2020]) if d[0] + d[1] * dju[2020] else None}
    return {"gaz": {a: round(v["kwh"]) for a, v in sorted(par_annee.items())},
            "pdl": {a: v["pdl"] for a, v in sorted(par_annee.items())},
            "corrige_2020": {a: round(v) for a, v in sorted(corrige.items())},
            "rapport_2020_sur_voisines": (corrige[2020] / statistics.fmean(voisines)) if voisines and 2020 in corrige else None,
            "annees_voisines": [a for a in ANNEES_VOISINES if a in corrige],
            "signature": signatures}


# ── Le tout ────────────────────────────────────────────────────────────────────────────────────────────────────────
def analyser() -> Dict[str, Any]:
    logs = logements()
    jeux = jeux_de_calculs()
    rendu: Dict[str, Any] = {"batiments": {}, "pistes": {}}
    for b in logs:
        e = {"recent": recent(b), "annee": b["annee_construction"], "eau_chaude_au_gaz": b["eau_chaude_au_gaz"],
             "sh": b["dpe"]["surface_habitable_m2"], "logements": b["logements"], "compteur_kwh": b["compteur"]["kwh"],
             "retraits": {"partie_4": banc.EAU_CHAUDE_LOGEMENT_KWH_PCS_M2[1] * b["dpe"]["surface_habitable_m2"]
                          if b["eau_chaude_au_gaz"] else 0.0},
             "rapports": {}}
        if b["eau_chaude_au_gaz"]:
            for cas in RETRAITS_3CL:
                e["retraits"][cas] = retrait_3cl(b, cas)
        for jeu, besoins in jeux.items():
            if b["id"] not in besoins:
                continue
            g = gaz(b, jeu, besoins[b["id"]])
            e["rapports"][jeu] = {r: (g / mesure(b, r) if mesure(b, r) > 0 else math.inf)
                                  for r in ("partie_4", "basse", "centrale", "haute")}
        rendu["batiments"][b["id"]] = e

    # Piste 1
    def med(jeu: str, retrait: str, recents: bool) -> Optional[float]:
        return mediane(e["rapports"][jeu][retrait] for e in rendu["batiments"].values()
                       if e["recent"] == recents and jeu in e["rapports"])

    p1 = {}
    for jeu in jeux:
        if med(jeu, "partie_4", True) is None:
            continue
        p1[jeu] = {cas: juger_piste(med(jeu, "partie_4", True), med(jeu, cas, True),
                                    med(jeu, "partie_4", False), med(jeu, cas, False)) for cas in RETRAITS_3CL}
    rendu["pistes"]["1"] = p1

    # Piste 2 et 3 : seulement si les données sont là
    bdnb_chemin = SORTIE / "bdnb.json"
    if bdnb_chemin.exists():
        bdnb = json.loads(bdnb_chemin.read_text(encoding="utf-8"))
        sdes = bool(lignes_sdes(2020)) if (SORTIE / "sdes").exists() else False
        l2020 = lignes_sdes(2020) if sdes else []
        dju = degres_jours() if (SORTIE / "temperatures.json").exists() else {}
        rendu["degres_jours"] = {a: round(v) for a, v in sorted(dju.items())}
        rendu["sdes"] = sdes
        for b in logs:
            pdl = point_de_livraison(b, bdnb, l2020) if sdes else None
            e = rendu["batiments"][b["id"]]
            e["rattachement"] = rattachement(b, bdnb, pdl, sdes)
            if pdl and dju:
                e["annees"] = annees(b, gaz_par_annee(pdl["ban_id"]), dju)
        p2 = {}
        for jeu in jeux:
            tous = [e["rapports"][jeu]["partie_4"] for e in rendu["batiments"].values() if e["recent"] and jeu in e["rapports"]]
            surs = [e["rapports"][jeu]["partie_4"] for e in rendu["batiments"].values()
                    if e["recent"] and jeu in e["rapports"] and e["rattachement"]["sur"]]
            douteux = [e["rapports"][jeu]["partie_4"] for e in rendu["batiments"].values()
                       if e["recent"] and jeu in e["rapports"] and not e["rattachement"]["sur"]]
            if not tous:
                continue
            m_tous, m_surs = mediane(tous), mediane(surs)
            p2[jeu] = {"tous": m_tous, "n_tous": len(tous), "surs": m_surs, "n_surs": len(surs),
                       "douteux": mediane(douteux), "n_douteux": len(douteux),
                       "jugee": len(surs) >= 3,
                       "explique": (len(surs) >= 3 and m_surs is not None and m_surs >= 1.25 * m_tous)}
        rendu["pistes"]["2"] = p2
    if any(e.get("annees") for e in rendu["batiments"].values()):
        r3 = [e["annees"]["rapport_2020_sur_voisines"] for e in rendu["batiments"].values()
              if e["recent"] and e.get("annees") and e["annees"]["rapport_2020_sur_voisines"]]
        t3 = [e["annees"]["rapport_2020_sur_voisines"] for e in rendu["batiments"].values()
              if not e["recent"] and e.get("annees") and e["annees"]["rapport_2020_sur_voisines"]]
        m3 = mediane(r3)
        p3 = {"recents": m3, "n_recents": len(r3), "temoin": mediane(t3), "n_temoin": len(t3),
              "explique": m3 is not None and m3 >= 1.10}
        # L'effet sur le rapport : comparer au gaz d'une année ordinaire ramenée à la météo de 2020 (la part chauffage
        # baisse du rapport de 2020 aux voisines, sur le compteur entier, retrait compris).
        if m3:
            p3["sur_le_rapport"] = {}
            for jeu in jeux:
                r0 = med(jeu, "partie_4", True)
                if r0 is None:
                    continue
                apres = []
                for e in rendu["batiments"].values():
                    if not (e["recent"] and jeu in e["rapports"] and e.get("annees")
                            and e["annees"]["rapport_2020_sur_voisines"]):
                        continue
                    m2020 = e["compteur_kwh"]
                    m_ordinaire = m2020 / e["annees"]["rapport_2020_sur_voisines"]
                    h0, h1 = m2020 - e["retraits"]["partie_4"], m_ordinaire - e["retraits"]["partie_4"]
                    apres.append(e["rapports"][jeu]["partie_4"] * h0 / h1 if h1 > 0 else math.inf)
                r1 = mediane(apres)
                if r1:
                    p3["sur_le_rapport"][jeu] = {"r0": r0, "r1": r1, "part": part_expliquee(r0, r1)}
        rendu["pistes"]["3"] = p3
    return rendu


def _medianes_par_case(lignes: List[Dict[str, Any]]) -> Dict[str, Any]:
    cases = {"logements avant 1975": lambda x: x["classe"] == "logement" and x["annee_construction"] < ANNEE_DE_COUPURE,
             "logements 1975 et après": lambda x: x["classe"] == "logement" and x["annee_construction"] >= ANNEE_DE_COUPURE,
             "bureaux avant 1975": lambda x: x["classe"] == "bureau" and x["annee_construction"] < ANNEE_DE_COUPURE,
             "bureaux 1975 et après": lambda x: x["classe"] == "bureau" and x["annee_construction"] >= ANNEE_DE_COUPURE,
             "bureaux": lambda x: x["classe"] == "bureau", "ensemble": lambda x: True}
    rendu = {}
    for nom, garde in cases.items():
        r = [x["rapport"] for x in lignes if garde(x)]
        rendu[nom] = {"n": len(r), "mediane": statistics.median(r) if r else None,
                      "dans_le_critere": sum(banc.DANS_LE_CRITERE[0] <= v <= banc.DANS_LE_CRITERE[1] for v in r)}
    return rendu


def comparer_departements() -> int:
    """La Gironde et la Loire-Atlantique côte à côte (partie 10) : base par case, g et eau chaude 3CL des récents,
    relevé / DPE, et le critère de la partie 10."""
    departements = {"33": (banc.FICHIER_BANC, ICI / "sorties" / "consommations_mesurees" / "resultats.json",
                           ICI / "sorties" / "consommations_mesurees_compteur" / "resultats.json"),
                    "44": (banc.FICHIER_BANC.with_name("banc_44.json"),
                           ICI / "sorties" / "consommations_mesurees_44" / "resultats.json",
                           ICI / "sorties" / "consommations_mesurees_compteur_44" / "resultats.json")}
    rendu: Dict[str, Any] = {}
    for dep, (chemin_banc, chemin_base, chemin_pistes) in departements.items():
        base = json.loads(chemin_base.read_text(encoding="utf-8"))
        pistes = json.loads(chemin_pistes.read_text(encoding="utf-8"))
        logs = [b for b in banc.lire_banc(chemin_banc)["batiments"] if b["classe"] == "logement"]
        rendu[dep] = {"base": _medianes_par_case(base["lignes"]), "verdict": base["verdict"],
                      "erreurs": base.get("erreurs")}
        for jeu in ("g",):
            for retrait in ("partie_4", "centrale"):
                v = [e["rapports"][jeu][retrait] for e in pistes["batiments"].values() if e["recent"] and jeu in e["rapports"]]
                rendu[dep][f"{jeu}_{retrait}"] = {"n": len(v), "mediane": statistics.median(v) if v else None}
        for retrait in ("centrale",):
            for est_recent in (True, False):
                v = [e["rapports"]["base"][retrait] for e in pistes["batiments"].values()
                     if e["recent"] == est_recent and "base" in e["rapports"]]
                rendu[dep][f"base_{retrait}_{'recents' if est_recent else 'anciens'}"] = statistics.median(v) if v else None
        for est_recent in (True, False):
            v = [b["dpe"]["releve_sur_dpe"] for b in logs if recent(b) == est_recent]
            rendu[dep][f"releve_sur_dpe_{'recents' if est_recent else 'anciens'}"] = statistics.median(v)
    r33 = rendu["33"]["base"]["logements 1975 et après"]["mediane"]
    r44 = rendu["44"]["base"]["logements 1975 et après"]["mediane"]
    q33 = r33 / rendu["33"]["base"]["logements avant 1975"]["mediane"]
    q44 = r44 / rendu["44"]["base"]["logements avant 1975"]["mediane"]
    if r33 / 1.5 <= r44 <= r33 * 1.5 and q33 / 1.5 <= q44 <= q33 * 1.5:
        verdict = "même écart : il vient du calcul ou de la méthode"
    elif r44 >= 1.5 * r33 and q44 >= 1.5 * q33:
        verdict = ("propre à la Gironde pour l'essentiel" if r44 > banc.DANS_LE_CRITERE[0]
                   else "en partie propre à la Gironde, le reste commun")
    else:
        verdict = "indécis"
    rendu["critere"] = {"r33": r33, "r44": r44, "q33": q33, "q44": q44, "verdict": verdict}
    sortie = ICI / "sorties" / "consommations_mesurees_departements.json"
    sortie.write_text(json.dumps(rendu, ensure_ascii=False, indent=1), encoding="utf-8")
    lignes = [f"{'case':28}{'Gironde':>16}{'Loire-Atlantique':>20}"]
    for case in rendu["33"]["base"]:
        a, b = rendu["33"]["base"][case], rendu["44"]["base"][case]
        f = lambda v: "-" if v["mediane"] is None else f"{v['mediane']:.2f} ({v['n']}, {v['dans_le_critere']})"  # noqa: E731
        lignes.append(f"{case:28}{f(a):>16}{f(b):>20}")
    for cle in ("g_partie_4", "g_centrale"):
        a, b = rendu["33"][cle], rendu["44"][cle]
        lignes.append(f"{'récents, ' + cle:28}{a['mediane'] or 0:>16.2f}{b['mediane'] or 0:>20.2f}")
    for cle in ("base_centrale_recents", "base_centrale_anciens", "releve_sur_dpe_recents", "releve_sur_dpe_anciens"):
        lignes.append(f"{cle:28}{rendu['33'][cle] or 0:>16.2f}{rendu['44'][cle] or 0:>20.2f}")
    lignes.append(f"critère : r33 {r33:.3f}, r44 {r44:.3f}, q33 {q33:.3f}, q44 {q44:.3f} -> {verdict}")
    print("\n".join(lignes))
    return 0


def court(gid: str) -> str:
    return gid[8:12]


def tableau(r: Dict[str, Any]) -> str:
    s = ["PISTE 1 : retrait de l'eau chaude par la 3CL (kWh PCS par m² habitable), et rapport calculé / mesuré"]
    s.append(f"{'bât.':6}{'année':>6}{'p4':>6}{'basse':>7}{'centr':>7}{'haute':>7}   rapports (p4 / basse / centrale / haute)")
    for gid, e in r["batiments"].items():
        ret = e["retraits"]
        cases = "".join(f"{(ret[c]['kwh_pcs'] if isinstance(ret.get(c), dict) else ret.get(c, 0.0)) / e['sh']:7.1f}"
                        for c in ("basse", "centrale", "haute")) if e["eau_chaude_au_gaz"] else f"{'sans eau chaude au gaz':>21}"
        rap = "  ".join(f"{j} " + "/".join(f"{x:.2f}" for x in v.values()) for j, v in e["rapports"].items())
        s.append(f"{court(gid):6}{e['annee']:>6}{ret['partie_4'] / e['sh']:6.1f}{cases}   {rap}")
    for jeu, cas in r["pistes"]["1"].items():
        for nom, v in cas.items():
            t = f", témoin {v['temoin0']:.2f} -> {v['temoin1']:.2f}" if v["temoin0"] else ""
            s.append(f"  {jeu:7} {nom:9} récents {v['r0']:.2f} -> {v['r1']:.2f}, part {100 * v['part']:+.0f} %{t} ; "
                     f"explique : {'oui' if v['explique'] else 'non'} ; propre aux récents : {v['propre_aux_recents']}")
    if "2" in r["pistes"]:
        s += ["", "PISTE 2 : rattachement du point de livraison"]
        for gid, e in r["batiments"].items():
            a = e["rattachement"]
            periode = "récent" if e["recent"] else "ancien"
            s.append(f"{court(gid):6}{e['annee']:>6} {periode:7} R1 {str(a['R1']):5} R2 {str(a['R2']):5} "
                     f"{'SÛR' if a['sur'] else 'douteux':8} pdl trouvé {str(a['pdl_trouve']):5} autres groupes à l'adresse "
                     f"{a['autres_groupes_a_l_adresse']} voisins sans gaz {a['voisins_de_parcelle_avec_logements_sans_gaz']} "
                     f"({a['logements_voisins_sans_gaz']:.0f} logements) ; {a['kwh_par_logement']:.0f} kWh/logement, "
                     f"{a['kwh_par_m2_habitable']:.0f} kWh/m² ; relevé / DPE {a['releve_sur_dpe']} ; logements FF "
                     f"{a['logements_ffo']} RPLS {a['logements_rpls']}")
        for jeu, v in r["pistes"]["2"].items():
            s.append(f"  {jeu:7} récents : tous {v['tous']:.2f} ({v['n_tous']}), sûrs "
                     f"{'-' if v['surs'] is None else format(v['surs'], '.2f')} ({v['n_surs']}), douteux "
                     f"{'-' if v['douteux'] is None else format(v['douteux'], '.2f')} ({v['n_douteux']}) ; jugée "
                     f"{v['jugee']} ; explique {v['explique']}")
        if not r.get("sdes"):
            s.append("  R1 à défaut (note du 10/12/2026) : sans le fichier du SDES, aucune adresse du groupe partagée")
    if "3" not in r["pistes"]:
        s += ["", "PISTE 3 : non jouée, les fichiers du SDES ne sont pas là (--telecharger)"]
    else:
        s += ["", f"PISTE 3 : degrés-jours base 18 : {r.get('degres_jours')}"]
        for gid, e in r["batiments"].items():
            a = e.get("annees")
            if not a:
                s.append(f"{court(gid):6} aucune année (point de livraison non retrouvé)")
                continue
            sig = "  ".join(f"{k} a {v['a_kwh_pcs_m2']:.0f} kWh/m² fixe {100 * (v['part_fixe_2020'] or 0):.0f} %"
                            for k, v in a["signature"].items())
            rap = a["rapport_2020_sur_voisines"]
            s.append(f"{court(gid):6}{e['annee']:>6} gaz {a['gaz']} pdl {a['pdl']} ; corrigé 2020 {a['corrige_2020']} ; "
                     f"2020 / voisines {'-' if rap is None else format(rap, '.3f')} {a['annees_voisines']} ; {sig}")
        p3 = r["pistes"]["3"]
        s.append(f"  récents : 2020 / voisines, médiane {p3['recents']} ({p3['n_recents']}) ; témoin {p3['temoin']} "
                 f"({p3['n_temoin']}) ; explique {p3['explique']}")
        for jeu, v in p3.get("sur_le_rapport", {}).items():
            s.append(f"  {jeu:7} rapport {v['r0']:.2f} -> {v['r1']:.2f}, part {100 * v['part']:+.0f} %")
    return "\n".join(s) + "\n"


def main(argv: List[str]) -> int:
    global CHEMIN_BANC, SORTIE, BASE
    if "--banc" in argv:
        CHEMIN_BANC = Path(argv[argv.index("--banc") + 1]).resolve()
        suffixe = CHEMIN_BANC.stem.replace("banc", "")             # banc_44 -> _44
        SORTIE = ICI / "sorties" / f"consommations_mesurees_compteur{suffixe}"
        BASE = ICI / "sorties" / f"consommations_mesurees{suffixe}" / "resultats.json"
    if "--base" in argv:
        BASE = Path(argv[argv.index("--base") + 1]).resolve()
    if "--comparer" in argv:
        return comparer_departements()
    if "--depart" in argv:
        suite = argv[argv.index("--depart") + 1:]
        return depart(Path(suite[0]).resolve() if suite and not suite[0].startswith("--") else SORTIE / "depart")
    if "--telecharger" in argv:
        return telecharger()
    if "--bdnb" in argv:
        return lire_bdnb(Path(argv[argv.index("--bdnb") + 1]))
    rendu = analyser()
    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / "resultats.json").write_text(json.dumps(rendu, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    texte = tableau(rendu)
    (SORTIE / "tableau.txt").write_text(texte, encoding="utf-8")
    print(texte)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
