"""L'année réelle mesurée (station Météo-France et NASA POWER) contre celle d'Open-Meteo, en 3 villes (ticket 15).

Pour chaque ville, l'année 2022 est préparée 2 fois au format de l'année type du lieu, comme une étude le ferait :
  - par Open-Meteo (`climats.annee_reelle`, ERA5-Land et ERA5, le défaut de Rayflect) ;
  - par la station Météo-France la plus proche (`climats.preparer(..., source="station")`).
Puis, heure par heure sur les 8 760 heures des 2 fichiers EPW : biais (mesurée moins Open-Meteo), écart quadratique,
corrélation, pour la température, l'humidité relative, le vent et le rayonnement global ; et les degrés-heures
au-dessus de 26 °C de chacune.

Ce n'est pas une validation de l'une par l'autre : la station mesure un point (souvent un aéroport), Open-Meteo rend
une maille de 11 km (température, humidité) ou 25 km (vent, soleil). L'écart dit ce qu'un résultat gagne ou perd en
changeant de source.

Réseau : PVGIS (en-tête de l'année type), Open-Meteo, NASA POWER, et un fichier Météo-France de 12 à 60 Mo par
département ; tout est gardé dans le cache de Rayflect, rien dans le dépôt.

Usage :
    python verification/annee_mesuree.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Dict, List, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rayflect import cache  # noqa: E402
from rayflect.io import climats, meteo  # noqa: E402

ANNEE = 2022
# Le centre de la ville, et son département : la station est cherchée dans ce département.
VILLES = (("Bordeaux", 44.84, -0.58, "33", 20.0), ("Strasbourg", 48.58, 7.75, "67", 143.0),
          ("Marseille", 43.30, 5.37, "13", 40.0))     # altitudes [H] : ordre de grandeur du centre-ville
SEUIL_C = 26.0
COLONNES = (("température (°C)", climats.C_TEMPERATURE), ("humidité relative (%)", climats.C_HUMIDITE),
            ("vent à 10 m (m/s)", climats.C_VENT), ("global horizontal (W/m²)", climats.C_GLOBAL))


def colonne(chemin: Path, k: int) -> List[float]:
    lignes = chemin.read_text(encoding="utf-8").splitlines()[meteo.LIGNES_D_EN_TETE:]
    return [float(ligne.split(",")[k]) for ligne in lignes]


def ecarts(a: Sequence[float], b: Sequence[float]) -> Dict[str, float]:
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    biais = ma - mb
    eqm = math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / n)
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    r = cov / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return {"moy_a": ma, "moy_b": mb, "biais": biais, "eqm": eqm, "r": r}


def degres_heures(t: Sequence[float]) -> float:
    return sum(max(0.0, x - SEUIL_C) for x in t)


def main() -> None:
    dossier = cache.dossier("meteo")
    for ville, latitude, longitude, departement, altitude in VILLES:
        type_, controle = meteo.preparer(latitude, longitude, dossier)
        om = climats.annee_reelle(latitude, longitude, ANNEE, type_, dossier)
        mesuree = climats.preparer(ANNEE, latitude, longitude, type_, dossier, "station", departement, altitude)
        print(f"\n{ville} ({latitude}, {longitude}), {ANNEE} : {mesuree.nom}")
        for remarque in mesuree.remarques[:4]:
            print(f"  {remarque}")
        print(f"  {'grandeur':26s} {'mesurée':>8s} {'O-M':>8s} {'biais':>7s} {'EQM':>7s} {'r':>6s}")
        for libelle, k in COLONNES:
            e = ecarts(colonne(mesuree.chemin, k), colonne(om.chemin, k))
            print(f"  {libelle:26s} {e['moy_a']:8.2f} {e['moy_b']:8.2f} {e['biais']:7.2f} {e['eqm']:7.2f} {e['r']:6.3f}")
        tm, to = colonne(mesuree.chemin, climats.C_TEMPERATURE), colonne(om.chemin, climats.C_TEMPERATURE)
        gm, go = colonne(mesuree.chemin, climats.C_GLOBAL), colonne(om.chemin, climats.C_GLOBAL)
        print(f"  degrés-heures au-dessus de {SEUIL_C:.0f} °C : mesurée {degres_heures(tm):.0f}, Open-Meteo "
              f"{degres_heures(to):.0f} °C.h ; global annuel : mesuré {sum(gm) / 1000:.0f}, Open-Meteo "
              f"{sum(go) / 1000:.0f} kWh/m²")


if __name__ == "__main__":
    main()
