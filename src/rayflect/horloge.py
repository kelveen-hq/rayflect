"""L'heure des horaires humains : l'heure légale du lieu et ses jours fériés, comme EnergyPlus les joue.

LA MÉTÉO ET LE SOLEIL RESTENT EN HEURE NORMALE, celle du fuseau de la ligne LOCATION du fichier météo
(voir rayflect.io.meteo). Seuls les horaires des occupants passent à l'heure légale : un bureau ouvert de 8 h à 18 h
l'est à 8 h légales, soit 7 h en heure normale, de fin mars à fin octobre.

CE QU'ENERGYPLUS DÉCALE, mesuré le 29/11/2026 sur EnergyPlus 25.2 (un modèle de l'étude du guide, 1 horaire de
chaque sorte, `RunPeriodControl:DaylightSavingTime` du dernier dimanche de mars au dernier dimanche d'octobre) :
  - TOUS LES HORAIRES, d'un bloc : Schedule:Year (les plannings de Honeybee), Schedule:Compact, et Schedule:File
    (les ScheduleFixedInterval de Honeybee en sont), jours entiers : à l'heure normale k d'un jour d'été, EnergyPlus
    lit la valeur de l'heure k + 1, celle du lendemain à 0 h pour la dernière heure du jour ;
  - NI LA MÉTÉO, NI LE SOLEIL, NI L'HEURE DES SORTIES : les séries de eplusout.sql restent rangées en heure normale,
    8 760 heures, avec un drapeau « Dst » à 1 les jours d'été.
UN Schedule:File PEUT ÉCHAPPER AU DÉCALAGE : son dernier champ, « Adjust Schedule for Daylight Savings », vaut Yes par
défaut ; à No, EnergyPlus lit la ligne k à l'heure normale k, même un jour d'été. Mesuré le 07/12/2026 sur EnergyPlus
25.2 (Denver, la série 0, 1, 2, ... 8 759 lue heure par heure dans les sorties) :
  - champ à No, série écrite telle quelle : 0 heure lue de travers ;
  - champ par défaut, série passée par `pour_energyplus` : 1 heure lue de travers (le jour du retour à l'heure normale) ;
  - champ à No ET série passée par `pour_energyplus` : 5 711 heures lues de travers, celles de l'heure précédente. C'est
    le défaut qu'avaient la convection du vent et les apports horaires jusqu'ici : à ne pas refaire.
D'où le moyen : l'objet natif d'EnergyPlus, posé par `regler`, décale les horaires humains ; les fichiers horaires qui
suivent la météo (la convection du vent, la température des modules d'un mur végétal, un apport horaire donné) sont
écrits TELS QUELS, avec « No » à ce champ, et nommés sans leur chemin ; seule la part des BSO que les occupants baissent
au soleil, écrite par Honeybee (qui ne pose pas ce champ), passe par `pour_energyplus`, qui compense le décalage
(1 heure par an reste de travers) ; et ce qui relit les sorties (heures occupées, nuit du logement) les relit par
`occupees` et `heures_legales`, qui suivent la même règle qu'EnergyPlus.

CE QUI SUIT QUELLE HEURE :
  - à l'heure légale, décalés par EnergyPlus : la présence, les apports intérieurs, l'air neuf programmé (avance et
    maintien compris), la consigne réduite de chauffage et celle de froid hors occupation (rayflect.hypotheses,
    `froid_reduit_c`), les ouvrants aux heures d'occupation ou à heures fixes (rayflect.aeration), la ventilation de
    nuit à heures fixes (rayflect.ventilation) : ce sont des horaires d'occupants ou d'exploitation, réglés sur la
    montre ;
  - à l'heure légale, rangés par Rayflect : les BSO manœuvrés par les occupants (rayflect.bso_occupants) ; les
    occupants y décident à leur heure, devant le soleil et la chaleur de l'heure normale ;
  - à l'heure normale, écrits tels quels avec « No » à « Adjust Schedule for Daylight Savings » : la convection du vent
    (rayflect.exterieur), la température des modules d'un mur végétal (rayflect.vegetation, rayflect.evaporation), un
    apport horaire donné (rayflect.apports) : sa colonne est lue comme les heures de la météo [H : celles d'un autre
    calcul sur la même météo, le cas prévu] ;
  - hors de ce module : la charge des sondes géothermiques (rayflect.sondes) part d'un calcul séparé, sans heure
    d'été, sur les sorties en heure normale ; les plannings par dates seules (saisons des lames, du feuillage, du
    mur Trombe, été fermé) ne connaissent pas l'heure ;
  - en relisant les sorties : les heures occupées (confort, lumière, heures au-dessus de 26 °C) par `occupees`, la
    nuit du logement (rayflect.confort) par `heures_legales`. Le bilan de chaleur (rayflect.bilan) et les propositions
    (rayflect.propositions) font des sommes sur l'année, sans heure.

LES JOURS D'ÉTÉ sont les jours entiers dont midi est à l'heure d'été dans la base IANA (`zoneinfo`), dans l'année du
calendrier : du 26 mars au 28 octobre 2017 à Paris, du 27 mars au 29 octobre 2022. Le vrai passage se fait à 2 h et à
3 h ; EnergyPlus ne connaît que des jours entiers [D].

LES JOURS FÉRIÉS sont fermés dans les plannings de l'usage qui ne travaille que les jours ouvrés (bureau,
enseignement, local d'activité) : une règle « fermé » par jour, en tête du planning (rayflect.hypotheses). Pas par
`RunPeriodControl:SpecialDays` : ce type de jour vaut pour tous les plannings, et ceux de Honeybee qui suivent les
saisons (feuillage, lames saisonnières) y prendraient leur valeur d'hiver. Les 11 jours du code du travail,
art. L3133-1, viennent de `rayflect.config.calendrier`, pour la France seule. Le logement et la santé avec
hébergement, occupés 7 jours sur 7, ne ferment pas. La RE2020 ne connaît pas les jours fériés : ses scénarios
comptent des semaines (52 par an pour le bureau et le local d'activité) ; les fermer est un choix de Rayflect [H]. Le
commerce, ouvert du lundi au samedi, ne ferme que le 1er mai (code du travail, art. L3133-4), le 1er janvier et le
25 décembre [H] (`config.calendrier.feries_commerce`).

LES VACANCES SCOLAIRES ferment l'usage qui les suit (l'enseignement), aux dates de la zone A, B ou C du lieu
(`config.calendrier`) : la zone se déduit du département par son académie, ou se donne par `[lieu] zone_scolaire`.
Les dates sont des jours entiers, à l'heure des occupants, posés par une règle « fermé » par période dans les
plannings (rayflect.hypotheses), et relus par `occupees`. Ce qu'y deviennent le chauffage et le froid : voir
rayflect.hypotheses, VACANCES SCOLAIRES. `[lieu] vacances_scolaires = false` les retire (l'ancien comportement).

L'ANNÉE DU CALENDRIER fait les week-ends, les jours fériés (Pâques en fixe 3) et les jours d'heure d'été. Par défaut
(`annee_par_defaut`) :
  - l'année de la météo quand elle en a une seule : un climat d'année réelle (`[lieu] climat = 2022`), l'été le plus
    chaud, et ce même été décalé vers 2040-2049 (`futur_chaud`), qui garde les jours de l'année réelle dont il vient
    (rayflect.io.climats) ; un fichier `meteo` donné dont toutes les heures portent la même année ET dont l'en-tête
    (ligne DATA PERIODS) commence le 1er janvier par le jour de la semaine de cette année (`annee_d_un_fichier`) ;
  - sinon l'année de convention, 2017, celle de Honeybee, qui commence un dimanche [H] : l'année type mêle 12 mois de
    12 années, aucun calendrier réel ne lui correspond ; un fichier donné dont l'année n'est pas sûre non plus.
`[lieu] annee_du_calendrier` la donne ; `CALENDRIER_DE_LA_METEO = False` revient à « toujours la convention ».

CE QU'ENERGYPLUS FAIT DE L'ANNÉE, mesuré le 29/11/2026 sur EnergyPlus 25.2, une météo ERA5 de 365 jours :
  - le RunPeriod de Honeybee porte toujours l'année 2017 (2016 si bissextile) ; quand l'année est écrite, EnergyPlus
    corrige le jour de départ donné pour celui de l'année (« start weekday (SATURDAY) does not match the start year
    (2017), corrected to SUNDAY ») : changer le jour de départ ne suffit pas, `au_calendrier` récrit l'année ;
  - sur une année bissextile écrite (2024) avec une météo sans 29 février, il joue 8 760 heures, saute le 29 février,
    et compte les jours de la semaine sans trou : le 1er mars 2024 y est un jeudi, au lieu d'un vendredi. Les jours
    de la semaine glissent de 1 jour après le 28 février.
D'où, pour une année bissextile : le calcul garde 365 jours, comme la météo qui retire le 29 février ; EnergyPlus
joue une année ordinaire (`annee_jouee`) dont le 1er mars tombe le jour du 1er mars réel. Du 1er mars au 31 décembre,
ses jours de la semaine sont donc ceux de l'année réelle ; du 1er janvier au 28 février, ils ont 1 jour d'avance, et
les plannings aux jours ouvrés le rattrapent par une règle de ces 2 mois (`jours_ouvres_avant_mars`,
rayflect.hypotheses) : les jours occupés sont ceux de l'année réelle toute l'année, le 29 février en moins [D].

Ce module ne se sert pas de `config.calendrier.calendrier_horaire` : son heure d'été passe à l'heure exacte, pas à
la journée comme EnergyPlus, et il ramène l'horaire à une série en temps universel. Il en reprend les jours fériés.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from rayflect.config import calendrier

HEURES = ("legale", "normale")
HEURE_PAR_DEFAUT = "legale"                 # « normale » : l'ancien comportement, sans heure d'été
FERIES_PAR_DEFAUT = True                    # False : l'ancien comportement, sans jour férié
ANNEE_DE_CONVENTION = 2017                  # [H] l'année de calcul de Honeybee (RunPeriod), qui commence un dimanche
FUSEAU_DE_LA_FRANCE = calendrier.FUSEAU_DEFAUT
HEURES_DE_L_ANNEE = 8760
# [H] Le calendrier d'une étude sous une météo d'une seule année : celui de cette année. False : toujours l'année de
# convention, l'ancien comportement.
CALENDRIER_DE_LA_METEO = True
ANNEES_DU_CALENDRIER = (1940, 2100)         # [H] de la première année d'ERA5 à la fin du siècle
_JOURS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_JOURS_FR = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
SOURCE_FERIES = "code du travail, art. L3133-1 [S]"


@dataclass(frozen=True)
class Horloge:
    """L'heure et le calendrier des horaires humains d'une étude. Par défaut : l'ancien comportement."""
    heure: str = "normale"
    fuseau: Optional[str] = None                        # le fuseau IANA, s'il est connu
    ete: Optional[Tuple[date, date]] = None             # le premier et le dernier jour entier à l'heure d'été
    feries: Tuple[date, ...] = ()                       # les jours fériés fermés, de l'année du calendrier
    dits: Tuple[str, ...] = field(default=(), compare=False)    # ce que le compte rendu en dit
    annee: int = ANNEE_DE_CONVENTION                    # l'année du calendrier
    # Les vacances scolaires de la zone du lieu, dans l'année du calendrier : (premier jour, dernier jour) par période,
    # pour un usage qui les suit (l'enseignement). Vide : aucune.
    vacances: Tuple[Tuple[date, date], ...] = ()
    zone_scolaire: Optional[str] = None

    def _jour(self, k: int) -> date:
        """Le jour réel de l'heure k : 365 jours, le 29 février d'une année bissextile retiré comme de la météo."""
        jour = k // 24
        if calendar.isleap(self.annee) and jour >= 59:
            jour += 1
        return date(self.annee, 1, 1) + timedelta(days=jour)

    def en_ete(self, k: int) -> bool:
        """L'heure k (de 0 à 8 759, en heure normale) tombe-t-elle un jour d'été ?"""
        return self.ete is not None and self.ete[0] <= self._jour(k) <= self.ete[1]

    def legale(self, k: int) -> Tuple[date, int]:
        """La date et l'heure (de 0 à 23, au début de l'heure) qu'EnergyPlus prête aux horaires à l'heure normale k."""
        k = k + (1 if self.en_ete(k) else 0)
        return self._jour(k), k % 24

    def heures_legales(self) -> List[int]:
        return [self.legale(k)[1] for k in range(HEURES_DE_L_ANNEE)]

    def pour_energyplus(self, valeurs: Sequence[float]) -> List[float]:
        """Une série horaire en heure normale, écrite pour qu'EnergyPlus la lise à l'heure normale malgré l'heure d'été.

        Pour un Schedule:File dont le champ « Adjust Schedule for Daylight Savings » est à son défaut (Yes), comme ceux
        de Honeybee. Avec « No » à ce champ, ne pas l'appeler : EnergyPlus ne décale pas, la compensation décalerait.

        Un jour d'été, EnergyPlus lit la ligne k + 1 à l'heure k : la ligne k + 1 reçoit donc la valeur k. Le jour du
        retour à l'heure normale, la ligne lue 2 fois garde la sienne : 1 heure par an est décalée [D]."""
        rendu = list(valeurs)
        if self.ete is None:
            return rendu
        for k in range(len(valeurs) - 1):
            if self.en_ete(k) and self.en_ete(k + 1):
                rendu[k + 1] = valeurs[k]
        return rendu

    def regler(self, parametres) -> None:
        """Pose l'heure d'été et le jour de départ sur les réglages du calcul (SimulationParameter de Honeybee).

        L'année, Honeybee l'écrit toujours 2017 : `au_calendrier` la récrit dans le texte du fichier."""
        if self.annee != ANNEE_DE_CONVENTION:
            parametres.run_period.start_day_of_week = _JOURS[date(annee_jouee(self.annee), 1, 1).weekday()]
        if self.ete is None:
            return
        from honeybee_energy.simulation.daylightsaving import DaylightSavingTime
        from ladybug.dt import Date

        parametres.run_period.daylight_saving_time = DaylightSavingTime(
            Date(self.ete[0].month, self.ete[0].day), Date(self.ete[1].month, self.ete[1].day))

    def feries_du_planning(self) -> Tuple[Tuple[int, int], ...]:
        """Les jours fériés, en (mois, jour), pour les plannings de rayflect.hypotheses."""
        return tuple((j.month, j.day) for j in self.feries)

    def vacances_du_planning(self) -> Tuple[Tuple[Tuple[int, int], Tuple[int, int]], ...]:
        """Les vacances, en ((mois, jour), (mois, jour)), pour les plannings de rayflect.hypotheses. Le 29 février, que
        le calcul retire comme la météo, est ramené au 28 février ou au 1er mars."""
        rendu = []
        for debut, fin in self.vacances:
            a = (3, 1) if (debut.month, debut.day) == (2, 29) else (debut.month, debut.day)
            b = (2, 28) if (fin.month, fin.day) == (2, 29) else (fin.month, fin.day)
            if a <= b:
                rendu.append((a, b))
        return tuple(rendu)

    def jours_ouvres_avant_mars(self) -> Tuple[int, ...]:
        """Les jours de la semaine d'EnergyPlus (0 = lundi) qui sont des jours ouvrés réels du 1er janvier au
        28 février, quand ils diffèrent de lundi à vendredi : une année bissextile, où EnergyPlus a 1 jour d'avance
        sur ces 2 mois (voir l'en-tête). Vide sinon."""
        if not calendar.isleap(self.annee):
            return ()
        return tuple((j + 1) % 7 for j in range(5))

    def au_calendrier(self, texte: str) -> str:
        """Le texte des réglages (SimulationParameter.to_idf), son RunPeriod à l'année jouée et à son jour de départ.

        À l'année de convention, le texte ne change pas."""
        if self.annee == ANNEE_DE_CONVENTION:
            return texte
        jouee = annee_jouee(self.annee)
        objet = re.search(r"^RunPeriod,", texte, flags=re.M)
        if objet is None:
            raise ValueError("réglages du calcul : pas de RunPeriod où poser l'année du calendrier")
        debut = objet.start()
        fin = texte.find(";", debut)
        bloc = texte[debut:fin + 1]
        nouveau, annees = re.subn(r"^(\s*)\d{4}(,\s*!- (?:start|end) year)$",
                                  lambda m: f"{m.group(1)}{jouee}{m.group(2)}", bloc, flags=re.M)
        nouveau, jours = re.subn(r"^(\s*)[A-Za-z]+(,\s*!- start day of week)$",
                                 lambda m: f"{m.group(1)}{_JOURS[date(jouee, 1, 1).weekday()]}{m.group(2)}", nouveau,
                                 flags=re.M)
        if annees != 2 or jours != 1:
            raise ValueError("réglages du calcul : l'année ou le jour de départ du RunPeriod n'a pas été trouvé")
        return texte[:debut] + nouveau + texte[fin + 1:]


