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

L'HEURE DE L'ANNÉE TYPE. Un fichier EPW se lit en heure normale du lieu, celle du fuseau de sa ligne LOCATION
(champ 9) : la ligne de l'heure h porte la température à l'instant h, et le rayonnement reçu pendant l'heure qui
finit à h, qu'EnergyPlus place au milieu de cette heure, à h - 0,5 [S : EnergyPlus, « Auxiliary Programs », EPW
Data Dictionary, et « Engineering Reference », Climate Calculations : « the average value is assumed to be the value
at the midpoint of the hour »]. EnergyPlus calcule le soleil pour cette heure-là, dans le fuseau de la ligne LOCATION.
Le fichier de PVGIS se déclare dans le fuseau légal du lieu (1 pour la France, 2 pour la Grèce), et sa notice dit
« the date & time timestamp is local time for the EPW format » [S : joint-research-centre.ec.europa.eu/PVGIS/tools/
tmy_en, lu le 29/11/2026]. Mesuré le 29/11/2026, il ne l'est pas tout à fait :
  - chaque ligne vient d'une heure ronde de la série de PVGIS en temps universel, décalée d'un nombre d'heures entier
    k propre au point (0 à Bordeaux et à Würzburg, -1 à Lisbonne, 2 à Athènes), sans lien simple avec le fuseau ;
  - le rayonnement y est le relevé du satellite à l'instant que donne le commentaire « Irradiance Time Offset (h) »
    de l'en-tête (-0,82 h environ, soit HH:10 en temps universel), pas la moyenne de l'heure.
Les témoins : la hauteur du soleil, et l'année réelle d'ERA5 que `rayflect.io.climats` écrit en heure normale. Sur
l'année type de Bordeaux, la température suit ERA5 2012 au même rang (corrélation 0,999 sur janvier, mai et novembre) ;
le rayonnement de la ligne h avait été relevé 0,65 h après le milieu de l'heure où EnergyPlus le place, soit 40
minutes d'écart avec son soleil. À Athènes, la température de la ligne h était en plus celle de h - 1 (ERA5 2018).
`en_heure_normale` réécrit donc l'année type dans le fuseau de sa ligne LOCATION, qu'elle garde : k se lit sur la
course du soleil (le rang entier qui colle le mieux le rayonnement à la hauteur du soleil), les grandeurs à l'instant
se décalent de lignes entières, le rayonnement global, direct et diffus est interpolé au milieu de l'heure [D]. Les
heures qui sortent de l'année y rentrent par l'autre bout : l'année type est un cycle de 8 760 heures. Le fichier
réécrit porte la marque MARQUE_HEURE_NORMALE dans son en-tête ; un fichier sans le commentaire de PVGIS, et tout
fichier donné par l'étude, est cru tel qu'il se déclare.
"""

from __future__ import annotations

import math
import os
import re
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence

SIGMA = 5.670374e-8
LIGNES_D_EN_TETE = 8
COLONNE_TEMPERATURE, COLONNE_ROSEE, COLONNE_HUMIDITE = 6, 7, 8
COLONNE_CIEL, COLONNE_SOLEIL = 12, 13
CIEL_MINIMAL_W_M2 = 100.0           # un ciel terrestre rayonne toujours plus : 100 W/m² correspond à −68 °C
ECART_AIR_CIEL_MAXIMAL_K = 35.0     # en moyenne annuelle ; les fichiers sains lus donnent 11 à 13 K
CLARTE_D_UN_JOUR_SANS_NUAGE = 0.72  # [H] part du soleil hors atmosphère qui arrive au sol un jour clair
COLONNES_DU_RAYONNEMENT = (13, 14, 15)      # global, direct et diffus : reçus pendant l'heure qui finit à h
HEURES_DE_L_ANNEE = 8760
# La marque d'une année type réécrite en heure normale. Changer sa version fait réécrire les fichiers du cache.
MARQUE_HEURE_NORMALE = "Rayflect heure normale v1"
REMARQUE_HEURE_NORMALE = ("année type de PVGIS réécrite en heure normale du lieu, le rayonnement au milieu de chaque "
                          "heure, comme EnergyPlus la lit [D : rayflect.io.meteo]")
_DECALAGE_PVGIS = re.compile(r"Irradiance Time Offset \(h\)\s*:\s*(-?\d+(?:\.\d+)?)")
DECALAGES_ESSAYES = range(-3, 4)            # [H] les rangs entiers k cherchés : PVGIS rend de -1 à 2 en Europe


@dataclass
class Controle:
    defauts: List[str] = field(default_factory=list)        # ce qui fausse le calcul
    remarques: List[str] = field(default_factory=list)      # ce qu'il faut savoir pour lire le résultat

    @property
    def bon(self) -> bool:
        return not self.defauts


def telecharger_pvgis(latitude: float, longitude: float, dossier, delai_s: float = 120.0) -> Path:
    """L'année type de PVGIS pour ce point, au format EPW. Gardée dans `dossier` pour ne pas la redemander."""
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"pvgis_{latitude:.3f}_{longitude:.3f}.epw"
    if not chemin.exists():
        url = f"https://re.jrc.ec.europa.eu/api/v5_2/tmy?lat={latitude:.4f}&lon={longitude:.4f}&outputformat=epw"
        with urllib.request.urlopen(url, timeout=delai_s) as reponse:
            chemin.write_bytes(reponse.read())
    return chemin


