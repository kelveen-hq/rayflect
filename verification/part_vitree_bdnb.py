"""La part vitrée des DPE dans la BDNB : sa définition recalculée, sa médiane par type de logement (ticket 9), et les
baies rapportées à la surface habitable, et cette surface rapportée à l'emprise par niveau (20/12/2026).

Ce script lit l'API ouverte de la BDNB (sans clé, 10 lignes par appel, Licence Ouverte 2.0), table
`batiment_groupe_dpe_representatif_logement`, champ `pourcentage_surface_baie_vitree_exterieur` et les surfaces du
DPE. Environ 70 appels pour les parties 1 à 3 ; la partie 4 lit aussi `batiment_groupe_complet` et `batiment_groupe`,
environ 170 appels de plus.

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
   D'où, du 10 au 20/12/2026, la part supposée de chaque façade libre : 0,14 pour une maison, 0,19 pour un logement
   collectif (remplacée le 20/12/2026, voir 3). Quelques valeurs sortent des bornes du banc (0,05 à 0,60) : de 0,029
   à 0,784 ici. Ce n'est pas un recensement : une autre série de rangs donnera d'autres médianes, à quelques centièmes
   (une recherche précédente, sur 40 à 400 DPE par période, trouvait 0,135 à 0,174 pour les maisons, 0,18 à 0,24 pour
   les appartements, 0,17 à 0,225 pour les immeubles).

3. LES BAIES RAPPORTÉES À LA SURFACE HABITABLE (20/12/2026). Toutes les baies du DPE divisées par sa surface habitable
   (`surface_habitable_logement`, `surface_habitable_immeuble` pour un immeuble), comparées à baies / façade brute
   (murs opaques + baies + portes), sur un autre tirage à pas fixe (`RANGS_HABITABLE`, 400 DPE). La dispersion est
   l'écart interquartile divisé par la médiane. Les tiers séparent les DPE par façade brute / surface habitable : « peu
   de façade par m² habitable » (un logement profond ou mitoyen), puis « beaucoup ». Lu le 20/12/2026 :
       maisons (199)       baies / habitable : médiane 0,158, quartiles 0,125 et 0,198, dispersion 0,47
                           baies / façade brute : 0,149, quartiles 0,118 et 0,192, dispersion 0,50
       appartements (100)  baies / habitable : 0,153 (0,119 et 0,191), dispersion 0,47
                           baies / façade brute : 0,189 (0,139 et 0,253), dispersion 0,60
       immeubles (98)      baies / habitable : 0,164 (0,117 et 0,219), dispersion 0,62
                           baies / façade brute : 0,201 (0,140 et 0,259), dispersion 0,59
   Médianes par tiers, peu de façade puis beaucoup :
       baies / habitable : maisons 0,142 et 0,164 ; appartements 0,147 et 0,154 ; immeubles 0,156 et 0,170
       baies / façade    : maisons 0,183 et 0,124 ; appartements 0,260 et 0,136 ; immeubles 0,258 et 0,148
   LE CRITÈRE POSÉ AVANT LE CALCUL N'EST PAS TENU. Il était : la dispersion de baies / habitable inférieure d'au moins
   15 % à celle de baies / façade brute, sur les maisons. Elle n'est inférieure que de 6 % (0,47 contre 0,50). Le
   recoupement par tiers a été fait APRÈS avoir vu ce résultat : il montre que baies / habitable bouge peu d'un tiers à
   l'autre (0,142 à 0,164 pour les maisons) quand baies / façade bouge beaucoup (0,183 à 0,124), c'est-à-dire qu'un
   logement qui a peu de façade n'a pas moins de baies. Le changement (`io/depuis_adresse`, « LA PART VITRÉE », étape
   3 : baies = 1/6 de la surface habitable estimée, réparties sur les façades libres) a été décidé malgré le critère
   manqué, sur ce recoupement et sur la règle du 1/6 [S : arrêté du 26 octobre 2010 (RT2012), article 20, un minimum
   du neuf]. Rejoué, les médianes bougeront de quelques millièmes : l'ordre de la table n'est pas garanti d'un appel à
   l'autre.

4. LA SURFACE HABITABLE RAPPORTÉE À L'EMPRISE PAR NIVEAU (20/12/2026). Le coefficient habitable / (emprise × niveaux)
   qui remplace le 0,8 unique de `io/depuis_adresse` (`HABITABLE_SUR_EMPRISE`, sans source).
   LE CRITÈRE, ÉCRIT AVANT LE CALCUL : une classe (type de logement, nombre de niveaux) reçoit son propre coefficient
   si elle compte au moins 30 bâtiments (`EFFECTIF_MIN`) ; sinon elle prend celui de la classe voisine (le nombre de
   niveaux le plus proche, à défaut le plus petit) et le dit. Le coefficient est la médiane, arrondie à 0,05 ; on donne
   aussi les quartiles. Les classes : maison à 1, 2, 3 niveaux et plus ; collectif à 1 à 4, 5 niveaux et plus.
   LA MÉTHODE, ÉCRITE AVANT LE CALCUL : des DPE tirés à pas fixe (`RANGS_NIVEAUX`) donnent la surface habitable et
   l'identifiant du groupe ; la table `batiment_groupe_complet` donne pour ce groupe l'emprise (`s_geom_groupe`, m²,
   l'aire du contour BD TOPO du groupe, murs compris), le nombre de logements (`nb_log`) et le nombre de niveaux
   (`nb_niveau`) ; la table `batiment_groupe` donne le contour (`geom_groupe`). Le nombre de niveaux de la classe est
   `nb_niveau` de la BDNB, celui que Rayflect lit quand la BD TOPO se tait, pas celui du DPE (comparés à part).
   Écartés, et comptés : une maison dont le groupe compte plus d'un logement (`nb_log` différent de 1 : maisons en
   bande réunies, maison divisée) ; un DPE d'appartement (sa surface est celle d'un logement, pas de l'emprise) ; un
   groupe de plus d'un polygone (un garage ou une annexe à part gonflerait l'emprise) ; un rapport hors de 0,2 à 2
   (une jointure fausse plutôt qu'un bâtiment) ; ce qui manque (habitable, emprise ou niveaux). Pour un immeuble, la
   surface est `surface_habitable_immeuble`.
   CE QUI A CHANGÉ APRÈS LE 1er PASSAGE, et pourquoi. (a) L'API sans clé rend 10 lignes au plus par appel, `limit` ou
   non : les 2 premiers passages, qui joignaient les groupes par lots de 30, en ont perdu les 2/3 ; les lots sont de 10
   (`LOT`). (b) Le 1er passage n'avait que 3 maisons de 3 niveaux : un supplément tire des groupes de la BDNB à
   `nb_niveau` = 3 et DPE de maison (`RANGS_SUPPLEMENT`, table rangée par identifiant, pas au hasard), puis leur DPE ;
   il ne sert qu'à cette classe, la seule où il tombe. Les classes, le critère et les écarts n'ont pas changé.
   Lu le 20/12/2026 (530 DPE ; écartés : 36 groupes de plus d'un polygone, 32 maisons d'un groupe de plus d'un
   logement, 19 rapports hors bornes, 2 manques) :
       maison à 1 niveau            109 : médiane 0,780, quartiles 0,659 et 0,953 ; coefficient 0,80
       maison à 2 niveaux           144 : médiane 0,571, quartiles 0,468 et 0,685 ; coefficient 0,55
       maison à 3 niveaux et plus    84 (dont 64 du supplément) : médiane 0,485, quartiles 0,412 et 0,612 ; 0,50
       collectif de 1 à 4 niveaux    73 : médiane 0,573, quartiles 0,459 et 0,759 ; coefficient 0,55
       collectif de 5 niveaux et +   31 : médiane 0,583, quartiles 0,345 et 0,708 ; coefficient 0,60
   LE CRITÈRE EST TENU : chaque classe a au moins 30 bâtiments, aucune ne prend celle d'une voisine. Les 2 médianes du
   collectif sont voisines (0,573 et 0,583) : l'arrondi à 0,05 les sépare en 0,55 et 0,60, c'est la règle écrite.
   Sans les emprises que la BDNB dit de fiabilité FAIBLE : 0,748, 0,589, 0,501 pour les maisons, 0,579 et 0,579 pour
   le collectif. Les niveaux : `nb_niveau` vient des fichiers fonciers (table `batiment_groupe_ffo_bat`) ; il égale
   ceux du DPE pour 156 maisons sur 239 (DPE plus haut 38 fois, plus bas 45), et la hauteur / 3 m arrondie, ce que
   Rayflect prend quand aucune base ne dit les niveaux, 178 fois sur 342 (plus haute 79, plus basse 85) ; classées par
   la hauteur, les médianes des maisons valent 0,795, 0,576 et 0,485. Pour comparaison, la même surface rapportée au
   plancher bas du DPE (intérieur, chauffé) donnait 1,00, 0,79 et 0,64 (tirage de 400 DPE du même jour) : les rapports
   des médianes vont de 1,28 à 1,38, sur d'autres DPE et d'autres niveaux (ceux du DPE), ce n'est donc qu'un ordre de
   grandeur de l'emprise extérieure (murs, garage) sur le plancher chauffé. Ce n'est pas un recensement ; rejoué, l'ordre
   de la table n'étant pas garanti, les médianes bougeront de quelques centièmes.

Usage :
    python verification/part_vitree_bdnb.py
    python verification/part_vitree_bdnb.py --niveaux [fichier.json]    la partie 4 seule, les lignes lues gardées
    python verification/part_vitree_bdnb.py --relire fichier.json        la partie 4 recomptée sur ces lignes, hors ligne
"""

