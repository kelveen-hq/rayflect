"""Les ponts thermiques de liaison, comptés par défaut depuis le 10/12/2026 ; `ponts_thermiques = false` dans l'étude
rend l'ancien calcul, qui ne compte que les parois (U × A), avec des fichiers d'entrée identiques à ceux d'avant. Une
table `[ponts_thermiques]` dit ce qu'on sait (isolation, menuiseries, nombre de logements).

Les 5 liaisons de la méthode 3CL-DPE 2021 sont comptées, chacune avec son coefficient linéique ψ (W/m.K) et sa longueur
lue sur la géométrie du modèle :

  - plancher bas / mur : le pied des murs extérieurs d'une pièce posée sur le sol, le dehors ou un local non chauffé ;
  - plancher intermédiaire / mur : le pied des murs extérieurs d'une pièce posée sur un autre niveau chauffé ;
  - plancher haut / mur : le haut des murs extérieurs d'une pièce sous un toit ou sous un local non chauffé ;
  - refend / mur : la longueur forfaitaire de la 3CL pour un immeuble de logements, 2 × Hsp × (logements − niveaux),
    seulement quand le nombre de logements est donné : il n'est dans aucune donnée du modèle, et aucun nombre n'est
    supposé ; sans lui, le compte rendu le met dans « à demander » (les cloisons du modèle sont légères : la 3CL les
    néglige). Hsp, la hauteur sous plafond, est la hauteur des pièces du modèle (d'un plancher au suivant) moins
    l'épaisseur du plancher du modèle (20 cm [H], rayflect.hypotheses) : la 3CL n'en donne pas par défaut ;
  - menuiserie / mur : le tour des fenêtres des murs extérieurs, et celui des portes sans leur seuil.

SOURCE [S] : méthode 3CL-DPE 2021, annexe 1 de l'arrêté du 31 mars 2021, version consolidée « Dernière mise à jour -
Octobre 2021 » (rt-re-batiment.developpement-durable.gouv.fr), §3.4, p. 32 à 37 ; lue le 10/12/2026. Les valeurs y sont
les mêmes que dans la version de février 2021 ; seules les pages ont glissé de 1.
  - « Aucun coefficient de réduction des températures (b) n'est appliqué aux ponts thermiques » (p. 33) ;
  - l'isolation inconnue (p. 33) : avant 1975, la paroi n'est pas isolée ; à partir de 1975, les murs sont isolés par
    l'intérieur, les plafonds par l'extérieur, les planchers sur terre-plein ne sont pas isolés avant 2001 et le sont
    par l'extérieur (en sous-face) à partir de 2001, les autres planchers sont isolés par l'extérieur ;
  - « les murs en ossature bois sont traités comme des murs à isolation répartie » (p. 33) ; « seuls les murs et
    planchers constitués d'un matériau lourd » portent les ponts de plancher et de refend (p. 35 et 36).

UN USAGE NON RÉSIDENTIEL : la 3CL est la méthode des logements. Les ψ des liaisons plancher / mur et menuiserie / mur
sont empruntés tels quels [H] ; le refend n'est pas compté (sa longueur forfaitaire compte des logements).

UN BALCON QUI PORTE SON PROPRE PONT (psi_w_m_k ou isolation_du_mur) l'emporte sur la liaison plancher / mur sous sa
dalle : elle n'est pas comptée ici. Avec `ponts_thermiques` donné explicitement, l'étude est refusée (rayflect.etude).

OÙ VA LE PONT : chaque pièce reçoit la somme de ses ψ × L, posée dans le U de ses murs extérieurs (ΔU = Σ ψ L / aire
opaque des murs), comme le pont du balcon (rayflect.protections_solaires.Balcon) : la chaleur part bien vers le dehors,
à la bonne pièce ; ni le froid local de la liaison, ni sa masse ne sont représentés.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

SOURCE = "[S] 3CL-DPE 2021, annexe 1 de l'arrêté du 31/03/2021, version consolidée d'octobre 2021, §3.4"
MURS = ("non_isole", "iti", "ite", "itr")                 # isolé par l'intérieur, l'extérieur, isolation répartie
PLANCHERS = ("non_isole", "iti", "ite")                   # plancher bas : ITI sous chape, ITE en sous-face
POSITIONS = ("nu_exterieur", "tunnel", "nu_interieur")    # la menuiserie dans l'épaisseur du mur
DORMANTS_CM = (5, 10)

# kpb, plancher bas / mur, p. 35 : PLANCHER_BAS[mur][plancher].
PLANCHER_BAS = {
    "non_isole": {"non_isole": 0.39, "iti": 0.47, "ite": 0.80},
    "iti": {"non_isole": 0.31, "iti": 0.08, "ite": 0.71},
    "ite": {"non_isole": 0.49, "iti": 0.48, "ite": 0.64},
    "itr": {"non_isole": 0.35, "iti": 0.10, "ite": 0.45},
}
# kpi, plancher intermédiaire / mur, p. 35.
PLANCHER_INTERMEDIAIRE = {"non_isole": 0.86, "iti": 0.92, "ite": 0.13, "itr": 0.24}
# kph, plancher haut lourd / mur, p. 36 : PLANCHER_HAUT[mur][plancher]. ITI : isolant sous le plancher haut ; ITE : dessus.
PLANCHER_HAUT = {
    "non_isole": {"non_isole": 0.30, "iti": 0.83, "ite": 0.40},
    "iti": {"non_isole": 0.27, "iti": 0.07, "ite": 0.75},
    "ite": {"non_isole": 0.55, "iti": 0.76, "ite": 0.58},
    "itr": {"non_isole": 0.40, "iti": 0.30, "ite": 0.48},
}
# krf, refend / mur, p. 36.
REFEND = {"non_isole": 0.73, "iti": 0.82, "ite": 0.13, "itr": 0.20}
# kmen, menuiserie / mur, p. 37 : MENUISERIE[(mur, retour d'isolant)][position] = (Lp 5 cm, Lp 10 cm). ITR : 0,2 partout.
MENUISERIE = {
    ("non_isole", False): {"nu_exterieur": (0.43, 0.29), "tunnel": (0.31, 0.19), "nu_interieur": (0.38, 0.25)},
    ("iti", True): {"nu_exterieur": (0.22, 0.18), "tunnel": (0.16, 0.13), "nu_interieur": (0.0, 0.0)},
    ("iti", False): {"nu_exterieur": (0.43, 0.29), "tunnel": (0.31, 0.19), "nu_interieur": (0.0, 0.0)},
    ("ite", True): {"nu_exterieur": (0.0, 0.0), "tunnel": (0.19, 0.15), "nu_interieur": (0.25, 0.20)},
    ("ite", False): {"nu_exterieur": (0.0, 0.0), "tunnel": (0.45, 0.40), "nu_interieur": (0.90, 0.80)},
    ("itr", True): {"nu_exterieur": (0.2, 0.2), "tunnel": (0.2, 0.2), "nu_interieur": (0.2, 0.2)},
    ("itr", False): {"nu_exterieur": (0.2, 0.2), "tunnel": (0.2, 0.2), "nu_interieur": (0.2, 0.2)},
}
# [H] La place de la menuiserie quand l'étude ne la donne pas : la 3CL n'en donne pas par défaut. Celle où l'isolant,
# s'il y en a, vient contre le dormant : au nu intérieur derrière un doublage, au nu extérieur sous un isolant
# extérieur ; en tunnel dans un mur sans isolant. Une isolation extérieure posée après coup, fenêtres restées au nu
# intérieur, se donne : menuiseries = "nu_interieur" (0,9 W/m.K sans retour d'isolant, au lieu de 0).
POSITION_PAR_DEFAUT = {"non_isole": "tunnel", "iti": "nu_interieur", "ite": "nu_exterieur", "itr": "tunnel"}
EN_CLAIR = {"non_isole": "non isolé", "iti": "ITI", "ite": "ITE", "itr": "ITR", "nu_exterieur": "au nu extérieur",
            "tunnel": "en tunnel", "nu_interieur": "au nu intérieur"}
DORMANT_PAR_DEFAUT_CM = 5           # [H] un dormant courant ; la 3CL arrondit à 5 ou 10 cm
AVANT_1975 = ("avant_1948", "1949_1974")
DEPUIS_2001 = ("2001_2005", "2006_2012", "2013_2020", "2021_et_apres")
TOLERANCE_M = 0.01


@dataclass(frozen=True)
class PontsThermiques:
    """Ce que l'étude dit des ponts thermiques ; tout ce qui est laissé vide vient de la 3CL (période) ou d'une [H].

    `murs`, `plancher_bas`, `plancher_haut` : le type d'isolation (MURS, PLANCHERS) ; `menuiseries` : leur place
    (POSITIONS) ; `dormant_cm` : 5 ou 10 ; `retour_d_isolant` : l'isolant revient contre le dormant ; `logements` : le
    nombre de logements d'un immeuble, pour le refend.
    """
    murs: Optional[str] = None
    plancher_bas: Optional[str] = None
    plancher_haut: Optional[str] = None
    menuiseries: Optional[str] = None
    dormant_cm: Optional[int] = None
    retour_d_isolant: Optional[bool] = None
    logements: Optional[int] = None

    def __post_init__(self) -> None:
        for nom, connus in (("murs", MURS), ("plancher_bas", PLANCHERS), ("plancher_haut", PLANCHERS),
                            ("menuiseries", POSITIONS)):
            valeur = getattr(self, nom)
            if valeur is not None and valeur not in connus:
                raise ValueError(f"{nom} : « {valeur} » ; connus : {', '.join(connus)}")
        if self.dormant_cm is not None and (isinstance(self.dormant_cm, bool) or self.dormant_cm not in DORMANTS_CM):
            raise ValueError(f"dormant_cm : {self.dormant_cm!r} ; la 3CL donne 5 ou 10 (arrondir au plus proche)")
        if self.retour_d_isolant is not None and not isinstance(self.retour_d_isolant, bool):
            raise ValueError("retour_d_isolant : true ou false")
        if self.logements is not None and (isinstance(self.logements, bool) or not isinstance(self.logements, int)
                                           or self.logements < 1):
            raise ValueError(f"logements : {self.logements!r} ; un nombre entier de logements")


def lire(donnee) -> Optional[PontsThermiques]:
    """La clé d'étude : absente (les ponts par défaut), true, false (l'ancien calcul, sans ponts), ou une table.
    Lève ValueError."""
    if donnee is False:
        return None
    if donnee is None or donnee is True:
        return PontsThermiques()
    if isinstance(donnee, dict):
        try:
            return PontsThermiques(**donnee)
        except TypeError as erreur:
            connues = ", ".join(PontsThermiques.__dataclass_fields__)
            raise ValueError(f"clé inconnue ({str(erreur).split(' ')[-1]}) ; connues : {connues}") from erreur
    raise ValueError(f"{donnee!r} : true, false, ou une table [ponts_thermiques]")


def isolations(ponts: PontsThermiques, periode: str, parois) -> Dict[str, Tuple[str, str]]:
    """Le type d'isolation retenu des murs, du plancher bas sur le sol, des autres planchers bas et du plancher haut,
    chacun avec son origine : {"murs": ("iti", "…"), ...}. `parois` : rayflect.hypotheses.Parois."""
    avant = periode in AVANT_1975
    regle = "[S] 3CL p. 33, isolation inconnue"
    retenu: Dict[str, Tuple[str, str]] = {}
    if ponts.murs is not None:
        retenu["murs"] = (ponts.murs, "donné")
    elif parois.inertie == "legere":
        retenu["murs"] = ("itr", "[S] 3CL p. 33 : un mur à ossature est traité comme à isolation répartie")
    elif parois.isolation_des_murs is not None:
        retenu["murs"] = ({"aucune": "non_isole", "interieure": "iti", "exterieure": "ite"}[parois.isolation_des_murs],
                          "[parois] isolation_des_murs")
    elif parois.isolant_des_murs_cm:
        retenu["murs"] = ("iti", "isolant donné, place inconnue : ITI [S] 3CL p. 35")
    else:
        retenu["murs"] = ("non_isole", f"{regle}, avant 1975") if avant else ("iti", f"{regle}, à partir de 1975")
    for cle, sur_le_sol in (("plancher_bas_sur_le_sol", True), ("plancher_bas_autre", False)):
        if ponts.plancher_bas is not None:
            retenu[cle] = (ponts.plancher_bas, "donné")
        elif parois.isolant_du_plancher_cm:
            retenu[cle] = ("ite", "isolant donné, place inconnue : ITE [S] 3CL p. 35")
        elif avant:
            retenu[cle] = ("non_isole", f"{regle}, avant 1975")
        elif sur_le_sol and periode not in DEPUIS_2001:
            retenu[cle] = ("non_isole", f"{regle}, terre-plein avant 2001")
        else:
            retenu[cle] = ("ite", f"{regle}, " + ("terre-plein à partir de 2001" if sur_le_sol else "à partir de 1975"))
    if ponts.plancher_haut is not None:
        retenu["plancher_haut"] = (ponts.plancher_haut, "donné")
    elif parois.isolant_du_toit_cm:
        retenu["plancher_haut"] = ("ite", "isolant donné, place inconnue : ITE [S] 3CL p. 36")
    else:
        retenu["plancher_haut"] = ("non_isole", f"{regle}, avant 1975") if avant else ("ite", f"{regle}, à partir de 1975")
    return retenu


def coefficients(ponts: PontsThermiques, types: Dict[str, Tuple[str, str]], lourd: bool) -> Dict[str, Tuple[float, str]]:
    """ψ (W/m.K) de chaque liaison avec son origine. `lourd` : murs et planchers en matériau lourd."""
    mur = types["murs"][0]
    nul = (0.0, "[S] 3CL p. 35-36 : nul hors des parois lourdes")
    position = ponts.menuiseries or POSITION_PAR_DEFAUT[mur]
    dormant = ponts.dormant_cm or DORMANT_PAR_DEFAUT_CM
    retour = bool(ponts.retour_d_isolant) and mur != "non_isole"
    menuiserie = (f"[S] 3CL §3.4.5, p. 37 ; {EN_CLAIR[position]}{'' if ponts.menuiseries else ' [H]'}, dormant "
                  f"{dormant} cm{'' if ponts.dormant_cm else ' [H]'}, "
                  + ("avec" if retour else "sans") + " retour d'isolant"
                  + ("" if ponts.retour_d_isolant is not None or mur == "non_isole" else " [H]"))
    psi = {
        "plancher_bas_sur_le_sol": (PLANCHER_BAS[mur][types["plancher_bas_sur_le_sol"][0]], "[S] 3CL §3.4.1, p. 35")
        if lourd else nul,
        "plancher_bas_autre": (PLANCHER_BAS[mur][types["plancher_bas_autre"][0]], "[S] 3CL §3.4.1, p. 35") if lourd else nul,
        "plancher_intermediaire": (PLANCHER_INTERMEDIAIRE[mur], "[S] 3CL §3.4.2, p. 35") if lourd else nul,
        "plancher_haut": (PLANCHER_HAUT[mur][types["plancher_haut"][0]], "[S] 3CL §3.4.3, p. 36") if lourd else nul,
        "refend": (REFEND[mur], "[S] 3CL §3.4.4, p. 36") if lourd else nul,
        "menuiserie": (MENUISERIE[(mur, retour)][position][DORMANTS_CM.index(dormant)], menuiserie),
    }
    return psi


# ════════════════════════════════════════════════════════════════════════════
#  LES LONGUEURS, LUES SUR LA GÉOMÉTRIE
# ════════════════════════════════════════════════════════════════════════════
def _horizontale_a(face_geometrie, z: float) -> float:
    """La longueur des côtés horizontaux d'un polygone posés à la hauteur z (m)."""
    return sum(s.length for s in face_geometrie.boundary_segments
               if abs(s.p1.z - z) < TOLERANCE_M and abs(s.p2.z - z) < TOLERANCE_M)