def fuseau(lignes_d_en_tete: Sequence[str]) -> float:
    """Le fuseau du fichier, en heures (champ 9 de la ligne LOCATION) : ses heures sont en heure normale locale."""
    return float(lignes_d_en_tete[0].split(",")[8])


def decalage_du_rayonnement(lignes_d_en_tete: Sequence[str]) -> Optional[float]:
    """L'« Irradiance Time Offset (h) » qu'un fichier de PVGIS écrit dans son en-tête, ou None : ce n'est pas un
    fichier brut de PVGIS, ou il est déjà réécrit."""
    en_tete = "\n".join(lignes_d_en_tete)
    if MARQUE_HEURE_NORMALE in en_tete:
        return None
    trouve = _DECALAGE_PVGIS.search(en_tete)
    return float(trouve.group(1)) if trouve else None


def sinus_de_la_hauteur(latitude: float, longitude: float, jour: int, heure_utc: float) -> float:
    """Le sinus de la hauteur du soleil, 0 sous l'horizon, le jour `jour` (1 à 365) à l'heure universelle donnée.

    [S] Formules de Spencer (1971) pour la déclinaison et l'équation du temps, à 0,1° près environ : assez pour dire à
    quelle heure tombe le soleil d'un fichier, pas pour un calcul d'ombre."""
    g = 2.0 * math.pi / 365.0 * (jour - 1 + (heure_utc - 12.0) / 24.0)
    declinaison = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
                   + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    equation_min = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                             - 0.040849 * math.sin(2 * g))
    angle = math.radians(15.0 * (heure_utc + longitude / 15.0 + equation_min / 60.0 - 12.0))
    phi = math.radians(latitude)
    return max(0.0, math.sin(phi) * math.sin(declinaison) + math.cos(phi) * math.cos(declinaison) * math.cos(angle))