from __future__ import annotations

import json
import statistics
import sys
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

API = "https://api.bdnb.io/v1/bdnb/donnees/batiment_groupe_dpe_representatif_logement"
CHAMP = "pourcentage_surface_baie_vitree_exterieur"
SURFACES = ("surface_vitree_nord", "surface_vitree_sud", "surface_vitree_est", "surface_vitree_ouest",
            "surface_vitree_horizontal")
# Les rangs lus le 10/12/2026, par type de DPE.
RANGS = {"maison": (0, 250_000, 500_000, 750_000, 1_000_000, 1_250_000, 1_500_000, 1_750_000),
         "appartement": (0, 250_000, 500_000, 750_000),
         "immeuble": (0, 50_000, 100_000, 150_000)}
# Les rangs lus le 20/12/2026 pour les baies rapportées à la surface habitable (partie 3).
RANGS_HABITABLE = {"maison": tuple(i * 90_000 for i in range(20)), "appartement": tuple(i * 80_000 for i in range(10)),
                   "immeuble": tuple(i * 16_000 for i in range(10))}
CHAMPS_HABITABLE = ("type_batiment_dpe", "surface_habitable_logement", "surface_habitable_immeuble",
                    "surface_mur_exterieur", "surface_porte") + SURFACES
CRITERE = 0.15         # posé avant le calcul : la dispersion par l'habitable plus faible d'au moins 15 % (maisons)
PAUSE_S = 1.0          # moins de 120 appels par minute, la limite de l'API sans clé
# Partie 4 : la surface habitable rapportée à l'emprise par niveau.
API_BDNB = "https://api.bdnb.io/v1/bdnb/donnees/"
RANGS_NIVEAUX = {"maison": tuple(i * 60_000 + 7_000 for i in range(30)),
                 "immeuble": tuple(i * 10_000 + 3_000 for i in range(15))}
