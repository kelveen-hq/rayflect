"""Des besoins de chaleur et de froid à ce que le bâtiment consomme, émet et paie.

Le calcul thermique rend des BESOINS : la chaleur à fournir aux pièces, la chaleur à en retirer. Ce module les
convertit en énergie achetée (par le rendement du système), en CO2 (par le facteur d'émission de l'énergie)
et en euros (par son prix).

CE QUI EST COMPTÉ : le chauffage et la climatisation. Pas l'éclairage, ni les ventilateurs, ni l'eau chaude,
ni les équipements : ce n'est pas la facture du bâtiment, c'est la part que les protections solaires
déplacent.

D'OÙ VIENNENT LES PRIX. Un prix donné par l'utilisateur passe avant tout. Sinon, pour l'électricité et le gaz,
le prix moyen du pays est pris à Eurostat : une moyenne nationale par tranche de consommation, publiée par
semestre. Ce n'est pas le contrat du bâtiment. Pour les autres énergies, aucun prix n'est supposé : sans prix
donné, le résultat sort en kWh et en CO2, et dit que les euros manquent.

LE PHOTOVOLTAÏQUE (rayflect.autoconsommation) : l'électricité consommée sur place est un achat évité, compté au prix
de l'électricité de l'étude (donné, sinon Eurostat) et au facteur d'émission de l'électricité que le photovoltaïque
remplace (rayflect.carbone). Le surplus part sur le réseau : il n'est payé qu'au tarif que l'étude donne
(`tarif_du_surplus_eur_kwh`). AUCUN TARIF N'EST SUPPOSÉ : aucun texte officiel n'a été lu pour ce code, et sans tarif
donné le surplus compte pour 0 €, ce que le compte rendu dit.

LE CAPTEUR SOLAIRE À AIR (rayflect.capteur_solaire_a_air) : le chauffage évité s'achète comme le chauffage de l'étude
(rendement, prix, facteur d'émission) ; l'électricité de son ventilateur, quand elle est donnée, au prix de l'électricité et au
facteur de l'électricité de chauffage du DPE [H : il ne tourne qu'aux heures de chauffage].

UNE INSTALLATION DÉCRITE (rayflect.systemes) : avec un générateur parmi `systemes.GENERATEURS` (`pac_air_eau`,
`chaudiere_gaz_condensation`...) et la table `[energie.installation]`, le rendement n'est plus un nombre fixe : il est
calculé heure par heure ou par la méthode 3CL-DPE 2021, scénario par scénario, et passé à `bilan`. Les anciennes clés
(`gaz`, `pac`...) gardent leur rendement fixe [H] : une étude qui ne change rien rend les mêmes chiffres.

CE QUE CE MODULE NE FAIT PAS : chiffrer ce que coûte une protection ou une installation. Le retour sur
investissement se compte dans rayflect.rentabilite, sur les coûts que l'étude donne ([scenario.cout]) ; le taux
d'actualisation, la dérive du prix de l'énergie et le retour visé (retour_vise_ans, pour le prix maximal) se donnent
ici, aucun n'est supposé.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from rayflect import cache, systemes

# Facteurs d'émission, en kgCO2 par kWh d'énergie finale.
# [S] arrêté du 31 mars 2021 modifiant diverses dispositions relatives au diagnostic de performance
# énergétique (JO du 13 avril 2021, NOR LOGL2107220A), art. 1er, 9° : tableau de la partie 1.1 de l'annexe 4
# de l'arrêté du 15 septembre 2006. Lu dans le texte le 15/11/2026. Valables pour la France métropolitaine.
FACTEURS_KGCO2_KWH = {
    "gaz": 0.227,
    "fioul": 0.324,
    "propane": 0.272,
    "bois": 0.030,                      # bûches et granulés ; plaquettes : 0,024
    "electricite_chauffage": 0.079,
    "electricite_refroidissement": 0.064,
}
SOURCE_DES_FACTEURS = "arrêté du 31 mars 2021 relatif au DPE, annexe 4, tableau 1.1 [S]"
PAYS_DES_FACTEURS = "FR"

# Systèmes de chauffage : énergie achetée, et chaleur rendue par kWh acheté.
# [H] ordres de grandeur sans source, à remplacer par le rendement du système réel (rendement_chauffage).
SYSTEMES_DE_CHAUFFAGE = {
    "gaz": ("gaz", 0.90, "chaudière gaz à condensation"),
    "gaz_ancien": ("gaz", 0.75, "chaudière gaz ancienne"),
    "fioul": ("fioul", 0.80, "chaudière fioul"),
    "propane": ("propane", 0.90, "chaudière propane"),
    "bois": ("bois", 0.75, "chaudière bois"),
    "electrique": ("electricite", 1.00, "convecteurs ou panneaux électriques"),
    "pac": ("electricite", 3.00, "pompe à chaleur, rendement de saison"),
    "reseau_de_chaleur": ("reseau_de_chaleur", 0.95, "sous-station de réseau de chaleur"),
}
RENDEMENT_CLIMATISATION = 3.0           # [H] froid rendu par kWh d'électricité, moyenne de saison
PCS_SUR_PCI_DU_GAZ = 1.11               # [C] le gaz se facture au pouvoir calorifique supérieur
KWH_PAR_GJ = 1000.0 / 3.6

EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
# (table, tranches par plafond de consommation annuelle en kWh). Vérifié sur l'API le 15/11/2026.
TABLES = {
    ("electricite", False): ("nrg_pc_205", [(20e3, "MWH_LT20"), (500e3, "MWH20-499"), (2000e3, "MWH500-1999"),
                                            (20000e3, "MWH2000-19999"), (70000e3, "MWH20000-69999"),
                                            (150000e3, "MWH70000-149999"), (float("inf"), "MWH_GE150000")]),
    ("electricite", True): ("nrg_pc_204", [(1000, "KWH_LT1000"), (2500, "KWH1000-2499"), (5000, "KWH2500-4999"),
                                           (15000, "KWH5000-14999"), (float("inf"), "KWH_GE15000")]),
    ("gaz", False): ("nrg_pc_203", [(1000 * KWH_PAR_GJ, "GJ_LT1000"), (10000 * KWH_PAR_GJ, "GJ1000-9999"),
                                    (100000 * KWH_PAR_GJ, "GJ10000-99999"),
                                    (1000000 * KWH_PAR_GJ, "GJ100000-999999"),
                                    (4000000 * KWH_PAR_GJ, "GJ1000000-3999999"), (float("inf"), "GJ_GE4000000")]),
    ("gaz", True): ("nrg_pc_202", [(20 * KWH_PAR_GJ, "GJ_LT20"), (200 * KWH_PAR_GJ, "GJ20-199"),
                                   (float("inf"), "GJ_GE200")]),
}
DUREE_DU_CACHE_S = 30 * 24 * 3600.0     # le prix est semestriel : le redemander chaque mois suffit
NOMS = {"gaz": "de gaz", "fioul": "de fioul", "propane": "de propane", "bois": "de bois",
        "electricite": "d'électricité", "reseau_de_chaleur": "de réseau de chaleur"}


class EnergieInvalide(ValueError):
    """La description de l'énergie ne peut pas être suivie : le message dit quoi corriger."""


