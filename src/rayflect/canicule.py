"""Les jours de canicule d'une météo horaire, par les indicateurs biométéorologiques du département.

LA DÉFINITION [S]. L'indice biométéorologique est le couple (IBMn, IBMx) : IBMn est la moyenne glissante sur 3 jours
des températures minimales, IBMx celle des maximales ; « l'IBM J0 à +2 correspond à la moyenne des jours J0, J0+1 et
J0+2 ». L'alerte tient à « l'atteinte ou le dépassement du seuil IBMn et du seuil IBMx » pour au moins un triplé de
jours (Cellule interrégionale d'épidémiologie de l'Est, « Bilan de la surveillance des données sanitaires dans le
cadre du Plan national canicule 2007 en régions Alsace, Champagne-Ardenne et Lorraine », 2007, §2.1.1, p. 3,
https://www.santepubliquefrance.fr/sites/default/files/rdd/document/81574_7021-cani2007.pdf). Les seuils sont ceux du département,
version 2005 (rayflect.config.seuils_canicule) : des seuils plus récents existent et n'ont pas été lus.

CE QUE RAYFLECT EN FAIT [D]. Un jour est « de canicule » quand il appartient à un triplé de jours consécutifs dont
l'IBMn et l'IBMx atteignent tous 2 leurs seuils. La température minimale et la maximale d'un jour sont celles de ses
24 heures dans le fichier météo, en heure normale du lieu ; une station de Météo-France les relève sur sa propre
journée, et un fichier fabriqué (année type, climat futur) lisse les extrêmes : à lire comme un repère, pas comme les
jours d'alerte de l'année.

CE QUI N'EST PAS CALCULÉ : l'indicateur thermique national (30 stations : un fichier d'un lieu ne le donne pas) ; la
méthode d'Ouzeau et al. (quantiles d'une série de 30 ans que le dépôt n'a pas) ; la séquence caniculaire des fichiers
de la RE2020. Hors de France métropolitaine, ou sans département, rien n'est détecté, et c'est dit.
"""

from __future__ import annotations

import calendar
import datetime
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from rayflect.config import seuils_canicule

JOURS_DU_TRIPLE = 3                         # [S] moyenne glissante sur 3 jours
SOURCE_DEFINITION = ("[S] Cellule interrégionale d'épidémiologie de l'Est, « Bilan de la surveillance des données "
                     "sanitaires dans le cadre du Plan national canicule 2007 en régions Alsace, Champagne-Ardenne et "
                     "Lorraine », 2007, §2.1.1, p. 3, https://www.santepubliquefrance.fr/sites/default/files/rdd/"
                     "document/81574_7021-cani2007.pdf")


@dataclass(frozen=True)
class Canicule:
    """Ce que la détection a trouvé : les jours (rang dans l'année, 0 pour le 1er janvier), et ce qu'il faut en dire."""
    jours: Tuple[int, ...]
    detectee: bool                          # False : pas de seuils pour ce lieu, rien n'a été cherché
    dit: str

    def contient(self, jour: int) -> bool:
        return jour in self.jours


def extremes_du_jour(temperatures_c: Sequence[float]) -> Tuple[List[float], List[float]]:
    """Les températures minimales et maximales de chaque jour entier, sur les heures du fichier."""
    jours = len(temperatures_c) // 24
    minimales = [min(temperatures_c[24 * j: 24 * j + 24]) for j in range(jours)]
    maximales = [max(temperatures_c[24 * j: 24 * j + 24]) for j in range(jours)]
    return minimales, maximales


def jours_de_canicule(temperatures_c: Sequence[float], seuil_n: float, seuil_x: float) -> List[int]:
    """Les jours qui appartiennent à un triplé dont l'IBMn et l'IBMx atteignent leurs seuils. Fonction pure."""
    minimales, maximales = extremes_du_jour(temperatures_c)
    retenus = set()
    for j in range(len(minimales) - JOURS_DU_TRIPLE + 1):
        ibmn = sum(minimales[j:j + JOURS_DU_TRIPLE]) / JOURS_DU_TRIPLE
        ibmx = sum(maximales[j:j + JOURS_DU_TRIPLE]) / JOURS_DU_TRIPLE
        if ibmn >= seuil_n and ibmx >= seuil_x:
            retenus.update(range(j, j + JOURS_DU_TRIPLE))
    return sorted(retenus)


def periodes(jours: Sequence[int]) -> List[Tuple[int, int]]:
    """Les jours regroupés en périodes de jours consécutifs : (premier, dernier)."""
    rendu: List[Tuple[int, int]] = []
    for j in sorted(jours):
        if rendu and j == rendu[-1][1] + 1:
            rendu[-1] = (rendu[-1][0], j)
        else:
            rendu.append((j, j))
    return rendu


def _date(jour: int, annee: Optional[int]) -> str:
    """La date du jour de rang `jour` : 365 jours, le 29 février d'une année bissextile retiré comme de la météo."""
    annee = 2017 if annee is None else annee
    if calendar.isleap(annee) and jour >= 59:
        jour += 1
    d = datetime.date(annee, 1, 1) + datetime.timedelta(days=jour)
    return f"{d.day}/{d.month:02d}"


def de_la_meteo(temperatures_c: Sequence[float], departement: Optional[str], annee: Optional[int] = None) -> Canicule:
    """Les jours de canicule de la météo d'une étude, pour le département du lieu, et la ligne du compte rendu.

    `annee` : l'année du calendrier, pour écrire les dates ; les jours se comptent sur les 365 jours du fichier."""
    seuils = seuils_canicule.SEUILS.get(str(departement or "").upper())
    if seuils is None:
        ou = f"le département {departement}" if departement else "un lieu sans département connu"
        return Canicule((), False, f"canicule : non cherchée, pas de seuils pour {ou} ; les seuils lus ne couvrent que "
                                   f"les 96 départements de métropole ({seuils_canicule.SOURCE})")
    nom, station, seuil_n, seuil_x = seuils
    jours = jours_de_canicule(temperatures_c, seuil_n, seuil_x)
    if jours:
        quand = ", ".join(f"du {_date(a, annee)} au {_date(b, annee)}" if a != b else f"le {_date(a, annee)}"
                          for a, b in periodes(jours))
        trouve = f"{len(jours)} jours de canicule dans la météo jouée : {quand}"
    else:
        trouve = ("aucun jour de canicule dans la météo jouée (une année type, faite de mois moyens, n'en porte "
                  "d'ordinaire aucun)")
    return Canicule(tuple(jours), True, (
        f"canicule : {trouve} ; un jour en est quand l'IBMn et l'IBMx (moyennes sur 3 jours des minimales et des "
        f"maximales du fichier) atteignent les seuils de {nom}, {seuil_n} et {seuil_x} °C (station {station}) [D : "
        f"définition {SOURCE_DEFINITION} ; {seuils_canicule.SOURCE}]"))
