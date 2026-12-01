"""La météo d'un lieu : la prendre à PVGIS, la contrôler avant tout calcul, la réparer quand c'est possible.

POURQUOI UN CONTRÔLE. Un fichier météo faux donne un résultat faux sans prévenir. Mesuré le 15/11/2026 : sur
7 années types demandées à PVGIS, celle du port de Marseille portait un rayonnement du ciel de 13 W/m² en
moyenne au lieu d'environ 320. Pour le calcul, c'est un ciel à −189 °C : le bâtiment y perdait une chaleur
absurde, et un panneau posé au-dessus du toit paraissait économiser 22 % de chauffage.

CE QU'UNE ANNÉE TYPE N'EST PAS. PVGIS assemble 12 mois pris dans des années différentes, choisis pour être
représentatifs du soleil. Rien ne garantit que les températures d'été le soient : à Lille, le mois de juillet
retenu est celui de 2011, plus froid que le mois de juin retenu (15,8 °C contre 19,3). Près de la mer, les
maximums d'été sont de plus écrêtés. Une année type convient pour comparer des protections entre elles ;
elle ne convient pas pour dire combien d'heures un bâtiment surchauffera lors d'un été chaud.

LA SOURCE. L'année type de PVGIS 5.3 (`API_PVGIS`), demandée au format JSON : 8 760 heures rondes en temps universel
(« time(UTC) »), 12 mois pris de 2005 à 2023 (« months_selected »), le rayonnement de SARAH3 et les autres grandeurs
d'ERA5 [S : joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/getting-started-
pvgis/api-non-interactive-service_en et joint-research-centre.ec.europa.eu/PVGIS/tools/tmy_en, lus le 01/12/2026 ;
« inputs » de la réponse]. Rayflect est passé de PVGIS 5.2 (SARAH2, 2005 à 2020) à la 5.3 le 01/12/2026, sur décision
de son propriétaire : l'année type tire d'autres mois, donc d'autres chiffres (à Bordeaux, le chauffage de l'étude du
guide passe de 20 941 à 17 436 kWh, les degrés-heures du niveau 1 de 941 à 780, sans changer le classement des
scénarios ; à Strasbourg, les degrés-jours montent de 5,4 %). L'écart vient du tirage des 12 mois (décembre 2005 à
4,0 °C remplacé par décembre 2022 à 8,2 °C à Bordeaux), pas d'une tendance. Le nom des fichiers du cache porte la
version (« tmy53 », « pvgis53 ») et la marque de l'en-tête sa version : un fichier de la 5.2 n'est jamais pris pour
un fichier de la 5.3.

L'HORLOGE. Un fichier EPW se lit en heure normale du lieu, celle du fuseau de sa ligne LOCATION (champ 9) : la ligne
de l'heure h porte la température à l'instant h, et le rayonnement reçu pendant l'heure qui finit à h, qu'EnergyPlus
place au milieu de cette heure, à h - 0,5 [S : EnergyPlus, « Auxiliary Programs », EPW Data Dictionary, et
« Engineering Reference », Climate Calculations : « the average value is assumed to be the value at the midpoint of
the hour »]. `annee_type` écrit ce fichier à partir de la réponse JSON, dont l'horloge est connue par construction :
  - les grandeurs à l'instant (température, humidité, pression, rayonnement du ciel, vent) : la ligne h prend l'heure
    ronde h - fuseau du temps universel ;
  - le rayonnement global, direct et diffus est un relevé du satellite à l'instant HH:00 + « irradiance_time_offset »
    en temps universel (0,176 h à Bordeaux, soit HH:10), pas la moyenne de l'heure : la ligne h prend sa valeur au
    milieu de l'heure, h - 0,5 - fuseau, interpolée entre les 2 relevés qui l'entourent. Un relevé à l'instant vaut la
    moyenne de l'heure qu'il centre, au premier ordre de la courbure du soleil [H] ;
  - la rosée, que le JSON ne donne pas, est tirée de la température et de l'humidité (`_rosee`) ;
  - le fuseau, que le JSON ne donne pas non plus, est celui que PVGIS écrit dans la ligne LOCATION de son fichier EPW
    (1 en France, 2 en Grèce, 0 au Portugal), demandé une fois pour son en-tête seul (`telecharger_pvgis`) ;
  - les heures qui sortent de l'année y rentrent par l'autre bout : l'année type est un cycle de 8 760 heures. Chaque
    ligne porte l'année du mois retenu pour son mois en heure normale.
Le fichier écrit porte la marque MARQUE_HEURE_NORMALE dans son en-tête. Tout fichier donné par l'étude est cru tel
qu'il se déclare, sans réécriture.

LA MESURE QUI FONDE CETTE VOIE (01/12/2026, Bordeaux et Athènes, mesurée avec PVGIS 5.2, le JSON et l'EPW demandés le
même jour ; les chiffres de cette section sont ceux de la 5.2 et restent vrais pour elle).
Le fichier EPW de PVGIS se dit en heure locale [S : tmy_en, « the date & time timestamp is local time for the
EPW format »] ; il ne l'est pas : sa ligne h est l'heure ronde h - 1 - k du JSON en temps universel, avec k = 0 à
Bordeaux et k = 2 à Athènes, sans lien simple avec le fuseau, et son rayonnement est relevé à l'instant que dit le
commentaire « Irradiance Time Offset (h) » (« irradiance_time_offset » - 1). Jusqu'au 30/11/2026, Rayflect devinait k
sur la course du soleil et réécrivait le fichier EPW ; l'année écrite ici depuis le JSON coïncide avec cette réécriture
sur les 8 760 heures des 2 points : température, humidité, rayonnement du ciel, direction du vent et rayonnement
global, direct et diffus à l'identique, pression à 0,5 Pa et vent à 0,05 m/s près (le JSON arrondit la pression au
pascal, l'EPW le vent au décimètre par seconde). Seule la rosée diffère, sur les 16 heures autour de chaque
changement de mois : PVGIS y lisse la rosée à part, et la sienne n'est plus celle de sa température et de son humidité
(jusqu'à 2,6 °C d'écart à Bordeaux) ; la nôtre l'est. EnergyPlus tire l'humidité de l'air de la température, de
l'humidité relative et de la pression, pas de la rosée [S : EnergyPlus 25.2, WeatherManager.cc, « OutHumRat =
PsyWFnTdbRhPb »]. L'étude du guide (docs/INSTALLATION.md, section 4) rejouée sur les 2 fichiers : 142 nombres sur 965
bougent, de 1 heure au-dessus de 26 °C, 1 kWh de chauffage sur 20 942, et au plus 36 kWh dans un mois d'aération de
nuit ; le vent de l'ancien fichier remis dans le nouveau, il n'en reste que 2 (1 kWh) : c'est la décimale de vent que
le JSON donne en plus.
"""