CHAMPS_NIVEAUX = ("batiment_groupe_id", "type_batiment_dpe", "surface_habitable_logement", "surface_habitable_immeuble",
                  "nombre_niveau_logement", "nombre_niveau_immeuble", "surface_plancher_bas_totale")
EFFECTIF_MIN = 30      # posé avant le calcul : au moins 30 bâtiments pour qu'une classe ait son coefficient
RAPPORT_BORNES = (0.2, 2.0)   # posé avant le calcul : hors de ces bornes, une jointure fausse
CLASSES = {"maison": ((1, 1), (2, 2), (3, 99)), "immeuble": ((1, 4), (5, 99))}
RANGS_SUPPLEMENT = tuple(i * 3_000 for i in range(8))    # les maisons à nb_niveau = 3 (ajout après le 1er passage)
LOT = 10               # identifiants de groupe par appel : l'API sans clé rend 10 lignes au plus, `limit` ou non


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


def dispersion(serie: List[float]) -> float:
    """Écart interquartile divisé par la médiane."""
    q1, _q2, q3 = statistics.quantiles(serie, n=4)
    return (q3 - q1) / statistics.median(serie)


def _resume(nom: str, serie: List[float]) -> None:
    if len(serie) < 8:
        print(f"    {nom:<22} {len(serie):>3} : trop peu")
        return
    q1, _q2, q3 = statistics.quantiles(serie, n=4)
    print(f"    {nom:<22} {len(serie):>3} : médiane {statistics.median(serie):.3f}, quartiles {q1:.3f} et {q3:.3f}, "
          f"dispersion {dispersion(serie):.2f}")


