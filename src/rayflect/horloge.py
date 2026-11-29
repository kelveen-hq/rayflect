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
D'où le moyen : l'objet natif d'EnergyPlus, posé par `regler`, décale les horaires humains ; les fichiers horaires qui
suivent la météo (la convection du vent, la température des modules d'un mur végétal, un apport horaire donné, la
part des BSO que les occupants baissent au soleil) sont écrits avec `pour_energyplus`, qui compense le décalage ; et
ce qui relit les sorties (heures occupées, nuit du logement) les relit par `occupees` et `heures_legales`, qui suivent
la même règle qu'EnergyPlus.

CE QUI SUIT QUELLE HEURE :
  - à l'heure légale, décalés par EnergyPlus : la présence, les apports intérieurs, l'air neuf programmé (avance et
    maintien compris), la consigne réduite de chauffage (rayflect.hypotheses), les ouvrants aux heures d'occupation
    ou à heures fixes (rayflect.aeration), la ventilation de nuit à heures fixes (rayflect.ventilation) : ce sont des
    horaires d'occupants ou d'exploitation, réglés sur la montre ;
  - à l'heure légale, rangés par Rayflect : les BSO manœuvrés par les occupants (rayflect.bso_occupants) ; les
    occupants y décident à leur heure, devant le soleil et la chaleur de l'heure normale ;
  - à l'heure normale, compensés par `pour_energyplus` : la convection du vent (rayflect.exterieur), la température
    des modules d'un mur végétal (rayflect.vegetation, rayflect.evaporation), un apport horaire donné
    (rayflect.apports) : sa colonne est lue comme les heures de la météo [H : celles d'un autre calcul sur la même
    météo, le cas prévu] ;
  - hors de ce module : la charge des sondes géothermiques (rayflect.sondes) part d'un calcul séparé, sans heure
    d'été, sur les sorties en heure normale ; les plannings par dates seules (saisons des lames, du feuillage, du
    mur Trombe, été fermé) ne connaissent pas l'heure ;
  - en relisant les sorties : les heures occupées (confort, lumière, heures au-dessus de 26 °C) par `occupees`, la
    nuit du logement (rayflect.confort) par `heures_legales`. Le bilan de chaleur (rayflect.bilan) et les propositions
    (rayflect.propositions) font des sommes sur l'année, sans heure.

LES JOURS D'ÉTÉ sont les jours entiers dont midi est à l'heure d'été dans la base IANA (`zoneinfo`) : du 26 mars au
28 octobre 2017 à Paris. Le vrai passage se fait à 2 h et à 3 h ; EnergyPlus ne connaît que des jours entiers [D].

LES JOURS FÉRIÉS sont fermés dans les plannings de l'usage qui ne travaille que les jours ouvrés (bureau,
enseignement) : une règle « fermé » par jour, en tête du planning (rayflect.hypotheses). Pas par
`RunPeriodControl:SpecialDays` : ce type de jour vaut pour tous les plannings, et ceux de Honeybee qui suivent les
saisons (feuillage, lames saisonnières) y prendraient leur valeur d'hiver. Les 11 jours du code du travail,
art. L3133-1, viennent de `rayflect.config.calendrier`, pour la France seule. Le logement ne ferme pas.

L'ANNÉE DE CALCUL est celle de Honeybee, 2017, qui commence un dimanche [H : une convention ; l'année type mêle 12 mois
de 12 années]. Pâques, donc 3 jours fériés, et les jours d'été en dépendent.

Ce module ne se sert pas de `config.calendrier.calendrier_horaire` : son heure d'été passe à l'heure exacte, pas à
la journée comme EnergyPlus, et il ramène l'horaire à une série en temps universel. Il en reprend les jours fériés.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import List, Optional, Sequence, Tuple

from rayflect.config import calendrier

HEURES = ("legale", "normale")
HEURE_PAR_DEFAUT = "legale"                 # « normale » : l'ancien comportement, sans heure d'été
FERIES_PAR_DEFAUT = True                    # False : l'ancien comportement, sans jour férié
ANNEE_DE_CONVENTION = 2017                  # [H] l'année de calcul de Honeybee (RunPeriod), qui commence un dimanche
FUSEAU_DE_LA_FRANCE = calendrier.FUSEAU_DEFAUT
HEURES_DE_L_ANNEE = 8760
SOURCE_FERIES = "code du travail, art. L3133-1 [S]"