@dataclass(frozen=True)
class Energie:
    """Avec quoi le bâtiment est chauffé et refroidi, et à quel prix si on le sait."""
    chauffage: str = "gaz"                                  # clé de SYSTEMES_DE_CHAUFFAGE, ou de systemes.GENERATEURS
    rendement_chauffage: Optional[float] = None
    rendement_climatisation: Optional[float] = None
    prix_chauffage_eur_kwh: Optional[float] = None          # prix de l'énergie de chauffage, tel que facturé
    prix_electricite_eur_kwh: Optional[float] = None
    facteur_chauffage_kgco2_kwh: Optional[float] = None     # à donner pour un réseau de chaleur, ou hors de France
    facteur_electricite_kgco2_kwh: Optional[float] = None
    pays: str = "FR"                                        # code du pays pour les prix d'Eurostat
    tarif_du_surplus_eur_kwh: Optional[float] = None        # [D] à donner : le prix payé pour le surplus photovoltaïque
    installation: Optional[Any] = None                      # [energie.installation] : rayflect.systemes.Installation
    taux_d_actualisation: Optional[float] = None            # à donner, fraction par an (rayflect.rentabilite)
    derive_du_prix_de_l_energie: Optional[float] = None     # à donner, fraction par an (rayflect.rentabilite)
    retour_vise_ans: Optional[float] = None                 # à donner : le prix maximal pour ce retour (rayflect.rentabilite)

    def __post_init__(self):
        if self.chauffage not in SYSTEMES_DE_CHAUFFAGE and self.chauffage not in systemes.GENERATEURS:
            raise EnergieInvalide(
                f"chauffage inconnu : « {self.chauffage} ». Connus : {', '.join(SYSTEMES_DE_CHAUFFAGE)} ; avec "
                f"l'installation décrite : {', '.join(systemes.GENERATEURS)}")
        if self.installation is not None and not isinstance(self.installation, systemes.Installation):
            try:
                object.__setattr__(self, "installation", systemes.Installation.lire(self.installation, self.chauffage))
            except (TypeError, ValueError) as erreur:
                raise EnergieInvalide(str(erreur)) from erreur
        if self.chauffage in systemes.GENERATEURS and self.rendement_chauffage is not None:
            raise EnergieInvalide(f"rendement_chauffage : « {self.chauffage} » calcule son rendement ; pour un rendement "
                                  f"fixe, prendre une des clés {', '.join(SYSTEMES_DE_CHAUFFAGE)}")
        if self.climatiseur is not None and self.rendement_climatisation is not None:
            raise EnergieInvalide("rendement_climatisation : le climatiseur décrit calcule son rendement ; ôter l'un ou "
                                  "l'autre")
        for nom in ("rendement_chauffage", "rendement_climatisation", "prix_chauffage_eur_kwh",
                    "prix_electricite_eur_kwh"):
            valeur = getattr(self, nom)
            if valeur is not None and (isinstance(valeur, bool) or valeur <= 0):
                raise EnergieInvalide(f"{nom} : {valeur} n'est pas une valeur possible")
        for nom in ("facteur_chauffage_kgco2_kwh", "facteur_electricite_kgco2_kwh", "tarif_du_surplus_eur_kwh"):
            valeur = getattr(self, nom)
            if valeur is not None and (isinstance(valeur, bool) or valeur < 0):
                raise EnergieInvalide(f"{nom} : {valeur} n'est pas une valeur possible")
        for nom in ("taux_d_actualisation", "derive_du_prix_de_l_energie"):
            valeur = getattr(self, nom)
            if valeur is not None and (isinstance(valeur, bool) or not isinstance(valeur, (int, float))
                                       or not -0.5 < valeur < 0.5 or (nom == "taux_d_actualisation" and valeur < 0)):
                raise EnergieInvalide(f"{nom} : {valeur} n'est pas une valeur possible ; une fraction par an, 0.04 pour "
                                      f"4 %")
        vise = self.retour_vise_ans
        if vise is not None and (isinstance(vise, bool) or not isinstance(vise, (int, float)) or not 0 < vise <= 100):
            raise EnergieInvalide(f"retour_vise_ans : {vise!r} n'est pas une valeur possible ; un nombre d'années, plus "
                                  f"de 0 et 100 au plus, 20 pour un retour en 20 ans")

    @property
    def climatiseur(self) -> Optional[str]:
        return self.installation.climatiseur if self.installation is not None else None

    @property
    def detaille(self) -> bool:
        """Vrai quand rayflect.systemes calcule un rendement : générateur décrit, ou climatiseur décrit."""
        return self.chauffage in systemes.GENERATEURS or self.climatiseur is not None

    @property
    def energie_de_chauffage(self) -> str:
        if self.chauffage in systemes.GENERATEURS:
            return systemes.GENERATEURS[self.chauffage].energie
        return SYSTEMES_DE_CHAUFFAGE[self.chauffage][0]

    def retenir(self, chauffage: Optional[float], climatisation: Optional[float]) -> None:
        """Les rendements saisonniers équivalents du scénario de référence, calculés par rayflect.systemes : ce qui ne
        lit pas encore les heures du système (photovoltaïque, capteur solaire à air) les prend [D]."""
        object.__setattr__(self, "_retenus", (chauffage, climatisation))

    @property
    def rendement_de_chauffage(self) -> float:
        if self.chauffage in systemes.GENERATEURS:
            retenu = getattr(self, "_retenus", (None, None))[0]
            if retenu is None:
                raise EnergieInvalide(f"« {self.chauffage} » : le rendement se calcule sur les heures de l'étude "
                                      f"(rayflect.systemes), pas avant")
            return retenu
        return self.rendement_chauffage or SYSTEMES_DE_CHAUFFAGE[self.chauffage][1]

    @property
    def rendement_de_climatisation(self) -> float:
        if self.climatiseur is not None:
            retenu = getattr(self, "_retenus", (None, None))[1]
            if retenu is not None:
                return retenu
        return self.rendement_climatisation or RENDEMENT_CLIMATISATION