def _perimetre(face_geometrie) -> float:
    return sum(s.length for s in face_geometrie.boundary_segments)


def _de_dessous(piece, z: float, non_chauffees: Sequence[str]) -> Optional[str]:
    """Ce qui est sous le pied d'un mur à la hauteur z : « sol », « autre » (dehors, local non chauffé),
    « niveau » (une pièce chauffée) ; None si aucun plancher de la pièce n'est à cette hauteur."""
    for face in piece.faces:
        if face.type.name != "Floor" or abs(face.geometry.max.z - z) > TOLERANCE_M:
            continue
        limite = face.boundary_condition.name
        if limite == "Ground":
            return "sol"
        if limite == "Outdoors":
            return "autre"
        if limite == "Surface" and _voisine(face) in non_chauffees:
            return "autre"
        return "niveau"
    return None


def _de_dessus(piece, z: float, non_chauffees: Sequence[str]) -> bool:
    """Le haut d'un mur à la hauteur z est-il sous un plancher haut (le dehors, un local non chauffé) ?"""
    for face in piece.faces:
        if face.type.name != "RoofCeiling" or abs(face.geometry.min.z - z) > TOLERANCE_M:
            continue
        limite = face.boundary_condition.name
        if limite == "Outdoors" or (limite == "Surface" and _voisine(face) in non_chauffees):
            return True
    return False


