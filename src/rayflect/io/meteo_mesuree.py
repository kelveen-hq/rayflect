"""Un fichier météo écrit depuis les mesures d'une station de site, complété hors des dates mesurées par l'année réelle.

POURQUOI. Un cas mesuré se rejoue sous la météo de son site, pas sous une année type : à Holzkirchen, la station de
l'expérience mesure la température, l'humidité, la pression, le vent, le global et le diffus horizontaux, le rayonnement
du ciel et la neige. Chaque cas de `verification/` réécrivait son fichier ; `ecrire` le fait une fois, et le fichier
rendu se donne à une étude par `[lieu] meteo = "chemin.epw"` (rayflect.etude le contrôle comme tout fichier donné,
`meteo.controler`, et lit son année, `horloge.annee_d_un_fichier`).

CE QUI ENTRE. Des heures mesurées, chacune un dictionnaire de grandeurs (`REQUISES`, `FACULTATIVES`), datées en heure
normale du fuseau `fuseau_h` (pas l'heure d'été) ; un rayonnement est la moyenne de l'heure. L'horodatage dit si la date
d'une heure est sa fin (« fin ») ou son début (« debut ») : c'est la question qui décale le soleil d'une heure, et
`calage_de_l_heure` la tranche sur les mesures elles-mêmes (voir plus bas).

CE QUI SORT. Un fichier EPW de 8 760 heures de l'année `annee` (365 jours : le 29 février est retiré, comme dans
`climats.annee_reelle`), chaque ligne l'heure qui FINIT à son heure, en heure normale [S : EPW Data Dictionary] :
  - aux heures mesurées complètes : les mesures. Le direct normal est tiré du global et du diffus,
    (global - diffus) / cos(zénith), le soleil pris au milieu de l'heure, borné par le rayonnement hors atmosphère, nul
    quand le soleil est à moins de 2° (son énergie alors comptée en diffus) [H] (`direct_normal`). La rosée est
    recalculée de la température et de l'humidité (`meteo._rosee`, Magnus) ;
  - ailleurs : l'année réelle d'ERA5 au point demandé (`climats.annee_reelle`, Open-Meteo, CC BY 4.0, ciel recalculé),
    écrite sur un gabarit qui garde, pour les colonnes qu'ERA5 ne donne pas (neige, albédo), les valeurs du repli ;
  - sans ERA5 (pas de réseau, année hors de la réanalyse, `completer=False`) : le repli, la même heure du premier jour
    mesuré (avant les mesures) ou du dernier (après) [H].
Une heure mesurée à laquelle manque une grandeur requise est écartée et comptée. Le rayonnement du ciel est requis
quand une heure au moins le donne ; quand aucune ne le donne, il est recalculé sur tout le fichier comme pour une année
d'ERA5 (`meteo.reparer_le_ciel`). La nébulosité, que les stations mesurent rarement, est écrite à 5 dixièmes [H] :
EnergyPlus ne s'en sert que si le rayonnement du ciel manque.

LE CALAGE DE L'HEURE. Sur les jours clairs (diffus du jour au plus 30 % du global [H]), le centre de gravité du global
dans la journée tombe au midi solaire si les dates sont au milieu des pas, `pas_min / 2` après si elles sont en fin de
pas, autant avant si elles sont au début. `calage_de_l_heure` mesure ce décalage (médiane sur les jours clairs) et dit
la convention la plus proche et l'erreur d'horloge qui reste. `ecrire` le joue sur les mesures données et le dit dans
ses remarques ; une convention qui contredit celle déclarée est dite, pas corrigée. Mesuré à Holzkirchen (hiver
2018-2019, 18 jours clairs) : +29,2 minutes au pas horaire, +4,1 au pas de 10 minutes, soit une fin de pas et une
horloge juste à 1 minute près [M : verification/maisons_jumelles.py, contrôle 1].

Ce module ne fait aucune demande lui-même : seul le complément passe par `climats.annee_reelle` (Open-Meteo), gardé dans
`dossier`.
"""

from __future__ import annotations

import datetime
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from rayflect.io import meteo