def habitable() -> Dict[str, List[tuple]]:
    """Par type : (baies / habitable, baies / façade brute, façade brute / habitable) de chaque DPE lu."""
    rendu: Dict[str, List[tuple]] = {}
    for type_, rangs in RANGS_HABITABLE.items():
        for rang in rangs:
            try:
                lignes = lire({"select": ",".join(CHAMPS_HABITABLE), "type_batiment_dpe": f"eq.{type_}",
                               CHAMP: "not.is.null", "limit": "10", "offset": str(rang)})
            except OSError as erreur:
                print(f"  {type_} au rang {rang} : {erreur}")
                continue
            for x in lignes:
                baies = sum(_f(x.get(c)) for c in SURFACES)
                hab = _f(x.get("surface_habitable_immeuble" if type_ == "immeuble" else "surface_habitable_logement"))
                brut = _f(x.get("surface_mur_exterieur")) + baies + _f(x.get("surface_porte"))
                if baies > 0 and hab > 0 and brut > 0:
                    rendu.setdefault(type_, []).append((baies / hab, baies / brut, brut / hab))
    return rendu


def _lire_table(table: str, parametres: Dict[str, str]) -> List[Dict[str, Any]]:
    """Une lecture, reprise une fois après 10 s : le 1er passage du 20/12/2026 a perdu des lots sans le dire (une erreur
    de l'API rendue en objet, pas en liste)."""
    url = f"{API_BDNB}{table}?{urllib.parse.urlencode(parametres, safe='(),')}"
    requete = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "rayflect"})
    for essai in (1, 2):
        try:
            with urllib.request.urlopen(requete, timeout=90) as reponse:
                rendu = json.loads(reponse.read().decode("utf-8") or "[]")
        except OSError as erreur:
            rendu = {"message": str(erreur)}
        time.sleep(PAUSE_S)
        if isinstance(rendu, list):
            return rendu
        print(f"  {table}, essai {essai} : {str(rendu)[:120]}")
        time.sleep(10.0)
    return []


def _polygones(geom: Any) -> int:
    if not isinstance(geom, dict):
        return 0
    return len(geom.get("coordinates") or []) if geom.get("type") == "MultiPolygon" else 1