def _voisine(face) -> Optional[str]:
    objets = getattr(face.boundary_condition, "boundary_condition_objects", ())
    return objets[-1] if objets else None


def _segments_a(face_geometrie, z: float):
    return [s for s in face_geometrie.boundary_segments
            if abs(s.p1.z - z) < TOLERANCE_M and abs(s.p2.z - z) < TOLERANCE_M]


def _cle(segment) -> tuple:
    """Un côté horizontal, quel que soit son sens : pour reconnaître le haut d'un mur au pied du mur du dessus."""
    a = (round(segment.p1.x, 2), round(segment.p1.y, 2))
    b = (round(segment.p2.x, 2), round(segment.p2.y, 2))
    return (min(a, b), max(a, b), round(segment.p1.z, 2))


def sous_un_balcon(modele, balcons: Sequence = ()) -> set:
    """Les côtés hauts des murs qui portent un balcon dont le pont est compté par le balcon lui-même
    (rayflect.protections_solaires.Balcon, psi_w_m_k ou isolation_du_mur) : la même règle que sa pose."""
    from rayflect.protections_solaires import secteur

    cles = set()
    for balcon in balcons:
        for piece in modele.rooms:
            for face in piece.faces:
                if face.type.name != "Wall" or face.boundary_condition.name != "Outdoors" or not face.apertures:
                    continue
                if balcon.orientations is not None and secteur(face.azimuth) not in balcon.orientations:
                    continue
                cles |= {_cle(s) for s in _segments_a(face.geometry, face.geometry.max.z)}
    return cles