from __future__ import annotations

import datetime
import json
import math
import os
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Sequence

SIGMA = 5.670374e-8
LIGNES_D_EN_TETE = 8
COLONNE_TEMPERATURE, COLONNE_ROSEE, COLONNE_HUMIDITE = 6, 7, 8
COLONNE_CIEL, COLONNE_SOLEIL = 12, 13
CIEL_MINIMAL_W_M2 = 100.0           # un ciel terrestre rayonne toujours plus : 100 W/m² correspond à −68 °C
ECART_AIR_CIEL_MAXIMAL_K = 35.0     # en moyenne annuelle ; les fichiers sains lus donnent 11 à 13 K
CLARTE_D_UN_JOUR_SANS_NUAGE = 0.72  # [H] part du soleil hors atmosphère qui arrive au sol un jour clair
HEURES_DE_L_ANNEE = 8760
API_PVGIS = "https://re.jrc.ec.europa.eu/api/v5_3/tmy"     # PVGIS 5.3 : SARAH3 et ERA5, 2005 à 2023 [S]
VERSION_PVGIS = "5.3"
BASE_PVGIS = "SARAH3, 2005 à 2023"
ETIQUETTE_PVGIS = "53"      # dans le nom des fichiers du cache : ceux de la 5.2 n'ont pas d'étiquette et ne sont jamais lus
# La marque d'une année type écrite en heure normale. Changer sa version fait réécrire les fichiers du cache.
MARQUE_HEURE_NORMALE = "Rayflect heure normale v3"
REMARQUE_HEURE_NORMALE = (f"année type de PVGIS {VERSION_PVGIS} ({BASE_PVGIS}) lue en temps universel et écrite en "
                          f"heure normale du lieu, le rayonnement au milieu de chaque heure, comme EnergyPlus la lit "
                          f"[D : rayflect.io.meteo] ; un tirage de 12 mois : lire les chiffres absolus comme un ordre "
                          f"de grandeur, et comparer les scénarios entre eux")