def tirage_niveaux() -> List[Dict[str, Any]]:
    """Les DPE de maison et d'immeuble tirés à pas fixe, chacun complété de son groupe de la BDNB."""
    dpe: List[Dict[str, Any]] = []
    for type_, rangs in RANGS_NIVEAUX.items():
        surface = "surface_habitable_immeuble" if type_ == "immeuble" else "surface_habitable_logement"
        for rang in rangs:
            try:
                dpe += _lire_table("batiment_groupe_dpe_representatif_logement", {
                    "select": ",".join(CHAMPS_NIVEAUX), "type_batiment_dpe": f"eq.{type_}", surface: "not.is.null",
                    "limit": "10", "offset": str(rang)})
            except OSError as erreur:
                print(f"  {type_} au rang {rang} : {erreur}")
    # Le supplément de la classe des maisons de 3 niveaux (ajouté après le 1er passage, voir l'en-tête, partie 4) : des
    # groupes de la BDNB à `nb_niveau` = 3 et DPE de maison, puis leur DPE.
    vus = {str(x.get("batiment_groupe_id")) for x in dpe}
    supplement: List[str] = []
    for rang in RANGS_SUPPLEMENT:
        try:
            supplement += [str(g["batiment_groupe_id"]) for g in _lire_table("batiment_groupe_complet", {
                "select": "batiment_groupe_id", "nb_niveau": "eq.3", "type_batiment_dpe": "eq.maison", "limit": "10",
                "offset": str(rang)}) if str(g.get("batiment_groupe_id")) not in vus]
        except OSError as erreur:
            print(f"  supplément au rang {rang} : {erreur}")
    for k in range(0, len(supplement), LOT):
        try:
            lignes = _lire_table("batiment_groupe_dpe_representatif_logement", {
                "select": ",".join(CHAMPS_NIVEAUX), "batiment_groupe_id": f"in.({','.join(supplement[k:k + LOT])})",
                "limit": str(LOT)})
        except OSError as erreur:
            print(f"  DPE du supplément {k} : {erreur}")
            continue
        dpe += [dict(x, supplement=True) for x in lignes]
    ids = sorted({str(x["batiment_groupe_id"]) for x in dpe if x.get("batiment_groupe_id")})
    groupes: Dict[str, Dict[str, Any]] = {}
    for k in range(0, len(ids), LOT):
        # L'API rend 10 lignes au plus : les 2 premiers passages du 20/12/2026, par lots de 30, ont perdu les 2/3 des groupes.
        filtre = {"batiment_groupe_id": f"in.({','.join(ids[k:k + LOT])})", "limit": str(LOT)}
        try:
            for g in _lire_table("batiment_groupe_complet", {
                    "select": "batiment_groupe_id,nb_log,nb_niveau,hauteur_mean,s_geom_groupe,fiabilite_emprise_sol",
                    **filtre}):
                groupes.setdefault(g["batiment_groupe_id"], {}).update(g)
            for g in _lire_table("batiment_groupe", {"select": "batiment_groupe_id,geom_groupe", **filtre}):
                groupes.setdefault(g["batiment_groupe_id"], {})["polygones"] = _polygones(g.get("geom_groupe"))
        except OSError as erreur:
            print(f"  groupes {k} à {k + LOT} : {erreur}")
    for x in dpe:
        x["groupe"] = groupes.get(str(x.get("batiment_groupe_id")), {})
    return dpe


def rapports_niveaux(dpe: List[Dict[str, Any]]) -> Tuple[Dict[str, List[tuple]], Dict[str, int]]:
    """Par type : (nb_niveau BDNB, habitable / (emprise × nb_niveau), niveaux du DPE, fiabilité de l'emprise, venu du
    supplément), et les écartés comptés par motif (la méthode écrite en tête, partie 4)."""
    rendu: Dict[str, List[tuple]] = {}
    ecartes: Dict[str, int] = {}

    def ecarte(motif: str) -> None:
        ecartes[motif] = ecartes.get(motif, 0) + 1

    for x in dpe:
        type_, g = x.get("type_batiment_dpe"), x.get("groupe") or {}
        if type_ not in RANGS_NIVEAUX:
            ecarte("type de DPE autre")
            continue
        if not g:
            ecarte("groupe non retrouvé dans la BDNB")
            continue
        hab = _f(x.get("surface_habitable_immeuble" if type_ == "immeuble" else "surface_habitable_logement"))
        emprise, niveaux = _f(g.get("s_geom_groupe")), _f(g.get("nb_niveau"))
        if hab <= 0 or emprise <= 0 or niveaux < 1:
            ecarte("habitable, emprise ou niveaux manquant")
            continue
        if type_ == "maison" and g.get("nb_log") != 1:
            ecarte("maison d'un groupe de plus d'un logement (ou nb_log absent)")
            continue
        if g.get("polygones") != 1:
            ecarte("groupe de plus d'un polygone (ou contour absent)")
            continue
        n = int(round(niveaux))
        rapport = hab / (emprise * n)
        if not RAPPORT_BORNES[0] <= rapport <= RAPPORT_BORNES[1]:
            ecarte(f"rapport hors de {RAPPORT_BORNES[0]:g} à {RAPPORT_BORNES[1]:g}")
            continue
        niveaux_dpe = x.get("nombre_niveau_immeuble" if type_ == "immeuble" else "nombre_niveau_logement")
        rendu.setdefault(type_, []).append((n, rapport, niveaux_dpe, g.get("fiabilite_emprise_sol"),
                                            bool(x.get("supplement"))))
    return rendu, ecartes


