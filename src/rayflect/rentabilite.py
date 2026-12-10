"""Le retour sur investissement d'un scénario, sur les coûts que l'étude donne elle-même.

RAYFLECT NE SUPPOSE AUCUN COÛT, AUCUN TAUX, AUCUNE DÉRIVE DE PRIX. Un scénario qui porte une table `[scenario.cout]`
est chiffré face au premier scénario (la référence) ; sans elle, rien n'est rendu et rien ne change :

    [scenario.cout]
    investissement_eur = 12000      # ce que coûte la mesure, posée [donné]
    entretien_eur_an = 150          # ce qu'elle coûte chaque année ; non donné : compté nul, et c'est dit
    duree_de_vie_ans = 25           # pour la valeur actuelle nette seulement

Ce qui sort, face à la référence :
  - la dépense d'énergie évitée par an : chauffage et climatisation achetés (rayflect.energie, rayflect.systemes),
    l'achat évité et le surplus du photovoltaïque, le net du capteur solaire à air [D] ;
  - le gain net par an : la dépense évitée moins l'entretien en plus [D] ;
  - le délai de retour simple : l'investissement en plus divisé par le gain net, sans actualisation ni dérive [D] ;
  - la valeur actuelle nette sur la durée de vie, SEULEMENT si `[energie]` donne `taux_d_actualisation` et
    `derive_du_prix_de_l_energie` (des fractions par an, 0.04 pour 4 %) :
        VAN = -I + somme sur t de 1 à N de (E × (1 + d)^(t - 1) - M) / (1 + r)^t       [D]
    E la dépense évitée de la 1re année aux prix de l'étude, d la dérive, M l'entretien en plus (sans dérive), r le
    taux, N la durée de vie. Ni valeur résiduelle, ni remplacement, ni aide ;
  - à côté : le retour carbone (rayflect.carbone) et, si l'installation est décrite (rayflect.systemes), l'écart de
    puissance de générateur requise en kW, jamais converti en euros (aucun prix de machine n'est supposé).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

CLES_DU_COUT = ("investissement_eur", "entretien_eur_an", "duree_de_vie_ans")


class CoutInvalide(ValueError):
    """La table [scenario.cout] ne se lit pas : le message dit quoi corriger."""


@dataclass(frozen=True)
class Cout:
    investissement_eur: float
    entretien_eur_an: Optional[float] = None
    duree_de_vie_ans: Optional[float] = None


def _nombre(fiche: dict, cle: str, strictement_positif: bool = False) -> Optional[float]:
    valeur = fiche.get(cle)
    if valeur is None:
        return None
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not math.isfinite(valeur) or valeur < 0 \
            or (strictement_positif and valeur == 0):
        raise CoutInvalide(f"{cle} = {valeur!r} : un nombre {'strictement positif' if strictement_positif else 'positif ou nul'}")
    return float(valeur)


def lire_cout(fiche: Any) -> Cout:
    """La table [scenario.cout] ; une clé inconnue est refusée, l'investissement est obligatoire."""
    if not isinstance(fiche, dict):
        raise CoutInvalide("[scenario.cout] est une table : investissement_eur = ..., entretien_eur_an = ..., "
                           "duree_de_vie_ans = ...")
    inconnues = sorted(set(fiche) - set(CLES_DU_COUT))
    if inconnues:
        raise CoutInvalide(f"clés inconnues : {', '.join(inconnues)} ; connues : {', '.join(CLES_DU_COUT)}")
    investissement = _nombre(fiche, "investissement_eur")
    if investissement is None:
        raise CoutInvalide("investissement_eur manque : le coût de la mesure posée, en euros (0 si elle ne coûte rien)")
    return Cout(investissement, _nombre(fiche, "entretien_eur_an"), _nombre(fiche, "duree_de_vie_ans", True))


def depense_par_an(euros_achetes: Optional[float], photovoltaique: Optional[dict],
                   capteur: Optional[dict]) -> Optional[float]:
    """La dépense d'énergie d'un scénario par an : l'achat de chauffage et de froid, moins ce que rapportent son
    photovoltaïque et son capteur solaire à air. None si une part manque."""
    if euros_achetes is None:
        return None
    depense = float(euros_achetes)
    if photovoltaique:
        euros = photovoltaique.get("euros") or {}
        if euros.get("achat_evite_euros") is None:
            return None
        depense -= euros["achat_evite_euros"] + (euros.get("surplus_euros") or 0)
    if capteur:
        euros = capteur.get("euros") or {}
        net = euros.get("net_euros")
        if net is None:
            net = euros.get("euros_evites")
        if net is None:
            return None
        depense -= net
    return depense


