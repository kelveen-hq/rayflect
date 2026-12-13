"""L'air qui passe d'un niveau à l'autre par une trémie : escalier ouvert, trappe, atrium (ticket 26).

Rayflect fait une zone par niveau, et aucun air ne passe de l'une à l'autre. Une table [[air_entre_niveaux]] de
l'étude en ouvre un passage entre 2 niveaux voisins, de 2 façons :

  - UN DÉBIT DONNÉ, `debit_m3_h` : le même débit dans les 2 sens, à toute heure, quel que soit l'écart de
    température (un débit mesuré, ou une hypothèse à faire varier) ;
  - UNE TRÉMIE, ses dimensions `largeur_m` et `longueur_m` (ou `aire_m2` seule, prise carrée) : le débit suit l'écart
    de température entre les 2 niveaux, heure après heure, par la corrélation de l'échange par flottabilité à travers
    une ouverture horizontale.

LA CORRÉLATION. Quand l'air du dessous est plus chaud que celui du dessus (la configuration instable), l'air
s'échange à travers l'ouverture horizontale dans les 2 sens, à débits égaux, même sans différence de pression.
Pour une ouverture circulaire de diamètre D, à écart de pression nul :

    V = 0,055 × (g × Δρ × D⁵ / ρ)^½       (m³/s dans chaque sens)

[S : L. Y. Cooper, « Calculation of the Flow Through a Horizontal Ceiling/Floor Vent », NISTIR 89-4052, NIST, 1989,
équation (8), d'après les essais eau salée / eau douce de M. Epstein, « Buoyancy-Driven Exchange Flow Through Small
Openings in Horizontal Partitions », J. Heat Transfer 110, 1988, p. 885-893, et ceux air chaud / air froid de Brown
1962 ; Cooper ajoute que les données d'Epstein suggèrent que les ouvertures carrées suivent la même loi]. Le même
débit est le « maximum buoyancy flow » du composant AirflowNetwork:MultiZone:Component:HorizontalOpening
d'EnergyPlus, écrit avec le diamètre hydraulique D = 4 × aire / périmètre [S : EnergyPlus 25.2, Engineering
Reference, § 13.1.3.3.2, équation 13.38, « mainly from a NIST report presented by Cooper (1989) »]. C'est ce
diamètre qui est pris ici pour une trémie rectangulaire. Δρ / ρ vaut ΔT / T (gaz parfait, même pression), T pris à
20 °C [H : 1 % sur le débit pour 6 K d'écart sur T]. Aucun échange quand le dessous est plus froid (configuration
stable) [S : Cooper, même rapport : « VEX = 0 », l'échange s'annule].

LIMITES, dites dans le compte rendu :
  - La PROFONDEUR de l'ouverture (l'épaisseur du plancher, d'une trappe) change le débit : Epstein y trouve 4 régimes
    selon le rapport profondeur / diamètre, et un pic [S : résumé de l'article d'Epstein 1988]. Les coefficients de
    ces régimes n'ont pas été lus : `profondeur_m` se donne, le rapport est écrit, mais le débit reste celui d'une
    ouverture mince.
  - Un écart de PRESSION entre les niveaux (ventilation mécanique déséquilibrée, tirage) réduit l'échange puis
    l'annule au-delà de la « pression de purge » [S : Engineering Reference, équations 13.39 à 13.41] : non repris,
    le débit est le maximum à écart de pression nul.
  - Un BRASSAGE forcé (ventilateurs, brasseurs d'air) pousse de l'air par l'ouverture sans écart de température :
    hors de la corrélation.
  - L'écart de température est celui des 2 zones, moyennes de chaque niveau, pas celui de l'air de part et d'autre
    de l'ouverture.

DANS ENERGYPLUS. Le réseau de flux d'air (AirflowNetwork) demande de décrire toutes les ouvertures et les fuites du
bâtiment : il n'est pas écrit. L'échange passe par des ZoneCrossMixing, le même débit dans les 2 sens, la chaleur
comptée des 2 côtés [S : Input Output Reference 25.2, § 1.17.8]. Une trémie en pose une marche par palier d'écart :
chaque objet ne mélange que si le niveau du dessous est plus chaud que celui du dessus d'au moins son palier (son
champ « Delta Temperature »), et la somme des objets actifs vaut le débit de la corrélation au milieu géométrique du
palier. Les paliers vont de 0,02 à 11 K, d'un facteur 1,5 : le débit suit la corrélation à 11 % près [D : √1,5 =
1,22 d'un bout à l'autre d'un palier, le milieu à 1,107 de chacun]. En dessous de 0,02 K, aucun échange ; au-dessus de
11 K, le débit du dernier palier.

LE PLANCHER, À CÔTÉ : la chaleur traverse aussi la dalle entre les 2 niveaux, par conduction (ticket 30 :
rayflect.io.releve_vers_honeybee en fait une paroi partagée, rayflect.hypotheses lui donne sa composition). Ce module
n'ajoute que l'air ; avec `planchers_adiabatiques = true`, la dalle ne conduit plus et seul l'air passe, ce qui est dit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

G = 9.81                                # m/s²
COEFFICIENT = 0.055                     # [S : Cooper 1989, éq. (8) ; Engineering Reference, éq. 13.38]
T_REFERENCE_K = 293.15                  # [H] 20 °C, pour ΔT / T
PALIER_MIN_K = 0.02                     # [H] en dessous, aucun échange (3 m³/h pour une trappe de 0,8 m²)
FACTEUR_DES_PALIERS = 1.5               # [H] 11 % d'écart au plus à la corrélation
PALIER_MAX_K = 11.0                     # [H] au-delà, le débit du dernier palier
CLES = ("nom", "niveaux", "debit_m3_h", "aire_m2", "largeur_m", "longueur_m", "profondeur_m")


def diametre_hydraulique(largeur_m: float, longueur_m: float) -> float:
    """4 × aire / périmètre d'une ouverture rectangulaire, en m."""
    return 2.0 * largeur_m * longueur_m / (largeur_m + longueur_m)