HEURES = 8760
HORODATAGES = ("fin", "debut")
# Les grandeurs d'une heure mesurée. Unités : °C, %, hPa, m/s, degrés depuis le nord, W/m² (moyenne de l'heure).
REQUISES = ("temperature_c", "humidite_pc", "pression_hpa", "vent_m_s", "direction_deg", "global_w_m2", "diffus_w_m2")
# Facultatives : le rayonnement infrarouge du ciel (W/m²), la hauteur de neige (cm), l'albédo du sol (0 à 1).
FACULTATIVES = ("ciel_w_m2", "neige_cm", "albedo")
NEBULOSITE_DIXIEMES = 5                         # [H] écrite aux heures mesurées ; EnergyPlus la lit sans ciel donné
HAUTEUR_MIN_DU_SOLEIL_DEG = 2.0                 # [H] plus bas, le direct normal est nul et le global va au diffus
FRACTION_DIFFUSE_CLAIR = 0.30                   # [H] un jour clair : diffus du jour / global du jour au plus
DRAPEAUX = "?9?9?9?9E0?9?9?9?9*9?9?9?9"         # le champ « sources et incertitudes » : non renseigné
_JOURS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


@dataclass
class FichierMesure:
    """Le fichier écrit, et ce qu'il faut en dire."""
    chemin: Path
    heures_mesurees: int            # heures de l'année prises aux mesures
    heures_completees: int          # heures de l'année prises au complément (ERA5 ou repli)
    heures_incompletes: int         # heures données auxquelles manque une grandeur requise : écartées
    heures_hors_annee: int          # heures complètes données hors de l'année (ou un 29 février) : non écrites
    complement: str                 # « era5 » ou « repli »
    complement_dit: str             # d'où viennent les heures complétées, en clair
    calage: Optional[dict]          # le résultat de `calage_de_l_heure` sur les mesures, None s'il n'a pas pu se faire
    remarques: List[str] = field(default_factory=list)


def _fuseau(fuseau_h: float) -> datetime.timezone:
    return datetime.timezone(datetime.timedelta(hours=fuseau_h))


def instants_de_l_annee(annee: int) -> List[datetime.datetime]:
    """Les 8 760 heures de l'année, chacune par l'instant qui la FINIT, en heure normale ; le 29 février est retiré.
    Le rang dans la liste est celui de la ligne du fichier EPW."""
    rendu, t = [], datetime.datetime(annee, 1, 1)
    while len(rendu) < HEURES:
        t += datetime.timedelta(hours=1)
        commence = t - datetime.timedelta(hours=1)
        if not (commence.month == 2 and commence.day == 29):
            rendu.append(t)
    return rendu


def direct_normal(fins: Sequence[datetime.datetime], global_w_m2, diffus_w_m2, pression_hpa, latitude: float,
                  longitude: float, altitude_m: float, fuseau_h: float, decalage_min: float = 30.0) -> dict:
    """Le direct normal tiré du global et du diffus horizontaux, pour des moyennes horaires qui finissent à `fins`
    (heure normale du fuseau `fuseau_h`).

    Le soleil est pris `decalage_min` avant la date (30 : au milieu d'une heure datée par sa fin). Le direct normal est
    (global - diffus) / cos(zénith), borné par le rayonnement hors atmosphère, nul quand le soleil est à moins de
    `HAUTEUR_MIN_DU_SOLEIL_DEG` au milieu de l'heure, son énergie alors comptée en diffus [H]. Rend les tableaux numpy
    « dni », « ghi », « dhi » (le diffus ainsi corrigé), « extra » et la position du soleil « soleil » (pvlib)."""
    import numpy as np
    import pandas as pd
    import pvlib

    index = pd.DatetimeIndex([t - datetime.timedelta(minutes=decalage_min) for t in fins]).tz_localize(_fuseau(fuseau_h))
    soleil = pvlib.solarposition.get_solarposition(index, latitude, longitude, altitude=altitude_m,
                                                   pressure=np.asarray(pression_hpa, dtype=float) * 100.0)
    g = np.clip(np.asarray(global_w_m2, dtype=float), 0.0, None)
    d = np.minimum(np.clip(np.asarray(diffus_w_m2, dtype=float), 0.0, None), g)
    haut = soleil["apparent_elevation"].to_numpy() > HAUTEUR_MIN_DU_SOLEIL_DEG
    cos_z = np.cos(np.radians(soleil["apparent_zenith"].to_numpy()))
    extra = pvlib.irradiance.get_extra_radiation(index).to_numpy()
    dni = np.where(haut, (g - d) / np.where(haut, cos_z, 1.0), 0.0)
    dni = np.minimum(dni, extra)
    d = np.where(haut, d, g)
    return {"dni": dni, "ghi": g, "dhi": d, "extra": extra, "soleil": soleil}


