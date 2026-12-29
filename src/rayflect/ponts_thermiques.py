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

APRÈS 2012, LE PLAFOND DE LA NORME (depuis le 29/12/2026) : les tables de la 3CL s'arrêtent à « après 2001 » et donnent
à un bâtiment neuf les ponts d'un bâtiment de 2005. Les limites réglementaires les bornent (PLAFONDS) :
  - 2013 à 2020, RT2012 [S] (arrêtés du 26/10/2010, article 19, et du 28/12/2012, article 16, même texte pour les autres
    bâtiments tertiaires) : 0,6 W/m.K au plancher intermédiaire, 0,28 W/K par m² de SRT pour l'ensemble des ponts ;
  - depuis 2021, RE2020 [S] (arrêté du 04/08/2021, article 22, II) : 0,6 W/m.K, et 0,33 W/K par m² de Sref ;
  - la surface de rapport est ici le plancher des pièces chauffées [H] : Sref est un peu plus petite, le plafond est donc
    un peu haut ;
  - 2 cas permis par les textes sortent de ces limites : 0,5 au lieu de 0,28 sur justification (RT2012), la règle de
    température de surface au lieu des 2 limites (RE2020). `plafond_de_la_norme = false` rend la 3CL seule ;
  - une liste de liaisons données n'est pas bornée, ni le pont qu'un balcon porte lui-même.
Textes lus le 29/12/2026 sur aida.ineris.fr.

OÙ VA LE PONT : chaque pièce reçoit la somme de ses ψ × L, posée dans le U de ses murs extérieurs (ΔU = Σ ψ L / aire
opaque des murs), comme le pont du balcon (rayflect.protections_solaires.Balcon) : la chaleur part bien vers le dehors,
à la bonne pièce ; ni le froid local de la liaison, ni sa masse ne sont représentés.

LES PONTS DONNÉS LIAISON PAR LIAISON (une étude de ponts, des ψ calculés par HEAT2, TRISCO, THERM) : la table
`[ponts_thermiques]` reçoit une liste, qui REMPLACE les forfaits de la 3CL (le plus net : 2 sources de ψ mêlées
compteraient 2 fois une liaison que l'une nomme autrement que l'autre). Une famille de la 3CL à garder se recopie dans
la liste, avec sa règle de longueur et le ψ que le compte rendu sans liste affiche.

    [ponts_thermiques]
    dimensions = "exterieures"              # à dire : les ψ en dépendent (interieures ou exterieures)
    [[ponts_thermiques.liaison]]
    nom = "angles sortants"
    psi_w_m_k = -0.095                      # négatif possible en dimensions extérieures
    regle = "angles_sortants"               # ou longueur_m = 12.4 ; et au besoin niveau = 0, orientations = ["S"]
    vers = "dehors"                         # dehors (le défaut), sol, local (le local sous le plancher)
    [[ponts_thermiques.ponctuel]]
    nom = "poteaux sur dalle"
    chi_w_k = 0.656
    nombre = 4
    vers = "local"

LES RÈGLES DE LONGUEUR (REGLES), lues sur le modèle, pièce chauffée par pièce chauffée, sur les murs extérieurs :
celles de la 3CL (plancher_bas_sur_le_sol, plancher_bas_autre, plancher_bas, plancher_intermediaire, plancher_haut,
menuiserie), le tour des baies (pourtour_des_baies, ou ses morceaux : tableaux, linteaux, appuis), celui des portes
sans seuil, les angles verticaux entre 2 murs extérieurs (sortants, rentrants) et, sous un toit en pente, les rives
(rives_du_toit : les côtés en pente des pignons). Sous un toit en pente, plancher_haut mesure l'égout et les rives
(le tour du toit contre les murs, comme sous un toit plat) ; rives_du_toit en isole les rives, pour leur donner un
autre psi : ne pas la donner avec plancher_haut, qui les compte déjà. Le faîtage n'est pas une règle (une liaison
entre 2 pans, qui se donne par sa longueur). `niveau` (le rang, 0 en bas) et
`orientations` (les secteurs du mur, N, NE...) les restreignent.

OÙ VA LA PERTE : « dehors » dans le U des murs extérieurs, « sol » dans celui des planchers posés sur le sol, « local »
dans celui des planchers posés sur le local sous le plancher (rayflect.exterieur), comme le fait le cas des maisons
jumelles (verification/maisons_jumelles_phases.py). Une liaison à règle va aux pièces où la règle la mesure ; une
longueur donnée et un pont ponctuel se répartissent au prorata des aires qui les reçoivent. Une somme négative
(des ψ négatifs en dimensions extérieures) baisse le U : elle est refusée au-delà de la moitié du U de la paroi
(MOITIE_DU_U [H]) : un ψ négatif corrige des aires comptées en trop, il ne retire pas l'isolant.

