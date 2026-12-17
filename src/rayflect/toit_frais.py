"""Le toit frais sur l'année : ce qu'un revêtement de toit gagne l'été, ce qu'il coûte l'hiver, et le net.

Un toit clair renvoie le soleil : moins de chaleur sous le toit l'été, et aussi moins l'hiver, quand ce soleil aidait le
chauffage. Le compte rendu met les 2 côte à côte, pour chaque scénario qui change le toit (un élément `toit` ou
`toiture_vegetalisee`, ou `absorption_du_toit` dans `[scenario.parois]`), face à SA RÉFÉRENCE : le scénario qui a
tout pareil sauf le toit (les
mêmes éléments, les mêmes parois, la même consigne), s'il y en a un ; sinon le premier scénario de l'étude. Ainsi
« isolé, toit clair » se lit face à « isolé », et « panneaux, toit clair » face à « panneaux » :

  - CLIMATISÉ : le froid évité et le chauffage en plus, en besoins (kWh de chaleur et de froid), puis le net = froid évité
    − chauffage en plus. Avec une table [energie], le net en énergie achetée, en euros et en CO2 : un kWh de froid
    s'achète en électricité divisée par le rendement de la climatisation, un kWh de chaleur selon le chauffage. Le net
    en besoins et le net en euros peuvent donc avoir des signes contraires ;
  - NON CLIMATISÉ : le gain d'été est du confort, pas de l'énergie : les degrés-heures et les heures au-dessus de 26 °C
    évités dans la pièce la plus chaude, à côté du chauffage en plus. Aucun net en kWh n'est fait : on n'additionne pas
    des °C.h et des kWh.

« À SAVOIR » quand le net est négatif ou proche de 0 : moins de 10 % du froid évité [H : le seuil d'une différence
qu'on ne lit plus sur une année type, dont les résultats absolus bougent davantage d'un tirage à l'autre].

Le bilan de chaleur du toit (rayflect.bilan, poste « toiture ») est rendu à côté, l'hiver (novembre à mars) et l'été
(juin à août) : la chaleur que le toit apporte aux pièces chauffées (positive) ou leur prend (négative).

LA PUISSANCE À INSTALLER NE CHANGE PAS : le chauffage se dimensionne au jour de base, sans soleil (rayflect.puissance) ;
un toit clair n'y change rien, et le compte rendu le dit quand les 2 puissances sont égales.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from rayflect import bilan as bilan_de_chaleur

PROCHE_DE_ZERO = 0.10           # [H] un net de moins de 10 % du froid évité se dit « proche de 0 »


def change_le_toit(scenario) -> bool:
    """Le scénario change-t-il le dessus du toit (revêtement, toiture végétalisée) ?"""
    return (any(isinstance(e, _du_toit()) for e in scenario.elements)
            or (scenario.parois or {}).get("absorption_du_toit") is not None)


def _du_toit() -> tuple:
    """Les éléments qui changent le dessus du toit."""
    from rayflect import protections_solaires as ps
    from rayflect.toiture_vegetalisee import ToitureVegetalisee

    return (ps.Toit, ToitureVegetalisee)


def _sans_le_toit(scenario) -> tuple:
    return ([e for e in scenario.elements if not isinstance(e, _du_toit())],
            {k: v for k, v in (scenario.parois or {}).items() if k != "absorption_du_toit"},
            getattr(scenario, "chauffage_c", None))


def reference_de(scenario, scenarios: Sequence[Any]) -> str:
    """Le scénario qui a tout pareil sauf le toit ; à défaut, le premier de l'étude."""
    cible = _sans_le_toit(scenario)
    for autre in scenarios:
        if autre is not scenario and not change_le_toit(autre) and _sans_le_toit(autre) == cible:
            return autre.nom
    return scenarios[0].nom


def _toiture(bilan: dict, nom: str) -> Optional[Dict[str, int]]:
    chaleur = (bilan.get("bilan_de_chaleur") or {}).get(nom)
    if not chaleur:
        return None
    ligne = next((ligne for ligne in chaleur["postes"] if ligne["poste"] == bilan_de_chaleur.TOITURE), None)
    if ligne is None:
        return {"annee": 0, "hiver": 0, "ete": 0}
    return {"annee": ligne["kwh"], "hiver": sum(ligne["par_mois"][m - 1] for m in bilan_de_chaleur.HIVER),
            "ete": sum(ligne["par_mois"][m - 1] for m in bilan_de_chaleur.ETE)}


def _pire_piece(par_piece: dict, reference: str, lire) -> Optional[str]:
    """La pièce la plus chaude du scénario de référence (sous le toit, d'ordinaire)."""
    valeurs = {cle: lire(v[reference]) for cle, v in par_piece.items() if v.get(reference) is not None}
    return max(valeurs, key=valeurs.get) if valeurs else None