# Les colonnes du JSON de PVGIS et celles du fichier EPW où elles vont, avec leur format [S : EPW Data Dictionary].
A_L_INSTANT = (("T2m", 6, "{:.2f}"), ("RH", 8, "{:.2f}"), ("SP", 9, "{:.0f}"), ("IR(h)", 12, "{:.2f}"),
               ("WD10m", 20, "{:.0f}"), ("WS10m", 21, "{:.2f}"))
AU_MILIEU_DE_L_HEURE = (("G(h)", 13), ("Gb(n)", 14), ("Gd(h)", 15))
# Ce que PVGIS ne donne pas : la valeur « manquante » du dictionnaire EPW, comme dans le fichier EPW de PVGIS. Aucune
# de ces colonnes ne sert au calcul d'EnergyPlus tant que le rayonnement du ciel est donné, sauf la neige et la pluie,
# manquantes : ni neige au sol, ni pluie [S : EPW Data Dictionary].
MANQUANTES = {10: "9999", 11: "9999", 16: "999999", 17: "999999", 18: "999999", 19: "9999", 22: "99", 23: "99",
              24: "9999", 25: "99999", 26: "9", 27: "999999999", 28: "999", 29: "0.999", 30: "999", 31: "99",
              32: "999", 33: "999", 34: "99"}
COLONNES_EPW = 35


@dataclass
class Controle:
    defauts: List[str] = field(default_factory=list)        # ce qui fausse le calcul
    remarques: List[str] = field(default_factory=list)      # ce qu'il faut savoir pour lire le résultat

    @property
    def bon(self) -> bool:
        return not self.defauts


def _deposer(chemin: Path, contenu: bytes) -> None:
    """Écrit d'un coup : plusieurs études peuvent préparer le même lieu en même temps."""
    provisoire = chemin.with_name(f"{chemin.stem}.{os.getpid()}.tmp")
    provisoire.write_bytes(contenu)
    os.replace(provisoire, chemin)


def telecharger_pvgis(latitude: float, longitude: float, dossier, delai_s: float = 120.0) -> Path:
    """L'année type de PVGIS pour ce point, au format EPW, gardée dans `dossier`. Seule sa ligne LOCATION sert : le
    fuseau du lieu et son altitude. Ses données ne servent plus (voir l'en-tête du module)."""
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"pvgis{ETIQUETTE_PVGIS}_{latitude:.3f}_{longitude:.3f}.epw"
    if not chemin.exists():
        url = f"{API_PVGIS}?lat={latitude:.4f}&lon={longitude:.4f}&outputformat=epw"
        with urllib.request.urlopen(url, timeout=delai_s) as reponse:
            _deposer(chemin, reponse.read())
    return chemin


def telecharger_pvgis_json(latitude: float, longitude: float, dossier, delai_s: float = 120.0) -> Path:
    """L'année type de PVGIS pour ce point, au format JSON, en temps universel. Gardée dans `dossier`."""
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"pvgis_tmy{ETIQUETTE_PVGIS}_{latitude:.3f}_{longitude:.3f}.json"
    if not chemin.exists():
        url = f"{API_PVGIS}?lat={latitude:.4f}&lon={longitude:.4f}&outputformat=json"
        with urllib.request.urlopen(url, timeout=delai_s) as reponse:
            contenu = reponse.read()
        heures = json.loads(contenu)["outputs"]["tmy_hourly"]       # une réponse tronquée ne reste pas dans le cache
        if len(heures) != HEURES_DE_L_ANNEE:
            raise ValueError(f"PVGIS a rendu {len(heures)} heures au lieu de 8 760")
        _deposer(chemin, contenu)
    return chemin


def fuseau(lignes_d_en_tete: Sequence[str]) -> float:
    """Le fuseau du fichier, en heures (champ 9 de la ligne LOCATION) : ses heures sont en heure normale locale."""
    return float(lignes_d_en_tete[0].split(",")[8])


def ecrire_epw(lignes_d_en_tete: Sequence[str], donnees: Sequence[Sequence[str]], commentaire: str, sortie) -> Path:
    """Un fichier EPW : l'en-tête donné, son commentaire 2 remplacé par `commentaire`, puis les lignes."""
    en_tete = list(lignes_d_en_tete)
    en_tete[6] = f"COMMENTS 2,{commentaire}"
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    _deposer(sortie, ("\n".join(en_tete + [",".join(d) for d in donnees]) + "\n").encode("utf-8"))
    return sortie