LES DIMENSIONS DU MODÈLE DE RAYFLECT : des parois sans épaisseur, d'un plancher au suivant en hauteur (la dalle
comprise), et en plan le contour donné (par ses chiffres : l'emprise dite, le plus souvent extérieure ; d'une maquette
IFC : à peu près la mi-épaisseur des murs, rayflect.io.lecture_ifc). Ni intérieures ni extérieures : entre les 2. Des
ψ extérieurs y comptent un peu trop peu (les aires du modèle sont plus petites que les aires extérieures), des ψ
intérieurs un peu trop (elles sont plus grandes que les intérieures) ; l'écart est la demi-épaisseur des murs et des
dalles, U × aire de ces bandes. Le compte rendu le rappelle avec la convention dite.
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
# Période -> (texte, ψ maximal plancher intermédiaire / mur en W/m.K, ensemble des ponts en W/K par m² de plancher).
PLAFONDS = {
    "2013_2020": ("RT2012, arrêtés du 26/10/2010 (art. 19) et du 28/12/2012 (art. 16)", 0.6, 0.28),
    "2021_et_apres": ("RE2020, arrêté du 04/08/2021 (art. 22, II)", 0.6, 0.33),
}
TOLERANCE_M = 0.01

# La liste des ponts donnés liaison par liaison.
DIMENSIONS = ("interieures", "exterieures")
VERS = ("dehors", "sol", "local")
REGLES = {
    "plancher_bas_sur_le_sol": "pied des murs extérieurs sur un plancher posé sur le sol",
    "plancher_bas_autre": "pied des murs extérieurs sur un plancher sur le dehors ou un local",
    "plancher_bas": "pied des murs extérieurs sur un plancher bas, quel qu'il soit",
    "plancher_intermediaire": "pied des murs extérieurs sur un autre niveau chauffé",
    "plancher_haut": "haut des murs extérieurs sous un toit ou un local non chauffé (le périmètre du toit ; sous un toit "
                     "en pente, l'égout et les rives des pignons)",
    "rives_du_toit": "côtés en pente des pignons sous les rampants d'un toit en pente (une part de plancher_haut)",
    "menuiserie": "tour des baies et des portes sans leur seuil (la liaison de la 3CL)",
    "pourtour_des_baies": "tour des baies",
    "tableaux_des_baies": "côtés verticaux des baies",
    "linteaux_des_baies": "haut des baies",
    "appuis_des_baies": "bas des baies",
    "pourtour_des_portes": "tour des portes sans leur seuil",
    "angles_sortants": "arêtes verticales saillantes entre 2 murs extérieurs (hauteur des angles)",
    "angles_rentrants": "arêtes verticales rentrantes entre 2 murs extérieurs",
}
MOITIE_DU_U = 0.5           # [H] une somme négative ne retire pas plus de la moitié du U de la paroi qui la reçoit
SECTEURS = ("N", "NE", "E", "SE", "S", "SO", "O", "NO")


def _nombre(valeur, nom: str) -> float:
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not math.isfinite(valeur):
        raise ValueError(f"{nom} : {valeur!r} n'est pas un nombre")
    return float(valeur)


@dataclass(frozen=True)
class Liaison:
    """Un pont linéique donné : ψ (W/m.K) × une longueur donnée (m) ou mesurée par une règle (REGLES), vers où."""
    nom: str
    psi_w_m_k: float
    longueur_m: Optional[float] = None
    regle: Optional[str] = None
    vers: str = "dehors"
    niveau: Optional[int] = None
    orientations: Optional[Tuple[str, ...]] = None

    def __post_init__(self) -> None:
        if not isinstance(self.nom, str) or not self.nom.strip():
            raise ValueError("une liaison sans nom : nom = \"angles sortants\"")
        ou = f"liaison « {self.nom} »"
        _nombre(self.psi_w_m_k, f"{ou}, psi_w_m_k")
        if (self.longueur_m is None) == (self.regle is None):
            raise ValueError(f"{ou} : donner longueur_m (en m) ou regle (une de : {', '.join(REGLES)}), l'une ou l'autre")
        if self.longueur_m is not None and _nombre(self.longueur_m, f"{ou}, longueur_m") < 0:
            raise ValueError(f"{ou}, longueur_m : {self.longueur_m!r} ; une longueur positive, en m")
        if self.regle is not None and self.regle not in REGLES:
            raise ValueError(f"{ou}, regle : « {self.regle} » ; connues : {', '.join(REGLES)}")
        if self.vers not in VERS:
            raise ValueError(f"{ou}, vers : « {self.vers} » ; connus : {', '.join(VERS)}")
        if self.regle is None and (self.niveau is not None or self.orientations is not None):
            raise ValueError(f"{ou} : niveau et orientations restreignent une règle ; une longueur donnée est déjà la bonne")
        if self.niveau is not None and (isinstance(self.niveau, bool) or not isinstance(self.niveau, int)
                                        or self.niveau < 0):
            raise ValueError(f"{ou}, niveau : {self.niveau!r} ; le rang d'un niveau, 0 pour le plus bas")
        if self.orientations is not None:
            if isinstance(self.orientations, str) or not self.orientations or any(
                    o not in SECTEURS for o in self.orientations):
                raise ValueError(f"{ou}, orientations : {self.orientations!r} ; une liste parmi {', '.join(SECTEURS)}")
            object.__setattr__(self, "orientations", tuple(self.orientations))