def resumer(bilan: dict, scenarios: Sequence[Any]) -> Dict[str, dict]:
    """Par scénario qui change le toit : le gain d'été, le chauffage en plus, le net, et ce qu'il faut savoir."""
    if not scenarios:
        return {}
    climatise = bool(bilan.get("froid_kwh"))
    pieces_dh = ((bilan.get("confort_d_ete") or {}).get("pieces")) or {}
    chaudes = bilan.get("heures_au_dessus_de_26") or {}
    rendu: Dict[str, dict] = {}
    for scenario in scenarios:
        nom, reference = scenario.nom, reference_de(scenario, scenarios)
        if not change_le_toit(scenario) or reference == nom:
            continue
        en_plus = bilan["chauffage_kwh"][nom] - bilan["chauffage_kwh"][reference]
        un: Dict[str, Any] = {"reference": reference, "chauffage_en_plus_kwh": en_plus, "froid_evite_kwh": None,
                              "net_kwh": None, "piece": None, "dh_evites": None, "heures_chaudes_evitees": None,
                              "euros_evites": None, "kgco2_evites": None, "puissance_inchangee": None,
                              "toiture_reference": _toiture(bilan, reference), "toiture": _toiture(bilan, nom),
                              "a_savoir": []}
        if climatise:
            evite = bilan["froid_kwh"][reference] - bilan["froid_kwh"][nom]
            un["froid_evite_kwh"] = evite
            un["net_kwh"] = evite - en_plus
        piece = _pire_piece(pieces_dh, reference, lambda v: v["dh"]) if pieces_dh else None
        if piece is not None and pieces_dh[piece].get(nom) is not None:
            un["piece"] = piece
            un["dh_evites"] = pieces_dh[piece][reference]["dh"] - pieces_dh[piece][nom]["dh"]
        chaude = piece if piece in chaudes else (_pire_piece(chaudes, reference, lambda v: v) if chaudes else None)
        if chaude is not None and chaudes[chaude].get(nom) is not None:
            un["piece"] = un["piece"] or chaude
            un["heures_chaudes_evitees"] = chaudes[chaude][reference] - chaudes[chaude][nom]
        comptes = bilan.get("energie") or {}
        if reference in comptes and nom in comptes:
            for cle, sortie in (("euros", "euros_evites"), ("kgco2", "kgco2_evites")):
                a, b = comptes[reference].get(cle), comptes[nom].get(cle)
                un[sortie] = None if a is None or b is None else a - b
        puissances = bilan.get("puissance") or {}
        cle = "chauffage_au_jour_de_base_kw"
        if (puissances.get(reference) or {}).get(cle) is not None and (puissances.get(nom) or {}).get(cle) is not None:
            un["puissance_inchangee"] = puissances[reference][cle] == puissances[nom][cle]
        un["a_savoir"] = _a_savoir(un, climatise)
        rendu[nom] = un
    return rendu


def _a_savoir(un: dict, climatise: bool) -> List[str]:
    dits = []
    if climatise and un["net_kwh"] is not None:
        evite, net = un["froid_evite_kwh"], un["net_kwh"]
        if net < 0:
            dits.append(f"à savoir : le chauffage en plus ({un['chauffage_en_plus_kwh']} kWh) dépasse le froid évité "
                        f"({evite} kWh) ; sur l'année, ce toit coûte plus de besoins qu'il n'en évite")
        elif evite <= 0 or net < PROCHE_DE_ZERO * evite:
            dits.append(f"à savoir : le net est proche de 0 ({net:+d} kWh, moins de {PROCHE_DE_ZERO * 100:g} % du froid "
                        f"évité) ; il se lit dans l'écart d'une année type à l'autre")
    if un["euros_evites"] is not None and un["euros_evites"] < 0:
        dits.append(f"à savoir : en euros, ce toit coûte {-un['euros_evites']} € par an de plus qu'il ne fait gagner")
    if not climatise and un["dh_evites"] is not None and un["dh_evites"] <= 0:
        dits.append("à savoir : ce toit n'évite aucun degré-heure dans la pièce la plus chaude")
    return dits


def dire(resumes: Dict[str, dict]) -> List[str]:
    """Le compte rendu : pour chaque scénario de toit, l'été, l'hiver et le net, côte à côte."""
    if not resumes:
        return []
    lignes = ["", "Le toit sur l'année : ce qu'il gagne l'été, ce qu'il coûte l'hiver, chaque scénario face à sa "
                  "référence (le même sans le changement du toit)"]
    for nom, un in resumes.items():
        morceaux = []
        if un["froid_evite_kwh"] is not None:
            morceaux.append(f"froid évité {un['froid_evite_kwh']:+d} kWh")
        if un["dh_evites"] is not None:
            morceaux.append(f"degrés-heures évités {un['dh_evites']:+d} °C.h")
        if un["heures_chaudes_evitees"] is not None:
            morceaux.append(f"heures chaudes évitées {un['heures_chaudes_evitees']:+d}")
        morceaux.append(f"chauffage en plus {un['chauffage_en_plus_kwh']:+d} kWh")
        if un["net_kwh"] is not None:
            morceaux.append(f"net {un['net_kwh']:+d} kWh de besoins évités")
        else:
            morceaux.append("pas de net en kWh : sans climatisation, le gain d'été est du confort")
        lignes.append(f"  « {nom} », face à « {un['reference']} » : " + ", ".join(morceaux))
        if un["piece"]:
            lignes.append(f"    pièce la plus chaude : {un['piece'].split(' | ', 1)[-1]}")
        if un["euros_evites"] is not None or un["kgco2_evites"] is not None:
            e = "à demander" if un["euros_evites"] is None else f"{un['euros_evites']:+d} €"
            c = "à demander" if un["kgco2_evites"] is None else f"{un['kgco2_evites']:+d} kg CO2"
            lignes.append(f"    évité par an, chauffage et climatisation achetés : {e}, {c}")
        if un["toiture"] is not None and un["toiture_reference"] is not None:
            r, s = un["toiture_reference"], un["toiture"]
            lignes.append(f"    chaleur apportée par le toit aux pièces chauffées, kWh : hiver {r['hiver']:+d} → "
                          f"{s['hiver']:+d}, été {r['ete']:+d} → {s['ete']:+d}")
        if un["puissance_inchangee"]:
            lignes.append("    puissance de chauffage à installer inchangée : le jour de base se joue sans soleil")
        lignes += [f"    {d}" for d in un["a_savoir"]]
    return lignes