def calage_de_l_heure(dates: Sequence[datetime.datetime], global_w_m2: Sequence[Optional[float]],
                      diffus_w_m2: Sequence[Optional[float]], latitude: float, longitude: float, fuseau_h: float,
                      pas_min: float = 60.0, fraction_diffuse_claire: float = FRACTION_DIFFUSE_CLAIR) -> dict:
    """Le décalage médian (minutes) entre le centre de gravité du global des jours clairs et le midi solaire (pvlib),
    les dates prises telles qu'elles sont données (heure normale du fuseau `fuseau_h`).

    Un jour compte s'il a toutes ses valeurs (24 × 60 / `pas_min`) et si son diffus fait au plus
    `fraction_diffuse_claire` de son global. Rend {"pas_min", "jours", "decalage_min" (None sans jour clair), "min",
    "max", "horodatage" (« fin » ou « debut », le plus proche du décalage), "erreur_horloge_min" (le décalage moins
    celui qu'attend cette convention)}."""
    import pandas as pd
    import pvlib

    par_jour: Dict[datetime.date, list] = {}
    for t, g, d in zip(dates, global_w_m2, diffus_w_m2):
        # Le jour d'une valeur : 1 minute avant sa date. Pour des dates de fin de pas, c'est le jour du pas ; pour des
        # dates de début, la valeur de minuit passe au jour d'avant, une valeur de nuit, sans poids dans le centre.
        jour = (t - datetime.timedelta(minutes=1)).date()
        par_jour.setdefault(jour, []).append(None if g is None or d is None else (t, max(g, 0.0), max(d, 0.0)))
    attendu = round(24 * 60 / pas_min)
    jours = sorted(j for j, v in par_jour.items() if None not in v and len(v) == attendu)
    rendu = {"pas_min": pas_min, "jours": [], "decalage_min": None, "horodatage": None, "erreur_horloge_min": None}
    if not jours:
        return rendu
    index = pd.DatetimeIndex([datetime.datetime.combine(j, datetime.time()) for j in jours]).tz_localize(_fuseau(fuseau_h))
    transits = pvlib.solarposition.sun_rise_set_transit_spa(index, latitude, longitude)["transit"]
    decalages, retenus = [], []
    for jour, transit in zip(jours, transits):
        valeurs = par_jour[jour]
        somme_g = sum(g for _, g, _ in valeurs)
        if somme_g <= 0 or sum(d for _, _, d in valeurs) / somme_g > fraction_diffuse_claire:
            continue
        minuit = datetime.datetime.combine(jour, datetime.time())
        centre = sum((t - minuit).total_seconds() / 60.0 * g for t, g, _ in valeurs) / somme_g
        midi = (transit.tz_localize(None) - minuit).total_seconds() / 60.0
        decalages.append(centre - midi)
        retenus.append(jour)
    if not decalages:
        return rendu
    decalage = statistics.median(decalages)
    horodatage = "fin" if abs(decalage - pas_min / 2.0) < abs(decalage + pas_min / 2.0) else "debut"
    rendu.update({"jours": retenus, "decalage_min": decalage, "min": min(decalages), "max": max(decalages),
                  "horodatage": horodatage,
                  "erreur_horloge_min": decalage - (pas_min / 2.0 if horodatage == "fin" else -pas_min / 2.0)})
    return rendu