def debit_d_echange_m3_h(ecart_k: float, largeur_m: float, longueur_m: Optional[float] = None) -> float:
    """Le débit échangé dans chaque sens (m³/h) à travers une ouverture horizontale, par flottabilité, à écart de
    pression nul (Cooper 1989, éq. 8, au diamètre hydraulique). `ecart_k` : le dessous moins le dessus ; 0 quand il
    est négatif ou nul (configuration stable). Sans `longueur_m`, une ouverture carrée de côté `largeur_m`."""
    if largeur_m <= 0 or (longueur_m is not None and longueur_m <= 0):
        raise ValueError("une ouverture a des dimensions positives")
    if ecart_k <= 0:
        return 0.0
    d = diametre_hydraulique(largeur_m, largeur_m if longueur_m is None else longueur_m)
    return COEFFICIENT * math.sqrt(G * ecart_k / T_REFERENCE_K * d ** 5) * 3600.0


def paliers(largeur_m: float, longueur_m: float) -> List[Tuple[float, float]]:
    """(écart minimal en K, débit ajouté en m³/h) de chaque marche : la somme des marches actives vaut le débit de la
    corrélation au milieu géométrique du palier."""
    bords = [PALIER_MIN_K]
    while bords[-1] < PALIER_MAX_K:
        bords.append(bords[-1] * FACTEUR_DES_PALIERS)
    rendu, avant = [], 0.0
    for bas, haut in zip(bords, bords[1:]):
        cumul = debit_d_echange_m3_h(math.sqrt(bas * haut), largeur_m, longueur_m)
        rendu.append((bas, cumul - avant))
        avant = cumul
    return rendu


@dataclass(frozen=True)
class AirEntreNiveaux:
    """Un passage d'air entre 2 niveaux voisins : un débit donné, ou une trémie dont le débit suit l'écart."""
    niveaux: Tuple[int, int]
    nom: str = "trémie"
    debit_m3_h: Optional[float] = None
    largeur_m: Optional[float] = None
    longueur_m: Optional[float] = None
    profondeur_m: Optional[float] = None

    @property
    def en_tremie(self) -> bool:
        return self.debit_m3_h is None

    def en_clair(self) -> List[str]:
        bas, haut = self.niveaux
        if not self.en_tremie:
            return [f"air entre les niveaux {bas} et {haut} (« {self.nom} ») : {self.debit_m3_h:g} m³/h dans chaque sens, "
                    f"à toute heure (débit donné)"]
        d = diametre_hydraulique(self.largeur_m, self.longueur_m)
        exemples = ", ".join(f"{debit_d_echange_m3_h(e, self.largeur_m, self.longueur_m):.0f} m³/h à {e:g} K".replace(
            ".", ",") for e in (0.2, 1.0, 3.0))
        dits = [f"air entre les niveaux {bas} et {haut} (« {self.nom} », {self.largeur_m:g} × {self.longueur_m:g} m, "
                f"diamètre hydraulique {d:.2f} m) : échange par flottabilité quand le niveau {bas} est plus chaud que le "
                f"niveau {haut}, dans chaque sens {exemples} [S : Cooper 1989, NISTIR 89-4052, éq. 8 ; EnergyPlus, "
                f"Engineering Reference, éq. 13.38] ; rien quand il est plus froid ; à écart de pression nul, sans "
                f"brassage forcé"]
        if self.profondeur_m is not None:
            dits.append(f"air entre les niveaux {bas} et {haut} : profondeur {self.profondeur_m:g} m, rapport profondeur / "
                        f"diamètre {self.profondeur_m / d:.2f} ; son effet (Epstein 1988) n'est pas repris, le débit est "
                        f"celui d'une ouverture mince")
        return dits