def lineaires(modele, non_chauffees: Sequence[str] = (), balcons: Sequence = ()) -> Dict[str, Dict[str, float]]:
    """Par pièce chauffée : les longueurs de chaque liaison (m), et l'aire opaque de ses murs extérieurs (m²).

    `balcons` : les balcons qui portent leur propre pont ; la liaison plancher / mur sous leur dalle n'est pas comptée
    ici (clé « sous_balcon », pour le dire), le balcon l'emporte."""
    retires = sous_un_balcon(modele, balcons)
    par_piece: Dict[str, Dict[str, float]] = {}
    for piece in modele.rooms:
        if piece.identifier in non_chauffees:
            continue
        compte = dict.fromkeys(("plancher_bas_sur_le_sol", "plancher_bas_autre", "plancher_intermediaire",
                                "plancher_haut", "menuiserie", "aire_opaque_m2", "sous_balcon"), 0.0)
        for face in piece.faces:
            if face.type.name != "Wall" or face.boundary_condition.name != "Outdoors":
                continue
            bas, haut = face.geometry.min.z, face.geometry.max.z
            dessous = _de_dessous(piece, bas, non_chauffees)
            if dessous is not None:
                cle = {"sol": "plancher_bas_sur_le_sol", "autre": "plancher_bas_autre",
                       "niveau": "plancher_intermediaire"}[dessous]
                for s in _segments_a(face.geometry, bas):
                    if cle == "plancher_intermediaire" and _cle(s) in retires:
                        compte["sous_balcon"] += s.length
                    else:
                        compte[cle] += s.length
            if _de_dessus(piece, haut, non_chauffees):
                for s in _segments_a(face.geometry, haut):
                    if _cle(s) in retires:
                        compte["sous_balcon"] += s.length
                    else:
                        compte["plancher_haut"] += s.length
            compte["menuiserie"] += sum(_perimetre(b.geometry) for b in face.apertures)
            # Une porte : son tour sans le seuil, que la 3CL ne compte pas (p. 37).
            compte["menuiserie"] += sum(_perimetre(p.geometry) - _horizontale_a(p.geometry, p.geometry.min.z)
                                        for p in face.doors)
            compte["aire_opaque_m2"] += face.area - sum(b.area for b in face.apertures) - sum(p.area for p in face.doors)
        par_piece[piece.identifier] = compte
    return par_piece