def ligne_epw(fin: datetime.datetime, v: Mapping[str, float]) -> List[str]:
    """Une ligne EPW (35 champs) pour l'heure qui finit à `fin`, heure 1 à 24 du jour où elle commence. `v` : les
    grandeurs de `REQUISES` (pression en hPa), la rosée « rosee_c » et le direct normal « direct_normal_w_m2 » ; parmi
    `FACULTATIVES`, une absente s'écrit comme manquante [S : EPW Data Dictionary]."""
    debut = fin - datetime.timedelta(hours=1)
    ciel, neige, albedo = v.get("ciel_w_m2"), v.get("neige_cm"), v.get("albedo")
    return [str(debut.year), str(debut.month), str(debut.day), str(debut.hour + 1), "0", DRAPEAUX,
            f"{v['temperature_c']:.1f}", f"{v['rosee_c']:.1f}", f"{v['humidite_pc']:.0f}",
            f"{v['pression_hpa'] * 100.0:.0f}", "9999", "9999", "9999" if ciel is None else f"{ciel:.0f}",
            f"{v['global_w_m2']:.0f}", f"{v['direct_normal_w_m2']:.0f}", f"{v['diffus_w_m2']:.0f}", "999999", "999999",
            "999999", "9999", f"{v['direction_deg']:.0f}", f"{v['vent_m_s']:.1f}", str(NEBULOSITE_DIXIEMES),
            str(NEBULOSITE_DIXIEMES), "9999", "99999", "9", "999999999", "999", "0.999",
            "999" if neige is None else f"{neige:.0f}", "99", "999" if albedo is None else f"{albedo:.2f}", "0", "0"]


def heures_mesurees(mesures: Mapping[datetime.datetime, Mapping[str, Optional[float]]], horodatage: str,
                    latitude: float, longitude: float, altitude_m: float, fuseau_h: float) -> Tuple[dict, int, bool]:
    """Les heures mesurées complètes, prêtes pour `ligne_epw`, chacune par l'instant qui la FINIT.

    Rend ({fin: grandeurs}, nombre d'heures écartées faute d'une grandeur requise, ciel requis ou non)."""
    if horodatage not in HORODATAGES:
        raise ValueError(f"horodatage « {horodatage} » : « fin » ou « debut » d'heure")
    avec_ciel = any(m.get("ciel_w_m2") is not None for m in mesures.values())
    requises = REQUISES + (("ciel_w_m2",) if avec_ciel else ())
    decale = datetime.timedelta(hours=1 if horodatage == "debut" else 0)
    complets = {t + decale: m for t, m in mesures.items() if all(m.get(c) is not None for c in requises)}
    fins = sorted(complets)
    if not fins:
        return {}, len(mesures), avec_ciel
    tire = direct_normal(fins, [complets[t]["global_w_m2"] for t in fins], [complets[t]["diffus_w_m2"] for t in fins],
                         [complets[t]["pression_hpa"] for t in fins], latitude, longitude, altitude_m, fuseau_h)
    rendu = {}
    for k, t in enumerate(fins):
        m = complets[t]
        humidite = min(max(m["humidite_pc"], 1.0), 100.0)
        v = {"temperature_c": m["temperature_c"], "humidite_pc": humidite,
             "rosee_c": meteo._rosee(m["temperature_c"], humidite), "pression_hpa": m["pression_hpa"],
             "global_w_m2": float(tire["ghi"][k]), "direct_normal_w_m2": float(tire["dni"][k]),
             "diffus_w_m2": float(tire["dhi"][k]), "direction_deg": m["direction_deg"] % 360.0,
             "vent_m_s": max(m["vent_m_s"], 0.0)}
        if m.get("ciel_w_m2") is not None:
            v["ciel_w_m2"] = m["ciel_w_m2"]
        if m.get("neige_cm") is not None:
            v["neige_cm"] = max(m["neige_cm"], 0.0)
        if m.get("albedo") is not None:
            v["albedo"] = min(max(m["albedo"], 0.0), 1.0)
        rendu[t] = v
    return rendu, len(mesures) - len(complets), avec_ciel