@dataclass(frozen=True)
class Prix:
    eur_kwh: float
    origine: str


def _demander(adresse: str, delai_s: float) -> dict:
    with urllib.request.urlopen(adresse, timeout=delai_s) as reponse:
        return json.loads(reponse.read().decode("utf-8"))


def _dernier(reponse: dict) -> Optional[tuple]:
    """(prix, semestre) le plus récent d'une réponse d'Eurostat qui ne porte qu'une série."""
    valeurs = reponse.get("value") or {}
    semestres = reponse["dimension"]["time"]["category"]["index"]
    connus = [(rang, nom) for nom, rang in semestres.items() if valeurs.get(str(rang)) is not None]
    if not connus:
        return None
    rang, nom = max(connus)
    return float(valeurs[str(rang)]), nom


def prix_eurostat(energie: str, pays: str, consommation_kwh: float, menage: bool, dossier=None,
                  delai_s: float = 40.0) -> Optional[Prix]:
    """Le prix moyen du pays pour cette énergie et cette consommation annuelle, ou None s'il n'est pas connu.

    Ménages : toutes taxes comprises. Autres consommateurs : hors TVA et taxes récupérables.
    """
    if (energie, menage) not in TABLES:
        return None
    table, tranches = TABLES[(energie, menage)]
    tranche = next(code for plafond, code in tranches if consommation_kwh < plafond)
    taxes = "I_TAX" if menage else "X_VAT"
    fichier = Path(dossier or cache.dossier("prix")) / f"{table}_{pays}_{taxes}_{tranche}.json"
    garde = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else None
    trop_vieux = ""
    if garde is None or time.time() - garde["lu_le"] > DUREE_DU_CACHE_S:
        requete = urllib.parse.urlencode({"format": "JSON", "geo": pays, "unit": "KWH", "currency": "EUR",
                                          "tax": taxes, "nrg_cons": tranche, "lastTimePeriod": "6"})
        try:
            dernier = _dernier(_demander(f"{EUROSTAT}/{table}?{requete}", delai_s))
        except (OSError, ValueError, KeyError):
            dernier = None
            trop_vieux = " ; Eurostat ne répond pas, valeur gardée d'une lecture précédente" if garde else ""
        if dernier is not None:
            garde = {"eur_kwh": dernier[0], "semestre": dernier[1], "lu_le": time.time()}
            cache.deposer(fichier, json.dumps(garde).encode("utf-8"))
    if garde is None:
        return None
    qui = "ménages, toutes taxes comprises" if menage else "entreprises, hors TVA"
    return Prix(garde["eur_kwh"], f"Eurostat {table}, {pays}, {garde['semestre']}, tranche {tranche}, {qui} : "
                                  f"moyenne nationale, pas le contrat du bâtiment ; tranche choisie sur le chauffage "
                                  f"et la climatisation seuls, un bâtiment qui consomme davantage paie moins "
                                  f"cher{trop_vieux}")