def _au_rang(serie: Sequence[float], x: float) -> float:
    """La valeur de la série au rang `x`, interpolée entre les 2 rangs voisins ; la série est un cycle."""
    bas = math.floor(x)
    part = x - bas
    n = len(serie)
    return (1.0 - part) * serie[bas % n] + part * serie[(bas + 1) % n]


def _marque(chemin: Path) -> bool:
    lignes = chemin.read_text(encoding="utf-8", errors="replace").splitlines()[:LIGNES_D_EN_TETE]
    return MARQUE_HEURE_NORMALE in "\n".join(lignes)


def _jours():
    """Le mois et le jour de chaque jour d'une année de 365 jours."""
    return [(d.month, d.day) for d in (datetime.date(2017, 1, 1) + datetime.timedelta(days=j) for j in range(365))]


def lire_pvgis_json(chemin) -> dict:
    """La réponse JSON de PVGIS, son horloge vérifiée : la ligne j est l'heure ronde j du temps universel d'une année
    de 365 jours, le 1er janvier à 0 h pour j = 0, chaque mois pris dans l'année que dit « months_selected »."""
    reponse = json.loads(Path(chemin).read_text(encoding="utf-8"))
    heures = reponse["outputs"]["tmy_hourly"]
    annees = {m["month"]: m["year"] for m in reponse["outputs"]["months_selected"]}
    if len(heures) != HEURES_DE_L_ANNEE or sorted(annees) != list(range(1, 13)):
        raise ValueError(f"{Path(chemin).name} : {len(heures)} heures et {len(annees)} mois, au lieu de 8 760 et 12")
    jours = _jours()
    for j, ligne in enumerate(heures):
        mois, jour = jours[j // 24]
        attendu = f"{annees[mois]:04d}{mois:02d}{jour:02d}:{j % 24:02d}00"
        if ligne["time(UTC)"] != attendu:
            raise ValueError(f"{Path(chemin).name} : l'heure {j} porte {ligne['time(UTC)']} au lieu de {attendu}")
    return reponse


def annee_type(chemin_json, lignes_d_en_tete: Sequence[str], sortie) -> Path:
    """L'année type de PVGIS, lue en temps universel dans `chemin_json`, écrite en heure normale du fuseau de la ligne
    LOCATION de `lignes_d_en_tete` (celles du fichier EPW de PVGIS, gardées sauf le commentaire 2). Voir l'en-tête du
    module. Le fichier rendu est réécrit s'il ne porte pas la marque de la version en cours.

    Un fuseau qui n'est pas un nombre entier d'heures est arrondi pour les grandeurs à l'instant [H]."""
    sortie = Path(sortie)
    if sortie.exists() and _marque(sortie):
        return sortie
    reponse = lire_pvgis_json(chemin_json)
    heures = reponse["outputs"]["tmy_hourly"]
    annees = {m["month"]: m["year"] for m in reponse["outputs"]["months_selected"]}
    entrees = reponse["inputs"]
    decalage_h = float(entrees["location"]["irradiance_time_offset"])
    zone = fuseau(lignes_d_en_tete)
    series = {nom: [float(h[nom]) for h in heures] for nom, _ in AU_MILIEU_DE_L_HEURE}
    jours = _jours()
    donnees = []
    for i in range(HEURES_DE_L_ANNEE):
        mois, jour = jours[i // 24]
        ligne = [str(annees[mois]), str(mois), str(jour), str(i % 24 + 1), "0", "?"] + [""] * (COLONNES_EPW - 6)
        instant = heures[round(i + 1 - zone) % HEURES_DE_L_ANNEE]       # l'instant h = i + 1, en temps universel
        for nom, colonne, forme in A_L_INSTANT:
            ligne[colonne] = forme.format(float(instant[nom]))
        ligne[COLONNE_ROSEE] = f"{_rosee(float(instant['T2m']), float(instant['RH'])):.2f}"
        milieu = i + 0.5 - zone - decalage_h                            # au rang des relevés du satellite
        for nom, colonne in AU_MILIEU_DE_L_HEURE:
            ligne[colonne] = f"{max(0.0, _au_rang(series[nom], milieu)):.2f}"
        for colonne, valeur in MANQUANTES.items():
            ligne[colonne] = valeur
        donnees.append(ligne)
    meteo = entrees.get("meteo_data", {})
    commentaire = (f"{MARQUE_HEURE_NORMALE} : annee type PVGIS {VERSION_PVGIS} ({meteo.get('radiation_db', '?')} et "
                   f"{meteo.get('meteo_db', '?')} {meteo.get('year_min', '?')}-{meteo.get('year_max', '?')}) lue en "
                   f"temps universel et ecrite en heure normale du fuseau {zone:g} ; rayonnement releve a HH:00 "
                   f"{decalage_h:+.3f} h UTC et interpole au milieu de l'heure")
    return ecrire_epw(lignes_d_en_tete, donnees, commentaire, sortie)


def _donnees(chemin) -> List[List[str]]:
    lignes = Path(chemin).read_text(encoding="utf-8", errors="replace").splitlines()
    return [ligne.split(",") for ligne in lignes[LIGNES_D_EN_TETE:] if ligne.strip()]


def controler(chemin) -> Controle:
    """Ce qui ne va pas dans un fichier météo, et ce qu'il faut savoir pour lire un résultat qui en sort."""
    rendu = Controle()
    donnees = _donnees(chemin)
    if len(donnees) != 8760:
        rendu.defauts.append(f"{len(donnees)} heures au lieu de 8 760")
        return rendu
    temperature = [float(d[COLONNE_TEMPERATURE]) for d in donnees]
    ciel = [float(d[COLONNE_CIEL]) for d in donnees]
    soleil = [float(d[COLONNE_SOLEIL]) for d in donnees]
    if min(temperature) < -60.0 or max(temperature) > 60.0:
        rendu.defauts.append(f"températures hors du possible : de {min(temperature):g} à {max(temperature):g} °C")
    if sum(soleil) <= 0:
        rendu.defauts.append("aucun soleil dans le fichier")
    froides = sum(1 for v in ciel if v < CIEL_MINIMAL_W_M2)
    ecart = sum(t - ((max(v, 1.0) / SIGMA) ** 0.25 - 273.15) for t, v in zip(temperature, ciel)) / 8760.0
    if froides or ecart > ECART_AIR_CIEL_MAXIMAL_K:
        rendu.defauts.append(
            f"rayonnement du ciel faux : {sum(ciel) / 8760.0:.0f} W/m² en moyenne, {froides} heures sous "
            f"{CIEL_MINIMAL_W_M2:g} W/m², soit un ciel {ecart:.0f} K plus froid que l'air en moyenne")

    annees = sorted({d[0] for d in donnees})
    if len(annees) > 1:
        rendu.remarques.append(
            f"année type : 12 mois pris dans {len(annees)} années différentes ({annees[0]} à {annees[-1]}), "
            f"choisis pour le soleil ; à ne pas lire comme un été chaud")
    jours_avant = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365)
    moyennes = [sum(temperature[jours_avant[m] * 24:jours_avant[m + 1] * 24]) / ((jours_avant[m + 1] - jours_avant[m]) * 24)
                for m in range(12)]
    if moyennes[6] < moyennes[5] - 1.0 and moyennes[7] < moyennes[5]:
        rendu.remarques.append(
            f"l'été du fichier est atypique : juillet à {moyennes[6]:.1f} °C et août à {moyennes[7]:.1f} °C, "
            f"plus froids que juin à {moyennes[5]:.1f} °C")
    return rendu


def _rosee(temperature_c: float, humidite_pc: float) -> float:
    """La température de rosée, par la formule de Magnus, sur l'eau liquide [S : coefficients 17,62 et 243,12 °C de
    Sonntag (1990), repris par le guide n° 8 de l'OMM]. Elle retrouve à 0,01 °C près la rosée du fichier EPW de PVGIS
    hors des changements de mois (mesuré le 01/12/2026 à Bordeaux et à Athènes)."""
    humidite = min(100.0, max(1.0, humidite_pc))
    a, b = 17.62, 243.12
    gamma = math.log(humidite / 100.0) + a * temperature_c / (b + temperature_c)
    return b * gamma / (a - gamma)


def reparer_le_ciel(chemin, sortie=None) -> Path:
    """Recalcule le rayonnement du ciel d'un fichier dont la colonne est fausse. Rend le fichier réparé.

    Méthode : émissivité d'un ciel clair d'après la température de rosée (Clark et Allen, 1978, la formule
    qu'EnergyPlus emploie quand la colonne manque), corrigée de la nébulosité. La nébulosité du jour est
    tirée de sa clarté : la part du soleil hors atmosphère arrivée au sol. La rosée est recalculée depuis
    l'humidité, la colonne de rosée d'un fichier défectueux n'étant pas sûre non plus.

    Confrontée à 6 fichiers sains de PVGIS (France et Allemagne) : la moyenne annuelle retrouvée s'écarte de
    −2,5 à +13 W/m² de la vraie, soit 4 % au plus, avec un écart type horaire d'environ 20 W/m².
    """
    from ladybug.epw import EPW
    from ladybug.sunpath import Sunpath

    chemin = Path(chemin)
    sortie = Path(sortie) if sortie else chemin.with_name(chemin.stem + "_ciel_repare.epw")
    lignes = chemin.read_text(encoding="utf-8", errors="replace").splitlines()
    course = Sunpath.from_location(EPW(str(chemin)).location)
    hors_atmosphere = [max(0.0, 1361.0 * math.sin(math.radians(course.calculate_sun_from_hoy(h + 0.5).altitude)))
                       for h in range(8760)]
    donnees = [ligne.split(",") for ligne in lignes[LIGNES_D_EN_TETE:LIGNES_D_EN_TETE + 8760]]
    for jour in range(365):
        heures = range(jour * 24, jour * 24 + 24)
        recu = sum(float(donnees[h][COLONNE_SOLEIL]) for h in heures)
        possible = sum(hors_atmosphere[h] for h in heures)
        clarte = recu / possible if possible > 0 else 0.4
        nebulosite = max(0.0, min(10.0, 10.0 * (1.0 - clarte / CLARTE_D_UN_JOUR_SANS_NUAGE)))    # en dixièmes
        nuages = 1.0 + 0.0224 * nebulosite - 0.0035 * nebulosite ** 2 + 0.00028 * nebulosite ** 3
        for h in heures:
            temperature = float(donnees[h][COLONNE_TEMPERATURE])
            rosee = _rosee(temperature, float(donnees[h][COLONNE_HUMIDITE]))
            emissivite = min(1.0, (0.787 + 0.764 * math.log(max(rosee + 273.15, 200.0) / 273.0)) * nuages)
            donnees[h][COLONNE_CIEL] = f"{emissivite * SIGMA * (temperature + 273.15) ** 4:.2f}"
            donnees[h][COLONNE_ROSEE] = f"{rosee:.2f}"
    sortie.write_text("\n".join(lignes[:LIGNES_D_EN_TETE] + [",".join(d) for d in donnees]) + "\n", encoding="utf-8")
    return sortie


def annee_type_de_pvgis(latitude: float, longitude: float, dossier) -> Path:
    """L'année type de PVGIS pour ce point, en heure normale du lieu : le JSON en temps universel pour les données, la
    ligne LOCATION du fichier EPW de PVGIS pour le fuseau. Un nom à elle dans le cache, avec la version de PVGIS : le
    fichier réécrit par l'ancienne voie (« _heure_normale.epw », jusqu'au 30/11/2026) et ceux de PVGIS 5.2
    (« pvgis_tmy_... », sans étiquette) ne sont jamais pris pour elle."""
    dossier = Path(dossier)
    sortie = dossier / f"pvgis_tmy{ETIQUETTE_PVGIS}_{latitude:.3f}_{longitude:.3f}.epw"
    if sortie.exists() and _marque(sortie):
        return sortie
    chemin_json = telecharger_pvgis_json(latitude, longitude, dossier)
    en_tete = telecharger_pvgis(latitude, longitude, dossier).read_text(encoding="utf-8", errors="replace").splitlines()
    return annee_type(chemin_json, en_tete[:LIGNES_D_EN_TETE], sortie)


def preparer(latitude: float, longitude: float, dossier) -> tuple:
    """(fichier météo prêt pour le calcul, contrôle). L'année type de PVGIS, écrite en heure normale
    (`annee_type_de_pvgis`) ; son ciel est réparé s'il est faux. Le contrôle dit l'un et l'autre."""
    chemin = annee_type_de_pvgis(latitude, longitude, dossier)
    controle = controler(chemin)
    if any("rayonnement du ciel" in d for d in controle.defauts):
        chemin = reparer_le_ciel(chemin)
        controle = controler(chemin)
        controle.remarques.insert(0, "le rayonnement du ciel du fichier d'origine était faux : il a été recalculé "
                                     "depuis l'humidité et la clarté du jour")
    if controle.bon and _marque(chemin):
        controle.remarques.append(REMARQUE_HEURE_NORMALE)
    return chemin, controle