def _repli(t: datetime.datetime, mesures: dict, premier: datetime.datetime, dernier: datetime.datetime) -> dict:
    """Hors des heures mesurées, sans ERA5 : la même heure du premier (avant) ou du dernier (après) jour mesuré [H]."""
    base = premier if t < premier else dernier
    candidat = datetime.datetime.combine(base.date(), datetime.time()) + datetime.timedelta(hours=t.hour)
    for decalage in (0, 24, -24, 48):
        u = candidat + datetime.timedelta(hours=decalage)
        if u in mesures:
            return mesures[u]
    return mesures[premier]


def annee_complete(mesures: dict, annee: int, complement: Optional[Sequence[Sequence[str]]] = None) -> tuple:
    """Les 8 760 lignes EPW de l'année : les heures mesurées ({fin: grandeurs} de `heures_mesurees`), et
    `complement` (8 760 lignes EPW) ailleurs, ou le repli. Rend (lignes, heures mesurées, heures complétées)."""
    instants = instants_de_l_annee(annee)
    heures = set(instants)
    dans_l_annee = {t: v for t, v in mesures.items() if t in heures}
    if not dans_l_annee:
        raise ValueError(f"aucune heure mesurée complète dans l'année {annee}")
    premier, dernier = min(dans_l_annee), max(dans_l_annee)
    lignes, mesurees = [], 0
    for rang, t in enumerate(instants):
        if t in dans_l_annee:
            lignes.append(ligne_epw(t, dans_l_annee[t]))
            mesurees += 1
        elif complement is not None:
            ligne = list(complement[rang])
            ligne[0] = str((t - datetime.timedelta(hours=1)).year)
            lignes.append(ligne)
        else:
            lignes.append(ligne_epw(t, _repli(t, dans_l_annee, premier, dernier)))
    return lignes, mesurees, HEURES - mesurees


def en_tete_epw(nom_du_lieu: str, latitude: float, longitude: float, altitude_m: float, fuseau_h: float, annee: int,
                region: str = "", pays: str = "", source: str = "", commentaire_1: str = "",
                commentaire_2: str = "") -> List[str]:
    """Les 8 lignes d'en-tête : le lieu (fuseau en heures, champ 9), les commentaires, une période du 1er janvier au
    31 décembre commençant le jour de la semaine du 1er janvier de `annee`."""
    return [f"LOCATION,{nom_du_lieu},{region},{pays},{source},999999,{latitude},{longitude},{fuseau_h:.1f},{altitude_m}",
            "DESIGN CONDITIONS,0", "TYPICAL/EXTREME PERIODS,0", "GROUND TEMPERATURES,0", "HOLIDAYS/DAYLIGHT SAVINGS,No,0,0,0",
            f"COMMENTS 1,{commentaire_1}", f"COMMENTS 2,{commentaire_2}",
            f"DATA PERIODS,1,1,Data,{_JOURS[datetime.date(annee, 1, 1).weekday()]},1/1,12/31"]


def _complement_era5(en_tete: List[str], gabarit: List[List[str]], point: Tuple[float, float], annee: int,
                     dossier: Path) -> Tuple[Optional[List[List[str]]], str]:
    """L'année `annee` d'ERA5 au `point` (climats.annee_reelle), écrite sur le gabarit, ou None et la raison."""
    from rayflect.io import climats

    chemin = meteo.ecrire_epw(en_tete, gabarit, "gabarit pour ERA5", Path(dossier) / f"gabarit_{annee}.epw")
    try:
        climat = climats.annee_reelle(point[0], point[1], annee, chemin, dossier)
    except climats.ClimatIndisponible as erreur:
        return None, (f"ERA5 indisponible ({erreur}) : hors des heures mesurées, la même heure du premier ou du dernier "
                      f"jour mesuré [H]")
    texte = Path(climat.chemin).read_text(encoding="utf-8", errors="replace").splitlines()
    lignes = [ligne.split(",") for ligne in texte[meteo.LIGNES_D_EN_TETE:meteo.LIGNES_D_EN_TETE + HEURES]]
    return lignes, "hors des heures mesurées : ERA5 (Copernicus) par Open-Meteo, CC BY 4.0, ciel recalculé par Rayflect"


