"""La part vitrée des DPE dans la BDNB : sa définition recalculée, et sa médiane par type de logement (ticket 9).

Ce script lit l'API ouverte de la BDNB (sans clé, 10 lignes par appel, Licence Ouverte 2.0), table
`batiment_groupe_dpe_representatif_logement`, champ `pourcentage_surface_baie_vitree_exterieur`. Environ 30 appels.

1. LA DÉFINITION. Le dictionnaire de la BDNB (millésime 2026-02.b) dit « pourcentage de surface de baies vitrées
   rapportée à la surface totale des murs extérieurs ». Recalculée depuis les surfaces du même DPE, elle vaut :
       (baies nord + sud + est + ouest + horizontales) / (surface_mur_exterieur + ces baies + surface_porte)
   `surface_mur_exterieur` est la partie opaque : c'est donc une part de l'aire brute des parois, le dénominateur de
   Rayflect (`io/depuis_adresse`, « LA PART VITRÉE »). Lu le 10/12/2026 par ce script : 30 lignes sur 30 à 0,001 près ;
   à la main, 32 sur 32 (11 lignes
   quelconques, 10 avec des baies horizontales, 10 immeubles, l'hôtel de ville de Mérignac), les DPE de l'arrêté 2012
   étant arrondis à 3 décimales. Les autres recalculs ne le redonnent pas : baies / murs (0,116 pour 0,103), baies /
   (murs + baies) sans les portes (0,104), baies verticales seules quand il y a des baies horizontales (0,139 pour
   0,165). L'écart signalé avant ce ticket (0,1537 stocké pour 0,2029 recalculé en baies / murs) est de cette sorte :
   0,2029 est le rapport aux murs opaques seuls ; la ligne n'a pas été relue.

2. LE TIRAGE. 10 lignes par appel, à des rangs espacés de la table filtrée par type (la table n'a pas d'ordre
   aléatoire : un tirage à pas fixe, pas un échantillon au hasard ; les rangs de 2 500 000 et 3 000 000 ne répondent
   pas, erreur 500 le 10/12/2026). Lu le 10/12/2026 :
       maison       80 DPE : médiane 0,141 (quartiles 0,115 et 0,170 ; de 0,042 à 0,378)
       appartement  40 DPE : médiane 0,186 (0,115 et 0,257 ; de 0,042 à 0,784)
       immeuble     40 DPE : médiane 0,184 (0,145 et 0,248 ; de 0,029 à 0,426)
       collectif    80 DPE (appartements et immeubles) : médiane 0,185 (0,119 et 0,248)
   Une première lecture des mêmes rangs, page par page et sans ce script, donnait 0,150 et 0,193 : l'ordre de la
   table n'est pas garanti d'un appel à l'autre.
   D'où `PARTS_VITREES_PAR_TYPE` : 0,14 pour une maison, 0,19 pour un logement collectif. Quelques valeurs sortent
   des bornes du banc (0,05 à 0,60) : de 0,029 à 0,784 ici. Ce n'est pas un recensement : une autre série de rangs
   donnera d'autres médianes, à quelques centièmes (une recherche précédente, sur 40 à 400 DPE par période, trouvait
   0,135 à 0,174 pour les maisons, 0,18 à 0,24 pour les appartements, 0,17 à 0,225 pour les immeubles).

Usage :
    python verification/part_vitree_bdnb.py
"""

from __future__ import annotations

import json
import statistics
import sys
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

API = "https://api.bdnb.io/v1/bdnb/donnees/batiment_groupe_dpe_representatif_logement"
CHAMP = "pourcentage_surface_baie_vitree_exterieur"
SURFACES = ("surface_vitree_nord", "surface_vitree_sud", "surface_vitree_est", "surface_vitree_ouest",
            "surface_vitree_horizontal")
# Les rangs lus le 10/12/2026, par type de DPE.
RANGS = {"maison": (0, 250_000, 500_000, 750_000, 1_000_000, 1_250_000, 1_500_000, 1_750_000),
         "appartement": (0, 250_000, 500_000, 750_000),
         "immeuble": (0, 50_000, 100_000, 150_000)}
PAUSE_S = 1.0          # moins de 120 appels par minute, la limite de l'API sans clé


def lire(parametres: Dict[str, str]) -> List[Dict[str, Any]]:
    url = f"{API}?{urllib.parse.urlencode(parametres)}"
    requete = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "rayflect"})
    with urllib.request.urlopen(requete, timeout=60) as reponse:
        rendu = json.loads(reponse.read().decode("utf-8") or "[]")
    time.sleep(PAUSE_S)
    return rendu if isinstance(rendu, list) else []


def _f(x: Any) -> float:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else 0.0


def recalcul(ligne: Dict[str, Any]) -> Optional[float]:
    """baies / (murs extérieurs opaques + baies + portes), toutes les baies, horizontales comprises."""
    baies = sum(_f(ligne.get(c)) for c in SURFACES)
    total = _f(ligne.get("surface_mur_exterieur")) + baies + _f(ligne.get("surface_porte"))
    return baies / total if total > 0 else None


def definition() -> int:
    """Le champ comparé à son recalcul sur 3 séries de 10 lignes ; rend le nombre d'écarts de plus de 0,001."""
    choix = ",".join(("type_batiment_dpe", CHAMP, "surface_mur_exterieur", "surface_porte") + SURFACES)
    series = [{"offset": "1000"}, {"surface_vitree_horizontal": "gt.0"},
              {"type_batiment_dpe": "eq.immeuble", "offset": "500"}]
    ecarts = 0
    for serie in series:
        for ligne in lire({"select": choix, CHAMP: "not.is.null", "limit": "10", **serie}):
            stocke, refait = ligne.get(CHAMP), recalcul(ligne)
            ok = refait is not None and abs(float(stocke) - refait) <= 0.001
            ecarts += not ok
            print(f"  {ligne.get('type_batiment_dpe'):<12} stocké {float(stocke):.4f}  recalculé "
                  f"{refait if refait is None else round(refait, 4)}  {'' if ok else 'ÉCART'}")
    return ecarts


def tirage() -> Dict[str, List[float]]:
    valeurs: Dict[str, List[float]] = {}
    for type_, rangs in RANGS.items():
        for rang in rangs:
            try:
                lignes = lire({"select": CHAMP, "type_batiment_dpe": f"eq.{type_}", CHAMP: "not.is.null",
                               "limit": "10", "offset": str(rang)})
            except OSError as erreur:
                print(f"  {type_} au rang {rang} : {erreur}")
                continue
            valeurs.setdefault(type_, []).extend(float(x[CHAMP]) for x in lignes if x.get(CHAMP) is not None)
    valeurs["collectif"] = valeurs.get("appartement", []) + valeurs.get("immeuble", [])
    return valeurs


def main() -> int:
    print("1. La définition recalculée")
    ecarts = definition()
    print(f"  {ecarts} écart(s) de plus de 0,001")
    print("2. Le tirage")
    for type_, serie in tirage().items():
        if len(serie) < 4:
            print(f"  {type_} : {len(serie)} DPE, trop peu")
            continue
        q1, _q2, q3 = statistics.quantiles(serie, n=4)
        print(f"  {type_:<12} {len(serie):>3} DPE : médiane {statistics.median(serie):.3f} (quartiles {q1:.3f} et "
              f"{q3:.3f} ; de {min(serie):.3f} à {max(serie):.3f})")
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
