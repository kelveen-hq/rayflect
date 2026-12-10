"""La fourchette des occupants : chaque scénario joué 3 fois, selon ce que font ceux qui manœuvrent.

Le résultat d'une mesure passive dépend des occupants : ouvrir la nuit, baisser les stores. Un seul comportement
donne un seul chiffre ; la fourchette en donne 3, et dit si le classement des scénarios tient de l'un à l'autre.

    fourchette_des_occupants = true         # dans le fichier d'étude ; ou : rayflect etude etude.toml --fourchette

LES 3 POINTS, les mêmes pour tous les usages (une option change le jour des bureaux non climatisés, voir plus bas) :
  - « jamais » : personne ne manœuvre. Les fenêtres de l'étude et les ouvrants des scénarios restent fermés, aux
    heures d'occupation comme sur leur plage ; les BSO manuels ne sont jamais baissés [D] ;
  - « mesure » : comme mesuré, la valeur centrale du catalogue (rayflect.comportements). Une plage qui passe minuit
    prend la part des fenêtres ouvertes la nuit, 37 %, 50 % les nuits de canicule (« renoptim_nuit_selon_canicule ») ;
    le jour et les heures d'occupation, les fenêtres s'ouvrent 60 % des jours (« renoptim_journees_jour_ouvert ») ;
    les seuils de température restent posés [H]. Les 2 sont mesurées en logement collectif, l'été (CSTB, RENOPTIM) :
    sur un autre usage, ou l'hiver, elles sont transposées [H], et le compte rendu le dit. Les BSO manuels prennent la
    population du dépôt, selon que l'usage est un logement ou non (config/system_constants.py, chaque part sourcée) ;
    EN OPTION, DES BUREAUX NON CLIMATISÉS (`fourchette_bureaux_loi_de_rijal = true`, `usage = "bureau"`, sans
    climatisation) : aux heures d'occupation que les fenêtres ouvrent, la part fixe des jours ouverts, mesurée en
    logement l'été, est remplacée par la loi de Rijal et al. 2008 (« rijal_2008 »), mesurée dans des bureaux toutes
    saisons : la part des fenêtres ouvertes selon la température opérative de la pièce et celle du dehors, jouée dans
    EnergyPlus à chaque pas de temps (rayflect.aeration, LA LOI DE RIJAL). Elle remplace les seuils de la RE2020 à
    ces heures. La nuit garde sa part mesurée (37 %, 50 % en canicule) et ses seuils, une plage de jour ou « jour et
    nuit » ses 60 % des jours et ses seuils hors occupation : la source n'observe que les heures de bureau. Sous
    climatisation, l'option est refusée : la source exclut ses bâtiments climatisés, et ses fenêtres se ferment déjà
    au-dessus de la consigne de froid (rayflect.aeration, SOUS CLIMATISATION).
    POURQUOI UNE OPTION, ET PAS LE DÉFAUT : la source relève un état ouvert ou fermé, pas une aire ; Rayflect ouvre
    toute l'aire ouvrable [H], et une fenêtre ouverte l'hiver est souvent entrebâillée. Le chauffage en sort en borne
    haute (bureaux du guide : 20 837 kWh au défaut, 31 449 avec la loi, mesuré le 10/12/2026), hors de l'étendue
    [jamais ; toujours] ; et la bande morte de la source n'est pas jouée. Il manque, pour en faire le défaut, une
    part d'aire ouverte en hiver, mesurée et sourcée ;
  - « toujours » : à chaque occasion. Les fenêtres s'ouvrent chaque jour de leur plage et à chaque heure d'occupation
    où les seuils de température le permettent : pour les fenêtres de l'étude, c'est la règle de la RE2020, telle que
    le calcul la joue sans fourchette ; les BSO manuels sont baissés à chaque heure de présence où le soleil direct et
    la chaleur sont là, relevés sinon (« a_chaque_occasion ») [D].
Ce que le fichier disait du comportement (assiduite, part_des_occupants, loi, assiduite_en_occupation, population) est
remplacé par chaque point : le compte rendu dit lequel. Tout le reste (plages, façades, seuils, type d'ouvrant,
ventilation mécanique, appareils, consignes) reste celui du fichier.

LE CALCUL. Le point « mesure » se joue dans le dossier de sortie, comme une étude ordinaire ; « jamais » et
« toujours » dans `occupants_jamais` et `occupants_toujours`. Chaque point joue d'abord son bâtiment tel quel, dont
les températures servent aux BSO manuels de ses autres scénarios. `resultats.json` est celui du point « mesure », avec
la clé `fourchette_des_occupants` : pour chaque grandeur principale, chaque scénario, les 3 valeurs, et si le
classement des scénarios tient sur toute la fourchette ou s'inverse.

RIEN N'IMPOSE jamais ≤ mesuré ≤ toujours : ouvrir peut refroidir l'été et coûter du chauffage, baisser un store coupe
le soleil d'hiver. La valeur mesurée est dite « hors de l'étendue » quand elle sort de [jamais ; toujours]. Avec la loi
des bureaux (en option), les 3 points restent ordonnés par l'air qu'ils font entrer l'été (jamais 0, la loi une part, toujours
toute l'aire dès que les seuils le permettent), pas l'hiver : la loi ouvre une petite part en hiver, que les seuils
de « toujours » ferment ; le chauffage mesuré peut sortir de l'étendue, par le haut.

CE QUI N'EST PAS FAIT : un voisin dont la température dépend de ses occupants (un mur mitoyen reste sans échange) ;
un niveau dont les occupants se comportent autrement que le reste (un élément `ouvrants` vaut pour tout le bâtiment).
Voir docs/FEUILLE_DE_ROUTE.md.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from rayflect import aeration, etude as etudes, hypotheses as hyp, protections_solaires as ps
from rayflect import resultats as format_des_resultats

POINTS = ("jamais", "mesure", "toujours")
LIBELLES = {"jamais": "personne ne manœuvre", "mesure": "comme mesuré", "toujours": "à chaque occasion"}
NUIT = "renoptim_nuit_selon_canicule"           # [S] la part des fenêtres ouvertes la nuit (rayflect.comportements)
JOUR = "renoptim_journees_jour_ouvert"          # [S] la part des journées où l'on ouvre le jour, [D] somme de 2 profils
BUREAUX = "rijal_2008"                          # [S] le jour des bureaux non climatisés : la loi de la pièce
BSO_JAMAIS = (("jamais_baisse", 1.0),)
BSO_TOUJOURS = (("a_chaque_occasion", 1.0),)
DOSSIERS = {"mesure": ".", "jamais": "occupants_jamais", "toujours": "occupants_toujours"}
DEFINITIONS = {
    "jamais": "personne ne manœuvre : fenêtres et ouvrants fermés, aux heures d'occupation comme sur leur plage ; BSO "
              "manuels jamais baissés [D]",
    "mesure": f"comme mesuré : la nuit, la part des fenêtres ouvertes « {NUIT} » (37 %, 50 % les nuits de "
              f"canicule) ; le jour et en occupation, les fenêtres ouvertes 60 % des jours (« {JOUR} ») ; les seuils "
              f"de température en plus [H] ; mesurées en logement collectif l'été (CSTB, RENOPTIM), transposées à tout "
              f"usage et toute saison [H] ; BSO manuels : la population du dépôt (config/system_constants.py)",
    "toujours": "à chaque occasion : fenêtres ouvertes chaque jour de leur plage et à chaque heure d'occupation où les "
                "seuils de température le permettent (la règle de la RE2020 pour les fenêtres de l'étude) ; BSO "
                "manuels baissés à chaque heure de présence où le soleil direct et la chaleur sont là, relevés sinon "
                "[D]",
}


DEFINITION_DES_BUREAUX = (
    f"bureaux non climatisés : aux heures d'occupation que les fenêtres ouvrent, la part des fenêtres ouvertes suit "
    f"la loi « {BUREAUX} » (Rijal et al. 2008, bureaux du Royaume-Uni, toutes saisons), selon la température "
    f"opérative de chaque pièce et celle du dehors, à chaque pas de temps, sans les seuils de la RE2020 ; hors "
    f"occupation, la plage garde sa part mesurée et ses seuils ; en option (fourchette_bureaux_loi_de_rijal = true), "
    f"le chauffage en sort en borne haute : une fenêtre ouverte l'est sur toute son aire ouvrable [H]")


def loi_des_bureaux(usage: Optional[str], climatise: bool, demandee: bool = False) -> bool:
    """Vrai quand le point « mesure » joue la loi des bureaux : l'option `fourchette_bureaux_loi_de_rijal`, dans un bureau
    non climatisé."""
    return demandee and usage == "bureau" and not climatise


def ouvrants(fiche: aeration.Ouvrants, point: str, bureaux: bool = False) -> aeration.Ouvrants:
    """L'élément `ouvrants` (ou les fenêtres de l'étude) tel que ce point le manœuvre : plages, façades et seuils gardés.
    `bureaux` : la loi des bureaux non climatisés remplace la part fixe du jour (voir `loi_des_bureaux`)."""
    aussi = fiche.aussi_en_occupation
    if point == "toujours":
        return dataclasses.replace(fiche, assiduite=1.0, part_des_occupants=None, loi=None, assiduite_en_occupation=1.0,
                                   loi_en_occupation=None)
    if point == "jamais":
        return dataclasses.replace(fiche, assiduite=0.0, part_des_occupants=None, loi=None,
                                   assiduite_en_occupation=0.0 if aussi else 1.0, loi_en_occupation=None)
    if point != "mesure":
        raise ValueError(f"point des occupants : « {point} » n'est pas {', '.join(POINTS)}")
    en_occupation = JOUR if aussi and not bureaux else 1.0
    # Les bureaux : la loi aux heures d'occupation que l'élément ouvre ; le reste de sa plage garde la part fixe.
    loi_en_occupation = BUREAUX if bureaux and (aussi or not fiche.de_nuit) else None
    if fiche.de_nuit:
        return dataclasses.replace(fiche, assiduite=1.0, part_des_occupants=NUIT, loi=None,
                                   assiduite_en_occupation=en_occupation, loi_en_occupation=loi_en_occupation)
    if bureaux and fiche.heures is None:
        # La loi remplace les seuils (rayflect.aeration) : ceux du fichier ne jouent plus, ils reprennent leur défaut.
        return dataclasses.replace(fiche, assiduite=1.0, part_des_occupants=None, loi=BUREAUX,
                                   assiduite_en_occupation=1.0, loi_en_occupation=None,
                                   seuil_interieur_c=hyp.OUVERTURE_T_INTERIEURE_MIN_C,
                                   exterieur_minimal_c=hyp.OUVERTURE_T_EXTERIEURE_MIN_C,
                                   ecart_minimal_k=hyp.OUVERTURE_ECART_MIN_K)
    return dataclasses.replace(fiche, assiduite=JOUR, part_des_occupants=None, loi=None,
                               assiduite_en_occupation=en_occupation, loi_en_occupation=loi_en_occupation)


def element(pose: Any, point: str, bureaux: bool = False) -> Any:
    """Un élément de scénario tel que ce point le manœuvre ; ce que les occupants ne manœuvrent pas reste tel quel."""
    if isinstance(pose, aeration.Ouvrants):
        return ouvrants(pose, point, bureaux)
    if isinstance(pose, ps.BSO) and pose.pilotage == "occupants":
        return dataclasses.replace(pose, population={"jamais": BSO_JAMAIS, "mesure": None, "toujours": BSO_TOUJOURS}[point])
    return pose


def scenarios(etude: "etudes.Etude", point: str) -> List["etudes.Scenario"]:
    """Les scénarios de l'étude, leurs éléments manœuvrés comme ce point le dit."""
    bureaux = loi_des_bureaux(etude.usage, etude.climatisation, etude.fourchette_bureaux_loi_de_rijal)
    return [dataclasses.replace(s, elements=[element(e, point, bureaux) for e in s.elements]) for s in etude.scenarios]


