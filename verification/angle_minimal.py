"""Ce que le seuil ANGLE_MINIMAL_DEG fait perdre : part du direct annuel reçu quand le soleil est bas.

Le seuil écarte un voisin vu sous 5° au-dessus de l'horizon. Cet essai chiffre, à Bordeaux, la part de
l'énergie solaire DIRECTE annuelle reçue par une façade verticale quand le soleil est sous 5°, 10° et 15°
de hauteur. C'est la borne haute de ce que le seuil retire : un voisin qui masque le soleil bas ne prive la
façade que de ce direct là.

Méthode : ciel clair de Ineichen (pvlib, turbidité de Linke mensuelle de la base de pvlib), pas de 5 minutes
sur une année de 365 jours, direct reçu = DNI × max(cos de l'incidence, 0) sur une façade verticale.
Pas de fichier météo : aucun n'est suivi par git (les fichiers météo ne sont pas redistribués).

Usage :
    python verification/angle_minimal.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pvlib import irradiance, location

LATITUDE, LONGITUDE = 44.841, -0.570           # Bordeaux
ANNEE = 2026
PAS = "5min"
FACADES = {"S": 180.0, "E": 90.0, "O": 270.0, "N": 0.0}
SEUILS_DEG = (5.0, 10.0, 15.0)


def direct_par_facade() -> tuple[pd.Series, dict[str, np.ndarray]]:
    """Hauteur du soleil et direct reçu (W/m²) par chaque façade verticale, en ciel clair."""
    lieu = location.Location(LATITUDE, LONGITUDE, tz="Europe/Paris", altitude=20.0)
    temps = pd.date_range(f"{ANNEE}-01-01", f"{ANNEE + 1}-01-01", freq=PAS, tz="Europe/Paris", inclusive="left")
    position = lieu.get_solarposition(temps)
    ciel = lieu.get_clearsky(temps, model="ineichen")
    direct = {}
    for nom, azimut in FACADES.items():
        incidence = irradiance.aoi(90.0, azimut, position["apparent_zenith"], position["azimuth"])
        direct[nom] = ciel["dni"].to_numpy() * np.clip(np.cos(np.radians(incidence)), 0.0, None)
    return position["apparent_elevation"], direct


def parts_perdues() -> pd.DataFrame:
    hauteur, direct = direct_par_facade()
    h = hauteur.to_numpy()
    lignes = {}
    for nom, serie in direct.items():
        serie = np.where(h > 0.0, serie, 0.0)
        total = serie.sum()
        lignes[nom] = [100.0 * serie[h < seuil].sum() / total for seuil in SEUILS_DEG]
    return pd.DataFrame(lignes, index=[f"< {s:g}°" for s in SEUILS_DEG]).T


def main() -> None:
    tableau = parts_perdues()
    print("Part du direct annuel reçu par une façade verticale quand le soleil est bas (%), Bordeaux, ciel clair")
    print(tableau.round(1).to_string())


if __name__ == "__main__":
    main()