def occupees(usage, horloge: Optional[Horloge] = None) -> List[bool]:
    """Les 8 760 heures (en heure normale, l'ordre des sorties d'EnergyPlus), vraies quand le planning de présence
    de l'usage vaut 1 : la même règle que le calcul (heure d'été, jours fériés, été fermé, vacances posées sur l'usage,
    week-end ; le samedi ouvert d'un commerce)."""
    horloge = horloge or Horloge()
    feries = set(horloge.feries) if usage.jours_ouvres_seuls else set()
    vacances = getattr(usage, "vacances", ())
    ouvres_par_semaine = 6 if getattr(usage, "samedi_ouvre", False) else 5
    masque = []
    for k in range(HEURES_DE_L_ANNEE):
        jour, heure = horloge.legale(k)
        ouvre = (not usage.jours_ouvres_seuls) or jour.weekday() < ouvres_par_semaine
        if usage.ferme_l_ete and date(jour.year, 7, 7) <= jour <= date(jour.year, 8, 31):
            ouvre = False
        if jour in feries:
            ouvre = False
        if vacances and any(a <= (jour.month, jour.day) <= b for a, b in vacances):
            ouvre = False
        masque.append(ouvre and usage.heures[0] <= heure < usage.heures[1])
    return masque


def jour_de_la_plage(jour: date, heure: int, heures: Tuple[int, int]) -> Optional[date]:
    """Le jour où commence la plage [début, fin[ qui contient cette heure des occupants, ou None hors de la plage.

    Une plage qui passe minuit ([22, 6]) forme une seule nuit, comptée au soir où elle commence ; [0, 24] est la
    journée entière. La même règle pour les ouvrants (rayflect.aeration) et les appareils (rayflect.appareils)."""
    debut, fin = heures
    if debut < fin:
        return jour if debut <= heure < fin else None
    if heure >= debut:
        return jour
    return date.fromordinal(jour.toordinal() - 1) if heure < fin else None