def _dire_l_element(pose: Any) -> Optional[str]:
    if isinstance(pose, aeration.Ouvrants):
        remplace = [f"{cle} = {getattr(pose, cle)!r}" for cle, defaut in (
            ("assiduite", 1.0), ("part_des_occupants", None), ("loi", None), ("assiduite_en_occupation", 1.0),
            ("loi_en_occupation", None))
            if getattr(pose, cle) != defaut]
        return (f"ouvrants {pose.quand()}" + (" (la nuit : part des fenêtres)" if pose.de_nuit else "")
                + (f" ; remplacés : {', '.join(remplace)}" if remplace else ""))
    if isinstance(pose, ps.BSO) and pose.pilotage == "occupants":
        return "BSO manuels" + (" ; remplacée : la population du fichier" if pose.population is not None else "")
    return None


def manoeuvres(etude: "etudes.Etude") -> List[str]:
    """Ce que les occupants manœuvrent dans l'étude, scénario par scénario. Vide : rien à mettre en fourchette."""
    dits = []
    for s in etude.scenarios:
        siens = [d for d in (_dire_l_element(e) for e in s.elements) if d]
        if etude.fenetres != "fermees" and not any(isinstance(e, aeration.Ouvrants) for e in s.elements):
            siens.insert(0, "fenêtres de l'étude " + ("jour et nuit" if etude.fenetres == "nuit" else "en occupation"))
        if siens:
            dits.append(f"« {s.nom} » : {' ; '.join(siens)}")
    return dits