def _arrondi_005(x: float) -> float:
    return round(round(x / 0.05) * 0.05, 2)


def niveaux_par_la_hauteur(dpe: List[Dict[str, Any]], type_: str) -> None:
    """Les niveaux que Rayflect tire de la hauteur (hauteur_mean / 3 m, arrondie, au moins 1) comparés à `nb_niveau`,
    et les médianes des classes refaites avec eux (mêmes écarts, sauf le rapport, borné après)."""
    egaux = plus = moins = 0
    par: Dict[int, List[float]] = {}
    for x in dpe:
        g = x.get("groupe") or {}
        if x.get("type_batiment_dpe") != type_ or g.get("polygones") != 1 or (type_ == "maison" and g.get("nb_log") != 1):
            continue
        hab = _f(x.get("surface_habitable_immeuble" if type_ == "immeuble" else "surface_habitable_logement"))
        hauteur, n, emprise = _f(g.get("hauteur_mean")), _f(g.get("nb_niveau")), _f(g.get("s_geom_groupe"))
        if hab <= 0 or hauteur <= 0 or n < 1 or emprise <= 0:
            continue
        par_h, n = max(1, round(hauteur / 3.0)), int(round(n))
        egaux, plus, moins = egaux + (par_h == n), plus + (par_h > n), moins + (par_h < n)
        rapport = hab / (emprise * par_h)
        if RAPPORT_BORNES[0] <= rapport <= RAPPORT_BORNES[1]:
            classe = next(c for c in CLASSES[type_] if c[0] <= par_h <= c[1])
            par.setdefault(classe[0], []).append(rapport)
    print(f"    niveaux par la hauteur / 3 m et nb_niveau : égaux {egaux}, plus haut {plus}, plus bas {moins} ; médianes "
          f"par classe de la hauteur : " + ", ".join(f"{k} : {statistics.median(v):.3f} ({len(v)})"
                                                    for k, v in sorted(par.items())))