def consommations(besoin_chauffage_kwh: float, besoin_froid_kwh: float, config: Energie,
                  rendement_chauffage: Optional[float] = None,
                  rendement_climatisation: Optional[float] = None) -> Dict[str, float]:
    """L'énergie achetée par an, par énergie, en kWh tels que comptés par le facteur d'émission.

    Les rendements donnés ici (ceux de rayflect.systemes, propres au scénario) passent avant ceux de `config`."""
    achete = {config.energie_de_chauffage:
              besoin_chauffage_kwh / (rendement_chauffage or config.rendement_de_chauffage)}
    froid = besoin_froid_kwh / (rendement_climatisation or config.rendement_de_climatisation)
    if froid > 0:
        achete["electricite"] = achete.get("electricite", 0.0) + froid
    return achete


def prix_de_l_etude(config: Energie, consommation_de_reference: Dict[str, float], menage: bool,
                    dossier=None) -> Dict[str, Optional[Prix]]:
    """Le prix de chaque énergie de l'étude : celui donné, sinon celui d'Eurostat, sinon None.

    Un seul prix par énergie pour tous les scénarios, pris à la consommation du scénario de référence :
    sinon un changement de tranche se lirait comme un effet de la protection.
    """
    prix: Dict[str, Optional[Prix]] = {}
    for energie, kwh in consommation_de_reference.items():
        donne = config.prix_electricite_eur_kwh if energie == "electricite" else None
        if energie == config.energie_de_chauffage and config.prix_chauffage_eur_kwh is not None:
            donne = config.prix_chauffage_eur_kwh
        if donne is not None:
            prix[energie] = Prix(float(donne), "donné")
        else:
            prix[energie] = prix_eurostat(energie, config.pays, kwh, menage, dossier)
    return prix