def _pire(bilan: dict, cle: str, scenario: str) -> Optional[float]:
    if cle == "dh":
        pieces = (bilan.get("confort_d_ete") or {}).get("pieces") or {}
        return etudes._pire(pieces, scenario, lambda v: v["dh"]) if pieces else None
    par_piece = bilan.get(cle) or {}
    return etudes._pire(par_piece, scenario, lambda v: v) if par_piece else None


GRANDEURS = (
    ("chauffage_kwh", "besoin de chauffage", "kWh par an", lambda b, s: (b.get("chauffage_kwh") or {}).get(s)),
    ("froid_kwh", "besoin de froid", "kWh par an", lambda b, s: (b.get("froid_kwh") or {}).get(s)),
    ("dh", "degrés-heures d'inconfort à la façon de la RE2020, pièce la plus chaude", "°C.h par an",
     lambda b, s: _pire(b, "dh", s)),
    ("heures_au_dessus_de_26", "heures d'occupation au-dessus de 26 °C, pièce la plus chaude", "heures par an",
     lambda b, s: _pire(b, "heures_au_dessus_de_26", s)),
)


def _nombre(v: Optional[float]) -> str:
    return "" if v is None else f"{v:.0f}"


def classement(par_scenario: Dict[str, Dict[str, Optional[float]]], titre: str) -> dict:
    """Le classement tient-il d'un point à l'autre ? Plus petit vaut mieux. Une inversion : « a » fait strictement
    mieux que « b » à un point, strictement moins bien à un autre ; une égalité n'en est pas une."""
    noms = list(par_scenario)
    inversions = []
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            ecarts = {p: par_scenario[a][p] - par_scenario[b][p] for p in POINTS
                      if par_scenario[a][p] is not None and par_scenario[b][p] is not None}
            a_mieux = [p for p in POINTS if ecarts.get(p, 0) < 0]
            b_mieux = [p for p in POINTS if ecarts.get(p, 0) > 0]
            if a_mieux and b_mieux:
                pa = "mesure" if "mesure" in a_mieux else a_mieux[0]
                pb = "mesure" if "mesure" in b_mieux else b_mieux[0]
                inversions.append({"a": a, "b": b, "a_mieux_quand": pa, "b_mieux_quand": pb,
                                   "ecart": max(abs(ecarts[pa]), abs(ecarts[pb]))})
    inversions.sort(key=lambda x: -x["ecart"])
    if len(noms) < 2:
        phrase = f"{titre} : un seul scénario, rien à classer"
    elif not inversions:
        phrase = f"{titre} : le classement des scénarios tient sur toute la fourchette"
    else:
        x = inversions[0]
        va, vb = par_scenario[x["a"]], par_scenario[x["b"]]
        pa, pb = x["a_mieux_quand"], x["b_mieux_quand"]
        phrase = (f"{titre} : le classement s'inverse, « {x['a']} » fait mieux que « {x['b']} » "
                  f"{LIBELLES[pa]} ({_nombre(va[pa])} contre {_nombre(vb[pa])}), moins bien {LIBELLES[pb]} "
                  f"({_nombre(va[pb])} contre {_nombre(vb[pb])})")
        autres = len(inversions) - 1
        if autres:
            phrase += " ; 1 autre paire s'inverse" if autres == 1 else f" ; {autres} autres paires s'inversent"
    return {"tient": not inversions, "inversions": inversions, "phrase": phrase}