def _nombre(fiche: dict, cle: str, ou: str) -> Optional[float]:
    valeur = fiche.get(cle)
    if valeur is None:
        return None
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or valeur <= 0:
        raise ValueError(f"{ou}, {cle} : {valeur!r} ; un nombre positif")
    return float(valeur)


def lire(fiches) -> List[AirEntreNiveaux]:
    """La liste [[air_entre_niveaux]] d'une étude. Lève ValueError avec ce qu'il faut corriger."""
    if not isinstance(fiches, list) or not all(isinstance(f, dict) for f in fiches):
        raise ValueError("une liste de tables, [[air_entre_niveaux]]")
    rendu = []
    for k, fiche in enumerate(fiches):
        ou = f"[[air_entre_niveaux]] « {fiche.get('nom', k + 1)} »"
        inconnues = sorted(set(fiche) - set(CLES))
        if inconnues:
            raise ValueError(f"{ou} : clés inconnues : {', '.join(inconnues)} ; connues : {', '.join(CLES)}")
        niveaux = fiche.get("niveaux")
        if (not isinstance(niveaux, list) or len(niveaux) != 2
                or any(isinstance(n, bool) or not isinstance(n, int) or n < 0 for n in niveaux)
                or niveaux[1] != niveaux[0] + 1):
            raise ValueError(f"{ou}, niveaux : {niveaux!r} ; les rangs de 2 niveaux voisins, le bas d'abord, par "
                             f"exemple [0, 1]")
        debit, aire = _nombre(fiche, "debit_m3_h", ou), _nombre(fiche, "aire_m2", ou)
        largeur, longueur = _nombre(fiche, "largeur_m", ou), _nombre(fiche, "longueur_m", ou)
        profondeur = _nombre(fiche, "profondeur_m", ou)
        if aire is not None:
            if largeur is not None or longueur is not None:
                raise ValueError(f"{ou} : aire_m2, ou largeur_m et longueur_m ; pas les 2")
            largeur = longueur = math.sqrt(aire)            # prise carrée [S : Cooper 1989, les ouvertures carrées]
        if (largeur is None) != (longueur is None):
            raise ValueError(f"{ou} : largeur_m et longueur_m vont ensemble")
        if (debit is None) == (largeur is None):
            raise ValueError(f"{ou} : debit_m3_h (un débit donné), ou les dimensions de la trémie (largeur_m et "
                             f"longueur_m, ou aire_m2) ; l'un ou l'autre")
        if debit is not None and profondeur is not None:
            raise ValueError(f"{ou} : profondeur_m va avec les dimensions de la trémie, pas avec un débit donné")
        rendu.append(AirEntreNiveaux((niveaux[0], niveaux[1]), str(fiche.get("nom", "trémie")), debit, largeur,
                                     longueur, profondeur))
    return rendu


def zones_des_niveaux(rangs: Dict[str, int]) -> Dict[int, List[str]]:
    rendu: Dict[int, List[str]] = {}
    for piece, rang in rangs.items():
        rendu.setdefault(rang, []).append(piece)
    return rendu


def texte(echanges: Sequence[AirEntreNiveaux], rangs: Dict[str, int]) -> str:
    """Les objets ZoneCrossMixing des échanges, pour le fichier d'EnergyPlus. `rangs` : le rang du niveau de chaque
    zone. Lève ValueError quand un niveau n'existe pas ou a plusieurs zones."""
    par_niveau = zones_des_niveaux(rangs)
    lignes = []
    for k, echange in enumerate(echanges):
        zones = []
        for rang in echange.niveaux:
            ici = par_niveau.get(rang, [])
            if len(ici) != 1:
                raise ValueError(f"[[air_entre_niveaux]] « {echange.nom} » : le niveau {rang} a {len(ici)} zones ; il en "
                                 f"faut une (sans zones = true)" if ici else
                                 f"[[air_entre_niveaux]] « {echange.nom} » : pas de niveau {rang} dans le modèle")
            zones.append(ici[0])
        bas, haut = zones
        if not echange.en_tremie:
            lignes.append(f"ZoneCrossMixing,air_entre_niveaux_{k},{haut},,Flow/Zone,{echange.debit_m3_h / 3600.0:.8f},,,,"
                          f"{bas},0;")
            continue
        for j, (ecart, debit) in enumerate(paliers(echange.largeur_m, echange.longueur_m)):
            lignes.append(f"ZoneCrossMixing,air_entre_niveaux_{k}_{j},{haut},,Flow/Zone,{debit / 3600.0:.8f},,,,{bas},"
                          f"{ecart:.6f};")
    if lignes:
        lignes.append("Output:Variable,*,Zone Mixing Volume,Hourly;")
    return "\n" + "\n".join(lignes) + "\n" if lignes else ""