@dataclass(frozen=True)
class Ponctuel:
    """Un pont ponctuel donné : χ (W/K) × un nombre, vers où."""
    nom: str
    chi_w_k: float
    nombre: int = 1
    vers: str = "dehors"

    def __post_init__(self) -> None:
        if not isinstance(self.nom, str) or not self.nom.strip():
            raise ValueError("un pont ponctuel sans nom : nom = \"poteaux\"")
        ou = f"pont ponctuel « {self.nom} »"
        _nombre(self.chi_w_k, f"{ou}, chi_w_k")
        if isinstance(self.nombre, bool) or not isinstance(self.nombre, int) or self.nombre < 1:
            raise ValueError(f"{ou}, nombre : {self.nombre!r} ; un nombre entier, 1 au moins")
        if self.vers not in VERS:
            raise ValueError(f"{ou}, vers : « {self.vers} » ; connus : {', '.join(VERS)}")


@dataclass(frozen=True)
class PontsThermiques:
    """Ce que l'étude dit des ponts thermiques ; tout ce qui est laissé vide vient de la 3CL (période) ou d'une [H].

    `murs`, `plancher_bas`, `plancher_haut` : le type d'isolation (MURS, PLANCHERS) ; `menuiseries` : leur place
    (POSITIONS) ; `dormant_cm` : 5 ou 10 ; `retour_d_isolant` : l'isolant revient contre le dormant ; `logements` : le
    nombre de logements d'un immeuble, pour le refend ; `plafond_de_la_norme` : false pour ne pas borner les ponts d'un
    bâtiment d'après 2012 par la RT2012 ou la RE2020 (PLAFONDS).
    """
    murs: Optional[str] = None
    plancher_bas: Optional[str] = None
    plancher_haut: Optional[str] = None
    menuiseries: Optional[str] = None
    dormant_cm: Optional[int] = None
    retour_d_isolant: Optional[bool] = None
    logements: Optional[int] = None
    plafond_de_la_norme: Optional[bool] = None
    dimensions: Optional[str] = None                # la convention des ψ de la liste
    liaisons: Tuple[Liaison, ...] = ()              # la liste, qui remplace les forfaits de la 3CL
    ponctuels: Tuple[Ponctuel, ...] = ()

    @property
    def liste(self) -> bool:
        return bool(self.liaisons or self.ponctuels)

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
        if self.plafond_de_la_norme is not None and not isinstance(self.plafond_de_la_norme, bool):
            raise ValueError("plafond_de_la_norme : true ou false")
        if self.logements is not None and (isinstance(self.logements, bool) or not isinstance(self.logements, int)
                                           or self.logements < 1):
            raise ValueError(f"logements : {self.logements!r} ; un nombre entier de logements")
        if self.liste:
            forfaits = [c for c in FORFAITS if getattr(self, c) is not None]
            if forfaits:
                raise ValueError(f"{', '.join(forfaits)} : ne servent qu'aux forfaits de la 3CL, que la liste des "
                                 f"liaisons remplace ; les retirer, ou retirer la liste")
            if self.dimensions not in DIMENSIONS:
                raise ValueError(f"dimensions : {self.dimensions!r} ; à dire avec la liste, les ψ en dépendent : "
                                 f"{' ou '.join(DIMENSIONS)}")
            noms = [x.nom for x in self.liaisons + self.ponctuels]
            doubles = sorted({n for n in noms if noms.count(n) > 1})
            if doubles:
                raise ValueError(f"nom donné 2 fois : {', '.join(doubles)} ; un nom par liaison")
        elif self.dimensions is not None:
            raise ValueError("dimensions : ne sert qu'avec une liste de liaisons ([[ponts_thermiques.liaison]])")