def retour_simple(investissement_eur: float, gain_net_eur_an: Optional[float]) -> Optional[float]:
    """Les années pour rembourser l'investissement en plus, sans actualisation ; None sans gain."""
    if gain_net_eur_an is None or gain_net_eur_an <= 0:
        return None
    if investissement_eur <= 0:
        return 0.0
    return round(investissement_eur / gain_net_eur_an, 1)


def valeur_actuelle_nette(investissement_eur: float, depense_evitee_eur_an: float, entretien_en_plus_eur_an: float,
                          duree_ans: float, taux: float, derive: float) -> float:
    """VAN = -I + somme sur t de 1 à N de (E × (1 + d)^(t - 1) - M) / (1 + r)^t ; une durée non entière compte ses
    années entières [D]."""
    van = -investissement_eur
    for t in range(1, int(duree_ans) + 1):
        van += (depense_evitee_eur_an * (1.0 + derive) ** (t - 1) - entretien_en_plus_eur_an) / (1.0 + taux) ** t
    return van


def calculer(couts: Dict[str, Optional[Cout]], ordre: Sequence[str], euros: Dict[str, Optional[float]],
             photovoltaique: Dict[str, dict], capteurs: Dict[str, dict], taux: Optional[float], derive: Optional[float],
             systemes: Optional[dict], carbone: Dict[str, dict]) -> Optional[dict]:
    """Le retour de chaque scénario qui donne son coût, face au premier ; None si aucun ne le donne."""
    reference = ordre[0]
    chiffres = [nom for nom in ordre[1:] if couts.get(nom) is not None]
    if not chiffres:
        return None
    dits: List[str] = []
    cout_ref = couts.get(reference) or Cout(0.0)
    depenses = {nom: depense_par_an(euros.get(nom), photovoltaique.get(nom), capteurs.get(nom))
                for nom in [reference] + chiffres}
    if any(euros.get(nom) is None for nom in [reference] + chiffres):
        dits.append("À DEMANDER : la dépense d'énergie manque (table [energie] et prix du kWh) ; sans elle, ni dépense "
                    "évitée, ni délai")
    if couts.get(reference) is not None:
        dits.append(f"« {reference} » porte un coût : les autres scénarios se comptent en plus ou en moins de lui")
    sans_entretien = [nom for nom in chiffres if couts[nom].entretien_eur_an is None]
    if sans_entretien:
        dits.append("entretien non donné, compté nul : " + ", ".join(f"« {n} »" for n in sans_entretien)
                    + " ([scenario.cout] entretien_eur_an)")
    actualise = taux is not None and derive is not None
    if not actualise:
        dits.append("valeur actuelle nette non calculée : Rayflect ne suppose ni taux ni dérive ; donner dans [energie] "
                    "taux_d_actualisation et derive_du_prix_de_l_energie (fractions par an, 0.04 pour 4 %), et "
                    "duree_de_vie_ans dans [scenario.cout]")
    else:
        dits.append(f"valeur actuelle nette : taux d'actualisation {taux:g}, dérive du prix de l'énergie {derive:g} par "
                    f"an, donnés ; l'entretien sans dérive, ni valeur résiduelle, ni remplacement, ni aide [D]")
    dits.append("dépense évitée : chauffage et climatisation achetés, photovoltaïque et capteur solaire à air compris, "
                "aux prix de l'étude (rayflect.energie) ; délai simple = investissement en plus / gain net par an, sans "
                "actualisation [D]")

    generateurs = (systemes or {}).get("scenarios", {})

    def requise(nom: str) -> Optional[float]:
        return ((generateurs.get(nom) or {}).get("chauffage") or {}).get("puissance_requise_kw")

    rendu: Dict[str, dict] = {}
    for nom in chiffres:
        cout = couts[nom]
        investissement = cout.investissement_eur - cout_ref.investissement_eur
        entretien = (cout.entretien_eur_an or 0.0) - (cout_ref.entretien_eur_an or 0.0)
        evitee = (depenses[reference] - depenses[nom]
                  if depenses[reference] is not None and depenses[nom] is not None else None)
        gain = evitee - entretien if evitee is not None else None
        delai = retour_simple(investissement, gain)
        if gain is None:
            pourquoi = "dépense d'énergie inconnue"
        elif gain <= 0:
            pourquoi = ("le scénario coûte plus cher en énergie que la référence" if evitee is not None and evitee < 0
                        else "aucune économie nette par an")
        elif investissement <= 0:
            pourquoi = "rien à rembourser : la mesure ne coûte pas plus que la référence"
        elif cout.duree_de_vie_ans is not None and delai is not None and delai > cout.duree_de_vie_ans:
            pourquoi = "au-delà de la durée de vie donnée"
        else:
            pourquoi = None
        van = None
        if actualise and cout.duree_de_vie_ans is not None and evitee is not None:
            van = round(valeur_actuelle_nette(investissement, evitee, entretien, cout.duree_de_vie_ans, taux, derive))
        ecart = (round(requise(nom) - requise(reference), 2)
                 if requise(nom) is not None and requise(reference) is not None else None)
        rendu[nom] = {
            "investissement_eur": round(investissement), "entretien_en_plus_eur_an": round(entretien),
            "duree_de_vie_ans": cout.duree_de_vie_ans,
            "depense_evitee_eur_an": round(evitee) if evitee is not None else None,
            "gain_net_eur_an": round(gain) if gain is not None else None,
            "retour_simple_ans": delai, "remarque": pourquoi,
            "valeur_actuelle_nette_eur": van,
            "ecart_puissance_requise_kw": ecart,
            "retour_carbone_ans": (carbone.get(nom) or {}).get("retour_ans")}
    if any(r["ecart_puissance_requise_kw"] for r in rendu.values()):
        dits.append("écart de puissance de générateur requise (rayflect.systemes) : rappelé en kW, jamais converti en "
                    "euros ; une machine plus petite qui coûterait moins se compte dans investissement_eur")
    return {"reference": reference, "taux_d_actualisation": taux, "derive_du_prix_de_l_energie": derive,
            "scenarios": rendu, "hypotheses": dits}