def assembler(rendus: Dict[str, dict], manoeuvre: Sequence[str], bureaux: bool = False) -> dict:
    """La clé `fourchette_des_occupants` d'un bilan, depuis les bilans des 3 points."""
    ordre = rendus["mesure"]["scenarios"]
    grandeurs: Dict[str, dict] = {}
    for cle, titre, unite, lire in GRANDEURS:
        par_scenario = {s: {p: lire(rendus[p], s) for p in POINTS} for s in ordre}
        if all(v["mesure"] is None for v in par_scenario.values()):
            continue                        # le froid d'une étude sans climatisation, les degrés-heures d'une climatisée
        for v in par_scenario.values():
            bornes = [v[p] for p in ("jamais", "toujours") if v[p] is not None]
            v["dans_l_etendue"] = (None if v["mesure"] is None or len(bornes) < 2
                                   else min(bornes) <= v["mesure"] <= max(bornes))
        grandeurs[cle] = {"titre": titre, "unite": unite, "par_scenario": par_scenario,
                          **classement({s: {p: v[p] for p in POINTS} for s, v in par_scenario.items()}, titre)}
    inversees = [g["titre"] for g in grandeurs.values() if not g["tient"]]
    if len(ordre) < 2:
        phrase = "Un seul scénario : la fourchette dit son étendue, il n'y a rien à classer."
    elif not inversees:
        phrase = ("Le classement des scénarios tient sur toute la fourchette des occupants, de « personne ne manœuvre » "
                  "à « à chaque occasion », pour chaque grandeur.")
    else:
        tiennent = [g["titre"] for g in grandeurs.values() if g["tient"]]
        phrase = ("Le classement des scénarios s'inverse dans la fourchette des occupants pour : " + ", ".join(inversees)
                  + (" ; il tient pour : " + ", ".join(tiennent) if tiennent else "") + ".")
    definitions = dict(DEFINITIONS)
    if bureaux:
        definitions["mesure"] += " ; " + DEFINITION_DES_BUREAUX
    return {"points": list(POINTS), "dossiers": dict(DOSSIERS), "definitions": definitions,
            "manoeuvres": list(manoeuvre), "grandeurs": grandeurs, "phrase": phrase}