def ecrire(mesures: Mapping[datetime.datetime, Mapping[str, Optional[float]]], sortie, *, horodatage: str,
           latitude: float, longitude: float, altitude_m: float, fuseau_h: float, annee: int,
           nom_du_lieu: str = "station du site", region: str = "", pays: str = "", source: str = "mesures",
           attribution: str = "", completer: bool = True, point_era5: Optional[Tuple[float, float]] = None,
           dossier=None) -> FichierMesure:
    """Écrit dans `sortie` le fichier EPW de l'année `annee` depuis les heures mesurées `mesures` (voir l'en-tête du
    module), et rend ce qu'il faut en dire.

    `mesures` : {date de l'heure: {grandeur: valeur ou None}}, en heure normale du fuseau `fuseau_h` (heures), datée par
    sa fin ou son début selon `horodatage`. `attribution` va au commentaire 1 de l'en-tête (la licence des mesures).
    `completer` : demander ERA5 hors des heures mesurées, au `point_era5` (le lieu par défaut) ; sinon le repli.
    `dossier` : où garder le gabarit, la réponse d'ERA5 et son fichier (celui de `sortie` par défaut)."""
    sortie = Path(sortie)
    dossier = Path(dossier) if dossier is not None else sortie.parent
    fins, incompletes, avec_ciel = heures_mesurees(mesures, horodatage, latitude, longitude, altitude_m, fuseau_h)
    if not fins:
        raise ValueError("aucune heure mesurée complète : il faut " + ", ".join(REQUISES))
    annee_ok = set(instants_de_l_annee(annee))
    hors_annee = sum(1 for t in fins if t not in annee_ok)
    en_tete = en_tete_epw(nom_du_lieu, latitude, longitude, altitude_m, fuseau_h, annee, region, pays, source,
                          attribution)
    complement, dit = None, "hors des heures mesurées : la même heure du premier ou du dernier jour mesuré [H]"
    if completer:
        gabarit = annee_complete(fins, annee)[0]
        complement, dit = _complement_era5(en_tete, gabarit, point_era5 or (latitude, longitude), annee, dossier)
    lignes, mesurees, completees = annee_complete(fins, annee, complement)
    commentaire = (f"{source}; horodatage en {'fin' if horodatage == 'fin' else 'debut'} d'heure; direct tire du global "
                   f"et du diffus; hors mesures: {'ERA5' if complement else 'repli'}")
    chemin = meteo.ecrire_epw(en_tete, lignes, commentaire, sortie)
    if not avec_ciel:
        chemin = meteo.reparer_le_ciel(chemin, sortie)

    remarques = [f"{mesurees} heures mesurées ({source}), {completees} complétées ; {dit}"]
    if incompletes:
        remarques.append(f"{incompletes} heures mesurées écartées : une grandeur requise y manque")
    if hors_annee:
        remarques.append(f"{hors_annee} heures mesurées hors de l'année {annee} (ou un 29 février) : non écrites")
    remarques.append("rayonnement du ciel mesuré" if avec_ciel else
                     "rayonnement du ciel non mesuré : recalculé sur tout le fichier depuis l'humidité et la clarté du jour")
    dates = sorted(mesures)
    calage = calage_de_l_heure(dates, [mesures[t].get("global_w_m2") for t in dates],
                               [mesures[t].get("diffus_w_m2") for t in dates], latitude, longitude, fuseau_h)
    if calage["decalage_min"] is None:
        remarques.append("calage de l'heure non contrôlé : aucun jour clair complet dans les mesures")
        calage_rendu = None
    else:
        calage_rendu = calage
        accord = "comme déclaré" if calage["horodatage"] == horodatage else (
            f"ATTENTION, déclaré « {horodatage} » : le soleil des mesures serait décalé d'une heure")
        remarques.append(f"calage de l'heure sur {len(calage['jours'])} jours clairs : centre du global "
                         f"{calage['decalage_min']:+.1f} min après le midi solaire, soit un horodatage en "
                         f"{calage['horodatage']} d'heure ({accord}) et une horloge juste à "
                         f"{calage['erreur_horloge_min']:+.1f} min près")
    return FichierMesure(chemin, mesurees, completees, incompletes, hors_annee, "era5" if complement else "repli", dit,
                         calage_rendu, remarques)