def planning_des_occupants(valeurs: Sequence[float], dossier, nom: str, limites: str, entete: str,
                           horloge: Optional[Horloge] = None, fichier: Optional[str] = None,
                           bornes: Tuple[float, float] = (0, 1)) -> str:
    """Écrit un planning des occupants de 8 760 heures dans `dossier` et rend son texte d'EnergyPlus (ses limites de 0 à
    1 et son Schedule:File). La seule façon de le faire, pour les ouvrants assidus et les appareils.

    `valeurs` : rangées à l'heure normale, les heures lues à l'horloge des occupants. Elles sont écrites pour
    qu'EnergyPlus ne les décale pas une seconde fois à l'heure d'été (`Horloge.pour_energyplus`, comme les BSO des
    occupants) : le dernier champ du Schedule:File (l'heure d'été) garde son défaut, « Yes », le décalage que
    `pour_energyplus` compense. `fichier` : le nom du CSV sans son extension, `nom` par défaut.

    LE FICHIER EST NOMMÉ SANS SON CHEMIN, et pas par un ScheduleFixedInterval de Honeybee, qui écrit le chemin entier :
    mesuré le 07/12/2026 sur EnergyPlus 25.2, lancé avec « -x » comme le fait rayflect.moteur, un Schedule:File au
    chemin entier n'est pas trouvé quand ce chemin porte un accent ; le nom seul est cherché dans le dossier du
    calcul, et trouvé.

    `bornes` : celles de ses limites, de 0 à 1 par défaut (une part) ; un seuil de température s'y écrit aussi."""
    a_ecrire = horloge.pour_energyplus(valeurs) if horloge is not None else list(valeurs)
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"{fichier or nom}.csv"
    chemin.write_text(f"{entete}\n" + "".join(f"{v:g}\n" for v in a_ecrire), encoding="utf-8")
    return (f"\nScheduleTypeLimits,\n  {limites}, {bornes[0]:g}, {bornes[1]:g}, Continuous;\n"
            f"\nSchedule:File,\n  {nom}, {limites}, {chemin.name}, 1, 1, {len(a_ecrire)}, Comma, No, 60;\n")