def lire(donnee) -> Optional[PontsThermiques]:
    """La clé d'étude : absente (les ponts par défaut), true, false (l'ancien calcul, sans ponts), ou une table.
    Lève ValueError."""
    if donnee is False:
        return None
    if donnee is None or donnee is True:
        return PontsThermiques()
    if isinstance(donnee, dict):
        donnee = dict(donnee)
        liste = {}
        for cle, classe, champ in (("liaison", Liaison, "liaisons"), ("ponctuel", Ponctuel, "ponctuels")):
            fiches = donnee.pop(cle, [])
            if not isinstance(fiches, list) or not all(isinstance(f, dict) for f in fiches):
                raise ValueError(f"{cle} : une liste de tables, [[ponts_thermiques.{cle}]]")
            rendus = []
            for fiche in fiches:
                inconnues = sorted(set(fiche) - set(classe.__dataclass_fields__))
                if inconnues:
                    raise ValueError(f"[[ponts_thermiques.{cle}]] « {fiche.get('nom', '?')} » : clés inconnues : "
                                     f"{', '.join(inconnues)} ; connues : {', '.join(classe.__dataclass_fields__)}")
                rendus.append(classe(**fiche))
            liste[champ] = tuple(rendus)
        connues = [c for c in PontsThermiques.__dataclass_fields__ if c not in liste] + ["liaison", "ponctuel"]
        inconnues = sorted(set(donnee) - set(connues))
        if inconnues:
            raise ValueError(f"clé inconnue ({', '.join(inconnues)}) ; connues : {', '.join(connues)}")
        return PontsThermiques(**donnee, **liste)
    raise ValueError(f"{donnee!r} : true, false, ou une table [ponts_thermiques]")


FORFAITS = ("murs", "plancher_bas", "plancher_haut", "menuiseries", "dormant_cm", "retour_d_isolant", "logements",
            "plafond_de_la_norme")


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
    """ψ (W/m.K) de chaque liaison avec son origine, dans les tables de la 3CL (avant `borner`). `lourd` : murs et
    planchers en matériau lourd."""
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


def norme(ponts: PontsThermiques, periode: str) -> Optional[Tuple[str, float, float]]:
    """La ligne de PLAFONDS qui borne les ponts ; None avant 2013, ou avec plafond_de_la_norme = false."""
    return None if ponts.plafond_de_la_norme is False else PLAFONDS.get(periode)


def borner(psi: Dict[str, Tuple[float, str]], plafond: Optional[Tuple[str, float, float]]) -> Dict[str, Tuple[float, str]]:
    """Les ψ, celui du plancher intermédiaire ramené à la limite de la norme quand il la dépasse."""
    if plafond is None or psi["plancher_intermediaire"][0] <= plafond[1]:
        return psi
    avant, origine = psi["plancher_intermediaire"]
    return {**psi, "plancher_intermediaire": (
        plafond[1], f"plafond [S] {plafond[0]}, au lieu de {_fr(avant)} {origine}")}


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
        if limite in ("Outdoors", "OtherSideTemperature"):     # le dehors, un local à température donnée (exterieur)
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


def _rives(face_geometrie) -> float:
    """La longueur des côtés en pente d'un mur (ni horizontaux ni verticaux) : un pignon sous les rampants."""
    return sum(s.length for s in face_geometrie.boundary_segments
               if abs(s.p1.z - s.p2.z) > TOLERANCE_M
               and (s.p1.x - s.p2.x) ** 2 + (s.p1.y - s.p2.y) ** 2 > TOLERANCE_M ** 2)


def _sous_des_rampants(piece, non_chauffees: Sequence[str]) -> bool:
    """La pièce a-t-elle des pans de toit en pente qui donnent sur le dehors ou un local non chauffé ?"""
    for face in piece.faces:
        if face.type.name != "RoofCeiling" or face.geometry.max.z - face.geometry.min.z <= TOLERANCE_M:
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
            if _sous_des_rampants(piece, non_chauffees):
                compte["plancher_haut"] += _rives(face.geometry)    # sous un toit en pente : les rives aussi
            compte["menuiserie"] += sum(_perimetre(b.geometry) for b in face.apertures)
            # Une porte : son tour sans le seuil, que la 3CL ne compte pas (p. 37).
            compte["menuiserie"] += sum(_perimetre(p.geometry) - _horizontale_a(p.geometry, p.geometry.min.z)
                                        for p in face.doors)
            compte["aire_opaque_m2"] += face.area - sum(b.area for b in face.apertures) - sum(p.area for p in face.doors)
        par_piece[piece.identifier] = compte
    return par_piece