def correlation(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Le coefficient de corrélation de Pearson de 2 séries de même longueur."""
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    produit = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    carres = math.sqrt(sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys))
    return produit / carres if carres > 0 else 0.0


def rang_pvgis(latitude: float, longitude: float, rayonnement: Sequence[float], decalage_h: float) -> int:
    """Le décalage entier k d'une année type de PVGIS : la ligne h (de 1 à 8 760) y vient de l'heure ronde h - 1 - k de
    sa série en temps universel, et son rayonnement est relevé à h - k + `decalage_h`, en temps universel.

    k est celui qui colle le mieux le rayonnement global à la hauteur du soleil [D] (mesuré : 0 à Bordeaux et à
    Würzburg, -1 à Lisbonne, 2 à Athènes)."""
    def accord(k: int) -> float:
        hauteurs = [sinus_de_la_hauteur(latitude, longitude, i // 24 + 1, i % 24 + 1 - k + decalage_h)
                    for i in range(len(rayonnement))]
        return correlation(hauteurs, rayonnement)
    return max(DECALAGES_ESSAYES, key=accord)


def _au_rang(serie: Sequence[float], x: float) -> float:
    """La valeur de la série au rang `x`, interpolée entre les 2 rangs voisins ; la série est un cycle."""
    bas = math.floor(x)
    part = x - bas
    n = len(serie)
    return (1.0 - part) * serie[bas % n] + part * serie[(bas + 1) % n]


def _marque(chemin: Path) -> bool:
    lignes = chemin.read_text(encoding="utf-8", errors="replace").splitlines()[:LIGNES_D_EN_TETE]
    return MARQUE_HEURE_NORMALE in "\n".join(lignes)


def en_heure_normale(chemin, sortie=None) -> Path:
    """L'année type de PVGIS réécrite comme EnergyPlus la lit : en heure normale du fuseau de sa ligne LOCATION.

    Rend le fichier tel quel s'il n'est pas un fichier brut de PVGIS (sans « Irradiance Time Offset » dans son
    en-tête) ou s'il porte déjà la marque. Voir l'en-tête du module pour la mesure qui fonde la réécriture.
      - les grandeurs à l'instant (température, rosée, humidité, pression, ciel, vent, nuages...) : la ligne h prend
        l'instant h de l'heure normale, celui de la ligne h - fuseau + 1 + k du fichier brut, un décalage entier ;
      - le rayonnement global, direct et diffus : la ligne h prend sa valeur au milieu de l'heure, h - 0,5, interpolée
        entre les 2 relevés qui l'entourent. Un relevé à l'instant vaut la moyenne de l'heure qu'il centre, au
        premier ordre de la courbure du soleil [H] ; sans interpolation, l'écart resterait d'un tiers d'heure ;
      - l'année, le mois, le jour et l'heure de chaque ligne ne bougent pas, la ligne LOCATION non plus.
    Un fuseau qui n'est pas un nombre entier d'heures est arrondi pour les grandeurs à l'instant [H].
    Le fichier rendu est gardé à côté du brut ; il est réécrit s'il ne porte pas la marque de la version en cours.
    """
    chemin = Path(chemin)
    lignes = chemin.read_text(encoding="utf-8", errors="replace").splitlines()
    en_tete = lignes[:LIGNES_D_EN_TETE]
    decalage_h = decalage_du_rayonnement(en_tete)
    donnees = [ligne.split(",") for ligne in lignes[LIGNES_D_EN_TETE:] if ligne.strip()]
    if decalage_h is None or len(donnees) != HEURES_DE_L_ANNEE:
        return chemin                   # pas un fichier brut de PVGIS, ou le contrôle dira ce qui manque
    sortie = Path(sortie) if sortie else chemin.with_name(chemin.stem + "_heure_normale.epw")
    if sortie.exists() and _marque(sortie):
        return sortie
    position = en_tete[0].split(",")
    latitude, longitude, zone = float(position[6]), float(position[7]), fuseau(en_tete)
    k = rang_pvgis(latitude, longitude, [float(d[COLONNES_DU_RAYONNEMENT[0]]) for d in donnees], decalage_h)
    a_l_instant = round(1 + k - zone)
    au_milieu = -0.5 - zone + k - decalage_h
    series = {c: [float(d[c]) for d in donnees] for c in COLONNES_DU_RAYONNEMENT}
    reecrit = []
    for i, ligne in enumerate(donnees):
        nouvelle = list(donnees[(i + a_l_instant) % HEURES_DE_L_ANNEE])
        nouvelle[:5] = ligne[:5]        # année, mois, jour, heure, minute : ceux de la ligne
        for c in COLONNES_DU_RAYONNEMENT:
            nouvelle[c] = f"{max(0.0, _au_rang(series[c], i + au_milieu)):.2f}"
        reecrit.append(nouvelle)
    en_tete = list(en_tete)
    en_tete[6] = (f"{en_tete[6]} ; {MARQUE_HEURE_NORMALE} : instants decales de {a_l_instant:+d} lignes, rayonnement "
                  f"au milieu de l'heure ({au_milieu:+.3f} lignes), fuseau {zone:g}, rang PVGIS k = {k:d}")
    provisoire = sortie.with_name(f"{sortie.stem}.{os.getpid()}.tmp")
    provisoire.write_text("\n".join(en_tete + [",".join(d) for d in reecrit]) + "\n", encoding="utf-8")
    os.replace(provisoire, sortie)      # plusieurs études peuvent préparer le même lieu en même temps
    return sortie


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
    """La température de rosée, par la formule de Magnus."""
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


def preparer(latitude: float, longitude: float, dossier) -> tuple:
    """(fichier météo prêt pour le calcul, contrôle). L'année type de PVGIS est réécrite en heure normale
    (`en_heure_normale`) ; son ciel est réparé s'il est faux. Le contrôle dit l'un et l'autre."""
    brut = telecharger_pvgis(latitude, longitude, dossier)
    chemin = en_heure_normale(brut)
    controle = controler(chemin)
    if any("rayonnement du ciel" in d for d in controle.defauts):
        chemin = reparer_le_ciel(chemin)
        controle = controler(chemin)
        controle.remarques.insert(0, "le rayonnement du ciel du fichier d'origine était faux : il a été recalculé "
                                     "depuis l'humidité et la clarté du jour")
    if chemin != brut and controle.bon:
        controle.remarques.append(REMARQUE_HEURE_NORMALE)
    return chemin, controle