def bilan(besoin_chauffage_kwh: float, besoin_froid_kwh: float, config: Energie,
          prix: Dict[str, Optional[Prix]], rendement_chauffage: Optional[float] = None,
          rendement_climatisation: Optional[float] = None) -> dict:
    """Énergie achetée, CO2 et euros d'un scénario. Une grandeur qui ne peut pas être établie vaut None.

    Les rendements donnés ici (ceux de rayflect.systemes, propres au scénario) passent avant ceux de `config`."""
    chaleur = besoin_chauffage_kwh / (rendement_chauffage or config.rendement_de_chauffage)
    froid = besoin_froid_kwh / (rendement_climatisation or config.rendement_de_climatisation)
    energie = config.energie_de_chauffage
    en_france = config.pays == PAYS_DES_FACTEURS

    facteur_chaleur = config.facteur_chauffage_kgco2_kwh
    if facteur_chaleur is None and energie == "electricite":
        facteur_chaleur = config.facteur_electricite_kgco2_kwh
    if facteur_chaleur is None and en_france:
        facteur_chaleur = FACTEURS_KGCO2_KWH.get("electricite_chauffage" if energie == "electricite" else energie)
    facteur_froid = config.facteur_electricite_kgco2_kwh
    if facteur_froid is None and en_france:
        facteur_froid = FACTEURS_KGCO2_KWH["electricite_refroidissement"]
    co2 = None
    if facteur_chaleur is not None and (froid == 0 or facteur_froid is not None):
        co2 = round(chaleur * facteur_chaleur + froid * (facteur_froid or 0.0))

    facture = chaleur * (PCS_SUR_PCI_DU_GAZ if energie == "gaz" else 1.0)
    prix_chaleur, prix_froid = prix.get(energie), prix.get("electricite")
    euros = None
    if prix_chaleur is not None and (froid == 0 or prix_froid is not None):
        euros = round(facture * prix_chaleur.eur_kwh + froid * (prix_froid.eur_kwh if prix_froid else 0.0))
    return {"chauffage_kwh": round(chaleur), "energie_de_chauffage": energie, "climatisation_kwh": round(froid),
            "kgco2": co2, "euros": euros}