def hauteur_sous_plafond(modele, non_chauffees: Sequence[str] = ()) -> Tuple[float, float]:
    """(hauteur sous plafond moyenne, hauteur des pièces du modèle) en m : la hauteur d'une pièce du modèle va d'un
    plancher au suivant ; la hauteur sous plafond en ôte l'épaisseur du plancher du modèle (rayflect.hypotheses,
    PLANCHER_INTERMEDIAIRE, 20 cm [H])."""
    from rayflect.hypotheses import PLANCHER_INTERMEDIAIRE

    pieces = [p for p in modele.rooms if p.identifier not in non_chauffees and p.floor_area > 0]
    plancher = sum(p.floor_area for p in pieces)
    hauteur = sum(p.volume for p in pieces) / plancher if plancher > 0 else 0.0
    return max(0.0, hauteur - PLANCHER_INTERMEDIAIRE["epaisseur"]), hauteur


def refend_forfaitaire(modele, logements: int, non_chauffees: Sequence[str] = ()) -> Tuple[float, float, int]:
    """(longueur du refend, hauteur sous plafond moyenne, niveaux) : 2 × Hsp × (logements − niveaux) [S] 3CL p. 33,
    nul quand il n'y a pas plus de logements que de niveaux."""
    pieces = [p for p in modele.rooms if p.identifier not in non_chauffees and p.floor_area > 0]
    niveaux = len({round(p.min.z, 1) for p in pieces})
    hsp, _hauteur = hauteur_sous_plafond(modele, non_chauffees)
    return max(0.0, 2.0 * hsp * (logements - niveaux)), hsp, niveaux