def _verticales(face_geometrie):
    """Les côtés verticaux d'un polygone."""
    return [s for s in face_geometrie.boundary_segments
            if abs(s.p1.x - s.p2.x) < TOLERANCE_M and abs(s.p1.y - s.p2.y) < TOLERANCE_M
            and abs(s.p1.z - s.p2.z) > TOLERANCE_M]


def _cle_verticale(segment) -> tuple:
    bas, haut = sorted((segment.p1.z, segment.p2.z))
    return (round(segment.p1.x, 2), round(segment.p1.y, 2), round(bas, 2), round(haut, 2))


def _murs_exterieurs(modele, non_chauffees, rangs, niveau, orientations):
    """[(pièce, mur)] des murs extérieurs des pièces chauffées, restreints au niveau et aux orientations donnés."""
    from rayflect.protections_solaires import secteur

    murs = []
    for piece in modele.rooms:
        if piece.identifier in non_chauffees:
            continue
        if niveau is not None and (rangs or {}).get(piece.identifier) != niveau:
            continue
        for face in piece.faces:
            if face.type.name != "Wall" or face.boundary_condition.name != "Outdoors":
                continue
            if orientations is not None and secteur(face.azimuth) not in orientations:
                continue
            murs.append((piece, face))
    return murs


def _angles(modele, non_chauffees, rangs, niveau, orientations, sortants: bool) -> Dict[str, float]:
    """Les arêtes verticales entre 2 murs extérieurs non parallèles, saillantes ou rentrantes, par pièce (une arête
    entre 2 pièces se partage par moitié). Avec `orientations`, une arête compte si l'un de ses 2 murs y est."""
    tous = _murs_exterieurs(modele, non_chauffees, rangs, niveau, None)
    gardes = {id(f) for _p, f in _murs_exterieurs(modele, non_chauffees, rangs, niveau, orientations)}
    par_arete: Dict[tuple, list] = {}
    for piece, face in tous:
        for s in _verticales(face.geometry):
            par_arete.setdefault(_cle_verticale(s), []).append((piece, face, s))
    rendu: Dict[str, float] = {}
    for (x, y, _bas, _haut), murs in par_arete.items():
        if len(murs) != 2:
            continue
        (p1, f1, s1), (p2, f2, _s2) = murs
        n1, n2 = f1.normal, f2.normal
        if abs(n1.x * n2.y - n1.y * n2.x) < 1e-3:              # 2 murs dans le même plan : pas un angle
            continue
        if id(f1) not in gardes and id(f2) not in gardes:
            continue
        c2 = f2.geometry.center
        saillant = (c2.x - x) * n1.x + (c2.y - y) * n1.y < 0
        if saillant != sortants:
            continue
        for piece in (p1, p2):
            rendu[piece.identifier] = rendu.get(piece.identifier, 0.0) + s1.length / 2.0
    return rendu