def justification(config: Energie, prix: Dict[str, Optional[Prix]], climatise: bool,
                  du_systeme: Optional[List[str]] = None) -> List[str]:
    """Ce qui a servi à convertir les besoins, valeur par valeur, avec son origine.

    `du_systeme` : ce que rayflect.systemes dit de l'installation décrite ; il remplace les rendements fixes."""
    energie = config.energie_de_chauffage
    lignes = []
    if config.chauffage in SYSTEMES_DE_CHAUFFAGE:
        nom = SYSTEMES_DE_CHAUFFAGE[config.chauffage][2]
        lignes.append(f"chauffage : {nom}, {config.rendement_de_chauffage:g} kWh de chaleur par kWh acheté "
                      f"({'donné' if config.rendement_chauffage else '[H]'})")
    if climatise and config.climatiseur is None:
        lignes.append(f"climatisation électrique : {config.rendement_de_climatisation:g} kWh de froid par kWh acheté "
                      f"({'donné' if config.rendement_climatisation else '[H]'})")
    lignes += list(du_systeme or [])
    if config.facteur_chauffage_kgco2_kwh is not None or config.facteur_electricite_kgco2_kwh is not None:
        lignes.append("facteurs d'émission donnés pour : "
                      + ", ".join(n for n, v in (("le chauffage", config.facteur_chauffage_kgco2_kwh),
                                                 ("l'électricité", config.facteur_electricite_kgco2_kwh))
                                  if v is not None))
    if config.pays == PAYS_DES_FACTEURS:
        lignes.append(f"facteurs d'émission : {SOURCE_DES_FACTEURS}")
        if energie == "reseau_de_chaleur" and config.facteur_chauffage_kgco2_kwh is None:
            lignes.append("À DEMANDER : le facteur d'émission du réseau de chaleur, propre à chaque réseau "
                          "(facteur_chauffage_kgco2_kwh) ; sans lui, pas de CO2")
    elif config.facteur_chauffage_kgco2_kwh is None:
        lignes.append(f"À DEMANDER : les facteurs d'émission du pays {config.pays} ; ceux du code ne valent que "
                      f"pour la France")
    concernees = [energie] + (["electricite"] if climatise and energie != "electricite" else [])
    for e in concernees:
        connu = prix.get(e)
        if connu is None:
            lignes.append(f"À DEMANDER : le prix du kWh {NOMS[e]} ; sans lui, pas d'euros")
        else:
            facture = " (par kWh facturé, au pouvoir calorifique supérieur)" if e == "gaz" else ""
            lignes.append(f"prix du kWh {NOMS[e]} : {connu.eur_kwh:.4f} €{facture}, {connu.origine}")
    lignes.append("comptés : le chauffage et la climatisation seulement, pas l'éclairage ni les autres usages")
    return lignes


def facteur_de_l_electricite_remplacee(config: Energie) -> Optional[float]:
    """Le facteur d'émission de l'électricité du réseau que le photovoltaïque remplace : celui donné, sinon, en France,
    celui de l'électricité de refroidissement, faute d'un facteur du DPE pour elle [H] (le même que rayflect.carbone)."""
    if config.facteur_electricite_kgco2_kwh is not None:
        return config.facteur_electricite_kgco2_kwh
    if config.pays == PAYS_DES_FACTEURS:
        return FACTEURS_KGCO2_KWH["electricite_refroidissement"]
    return None


def bilan_photovoltaique(consomme_sur_place_kwh: float, surplus_kwh: float, config: Energie,
                         prix: Dict[str, Optional[Prix]]) -> dict:
    """Ce que le photovoltaïque évite d'acheter, en kWh, en euros et en CO2, et ce que rapporte le surplus.

    Une grandeur qui ne peut pas être établie vaut None ; le surplus sans tarif donné vaut 0 €."""
    prix_electricite = prix.get("electricite")
    facteur = facteur_de_l_electricite_remplacee(config)
    tarif = config.tarif_du_surplus_eur_kwh
    return {"achat_evite_kwh": round(consomme_sur_place_kwh),
            "achat_evite_euros": round(consomme_sur_place_kwh * prix_electricite.eur_kwh) if prix_electricite else None,
            "achat_evite_kgco2": round(consomme_sur_place_kwh * facteur) if facteur is not None else None,
            "surplus_kwh": round(surplus_kwh),
            "surplus_euros": round(surplus_kwh * tarif) if tarif is not None else 0,
            "tarif_du_surplus_donne": tarif is not None}