def dire(rendu: Optional[dict], en_tetes: Dict[str, str]) -> List[str]:
    """Le compte rendu : le retour en euros et le retour carbone côte à côte, un scénario par colonne."""
    if not rendu:
        return []
    noms = list(rendu["scenarios"])
    par = rendu["scenarios"]

    def ligne(titre: str, cle: str) -> str:
        valeurs = [par[n].get(cle) for n in noms]
        return f"{titre:<40}" + "".join(f"{'' if v is None else v:>15}" for v in valeurs)

    lignes = ["", f"Retour sur investissement, face à « {rendu['reference']} » (coûts donnés par l'étude)",
              f"{'':<40}" + "".join(f"{en_tetes.get(n, n):>15}" for n in noms),
              ligne("investissement en plus, €", "investissement_eur"),
              ligne("entretien en plus, € par an", "entretien_en_plus_eur_an"),
              ligne("dépense d'énergie évitée, € par an", "depense_evitee_eur_an"),
              ligne("gain net, € par an", "gain_net_eur_an"),
              ligne("retour simple, ans", "retour_simple_ans"),
              ligne("retour carbone, ans", "retour_carbone_ans")]
    if any(par[n].get("valeur_actuelle_nette_eur") is not None for n in noms):
        lignes += [ligne("durée de vie, ans", "duree_de_vie_ans"),
                   ligne("valeur actuelle nette, €", "valeur_actuelle_nette_eur")]
    if any(par[n].get("ecart_puissance_requise_kw") for n in noms):
        lignes.append(ligne("puissance de générateur requise, écart kW", "ecart_puissance_requise_kw"))
    for n in noms:
        if par[n].get("remarque"):
            sans = "pas de retour simple : " if par[n].get("retour_simple_ans") is None else ""
            lignes.append(f"  - « {n} » : {sans}{par[n]['remarque']}")
    lignes += [f"  - {d}" for d in rendu["hypotheses"]]
    return lignes