def annee_jouee(annee: int) -> int:
    """L'année qu'EnergyPlus joue pour le calendrier de `annee` : elle-même si elle est ordinaire ; pour une année
    bissextile, la dernière année ordinaire d'avant dont le 1er mars tombe le même jour de la semaine (voir l'en-tête)."""
    if not calendar.isleap(annee):
        return annee
    mars = date(annee, 3, 1).weekday()
    autre = annee - 1
    while calendar.isleap(autre) or date(autre, 3, 1).weekday() != mars:
        autre -= 1
    return autre


def annee_par_defaut(annee_donnee: Optional[int], annee_de_la_meteo: Optional[int],
                     dit_de_la_meteo: str) -> Tuple[int, str]:
    """L'année du calendrier d'une étude et son origine, dite avec sa source.

    `annee_donnee` : [lieu] annee_du_calendrier ; `annee_de_la_meteo` : l'année de la météo quand elle en a une seule,
    sinon None ; `dit_de_la_meteo` dit d'où elle vient, ou pourquoi il n'y en a pas."""
    if annee_donnee is not None:
        return int(annee_donnee), "donnée dans l'étude, [lieu] annee_du_calendrier [D]"
    if not CALENDRIER_DE_LA_METEO:
        return ANNEE_DE_CONVENTION, "la convention de Honeybee, toujours prise (rayflect.horloge.CALENDRIER_DE_LA_METEO) [H]"
    if annee_de_la_meteo is not None:
        return int(annee_de_la_meteo), f"l'année de la météo, {dit_de_la_meteo} [D]"
    return ANNEE_DE_CONVENTION, f"la convention de Honeybee : {dit_de_la_meteo} [H]"