def longueurs_par_regle(modele, regle: str, non_chauffees: Sequence[str] = (), rangs: Optional[Dict[str, int]] = None,
                        niveau: Optional[int] = None, orientations: Optional[Sequence[str]] = None) -> Dict[str, float]:
    """La longueur (m) d'une règle de REGLES, par pièce chauffée qui en a. `rangs` : le rang du niveau de chaque pièce,
    pour `niveau`. Les règles de la 3CL mesurent comme `lineaires`, sans balcon."""
    if regle not in REGLES:
        raise ValueError(f"règle inconnue : « {regle} » ; connues : {', '.join(REGLES)}")
    if niveau is not None and not rangs:
        raise ValueError("une règle restreinte à un niveau demande le rang des niveaux")
    if regle in ("angles_sortants", "angles_rentrants"):
        return _angles(modele, non_chauffees, rangs, niveau, orientations, regle == "angles_sortants")
    rendu: Dict[str, float] = {}
    for piece, face in _murs_exterieurs(modele, non_chauffees, rangs, niveau, orientations):
        g, longueur = face.geometry, 0.0
        if regle.startswith("plancher_bas") or regle == "plancher_intermediaire":
            dessous = _de_dessous(piece, g.min.z, non_chauffees)
            voulus = {"plancher_bas_sur_le_sol": ("sol",), "plancher_bas_autre": ("autre",),
                      "plancher_bas": ("sol", "autre"), "plancher_intermediaire": ("niveau",)}[regle]
            if dessous in voulus:
                longueur = sum(s.length for s in _segments_a(g, g.min.z))
        elif regle == "plancher_haut":
            if _de_dessus(piece, g.max.z, non_chauffees):
                longueur = sum(s.length for s in _segments_a(g, g.max.z))
            if _sous_des_rampants(piece, non_chauffees):
                longueur += _rives(g)
        elif regle == "rives_du_toit":
            longueur = _rives(g) if _sous_des_rampants(piece, non_chauffees) else 0.0
        else:
            baies = [b.geometry for b in face.apertures]
            portes = sum(_perimetre(d.geometry) - _horizontale_a(d.geometry, d.geometry.min.z) for d in face.doors)
            longueur = {
                "menuiserie": lambda: sum(_perimetre(b) for b in baies) + portes,
                "pourtour_des_baies": lambda: sum(_perimetre(b) for b in baies),
                "tableaux_des_baies": lambda: sum(sum(s.length for s in _verticales(b)) for b in baies),
                "linteaux_des_baies": lambda: sum(_horizontale_a(b, b.max.z) for b in baies),
                "appuis_des_baies": lambda: sum(_horizontale_a(b, b.min.z) for b in baies),
                "pourtour_des_portes": lambda: portes,
            }[regle]()
        if longueur > 0:
            rendu[piece.identifier] = rendu.get(piece.identifier, 0.0) + longueur
    return rendu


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
    """Σ U × A des parois qui donnent sur le dehors, le sol ou un local à température donnée, baies comprises (W/K),
    U de la construction posée, sans coefficient de réduction."""
    total = 0.0
    for piece in modele.rooms:
        if piece.identifier in non_chauffees:
            continue
        for face in piece.faces:
            if face.boundary_condition.name not in ("Outdoors", "Ground", "OtherSideTemperature"):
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
          non_chauffees: Sequence[str] = (), balcons: Sequence = (),
          rangs: Optional[Dict[str, int]] = None) -> Tuple[List[str], Dict[str, float]]:
    """Pose les ponts thermiques dans le U des murs extérieurs de chaque pièce. Rend (ce qu'il faut en dire : la ligne
    du compte rendu d'abord, le détail liaison par liaison ensuite ; le décompte en W/K : une clé par liaison,
    « ponts », « parois » sans les ponts). `balcons` : ceux qui portent leur propre pont, qui l'emporte sur la liaison
    plancher / mur sous leur dalle. Une liste de liaisons dans `ponts` remplace les forfaits : `poser_la_liste`, et
    `rangs` (le rang du niveau de chaque pièce) sert à ses règles restreintes à un niveau. Lève ValueError."""
    from rayflect.protections_solaires import degrader

    if ponts.liste:
        return poser_la_liste(modele, ponts, non_chauffees, rangs)

    types = isolations(ponts, periode, parois)
    plafond = norme(ponts, periode)
    psi = borner(coefficients(ponts, types, lourd=parois.inertie == "lourde"), plafond)
    longueurs = lineaires(modele, non_chauffees, balcons)
    parois_w_k = deperditions_des_parois(modele, non_chauffees)
    refend_m, hsp, niveaux = 0.0, 0.0, 0
    if ponts.logements is not None and usage == "logement":
        refend_m, hsp, niveaux = refend_forfaitaire(modele, ponts.logements, non_chauffees)
    aire_totale = sum(c["aire_opaque_m2"] for c in longueurs.values())
    for compte in longueurs.values():         # le refend forfaitaire, réparti au prorata des murs extérieurs
        compte["refend"] = refend_m * compte["aire_opaque_m2"] / aire_totale if aire_totale > 0 else 0.0
    # L'ensemble des ponts, borné par la norme : la même réduction pour toutes les liaisons et toutes les pièces.
    plancher_m2 = sum(p.floor_area for p in modele.rooms if p.identifier not in non_chauffees)
    somme = sum(psi[cle][0] * compte[cle] for compte in longueurs.values() for cle, _nom in LIAISONS)
    limite = plafond[2] * plancher_m2 if plafond is not None else math.inf
    part_gardee = limite / somme if somme > limite else 1.0
    decompte = {cle: 0.0 for cle, _nom in LIAISONS}
    metres = {cle: 0.0 for cle, _nom in LIAISONS}
    refaites: Dict[Tuple[str, float], object] = {}
    for piece in modele.rooms:
        compte = longueurs.get(piece.identifier)
        if compte is None:
            continue
        w_k = 0.0
        for cle, _nom in LIAISONS:
            decompte[cle] += part_gardee * psi[cle][0] * compte[cle]
            metres[cle] += compte[cle]
            w_k += part_gardee * psi[cle][0] * compte[cle]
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
             + (f" ; {sous_balcon:.0f} m de dalle comptés par le balcon" if sous_balcon > 0 else "")
             + (f" ; bornés par la {plafond[0].split(',')[0]}" if plafond is not None else ""))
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
        dit.append(f"  {nom} : ψ = {psi[cle][0]:g} W/m.K ({psi[cle][1]}) × {longueur} = "
                   f"{psi[cle][0] * metres[cle]:.0f} W/K")
    if plafond is not None:
        dit.append(f"  limite sur l'ensemble des ponts : {_fr(plafond[2])} W/K par m² × {plancher_m2:.0f} m² de plancher "
                   f"chauffé [H] = {limite:.0f} W/K [S] {plafond[0]} ; "
                   + (f"atteinte, les {somme:.0f} W/K ci-dessus y sont ramenés" if part_gardee < 1.0 else "non atteinte"))
    return dit, decompte


