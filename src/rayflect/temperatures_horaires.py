"""Les températures heure par heure d'un scénario, écrites en CSV à côté de `resultats.json`.

Un banc qui compare Rayflect à un autre logiciel a besoin de la température de chaque pièce à chaque heure, pas
seulement des sommes du compte rendu. 8 760 valeurs par pièce et par scénario feraient un `resultats.json` énorme :
elles vont dans un fichier par scénario, `temperatures_horaires_<scénario>.csv`, et `resultats.json` en cite le nom
(clé facultative `temperatures_horaires`, par scénario).

LE FORMAT, comme le fichier d'un `apport_horaire` (rayflect.apports) : UTF-8, virgule entre les colonnes, point
décimal, une ligne d'en-tête, puis une ligne par heure.
  - `date_heure_normale` : le DÉBUT de l'heure (la ligne de 00:00 est l'heure de 0 h à 1 h ; EnergyPlus étiquette la
    même heure par sa fin, 01:00 dans sa base `eplusout.sql`), `AAAA-MM-JJ HH:MM`, EN HEURE NORMALE du lieu, celle de la météo et
    des sorties d'EnergyPlus toute l'année, heure d'été comprise : les horaires des occupants suivent l'heure légale,
    pas les sorties (voir rayflect.horloge). En été à Paris, l'heure légale vaut cette heure plus 1. L'année est
    celle du calendrier de l'étude ; l'année type n'a pas de 29 février, il y a 8 760 lignes.
  - puis, par pièce chauffée ou occupée, la température d'air `air_c [pièce]` (« Zone Mean Air Temperature »), puis
    la température ressentie `ressentie_c [pièce]` (« Zone Operative Temperature », celle des degrés-heures), en °C,
    2 décimales. `pièce` est la clé de `pieces` de `resultats.json` : « rang | niveau | côté ».
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

AIR = "Zone Mean Air Temperature"
COLONNE_DES_HEURES = "date_heure_normale"


def nom_du_fichier(dossier_du_scenario: str) -> str:
    return f"temperatures_horaires_{dossier_du_scenario}.csv"


def libelles_des_heures(instants: Sequence[Any], annee: int) -> List[str]:
    """`AAAA-MM-JJ HH:MM` pour chaque instant (mois, jour, heure) des séries ; l'année du calendrier de l'étude."""
    return [f"{annee:04d}-{t.month:02d}-{t.day:02d} {t.hour:02d}:{t.minute:02d}" for t in instants]


def ecrire(chemin: Path, heures: Sequence[str], pieces: Dict[Tuple[Any, ...], Tuple[Sequence[float], Sequence[float]]]) -> None:
    """Écrit le fichier. `pieces` : par pièce (rang, niveau, côté), son (air, ressentie) de l'année, rangées dans l'ordre."""
    cles = sorted(pieces)
    noms = [" | ".join(map(str, cle)) for cle in cles]
    for cle, (air, ressentie) in pieces.items():
        if len(air) != len(heures) or len(ressentie) != len(heures):
            raise ValueError(f"pièce {cle} : {len(air)} et {len(ressentie)} valeurs pour {len(heures)} heures")
    with open(chemin, "w", newline="", encoding="utf-8") as flux:
        ecrit = csv.writer(flux, lineterminator="\n")
        ecrit.writerow([COLONNE_DES_HEURES] + [f"air_c [{n}]" for n in noms] + [f"ressentie_c [{n}]" for n in noms])
        for k, heure in enumerate(heures):
            ecrit.writerow([heure] + [f"{pieces[c][0][k]:.2f}" for c in cles] + [f"{pieces[c][1][k]:.2f}" for c in cles])