def annee_d_un_fichier(chemin) -> Tuple[Optional[int], str]:
    """L'année d'un fichier météo donné, si elle est sûre, et ce qui en décide.

    Sûre : toutes les heures portent la même année, et l'en-tête (DATA PERIODS) fait commencer le 1er janvier le jour
    de la semaine de cette année. Une année type mêle les années ; un fichier fabriqué porte souvent une année sans
    rapport avec son en-tête : dans le doute, None."""
    from rayflect.io import meteo

    lignes = Path(chemin).read_text(encoding="utf-8", errors="replace").splitlines()
    periodes = next((ligne for ligne in lignes[:meteo.LIGNES_D_EN_TETE] if ligne.startswith("DATA PERIODS")), "")
    annees = {ligne.split(",", 1)[0].strip() for ligne in lignes[meteo.LIGNES_D_EN_TETE:] if ligne.strip()}
    nom = Path(chemin).name
    if len(annees) != 1 or not next(iter(annees)).isdigit():
        return None, f"le fichier {nom} mêle {len(annees)} années, aucun calendrier réel ne lui correspond"
    annee = int(next(iter(annees)))
    if not ANNEES_DU_CALENDRIER[0] <= annee <= ANNEES_DU_CALENDRIER[1]:
        return None, (f"le fichier {nom} porte l'année {annee}, hors de {ANNEES_DU_CALENDRIER[0]} à "
                      f"{ANNEES_DU_CALENDRIER[1]}")
    champs = [c.strip() for c in periodes.split(",")]
    jour = champs[4] if len(champs) > 5 else ""
    if jour != _JOURS[date(annee, 1, 1).weekday()]:
        return None, (f"le fichier {nom} porte l'année {annee}, mais son en-tête fait commencer l'année un "
                      f"« {jour or 'jour non dit'} » : l'année n'est pas sûre, à donner par [lieu] annee_du_calendrier")
    return annee, f"le fichier {nom}, dont toutes les heures et l'en-tête sont de {annee}"