def niveaux_partie_4(sortie: Optional[str] = None, relu: Optional[str] = None) -> None:
    """Tire et compte ; `sortie` garde les lignes lues, `relu` recompte des lignes gardées sans appel au réseau."""
    if relu:
        with open(relu, encoding="utf-8") as fichier:
            dpe = json.load(fichier)
    else:
        dpe = tirage_niveaux()
    if sortie and not relu:
        with open(sortie, "w", encoding="utf-8") as fichier:
            json.dump(dpe, fichier, ensure_ascii=False)
    print(f"  {len(dpe)} DPE lus")
    lus, ecartes = rapports_niveaux(dpe)
    for motif, nombre in sorted(ecartes.items()):
        print(f"  écartés : {nombre} ({motif})")
    for type_, classes in CLASSES.items():
        serie = lus.get(type_, [])
        print(f"  {type_} : {len(serie)} bâtiments gardés")
        par_classe = {c: [r for n, r, *_ in serie if c[0] <= n <= c[1]] for c in classes}
        propres = {c: v for c, v in par_classe.items() if len(v) >= EFFECTIF_MIN}
        for c, valeurs in par_classe.items():
            nom = f"{c[0]} niveau(x)" if c[0] == c[1] else (f"{c[0]} niveaux et plus" if c[1] >= 99 else
                                                           f"{c[0]} à {c[1]} niveaux")
            if len(valeurs) >= 4:
                q1, _q2, q3 = statistics.quantiles(valeurs, n=4)
                mesure = (f"médiane {statistics.median(valeurs):.3f}, quartiles {q1:.3f} et {q3:.3f}")
            else:
                mesure = "trop peu pour des quartiles"
            if c in propres:
                choix = f"coefficient {_arrondi_005(statistics.median(valeurs)):.2f}"
            elif propres:
                voisine = min(propres, key=lambda p: (abs(p[0] - c[0]), p[0]))
                choix = (f"moins de {EFFECTIF_MIN} : prend la classe voisine {voisine[0]}, coefficient "
                         f"{_arrondi_005(statistics.median(propres[voisine])):.2f}")
            else:
                choix = f"moins de {EFFECTIF_MIN} et aucune classe voisine n'en a assez"
            print(f"    {nom:<20} {len(valeurs):>3} : {mesure} ; {choix}")
            fiables = [r for n, r, _d, fi, _s in serie if c[0] <= n <= c[1] and fi != "FAIBLE"]
            venus = sum(1 for n, *_r, s in serie if c[0] <= n <= c[1] and s)
            if venus:
                print(f"      dont {venus} du supplément")
            if len(fiables) >= 4:
                print(f"      sans les emprises de fiabilité FAIBLE : {len(fiables)}, médiane "
                      f"{statistics.median(fiables):.3f}")
        accord = [(n, d) for n, _r, d, *_ in serie if isinstance(d, (int, float))]
        if accord:
            egaux = sum(1 for n, d in accord if int(d) == n)
            plus = sum(1 for n, d in accord if int(d) > n)
            print(f"    nb_niveau BDNB et niveaux du DPE : égaux {egaux} sur {len(accord)}, DPE plus haut {plus}, "
                  f"plus bas {len(accord) - egaux - plus}")
        niveaux_par_la_hauteur(dpe, type_)


def main() -> int:
    for option in ("--niveaux", "--relire"):
        if option in sys.argv:
            print("4. La surface habitable rapportée à l'emprise par niveau")
            i = sys.argv.index(option)
            fichier = sys.argv[i + 1] if len(sys.argv) > i + 1 else None
            niveaux_partie_4(fichier, relu=fichier if option == "--relire" else None)
            return 0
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
    print("3. Les baies rapportées à la surface habitable")
    lus = habitable()
    for type_, dpe in lus.items():
        print(f"  {type_} ({len(dpe)} DPE)")
        _resume("baies / habitable", [h for h, _b, _r in dpe])
        _resume("baies / façade brute", [b for _h, b, _r in dpe])
        # Les tiers de façade brute par m² habitable, bornes comprises (méthode « inclusive », celle du 20/12/2026).
        if len(dpe) >= 12:
            bas, haut = statistics.quantiles([r for _h, _b, r in dpe], n=3, method="inclusive")
            peu, beaucoup = [t for t in dpe if t[2] <= bas], [t for t in dpe if t[2] >= haut]
            print(f"    tiers peu de façade puis beaucoup : baies / habitable "
                  f"{statistics.median(h for h, _b, _r in peu):.3f} et {statistics.median(h for h, _b, _r in beaucoup):.3f}"
                  f" ; baies / façade {statistics.median(b for _h, b, _r in peu):.3f} et "
                  f"{statistics.median(b for _h, b, _r in beaucoup):.3f}")
    maisons = lus.get("maison", [])
    if len(maisons) >= 8:
        par_hab, par_fac = dispersion([h for h, _b, _r in maisons]), dispersion([b for _h, b, _r in maisons])
        gain = 1 - par_hab / par_fac
        print(f"  critère posé avant le calcul (maisons) : dispersion {par_hab:.2f} par l'habitable contre {par_fac:.2f} "
              f"par la façade, {-gain * 100:+.0f} % ; il faut au moins {-CRITERE * 100:.0f} % : "
              f"{'TENU' if gain >= CRITERE else 'NON TENU'}")
    print("4. La surface habitable rapportée à l'emprise par niveau")
    niveaux_partie_4()
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