def calculer(etude: "etudes.Etude", sortie, dire: Callable[[str], None] = print,
             suivre: Optional[Callable[[Any], None]] = None) -> dict:
    """Joue l'étude aux 3 points ; rend le bilan du point « mesure », avec la clé `fourchette_des_occupants`, et
    l'écrit dans `sortie/resultats.json`. Lève `EtudeInvalide` quand rien n'est manœuvré par les occupants."""
    manoeuvre = manoeuvres(etude)
    if not manoeuvre:
        raise etudes.EtudeInvalide("fourchette_des_occupants : rien dans cette étude n'est manœuvré par les occupants "
                                   "(fenêtres fermées, ni ouvrants ni BSO manuels) ; les 3 points seraient les mêmes")
    sortie = Path(sortie)
    rendus: Dict[str, dict] = {}
    for point in ("mesure", "jamais", "toujours"):
        dire(f"occupants : {LIBELLES[point]} ({point})")
        joue = dataclasses.replace(etude, scenarios=scenarios(etude, point), point_des_occupants=point)
        rendus[point] = etudes.calculer(joue, sortie / DOSSIERS[point], dire, suivre)
    bilan = dict(rendus["mesure"])
    bilan["fourchette_des_occupants"] = assembler(
        rendus, manoeuvre, loi_des_bureaux(etude.usage, etude.climatisation, etude.fourchette_bureaux_loi_de_rijal))
    format_des_resultats.controler(bilan)
    (sortie / "resultats.json").write_text(json.dumps(bilan, indent=2, ensure_ascii=False), encoding="utf-8")
    return bilan


def dire(fourchette: dict) -> List[str]:
    """La partie du compte rendu : pour chaque grandeur, la valeur mesurée et l'étendue [jamais ; toujours]."""
    lignes = ["", "La fourchette des occupants : la valeur mesurée, et l'étendue [jamais ; toujours]",
              f"  {fourchette['phrase']}"]
    lignes += [f"  - {p} : {fourchette['definitions'][p]}" for p in fourchette["points"]]
    lignes += ["  - manœuvré dans cette étude :"] + [f"      {m}" for m in fourchette["manoeuvres"]]
    lignes.append(f"  - « jamais » et « toujours » sont joués dans {fourchette['dossiers']['jamais']} et "
                  f"{fourchette['dossiers']['toujours']}, à côté de ce compte rendu")
    for grandeur in fourchette["grandeurs"].values():
        noms = list(grandeur["par_scenario"])
        largeur = max([len("scénario")] + [len(n) for n in noms]) + 2
        lignes += ["", f"{grandeur['titre']}, {grandeur['unite']}",
                   f"{'scénario':<{largeur}}{'mesuré':>10}{'[jamais ; toujours]':>24}"]
        for nom, v in grandeur["par_scenario"].items():
            etendue = f"[{_nombre(v['jamais'])} ; {_nombre(v['toujours'])}]"
            hors = "   hors de l'étendue" if v["dans_l_etendue"] is False else ""
            lignes.append(f"{nom:<{largeur}}{_nombre(v['mesure']):>10}{etendue:>24}{hors}")
        lignes.append(f"  - {grandeur['phrase']}")
    return lignes