def jours_d_ete(fuseau: str, annee: int = ANNEE_DE_CONVENTION) -> Optional[Tuple[date, date]]:
    """Le premier et le dernier jour de l'année dont midi est à l'heure d'été, ou None si le fuseau n'en a pas."""
    from zoneinfo import ZoneInfo

    zone = ZoneInfo(fuseau)
    normale = datetime(annee, 1, 15, 12, tzinfo=zone).utcoffset()
    jours = (date(annee, 1, 1) + timedelta(days=j) for j in range(366 if calendar.isleap(annee) else 365))
    ete = [j for j in jours if datetime(j.year, j.month, j.day, 12, tzinfo=zone).utcoffset() != normale]
    return (ete[0], ete[-1]) if ete else None


def decalage_normal_h(fuseau: str, annee: int = ANNEE_DE_CONVENTION) -> float:
    """Le décalage de l'heure normale du fuseau sur le temps universel, en heures (celui du 15 janvier)."""
    from zoneinfo import ZoneInfo

    return datetime(annee, 1, 15, 12, tzinfo=ZoneInfo(fuseau)).utcoffset().total_seconds() / 3600.0


def de_l_etude(heure: str, feries: bool, fuseau_donne: Optional[str], departement: Optional[str],
               fuseau_de_la_meteo: float, usage, annee: int = ANNEE_DE_CONVENTION,
               origine_de_l_annee: str = "la convention de Honeybee [H]", vacances_scolaires: bool = True,
               zone_scolaire: Optional[str] = None) -> Horloge:
    """L'horloge d'une étude : son réglage, le lieu (le département que l'IGN a trouvé, en France), la météo, et
    l'année du calendrier (`annee_par_defaut`). Pour un usage qui suit les vacances scolaires : celles de la zone
    donnée (`zone_scolaire`), sinon de celle du département ; `vacances_scolaires = False` : aucune (l'ancien
    comportement)."""
    if zone_scolaire is not None and zone_scolaire not in calendrier.ZONES_SCOLAIRES:
        raise ValueError(f"zone scolaire : « {zone_scolaire} » n'est pas dans {', '.join(calendrier.ZONES_SCOLAIRES)}")
    if heure not in HEURES:
        raise ValueError(f"heure des horaires : « {heure} » n'est pas dans {', '.join(HEURES)}")
    if not annee_valide(annee):
        raise ValueError(f"année du calendrier : « {annee} » n'est pas une année de {ANNEES_DU_CALENDRIER[0]} à "
                         f"{ANNEES_DU_CALENDRIER[1]}")
    en_france = bool(departement)
    outre_mer = en_france and str(departement).startswith("97")
    dits: List[str] = []
    fuseau = fuseau_donne
    if fuseau_donne:
        origine = "donné dans l'étude"
    elif en_france and not outre_mer:
        fuseau, origine = FUSEAU_DE_LA_FRANCE, f"France métropolitaine, d'après le département {departement} (IGN) [D]"
    else:
        origine = ("outre-mer : fuseau non déduit [H]" if outre_mer
                   else "hors de France, ou commune non trouvée : fuseau non déduit, à donner par [lieu] fuseau")
    ete = None
    if heure == "normale":
        dits.append("horaires des occupants : à l'heure normale de la météo, toute l'année, sans heure d'été "
                    "(réglage de l'étude, [lieu] heure_des_horaires = \"normale\")")
    elif fuseau is None:
        dits.append(f"horaires des occupants : à l'heure normale de la météo, sans heure d'été ; {origine}")
    else:
        try:
            normal = decalage_normal_h(fuseau, annee)
        except (KeyError, ValueError, OSError) as erreur:
            raise ValueError(f"fuseau inconnu de la base IANA : « {fuseau} » ({erreur})") from erreur
        if abs(normal - fuseau_de_la_meteo) > 1e-6:
            dits.append(f"horaires des occupants : à l'heure normale de la météo, sans heure d'été ; le fuseau "
                        f"{fuseau} ({origine}) est à {normal:+g} h en hiver, la météo à {fuseau_de_la_meteo:+g} h : "
                        f"la déduction est douteuse [H]")
        else:
            ete = jours_d_ete(fuseau, annee)
            if ete is None:
                dits.append(f"horaires des occupants : heure légale du fuseau {fuseau} ({origine}), qui n'a pas "
                            f"d'heure d'été")
            else:
                dits.append(f"horaires des occupants : heure légale du fuseau {fuseau} ({origine}) ; heure d'été du "
                            f"{_date(ete[0])} au {_date(ete[1])} {annee}, en jours entiers comme EnergyPlus "
                            f"la compte [D : base IANA] ; la météo et le soleil restent à l'heure normale")
    jours: Tuple[date, ...] = ()
    if not feries:
        dits.append("jours fériés : non fermés (réglage de l'étude, [lieu] jours_feries = false)")
    elif not en_france:
        dits.append("jours fériés : aucun, ceux du lieu ne sont connus que pour la France")
    elif not usage.jours_ouvres_seuls:
        dits.append(f"jours fériés : sans effet, l'usage {usage.nom} est occupé tous les jours")
    elif getattr(usage, "samedi_ouvre", False):
        jours = tuple(sorted(calendrier.feries_commerce(annee)))
        dits.append(f"jours fériés fermés : {', '.join(_date(j) for j in jours)} {annee} ; le 1er mai, seul jour férié "
                    f"chômé d'office (code du travail, art. L3133-4 [S]), et le 1er janvier et le 25 décembre [H : un "
                    f"commerce ouvre d'ordinaire les autres jours fériés]")
    else:
        jours = tuple(sorted(calendrier.jours_feries(annee)))
        dits.append(f"jours fériés fermés : les {len(jours)} du {SOURCE_FERIES}, en {annee} : "
                    + ", ".join(_date(j) for j in jours)
                    + (" ; ceux propres à l'outre-mer ne sont pas comptés [H]" if outre_mer else ""))
    vacances, zone, dit = _vacances_de_l_etude(usage, vacances_scolaires, zone_scolaire, departement, annee)
    if dit:
        dits.append(dit)
    dits.append(dire_l_annee(annee, origine_de_l_annee))
    return Horloge(heure, fuseau, ete, jours, tuple(dits), annee, vacances, zone)