def justification_photovoltaique(config: Energie, prix: Dict[str, Optional[Prix]]) -> List[str]:
    """Ce qui a servi à chiffrer le photovoltaïque, valeur par valeur."""
    lignes = []
    connu = prix.get("electricite")
    if connu is None:
        lignes.append("À DEMANDER : le prix du kWh d'électricité ; sans lui, l'achat évité n'a pas d'euros")
    else:
        lignes.append(f"achat évité au prix du kWh d'électricité : {connu.eur_kwh:.4f} €, {connu.origine}")
    facteur = facteur_de_l_electricite_remplacee(config)
    if facteur is None:
        lignes.append(f"À DEMANDER : le facteur d'émission de l'électricité du pays {config.pays} "
                      f"(facteur_electricite_kgco2_kwh) ; sans lui, pas de CO2 évité")
    elif config.facteur_electricite_kgco2_kwh is None:
        lignes.append(f"CO2 de l'achat évité : {facteur:g} kg/kWh, celui de l'électricité de refroidissement, faute "
                      f"d'un facteur du DPE pour l'électricité que le photovoltaïque remplace [H] ; {SOURCE_DES_FACTEURS}")
    if config.tarif_du_surplus_eur_kwh is None:
        lignes.append("surplus compté à 0 € : aucun tarif de rachat n'est supposé ; le donner par "
                      "[energie] tarif_du_surplus_eur_kwh, celui du contrat ou de l'arrêté en vigueur")
    else:
        lignes.append(f"surplus payé {config.tarif_du_surplus_eur_kwh:g} € par kWh, donné")
    return lignes


def facteur_de_l_electricite_du_ventilateur(config: Energie) -> Optional[float]:
    """Le facteur d'émission de l'électricité d'un ventilateur qui tourne aux heures de chauffage : celui donné, sinon,
    en France, celui de l'électricité de chauffage du DPE [H : il ne tourne que quand le bâtiment chauffe]."""
    if config.facteur_electricite_kgco2_kwh is not None:
        return config.facteur_electricite_kgco2_kwh
    if config.pays == PAYS_DES_FACTEURS:
        return FACTEURS_KGCO2_KWH["electricite_chauffage"]
    return None


def bilan_capteur_solaire_a_air(chauffage_evite_kwh: float, ventilateur_kwh: Optional[float], config: Energie,
                                prix: Dict[str, Optional[Prix]]) -> dict:
    """Ce que le capteur solaire à air évite d'acheter (le chauffage, par son rendement et son prix), ce que coûte son
    ventilateur en électricité, et le net, en euros et en CO2 (rayflect.capteur_solaire_a_air).

    Une grandeur qui ne peut pas être établie vaut None ; sans ventilateur compté, le net vaut None."""
    evite = bilan(chauffage_evite_kwh, 0.0, config, prix)
    rendu = {"achat_evite_kwh": evite["chauffage_kwh"], "energie_de_chauffage": evite["energie_de_chauffage"],
             "euros_evites": evite["euros"], "kgco2_evites": evite["kgco2"], "ventilateur_kwh": None,
             "ventilateur_euros": None, "ventilateur_kgco2": None, "net_euros": None, "net_kgco2": None}
    if ventilateur_kwh is None:
        return rendu
    prix_electricite = prix.get("electricite")
    facteur = facteur_de_l_electricite_du_ventilateur(config)
    rendu["ventilateur_kwh"] = round(ventilateur_kwh)
    rendu["ventilateur_euros"] = round(ventilateur_kwh * prix_electricite.eur_kwh) if prix_electricite else None
    rendu["ventilateur_kgco2"] = round(ventilateur_kwh * facteur) if facteur is not None else None
    if rendu["euros_evites"] is not None and rendu["ventilateur_euros"] is not None:
        rendu["net_euros"] = rendu["euros_evites"] - rendu["ventilateur_euros"]
    if rendu["kgco2_evites"] is not None and rendu["ventilateur_kgco2"] is not None:
        rendu["net_kgco2"] = rendu["kgco2_evites"] - rendu["ventilateur_kgco2"]
    return rendu