def _part(ponts_w_k: float, parois_w_k: float) -> str:
    total = ponts_w_k + parois_w_k
    return f"{100.0 * ponts_w_k / total:.0f} %" if total > 0 and math.isfinite(total) else "une part inconnue"


# ════════════════════════════════════════════════════════════════════════════
#  LA LISTE DONNÉE LIAISON PAR LIAISON
# ════════════════════════════════════════════════════════════════════════════
def _parois_qui_recoivent(modele, vers: str, non_chauffees: Sequence[str]) -> Dict[str, list]:
    """Par pièce chauffée, les parois où se pose une perte vers `vers` : les murs extérieurs (dehors), les planchers
    posés sur le sol (sol) ou sur le local sous le plancher (local)."""
    rendu: Dict[str, list] = {}
    for piece in modele.rooms:
        if piece.identifier in non_chauffees:
            continue
        faces = [f for f in piece.faces if (
            (vers == "dehors" and f.type.name == "Wall" and f.boundary_condition.name == "Outdoors")
            or (vers == "sol" and f.type.name == "Floor" and f.boundary_condition.name == "Ground")
            or (vers == "local" and f.type.name == "Floor" and f.boundary_condition.name == "OtherSideTemperature"))]
        if faces:
            rendu[piece.identifier] = faces
    return rendu


def _aire_opaque(face) -> float:
    return face.area - sum(b.area for b in face.apertures) - sum(d.area for d in face.doors)


def _fr(valeur: float, format_: str = ".2f") -> str:
    return format(valeur, format_).replace(".", ",")


def dire_les_dimensions(dimensions: str) -> str:
    """Ce que veut dire la convention des ψ sur le modèle de Rayflect, qui est entre les 2."""
    effet = ("les aires du modèle sont un peu plus petites que les aires extérieures : la perte est un peu sous-estimée"
             if dimensions == "exterieures" else
             "les aires du modèle sont un peu plus grandes que les aires intérieures : la perte est un peu surestimée")
    return (f"ψ en dimensions {'extérieures' if dimensions == 'exterieures' else 'intérieures'} (dites dans l'étude) ; "
            f"le modèle de Rayflect est entre les 2 (parois sans épaisseur, d'un plancher au suivant ; en plan le contour "
            f"donné) : {effet}, de U × l'aire des demi-épaisseurs de murs et de dalles [D]")


VERS_EN_CLAIR = {"dehors": "vers le dehors", "sol": "vers le sol", "local": "vers le local sous le plancher"}


