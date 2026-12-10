"""La complétude et la confiance d'un bâtiment commun : ce qui est lu, déduit, supposé, et une note d'ensemble.

Le relevé par adresse (`io/depuis_adresse`) et celui d'une emprise GeoJSON (`io/depuis_geojson`) disent, valeur clé
par valeur clé, si elle est lue dans une base, donnée, déduite de valeurs lues, ou supposée (`completude`). Un attribut
lu dans un fichier compte comme une valeur donnée (`DONNEES`), pas lue dans une base. La NOTE DE CONFIANCE résume
cela en un chiffre sur 100, pondéré par le poids de chaque valeur sur le chauffage ou la surchauffe d'été : une valeur
lourde qui manque fait plus baisser la note qu'une valeur légère. Ce module ne demande pas shapely : le lecteur du
bâtiment commun s'en sert pour une étude.

LA NOTE. Chaque valeur clé reçoit un crédit selon son origine (`CREDITS`) : lue dans une base ou donnée, 1 ; déduite
de valeurs lues, 0,8 [H : un calcul depuis des valeurs lues ajoute sa propre erreur] ; supposée ou absente, 0. Une
valeur que 2 sources contredisent (une ligne de `desaccords` qui commence par son nom) reçoit 0, comme une valeur
supposée [H : on ne sait pas laquelle des 2 est juste ; une note plus haute rassurerait à tort]. La note vaut
100 × somme(poids × crédit) / somme(poids), arrondie à l'entier.

LES POIDS (`POIDS_DES_VALEURS_CLES`) : le plus grand écart, en valeur absolue, du chauffage OU des degrés-heures de
surchauffe quand la valeur est divisée par 2 ou doublée (décision du 10/12/2026 : l'outil sert autant au confort d'été
qu'au chauffage ; la part vitrée pèse 11 % sur l'un, 19 % sur l'autre). Chaque `poids_source` dit laquelle des 2
grandeurs le donne. Tous mesurés [D] par `verification/poids_des_hypotheses.py` (bureaux de 20 × 10 m sur 2 niveaux à Bordeaux) :
  - l'année de construction fixe ensemble par sa période le U des murs, celui du toit et l'étanchéité par défaut
    (`hypotheses.parois_retenues`) : la somme de leurs 3 poids (`hypotheses.POIDS_DES_HYPOTHESES`) ;
  - l'usage : les apports intérieurs (il fixe aussi horaires et consignes, non mesurés : poids par défaut bas) ;
  - l'emprise, la hauteur (d'étage, à niveaux égaux), les niveaux, le vitrage (la part vitrée), la mitoyenneté (un
    mur de 10 × 6 m mitoyen contre aucun) et la position (déplacée de 111 m) : `hypotheses.POIDS_DE_LA_GEOMETRIE`.
    La position pèse moins de 1 % : une position mal placée ne baisse presque pas la note.
L'inertie n'a pas de poids ici : aucune valeur clé ne la fixe (la période ne la change pas, `hypotheses.Parois`).
Sur un autre usage ou un autre climat, ces poids changent ; leur ordre reste.

CE QUE LA NOTE NE DIT PAS : si le bon bâtiment a été retenu parmi ceux de l'adresse, ni la justesse d'une valeur lue
dans une base (une base peut se tromper sans qu'une autre la contredise). Elle se lit avec ce qui est à demander.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from rayflect import hypotheses as hyp

# Les valeurs clés du bâtiment pour une étude, et où les trouver dans le bâtiment commun. Liste [H] : ce que
# l'étude ne peut pas tirer d'ailleurs. Une valeur que plusieurs façades portent (le vitrage) est supposée dès qu'une
# façade l'est.
VALEURS_CLES = (("position", "lieu.position"), ("emprise", "emprise_m"), ("hauteur", "hauteur_m"),
                ("niveaux", "nombre_de_niveaux"), ("année de construction", "enveloppe.annee_construction"),
                ("usage", "usage"), ("vitrage", "vitrage_m2"), ("mitoyenneté", "longueur_mitoyenne_m"))
BASES = ("bd_topo", "rnb", "bdnb")
# Les valeurs données : saisies par une personne, ou lues dans un fichier qu'elle a apporté (`io/depuis_geojson`,
# provenance « autre_source »). Ce fichier peut venir d'une base, mais Rayflect ne voit ni laquelle ni s'il a été
# retouché : la valeur n'est pas dite « lue dans une base », elle est donnée par qui apporte le fichier.
DONNEES = ("saisie", "autre_source")

CREDITS = {"lue": 1.0, "donnee": 1.0, "deduite": 0.8, "supposee": 0.0}    # [H] voir l'en-tête
CREDIT_CONTREDITE = 0.0                                                    # [H] voir l'en-tête
EN_CLAIR = {"lue": "lue dans une base", "donnee": "donnée", "deduite": "déduite de valeurs lues",
            "supposee": "supposée ou absente", "contredite": "contredite par 2 sources"}


GRANDEURS = ("chauffage", "degrés-heures")       # dans l'ordre des tuples de hypotheses.POIDS_DES_HYPOTHESES


def _poids_mesure(detail: str, *cles: str) -> Tuple[float, str]:
    """(poids, source) : pour chaque grandeur que la valeur fixe, le plus grand écart, en valeur absolue, du chauffage
    ou des degrés-heures quand elle est divisée par 2 ou doublée ; sommé sur ces grandeurs. La source dit laquelle
    des 2 gouverne chacune."""
    mesures = {**hyp.POIDS_DES_HYPOTHESES, **hyp.POIDS_DE_LA_GEOMETRIE}
    total, dites = 0.0, []
    for cle in cles:
        ecarts = {nom: max(abs(x) for x in mesures[cle][1 + rang]) for rang, nom in enumerate(GRANDEURS)}
        gouverne = max(GRANDEURS, key=lambda nom: ecarts[nom])
        total += ecarts[gouverne]
        valeur = f"{ecarts[gouverne]:.2f}".replace(".", ",")
        dites.append(f"{cle} {valeur} sur les {gouverne}" if gouverne == "degrés-heures"
                     else f"{cle} {valeur} sur le {gouverne}")
    return round(total, 2), f"[D : {hyp.POIDS_SOURCE} ; {detail} ; {' + '.join(dites)}]"


# nom : (poids sur le chauffage ou la surchauffe, d'où vient ce poids et quelle grandeur le donne)
POIDS_DES_VALEURS_CLES: Dict[str, Tuple[float, str]] = {
    "année de construction": _poids_mesure("la période fixe ensemble le U des murs, celui du toit et l'étanchéité "
                                           "par défaut : somme de leurs poids", "u_mur", "u_toit", "etancheite"),
    "usage": _poids_mesure("les apports intérieurs de l'usage ; il fixe aussi horaires et consignes, non mesurés : "
                           "poids par défaut bas", "apports"),
    "emprise": _poids_mesure("aire au sol ÷2 ou ×2, à forme égale", "emprise"),
    "hauteur": _poids_mesure("hauteur d'étage ÷2 ou ×2, à niveaux égaux", "hauteur_d_etage"),
    "niveaux": _poids_mesure("1 ou 4 niveaux pour 2", "niveaux"),
    "vitrage": _poids_mesure("vitrage de chaque façade ÷2 ou ×2", "part_vitree"),
    "mitoyenneté": _poids_mesure("un mur de 10 × 6 m mitoyen contre aucun", "mitoyen"),
    "position": _poids_mesure("le point déplacé de 111 m", "position"),
}


def _valeurs(objet: Any, chemin: str = "") -> List[Tuple[str, dict]]:
    if isinstance(objet, dict):
        if "provenance" in objet and "valeur" in objet:
            return [(chemin, objet)]
        return [x for cle, valeur in objet.items() if cle not in ("manques", "desaccords")
                for x in _valeurs(valeur, f"{chemin}.{cle}" if chemin else cle)]
    if isinstance(objet, list):
        return [x for rang, valeur in enumerate(objet)
                for x in _valeurs(valeur, f"{chemin}[{valeur.get('id', rang) if isinstance(valeur, dict) else rang}]")]
    return []


def completude(bc: Dict[str, Any]) -> Dict[str, List[str]]:
    """Les valeurs clés rangées par origine : lue (dans une base), donnee, deduite, supposee (ou absente)."""
    provenances: Dict[str, List[str]] = {}
    for chemin, champ in _valeurs(bc):
        cle = chemin.rsplit(".", 1)[-1] if chemin.startswith("facades[") else chemin
        provenances.setdefault(cle, []).append(champ["provenance"])
    rangs: Dict[str, List[str]] = {"lue": [], "donnee": [], "deduite": [], "supposee": []}
    for nom, chemin in VALEURS_CLES:
        vues = provenances.get(chemin, [])
        if not vues or any(p == "supposee" for p in vues):
            rangs["supposee"].append(nom)
        elif any(p in DONNEES for p in vues):
            rangs["donnee"].append(nom)
        elif all(p in BASES for p in vues):
            rangs["lue"].append(nom)
        else:
            rangs["deduite"].append(nom)
    return rangs


def contredites(bc: Dict[str, Any]) -> List[str]:
    """Les valeurs clés que 2 sources contredisent : une ligne de `desaccords` commence par leur nom."""
    lignes = [str(d) for d in bc.get("desaccords") or []]
    return [nom for nom, _chemin in VALEURS_CLES if any(d.startswith(f"{nom} :") for d in lignes)]


def note(bc: Dict[str, Any]) -> Dict[str, Any]:
    """La note de confiance du bâtiment commun, sur 100, avec sa raison en clair et le détail par valeur clé."""
    origine = {nom: rang for rang, noms in completude(bc).items() for nom in noms}
    contre = set(contredites(bc))
    total = sum(p for p, _s in POIDS_DES_VALEURS_CLES.values())
    valeurs, pertes, obtenu = [], [], 0.0
    for nom, _chemin in VALEURS_CLES:
        poids, source = POIDS_DES_VALEURS_CLES[nom]
        credit = CREDIT_CONTREDITE if nom in contre else CREDITS[origine[nom]]
        obtenu += poids * credit
        valeurs.append({"nom": nom, "origine": origine[nom], "contredite": nom in contre, "poids": poids,
                        "poids_source": source, "credit": credit})
        if credit < 1.0:
            etat = EN_CLAIR["contredite" if nom in contre else origine[nom]]
            pertes.append((100.0 * poids * (1.0 - credit) / total, nom, etat))
    rendu = round(100.0 * obtenu / total)
    supposes = [nom for nom, (_p, s) in POIDS_DES_VALEURS_CLES.items() if not s.startswith("[D")]
    dites = [(q, nom, etat) for q, nom, etat in sorted(pertes, reverse=True) if round(q) >= 1]
    if dites:
        raison = "perd " + " ; ".join(f"{q:.0f} point{'s' if round(q) > 1 else ''} : {nom} (valeur {etat})"
                                      for q, nom, etat in dites)
    elif pertes:
        raison = "perd moins de 1 point par valeur : " + ", ".join(f"{nom} (valeur {etat})" for _q, nom, etat in pertes)
    else:
        raison = "toutes les valeurs clés sont lues dans une base ou données"
    raison += (f". Pondérée par le poids de chaque valeur sur le chauffage ou la surchauffe, mesuré "
               f"[D : {hyp.POIDS_SOURCE}]"
               + (f" sauf pour {', '.join(supposes)}, supposé [H]" if supposes else "")
               + ". Ne dit pas si le bon bâtiment est retenu")
    return {"note": int(rendu), "sur": 100, "raison": raison, "valeurs": valeurs}