def deperditions_des_parois(modele, non_chauffees: Sequence[str] = ()) -> float:
    """Σ U × A des parois qui donnent sur le dehors ou le sol, baies comprises (W/K), U de la construction posée."""
    total = 0.0
    for piece in modele.rooms:
        if piece.identifier in non_chauffees:
            continue
        for face in piece.faces:
            if face.boundary_condition.name not in ("Outdoors", "Ground"):
                continue
            ouvertures = list(face.apertures) + list(face.doors)
            total += face.properties.energy.construction.u_factor * (face.area - sum(o.area for o in ouvertures))
            total += sum(o.properties.energy.construction.u_factor * o.area for o in ouvertures)
    return total


# ════════════════════════════════════════════════════════════════════════════
#  LA POSE
# ════════════════════════════════════════════════════════════════════════════
LIAISONS = (("plancher_bas_sur_le_sol", "plancher bas sur le sol / mur"), ("plancher_bas_autre", "plancher bas / mur"),
            ("plancher_intermediaire", "plancher intermédiaire / mur"), ("plancher_haut", "plancher haut / mur"),
            ("refend", "refend / mur"), ("menuiserie", "menuiserie / mur"))


def poser(modele, ponts: PontsThermiques, periode: str, parois, usage: str,
          non_chauffees: Sequence[str] = (), balcons: Sequence = ()) -> Tuple[List[str], Dict[str, float]]:
    """Pose les ponts thermiques dans le U des murs extérieurs de chaque pièce. Rend (ce qu'il faut en dire : la ligne
    du compte rendu d'abord, le détail liaison par liaison ensuite ; le décompte en W/K : une clé par liaison,
    « ponts », « parois » sans les ponts). `balcons` : ceux qui portent leur propre pont, qui l'emporte sur la liaison
    plancher / mur sous leur dalle. Lève ValueError."""
    from rayflect.protections_solaires import degrader

    types = isolations(ponts, periode, parois)
    psi = coefficients(ponts, types, lourd=parois.inertie == "lourde")
    longueurs = lineaires(modele, non_chauffees, balcons)
    parois_w_k = deperditions_des_parois(modele, non_chauffees)
    refend_m, hsp, niveaux = 0.0, 0.0, 0
    if ponts.logements is not None and usage == "logement":
        refend_m, hsp, niveaux = refend_forfaitaire(modele, ponts.logements, non_chauffees)
    aire_totale = sum(c["aire_opaque_m2"] for c in longueurs.values())
    for compte in longueurs.values():         # le refend forfaitaire, réparti au prorata des murs extérieurs
        compte["refend"] = refend_m * compte["aire_opaque_m2"] / aire_totale if aire_totale > 0 else 0.0
    decompte = {cle: 0.0 for cle, _nom in LIAISONS}
    metres = {cle: 0.0 for cle, _nom in LIAISONS}
    refaites: Dict[Tuple[str, float], object] = {}
    for piece in modele.rooms:
        compte = longueurs.get(piece.identifier)
        if compte is None:
            continue
        w_k = 0.0
        for cle, _nom in LIAISONS:
            decompte[cle] += psi[cle][0] * compte[cle]
            metres[cle] += compte[cle]
            w_k += psi[cle][0] * compte[cle]
        if w_k <= 0:
            continue
        if compte["aire_opaque_m2"] <= TOLERANCE_M:
            raise ValueError(f"ponts thermiques : la pièce {piece.identifier} n'a pas de mur opaque où les poser")
        delta_u = round(w_k / compte["aire_opaque_m2"], 4)
        for face in piece.faces:
            if face.type.name != "Wall" or face.boundary_condition.name != "Outdoors":
                continue
            avant = face.properties.energy.construction
            cle_refaite = (avant.identifier, delta_u)
            if cle_refaite not in refaites:
                refaites[cle_refaite] = degrader(avant, delta_u, f"ponts_{int(round(delta_u * 10000))}",
                                                 "des ponts thermiques")
            face.properties.energy.construction = refaites[cle_refaite]
    ponts_w_k = sum(decompte.values())
    sous_balcon = sum(c["sous_balcon"] for c in longueurs.values())
    decompte.update(ponts=ponts_w_k, parois=parois_w_k, sous_balcon_m=sous_balcon)
    residentiel = usage == "logement"
    if refend_m > 0:
        refends = f"refends {decompte['refend']:.0f} W/K"
    elif not residentiel:
        refends = "refends non comptés (la 3CL ne les chiffre que pour un immeuble de logements)"
    elif ponts.logements is None:
        refends = "refends non comptés, faute du nombre de logements"
    else:
        refends = "refends nuls, pas plus de logements que de niveaux"
    ligne = (f"ponts thermiques : {ponts_w_k:.0f} W/K, {_part(ponts_w_k, parois_w_k)} des pertes par l'enveloppe "
             f"(parois {parois_w_k:.0f} W/K [D]) ; ψ de la 3CL-DPE 2021, §3.4"
             + ("" if residentiel else ", empruntés aux logements pour un usage non résidentiel [H]")
             + " ; " + refends
             + ("" if ponts.menuiseries else f" ; menuiseries {EN_CLAIR[POSITION_PAR_DEFAUT[types['murs'][0]]]} [H]")
             + (f" ; {sous_balcon:.0f} m de dalle comptés par le balcon" if sous_balcon > 0 else ""))
    dit = [ligne, "  isolation retenue : " + " ; ".join(
        f"{nom} {EN_CLAIR[types[cle][0]]} ({types[cle][1]})"
        for cle, nom in (("murs", "murs"), ("plancher_bas_sur_le_sol", "plancher sur le sol"),
                         ("plancher_bas_autre", "autre plancher bas"), ("plancher_haut", "plancher haut")))]
    for cle, nom in LIAISONS:
        if metres[cle] <= 0:
            continue
        longueur = (f"{metres[cle]:.0f} m [D] géométrie" if cle != "refend" else
                    f"{metres[cle]:.0f} m = 2 × {hsp:.2f} m (hauteur sous plafond [D]) × ({ponts.logements} "
                    f"logements − {niveaux} niveaux) [S] 3CL p. 33")
        dit.append(f"  {nom} : ψ = {psi[cle][0]:g} W/m.K ({psi[cle][1]}) × {longueur} = {decompte[cle]:.0f} W/K")
    return dit, decompte


def _part(ponts_w_k: float, parois_w_k: float) -> str:
    total = ponts_w_k + parois_w_k
    return f"{100.0 * ponts_w_k / total:.0f} %" if total > 0 and math.isfinite(total) else "une part inconnue"