def poser_la_liste(modele, ponts: PontsThermiques, non_chauffees: Sequence[str] = (),
                   rangs: Optional[Dict[str, int]] = None) -> Tuple[List[str], Dict[str, float]]:
    """Pose les ponts donnés liaison par liaison, chacun dans le U des parois de sa destination (dehors : murs
    extérieurs ; sol : planchers sur le sol ; local : planchers sur le local), pièce par pièce. Rend (ce qu'il faut en
    dire, le décompte en W/K : « dehors », « sol », « local », « ponts », « parois »). Lève ValueError : une règle
    qui ne mesure rien, une destination sans paroi, une somme négative qui retirerait plus de la moitié d'un U."""
    from rayflect.protections_solaires import degrader

    parois_w_k = deperditions_des_parois(modele, non_chauffees)        # avant la pose : les parois seules
    recoivent = {vers: _parois_qui_recoivent(modele, vers, non_chauffees) for vers in VERS}
    aires = {vers: {piece: sum(_aire_opaque(f) for f in faces) for piece, faces in par.items()}
             for vers, par in recoivent.items()}
    par_piece: Dict[str, Dict[str, float]] = {vers: {} for vers in VERS}
    details: List[str] = []

    def repartir(vers: str, w_k: float, quoi: str) -> None:
        total = sum(aires[vers].values())
        if total <= TOLERANCE_M:
            raise ValueError(f"ponts thermiques, {quoi} : aucune paroi {VERS_EN_CLAIR[vers]} où poser la perte"
                             + (" (le local se donne par [local_sous_le_plancher])" if vers == "local" else ""))
        for piece, aire in aires[vers].items():
            par_piece[vers][piece] = par_piece[vers].get(piece, 0.0) + w_k * aire / total

    for liaison in ponts.liaisons:
        quoi = f"liaison « {liaison.nom} »"
        if liaison.regle is None:
            longueur, origine = liaison.longueur_m, "donnée"
            repartir(liaison.vers, liaison.psi_w_m_k * longueur, quoi)
        else:
            mesures = longueurs_par_regle(modele, liaison.regle, non_chauffees, rangs, liaison.niveau,
                                          liaison.orientations)
            longueur = sum(mesures.values())
            if longueur <= TOLERANCE_M:
                raise ValueError(f"ponts thermiques, {quoi} : la règle « {liaison.regle} » ne mesure rien sur ce "
                                 f"bâtiment ({REGLES[liaison.regle]}) ; donner longueur_m, ou retirer la liaison")
            origine = (f"règle {liaison.regle} [D] géométrie"
                       + (f", niveau {liaison.niveau}" if liaison.niveau is not None else "")
                       + (f", {' '.join(liaison.orientations)}" if liaison.orientations else ""))
            reste = 0.0
            for piece, metres in mesures.items():
                if aires[liaison.vers].get(piece, 0.0) > TOLERANCE_M:
                    par_piece[liaison.vers][piece] = par_piece[liaison.vers].get(piece, 0.0) + liaison.psi_w_m_k * metres
                else:
                    reste += liaison.psi_w_m_k * metres
            if reste:
                repartir(liaison.vers, reste, quoi)
        details.append(f"  {liaison.nom} : ψ = {_fr(liaison.psi_w_m_k, 'g')} W/m.K × {_fr(longueur)} m ({origine}) = "
                       f"{_fr(liaison.psi_w_m_k * longueur)} W/K, {VERS_EN_CLAIR[liaison.vers]}")
    for ponctuel in ponts.ponctuels:
        repartir(ponctuel.vers, ponctuel.chi_w_k * ponctuel.nombre, f"pont ponctuel « {ponctuel.nom} »")
        details.append(f"  {ponctuel.nom} : χ = {_fr(ponctuel.chi_w_k, 'g')} W/K × {ponctuel.nombre} = "
                       f"{_fr(ponctuel.chi_w_k * ponctuel.nombre)} W/K, {VERS_EN_CLAIR[ponctuel.vers]}")

    refaites: Dict[Tuple[str, float], object] = {}
    for vers in VERS:
        for piece, w_k in par_piece[vers].items():
            if abs(w_k) < 1e-9:
                continue
            delta_u = round(w_k / aires[vers][piece], 4)
            if delta_u == 0:
                continue
            for face in recoivent[vers][piece]:
                avant = face.properties.energy.construction
                if avant.u_factor + delta_u < (1.0 - MOITIE_DU_U) * avant.u_factor:
                    raise ValueError(
                        f"ponts thermiques {VERS_EN_CLAIR[vers]} : leur somme, {_fr(w_k)} W/K sur {piece}, baisserait "
                        f"le U de {face.identifier} de {_fr(avant.u_factor, '.3f')} à "
                        f"{_fr(avant.u_factor + delta_u, '.3f')} W/m².K ; un ψ négatif corrige des aires comptées en "
                        f"trop, il ne retire pas plus de la moitié du U [H] : revoir les longueurs, les signes, ou la "
                        f"convention de dimensions")
                cle_refaite = (avant.identifier, delta_u)
                if cle_refaite not in refaites:
                    suffixe = f"ponts_{'m' if delta_u < 0 else ''}{int(round(abs(delta_u) * 10000))}"
                    refaites[cle_refaite] = degrader(avant, delta_u, suffixe, "des ponts thermiques")
                face.properties.energy.construction = refaites[cle_refaite]
    decompte = {vers: sum(par_piece[vers].values()) for vers in VERS}
    ponts_w_k = sum(decompte.values())
    decompte.update(ponts=ponts_w_k, parois=parois_w_k)
    ligne = (f"ponts thermiques donnés liaison par liaison ({len(ponts.liaisons)} linéiques, {len(ponts.ponctuels)} "
             f"ponctuels) : {_fr(ponts_w_k, '.1f')} W/K, {_part(ponts_w_k, parois_w_k)} des pertes par l'enveloppe "
             f"(parois {parois_w_k:.0f} W/K [D]) ; "
             + ", ".join(f"{VERS_EN_CLAIR[v]} {_fr(decompte[v], '.1f')} W/K" for v in VERS)
             + " ; les forfaits de la 3CL ne sont pas comptés ; " + dire_les_dimensions(ponts.dimensions))
    return [ligne] + details, decompte