ANCIEN_ETE_FERME = "fermé du 7 juillet au 31 août seulement [H], comme avant"


def _vacances_de_l_etude(usage, vacances_scolaires: bool, zone_donnee: Optional[str], departement: Optional[str],
                         annee: int) -> Tuple[Tuple[Tuple[date, date], ...], Optional[str], str]:
    """(les vacances de l'année, la zone, ce qu'en dit le compte rendu) pour un usage qui les suit."""
    if not getattr(usage, "suit_les_vacances_scolaires", False):
        return (), None, ""
    if not vacances_scolaires:
        return (), None, (f"vacances scolaires : non posées (réglage de l'étude, [lieu] vacances_scolaires = false) ; "
                          f"{ANCIEN_ETE_FERME}")
    if zone_donnee is not None:
        zone, origine = zone_donnee, "donnée dans l'étude, [lieu] zone_scolaire"
    else:
        trouvee = calendrier.zone_scolaire(departement)
        if trouvee is None:
            pourquoi = (f"le département {departement} (Corse ou outre-mer) a son propre calendrier, non couvert"
                        if departement else "le lieu n'a pas de département connu")
            return (), None, (f"vacances scolaires : la zone ne se déduit pas ({pourquoi}) ; à donner par [lieu] "
                              f"zone_scolaire = \"A\", \"B\" ou \"C\" ; en attendant, {ANCIEN_ETE_FERME}")
        zone, academie = trouvee
        origine = f"académie de {academie}, d'après le département {departement} [D]"
    jours, table = calendrier.jours_de_vacances(zone, annee)
    texte = (f"vacances scolaires de la zone {zone} ({origine}), fermées en {annee} : "
             + ", ".join(f"du {_date(a)} au {_date(b)}" for a, b in jours)
             + f" ; {calendrier.SOURCES_VACANCES_PAR_ZONE[zone]}"
             + ("" if table else f" ; RÈGLE TYPE pour une partie de {annee} [H : hors des années publiées]"))
    return jours, zone, texte


def annee_valide(annee) -> bool:
    return (not isinstance(annee, bool) and isinstance(annee, int)
            and ANNEES_DU_CALENDRIER[0] <= annee <= ANNEES_DU_CALENDRIER[1])


def dire_l_annee(annee: int, origine: str) -> str:
    """Ce que le compte rendu dit de l'année du calendrier."""
    texte = (f"année du calendrier : {annee}, qui commence un {_JOURS_FR[date(annee, 1, 1).weekday()]} ; {origine} ; "
             f"les week-ends, les jours fériés et les jours d'heure d'été sont ceux de {annee}")
    if calendar.isleap(annee):
        texte += (f" ; année bissextile : le 29 février est retiré comme de la météo, 365 jours, et les jours de la "
                  f"semaine restent ceux de {annee} (EnergyPlus joue {annee_jouee(annee)}, dont le 1er mars tombe le "
                  f"même jour, et les plannings rattrapent janvier et février) [D]")
    return texte


_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
         "décembre")


def _date(j: date) -> str:
    return f"{'1er' if j.day == 1 else j.day} {_MOIS[j.month - 1]}"