@dataclass(frozen=True)
class Horloge:
    """L'heure et le calendrier des horaires humains d'une étude. Par défaut : l'ancien comportement."""
    heure: str = "normale"
    fuseau: Optional[str] = None                        # le fuseau IANA, s'il est connu
    ete: Optional[Tuple[date, date]] = None             # le premier et le dernier jour entier à l'heure d'été
    feries: Tuple[date, ...] = ()                       # les jours fériés fermés, de l'année de convention
    dits: Tuple[str, ...] = field(default=(), compare=False)    # ce que le compte rendu en dit

    def _jour(self, k: int) -> date:
        return date(ANNEE_DE_CONVENTION, 1, 1) + timedelta(days=k // 24)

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
        """Pose l'heure d'été sur les réglages du calcul (SimulationParameter de Honeybee)."""
        if self.ete is None:
            return
        from honeybee_energy.simulation.daylightsaving import DaylightSavingTime
        from ladybug.dt import Date

        parametres.run_period.daylight_saving_time = DaylightSavingTime(
            Date(self.ete[0].month, self.ete[0].day), Date(self.ete[1].month, self.ete[1].day))

    def feries_du_planning(self) -> Tuple[Tuple[int, int], ...]:
        """Les jours fériés, en (mois, jour), pour les plannings de rayflect.hypotheses."""
        return tuple((j.month, j.day) for j in self.feries)


def occupees(usage, horloge: Optional[Horloge] = None) -> List[bool]:
    """Les 8 760 heures (en heure normale, l'ordre des sorties d'EnergyPlus), vraies quand le planning de présence
    de l'usage vaut 1 : la même règle que le calcul (heure d'été, jours fériés, été fermé, week-end)."""
    horloge = horloge or Horloge()
    feries = set(horloge.feries) if usage.jours_ouvres_seuls else set()
    masque = []
    for k in range(HEURES_DE_L_ANNEE):
        jour, heure = horloge.legale(k)
        ouvre = (not usage.jours_ouvres_seuls) or jour.weekday() < 5
        if usage.ferme_l_ete and date(jour.year, 7, 7) <= jour <= date(jour.year, 8, 31):
            ouvre = False
        if jour in feries:
            ouvre = False
        masque.append(ouvre and usage.heures[0] <= heure < usage.heures[1])
    return masque


def jours_d_ete(fuseau: str, annee: int = ANNEE_DE_CONVENTION) -> Optional[Tuple[date, date]]:
    """Le premier et le dernier jour de l'année dont midi est à l'heure d'été, ou None si le fuseau n'en a pas."""
    from zoneinfo import ZoneInfo

    zone = ZoneInfo(fuseau)
    normale = datetime(annee, 1, 15, 12, tzinfo=zone).utcoffset()
    jours = (date(annee, 1, 1) + timedelta(days=j) for j in range(365))
    ete = [j for j in jours if datetime(j.year, j.month, j.day, 12, tzinfo=zone).utcoffset() != normale]
    return (ete[0], ete[-1]) if ete else None


def decalage_normal_h(fuseau: str, annee: int = ANNEE_DE_CONVENTION) -> float:
    """Le décalage de l'heure normale du fuseau sur le temps universel, en heures (celui du 15 janvier)."""
    from zoneinfo import ZoneInfo

    return datetime(annee, 1, 15, 12, tzinfo=ZoneInfo(fuseau)).utcoffset().total_seconds() / 3600.0


def de_l_etude(heure: str, feries: bool, fuseau_donne: Optional[str], departement: Optional[str],
               fuseau_de_la_meteo: float, usage) -> Horloge:
    """L'horloge d'une étude : son réglage, le lieu (le département que l'IGN a trouvé, en France) et la météo."""
    if heure not in HEURES:
        raise ValueError(f"heure des horaires : « {heure} » n'est pas dans {', '.join(HEURES)}")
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
            normal = decalage_normal_h(fuseau)
        except (KeyError, ValueError, OSError) as erreur:
            raise ValueError(f"fuseau inconnu de la base IANA : « {fuseau} » ({erreur})") from erreur
        if abs(normal - fuseau_de_la_meteo) > 1e-6:
            dits.append(f"horaires des occupants : à l'heure normale de la météo, sans heure d'été ; le fuseau "
                        f"{fuseau} ({origine}) est à {normal:+g} h en hiver, la météo à {fuseau_de_la_meteo:+g} h : "
                        f"la déduction est douteuse [H]")
        else:
            ete = jours_d_ete(fuseau)
            if ete is None:
                dits.append(f"horaires des occupants : heure légale du fuseau {fuseau} ({origine}), qui n'a pas "
                            f"d'heure d'été")
            else:
                dits.append(f"horaires des occupants : heure légale du fuseau {fuseau} ({origine}) ; heure d'été du "
                            f"{_date(ete[0])} au {_date(ete[1])} {ANNEE_DE_CONVENTION}, en jours entiers comme EnergyPlus "
                            f"la compte [D : base IANA] ; la météo et le soleil restent à l'heure normale")
    jours: Tuple[date, ...] = ()
    if not feries:
        dits.append("jours fériés : non fermés (réglage de l'étude, [lieu] jours_feries = false)")
    elif not en_france:
        dits.append("jours fériés : aucun, ceux du lieu ne sont connus que pour la France")
    elif not usage.jours_ouvres_seuls:
        dits.append(f"jours fériés : sans effet, l'usage {usage.nom} est occupé tous les jours")
    else:
        jours = tuple(sorted(calendrier.jours_feries(ANNEE_DE_CONVENTION)))
        dits.append(f"jours fériés fermés : les {len(jours)} du {SOURCE_FERIES}, en {ANNEE_DE_CONVENTION} : "
                    + ", ".join(_date(j) for j in jours)
                    + (" ; ceux propres à l'outre-mer ne sont pas comptés [H]" if outre_mer else ""))
    dits.append(f"année de calcul : {ANNEE_DE_CONVENTION}, qui commence un dimanche, la convention de Honeybee [H] ; les "
                f"week-ends, Pâques et les jours d'été en dépendent")
    return Horloge(heure, fuseau, ete, jours, tuple(dits))


_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
         "décembre")


def _date(j: date) -> str:
    return f"{'1er' if j.day == 1 else j.day} {_MOIS[j.month - 1]}"
