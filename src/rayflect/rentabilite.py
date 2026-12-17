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

LE PRIX MAXIMAL, SEULEMENT SI L'ÉTUDE DONNE LE RETOUR VISÉ : la question retournée, « jusqu'à quel prix ce scénario
se rembourse-t-il en N ans ? », sans supposer aucun coût :

    [energie]
    retour_vise_ans = 20            # N, un nombre d'années, plus de 0 et 100 au plus ; aucun défaut

Pour chaque scénario autre que la référence, avec ou sans [scenario.cout] :
  - le prix maximal = gain net par an × N, retour simple, sans actualisation ni dérive [D] ; le gain net est la
    dépense évitée moins l'entretien en plus, compté nul s'il n'est pas donné (et c'est dit) : un entretien baisse
    ce prix. [scenario.cout] peut alors ne donner que l'entretien (entretien_eur_an sans investissement_eur) ;
  - avec taux_d_actualisation et derive_du_prix_de_l_energie, le prix maximal actualisé : l'investissement I qui rend
    nulle la VAN ci-dessus sur N ans, soit la somme sur t de 1 à N de (E × (1 + d)^(t - 1) - M) / (1 + r)^t [D] ;
    une durée non entière compte ses années entières ;
  - un gain net nul ou négatif ne donne aucun prix, jamais un prix négatif. Le prix ne compte que l'énergie, pas le
    confort : un dispositif d'été dans un bâtiment non climatisé n'évite presque aucune dépense, et son prix maximal
    est bas ou nul même s'il est utile.

DES COÛTS DE RÉFÉRENCE, SEULEMENT SI L'ÉTUDE LES DEMANDE (rayflect.couts_de_reference) : quelques prix publiés par
l'ADEME, le CSTB ou Plante & Cité, mesure par mesure, chacun avec sa nature (quartiles, ou valeur seule), sa page, l'année
de ses prix (ou « non dit par la source ») et son périmètre. L'étude nomme la
mesure et donne sa quantité, dans l'unité de la mesure ; investissement_eur, s'il est donné, s'y ajoute (ce que la
référence ne couvre pas) :

    [scenario.cout]
    prix_de_reference = { isolation_murs_par_l_exterieur_m2 = 420, fenetres = 24 }
    investissement_eur = 3000       # facultatif avec prix_de_reference : ce qui n'a pas de référence

Le retour sort alors en fourchette : bas avec le quartile bas des prix, médian, haut avec le quartile haut ; la
dépense d'énergie évitée est la même aux 3 bornes. Les prix ne sont pas actualisés (aucune des études ne donne de
coefficient) et le compte rendu le dit, avec la source, l'année des prix, les taxes et le périmètre. Une référence
relevée sur des logements, demandée pour un autre usage, est acceptée et dite empruntée [H]. Une mesure sans source
publique (une protection solaire, une serre, le triple vitrage) est refusée : son coût se donne.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from rayflect import couts_de_reference as references

CLES_DU_COUT = ("investissement_eur", "entretien_eur_an", "duree_de_vie_ans", "prix_de_reference")
BORNES = ("bas", "median", "haut")


class CoutInvalide(ValueError):
    """La table [scenario.cout] ne se lit pas : le message dit quoi corriger."""


@dataclass(frozen=True)
class Cout:
    investissement_eur: float
    entretien_eur_an: Optional[float] = None
    duree_de_vie_ans: Optional[float] = None
    prix_de_reference: Tuple[Tuple[str, float], ...] = ()  # (clé de rayflect.couts_de_reference, quantité), demandés
    investissement_donne: bool = True       # faux : l'entretien seul, lu pour le prix maximal (retour_vise_ans)

    def montants(self) -> Dict[str, float]:
        """L'investissement aux 3 bornes : celui donné, plus les coûts de référence demandés."""
        return {borne: self.investissement_eur + sum(q * getattr(references.REFERENCES[cle], borne)
                                                     for cle, q in self.prix_de_reference) for borne in BORNES}


def _nombre(fiche: dict, cle: str, strictement_positif: bool = False) -> Optional[float]:
    valeur = fiche.get(cle)
    if valeur is None:
        return None
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not math.isfinite(valeur) or valeur < 0 \
            or (strictement_positif and valeur == 0):
        raise CoutInvalide(f"{cle} = {valeur!r} : un nombre {'strictement positif' if strictement_positif else 'positif ou nul'}")
    return float(valeur)


def lire_cout(fiche: Any, entretien_seul: bool = False) -> Cout:
    """La table [scenario.cout] ; une clé inconnue est refusée, l'investissement est obligatoire, sauf avec
    `entretien_seul` ([energie] retour_vise_ans donné) : l'entretien seul se lit alors, pour le prix maximal."""
    if not isinstance(fiche, dict):
        raise CoutInvalide("[scenario.cout] est une table : investissement_eur = ..., entretien_eur_an = ..., "
                           "duree_de_vie_ans = ...")
    inconnues = sorted(set(fiche) - set(CLES_DU_COUT))
    if inconnues:
        raise CoutInvalide(f"clés inconnues : {', '.join(inconnues)} ; connues : {', '.join(CLES_DU_COUT)}")
    demandes = _prix_de_reference(fiche.get("prix_de_reference"))
    investissement = _nombre(fiche, "investissement_eur")
    entretien = _nombre(fiche, "entretien_eur_an")
    duree = _nombre(fiche, "duree_de_vie_ans", True)
    if investissement is None and not demandes:
        if entretien_seul and entretien is not None:
            return Cout(0.0, entretien, duree, (), investissement_donne=False)
        raise CoutInvalide("investissement_eur manque : le coût de la mesure posée, en euros (0 si elle ne coûte rien) ; "
                           "ou prix_de_reference = { mesure = quantité } pour un coût de référence publié"
                           + (" ; l'entretien seul ne se lit qu'avec [energie] retour_vise_ans, pour le prix maximal"
                              if entretien is not None else ""))
    return Cout(investissement or 0.0, entretien, duree, demandes)


def _prix_de_reference(table: Any) -> Tuple[Tuple[str, float], ...]:
    """prix_de_reference = { mesure = quantité } : chaque mesure connue, chaque quantité strictement positive."""
    if table is None:
        return ()
    if not isinstance(table, dict) or not table:
        raise CoutInvalide("prix_de_reference est une table { mesure = quantité }, par exemple "
                           "{ isolation_murs_par_l_exterieur_m2 = 420 } ; connues : " + ", ".join(references.REFERENCES))
    demandes = []
    for cle, quantite in table.items():
        if cle not in references.REFERENCES:
            raise CoutInvalide("prix_de_reference : " + references.refus(cle))
        if isinstance(quantite, bool) or not isinstance(quantite, (int, float)) or not math.isfinite(quantite) \
                or quantite <= 0:
            raise CoutInvalide(f"prix_de_reference : {cle} = {quantite!r} : une quantité strictement positive, en "
                               f"{references.REFERENCES[cle].unite}")
        demandes.append((str(cle), float(quantite)))
    return tuple(demandes)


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


A_DEMANDER = ("À DEMANDER : la dépense d'énergie manque (table [energie] et prix du kWh) ; sans elle, ni dépense évitée, "
              "ni délai")


def _depenses(noms: Sequence[str], euros: Dict[str, Optional[float]], photovoltaique: Dict[str, dict],
              capteurs: Dict[str, dict]) -> Dict[str, Optional[float]]:
    return {nom: depense_par_an(euros.get(nom), photovoltaique.get(nom), capteurs.get(nom)) for nom in noms}


def _evitee(depenses: Dict[str, Optional[float]], reference: str, nom: str) -> Optional[float]:
    """La dépense d'énergie évitée par an face à la référence ; None si l'une des 2 manque."""
    if depenses[reference] is None or depenses[nom] is None:
        return None
    return depenses[reference] - depenses[nom]


def _entretien_en_plus(cout: Optional[Cout], cout_ref: Cout) -> float:
    """L'entretien du scénario moins celui de la référence ; non donné, compté nul."""
    return ((cout.entretien_eur_an if cout is not None else None) or 0.0) - (cout_ref.entretien_eur_an or 0.0)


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
             systemes: Optional[dict], carbone: Dict[str, dict], usage: Optional[str] = None) -> Optional[dict]:
    """Le retour de chaque scénario qui donne son coût, face au premier ; None si aucun ne le donne.

    Avec des coûts de référence demandés (prix_de_reference), le retour s'y donne aussi en fourchette."""
    reference = ordre[0]
    chiffres = [nom for nom in ordre[1:] if couts.get(nom) is not None and couts[nom].investissement_donne]
    if not chiffres:
        return None
    dits: List[str] = []
    cout_ref = couts.get(reference) or Cout(0.0)
    depenses = _depenses([reference] + chiffres, euros, photovoltaique, capteurs)
    if any(euros.get(nom) is None for nom in [reference] + chiffres):
        dits.append(A_DEMANDER)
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
        entretien = _entretien_en_plus(cout, cout_ref)
        evitee = _evitee(depenses, reference, nom)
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
        avec_reference = bool(cout.prix_de_reference or cout_ref.prix_de_reference)
        if avec_reference:      # l'investissement et le retour aux 3 bornes ; le médian fait la colonne principale
            ici, la = cout.montants(), cout_ref.montants()
            investissements = {b: ici[b] - la[b] for b in BORNES}
            investissement = investissements["median"]
            delai = retour_simple(investissement, gain)
            if gain is not None and gain > 0 and investissement <= 0:
                pourquoi = "rien à rembourser : la mesure ne coûte pas plus que la référence"
            elif gain is not None and gain > 0 and cout.duree_de_vie_ans is not None and delai is not None \
                    and delai > cout.duree_de_vie_ans:
                pourquoi = "au-delà de la durée de vie donnée"
            elif gain is not None and gain > 0:
                pourquoi = None
            if van is not None:
                van = round(valeur_actuelle_nette(investissement, evitee, entretien, cout.duree_de_vie_ans, taux, derive))
        rendu[nom] = {
            "investissement_eur": round(investissement), "entretien_en_plus_eur_an": round(entretien),
            "duree_de_vie_ans": cout.duree_de_vie_ans,
            "depense_evitee_eur_an": round(evitee) if evitee is not None else None,
            "gain_net_eur_an": round(gain) if gain is not None else None,
            "retour_simple_ans": delai, "remarque": pourquoi,
            "valeur_actuelle_nette_eur": van,
            "ecart_puissance_requise_kw": ecart,
            "retour_carbone_ans": (carbone.get(nom) or {}).get("retour_ans")}
        if avec_reference:
            rendu[nom]["fourchette"] = {
                "investissement_eur": {b: round(investissements[b]) for b in BORNES},
                "retour_simple_ans": {b: retour_simple(investissements[b], gain) for b in BORNES},
                "valeur_actuelle_nette_eur": (
                    {b: round(valeur_actuelle_nette(investissements[b], evitee, entretien, cout.duree_de_vie_ans, taux,
                                                    derive)) for b in BORNES} if van is not None else None)}
            rendu[nom]["prix_de_reference"] = [_demande(cle, q, usage) for cle, q in cout.prix_de_reference]
    if any(r["ecart_puissance_requise_kw"] for r in rendu.values()):
        dits.append("écart de puissance de générateur requise (rayflect.systemes) : rappelé en kW, jamais converti en "
                    "euros ; une machine plus petite qui coûterait moins se compte dans investissement_eur")
    demandes = [(cle, q) for nom in [reference] + chiffres for cle, q in (couts.get(nom) or Cout(0.0)).prix_de_reference]
    if demandes:
        dits += _dits_des_references(demandes, usage, [couts[n] for n in chiffres] + [couts.get(reference)])
    return {"reference": reference, "taux_d_actualisation": taux, "derive_du_prix_de_l_energie": derive,
            "scenarios": rendu, "hypotheses": dits}


AUCUN_PRIX = "aucun prix : pas d'économie nette"
CONFORT = ("le prix maximal ne compte que la dépense d'énergie, pas le confort : un dispositif d'été dans un bâtiment "
           "non climatisé n'évite presque aucune dépense, son prix maximal est bas ou nul même s'il est utile ; son effet "
           "se lit dans le confort d'été, plus haut")


def prix_maximal(couts: Dict[str, Optional[Cout]], ordre: Sequence[str], euros: Dict[str, Optional[float]],
                 photovoltaique: Dict[str, dict], capteurs: Dict[str, dict], taux: Optional[float],
                 derive: Optional[float], retour_vise_ans: Optional[float]) -> Optional[dict]:
    """Jusqu'à quel prix chaque scénario, face au premier, se rembourse en `retour_vise_ans` ; None sans retour visé.

    Avec ou sans [scenario.cout] : prix maximal = gain net par an × N [D] ; actualisé (VAN nulle sur N ans) avec taux
    et dérive. Un gain net nul ou négatif ne donne aucun prix."""
    if retour_vise_ans is None or len(ordre) < 2:
        return None
    n = float(retour_vise_ans)
    reference, autres = ordre[0], list(ordre[1:])
    cout_ref = couts.get(reference) or Cout(0.0)
    depenses = _depenses([reference] + autres, euros, photovoltaique, capteurs)
    actualise = taux is not None and derive is not None
    rendu: Dict[str, dict] = {}
    for nom in autres:
        cout = couts.get(nom)
        entretien = _entretien_en_plus(cout, cout_ref)
        evitee = _evitee(depenses, reference, nom)
        gain = evitee - entretien if evitee is not None else None
        prix = actualise_ = remarque = None
        if gain is None:
            remarque = "aucun prix : dépense d'énergie inconnue"
        elif gain <= 0:
            remarque = AUCUN_PRIX
        else:
            prix = round(gain * n)
            if actualise and n >= 1:
                valeur = valeur_actuelle_nette(0.0, evitee, entretien, n, taux, derive)
                if valeur > 0:
                    actualise_ = round(valeur)
                else:
                    remarque = "aucun prix actualisé : pas d'économie nette une fois actualisée"
        rendu[nom] = {"depense_evitee_eur_an": round(evitee) if evitee is not None else None,
                      "entretien_en_plus_eur_an": round(entretien),
                      "entretien_donne": cout is not None and cout.entretien_eur_an is not None,
                      "gain_net_eur_an": round(gain) if gain is not None else None,
                      "prix_maximal_eur": prix, "prix_maximal_actualise_eur": actualise_, "remarque": remarque}
    dits: List[str] = []
    if any(euros.get(nom) is None for nom in [reference] + autres):
        dits.append(A_DEMANDER)
    dits.append(f"prix maximal : ce qu'un scénario peut coûter de plus que « {reference} » pour se rembourser en {n:g} ans "
                f"([energie] retour_vise_ans, donné) ; gain net par an × {n:g}, retour simple, sans actualisation ni "
                f"dérive [D] ; gain net = dépense d'énergie évitée - entretien en plus ; aucun coût n'est supposé")
    sans_entretien = [nom for nom in autres if not rendu[nom]["entretien_donne"]]
    if sans_entretien:
        dits.append("prix maximal, entretien non donné, compté nul : " + ", ".join(f"« {s} »" for s in sans_entretien)
                    + " ([scenario.cout] entretien_eur_an) ; un entretien en plus baisse ce prix")
    if cout_ref.entretien_eur_an:
        dits.append(f"l'entretien de « {reference} » se retranche de celui des autres scénarios")
    if actualise:
        dits.append(f"prix maximal actualisé : l'investissement qui rend nulle la valeur actuelle nette sur {n:g} ans, "
                    f"taux d'actualisation {taux:g}, dérive du prix de l'énergie {derive:g} par an, donnés ; l'entretien "
                    f"sans dérive, ni valeur résiduelle, ni remplacement, ni aide [D]"
                    + (f" ; une durée non entière compte ses années entières ({int(n)})" if n != int(n) else ""))
    else:
        dits.append("prix maximal actualisé non calculé : Rayflect ne suppose ni taux ni dérive ; donner dans [energie] "
                    "taux_d_actualisation et derive_du_prix_de_l_energie")
    dits.append(CONFORT)
    return {"reference": reference, "retour_vise_ans": n, "taux_d_actualisation": taux,
            "derive_du_prix_de_l_energie": derive, "scenarios": rendu, "hypotheses": dits}


def _demande(cle: str, quantite: float, usage: Optional[str]) -> dict:
    """Un coût de référence demandé, tel que resultats.json le rend : la mesure, sa quantité, son prix, sa source."""
    ref = references.REFERENCES[cle]
    return {"mesure": cle, "en_clair": ref.mesure, "quantite": quantite, "unite": ref.unite,
            "prix_unitaire_eur": {b: getattr(ref, b) for b in BORNES},
            "montant_eur": {b: round(quantite * getattr(ref, b)) for b in BORNES},
            "annee_des_prix": ref.annee_des_prix, "taxes": ref.taxes, "perimetre": ref.perimetre,
            "source": f"{ref.marque} {ref.source}, {ref.ou}",
            "emprunt": "; ".join(m for m in (references.emprunt(ref, usage), references.hors_classe(ref, quantite)) if m)
            or None}


def _dits_des_references(demandes: List[Tuple[str, float]], usage: Optional[str], couts: List[Optional[Cout]]) -> List[str]:
    """Ce que le compte rendu dit des coûts de référence : chaque prix cité, ce qui est emprunté, ce qui n'est pas fait."""
    dits = []
    vues: List[str] = []
    for cle, quantite in demandes:
        ref = references.REFERENCES[cle]
        if cle not in vues:
            vues.append(cle)
            prix = (f"{ref.median:g} € par {ref.unite}, une seule valeur"
                    + (f" ({ref.lecture})" if ref.lecture else "") if ref.une_seule_valeur else
                    f"{ref.bas:g} / {ref.median:g} / {ref.haut:g} € par {ref.unite} (quartile bas, médiane, quartile haut)")
            mots = [m for m in (references.emprunt(ref, usage),) if m]
            dits.append(f"coût de référence « {ref.mesure} » : {prix} {ref.marque} ; "
                        + (f"prix de {ref.annee_des_prix}" if ref.annee_des_prix is not None
                           else "année des prix non dite par la source")
                        + f", {ref.taxes} ; périmètre : {ref.perimetre} ; {ref.source}, {ref.ou}"
                        + "".join(f" ; {m}" for m in mots))
        dehors = references.hors_classe(ref, quantite)
        if dehors:
            dits.append(f"« {ref.mesure} » : {dehors}")
    annees = sorted({references.REFERENCES[c].annee_des_prix for c in vues} - {None})
    sans_annee = [references.REFERENCES[c].mesure for c in vues if references.REFERENCES[c].annee_des_prix is None]
    dits.append(f"prix de référence NON ACTUALISÉS : ceux de {' et de '.join(str(a) for a in annees) or 'aucune année dite'}"
                + (f" ; année non dite par la source pour {', '.join(sans_annee)}, jamais supposée" if sans_annee else "")
                + ", face aux prix de "
                "l'énergie de l'étude (rayflect.energie : leur date et leurs taxes sont dites plus haut) ; aucune "
                "des études citées ne donne de coefficient pour les porter à une autre année, et Rayflect n'en suppose "
                "aucun ; ce sont des citations, pas un devis")
    taxes = {references.REFERENCES[c].taxes.split()[0] if references.REFERENCES[c].taxes.startswith(("HT", "TTC"))
             else "taxes non dites" for c in vues}
    donnes = any(c is not None and c.investissement_eur > 0 for c in couts)
    if len(taxes) > 1 or donnes:
        dits.append("taxes mêlées : " + ", ".join(sorted(taxes)) + (" et investissement_eur donné (taxes non dites)"
                                                                     if donnes else "") + " s'additionnent tels quels [H]")
    dits.append("retour en fourchette : bas avec le quartile bas des prix de référence, haut avec le quartile haut ; une "
                "mesure à une seule valeur ne s'élargit pas ; la dépense évitée est la même aux 3 bornes [D] ; le coût "
                "de référence ne compte que les mesures demandées, ce que le scénario pose d'autre se donne dans "
                "investissement_eur")
    return dits


def dire(rendu: Optional[dict], en_tetes: Dict[str, str], prix: Optional[dict] = None) -> List[str]:
    """Le compte rendu : le retour en euros et le retour carbone côte à côte, un scénario par colonne ; avec le
    prix maximal (`prix_maximal`), ses lignes dans le même tableau, chaque scénario autre que la référence en colonne."""
    if not rendu and not prix:
        return []
    par = rendu["scenarios"] if rendu else {}
    plafonds = prix["scenarios"] if prix else {}
    noms = list(plafonds) if prix else list(par)

    def valeur(n: str, cle: str):
        v = (par.get(n) or {}).get(cle)
        return (plafonds.get(n) or {}).get(cle) if v is None else v

    def ligne(titre: str, cle: str) -> str:
        valeurs = [valeur(n, cle) for n in noms]
        return f"{titre:<40}" + "".join(f"{'' if v is None else v:>15}" for v in valeurs)

    if not rendu:
        lignes = ["", f"Prix maximal pour un retour en {prix['retour_vise_ans']:g} ans, face à « {prix['reference']} » "
                      "(aucun coût donné par l'étude)",
                  f"{'':<40}" + "".join(f"{en_tetes.get(n, n):>15}" for n in noms),
                  ligne("entretien en plus, € par an", "entretien_en_plus_eur_an"),
                  ligne("dépense d'énergie évitée, € par an", "depense_evitee_eur_an"),
                  ligne("gain net, € par an", "gain_net_eur_an")]
        return lignes + _dire_le_prix(prix, noms, ligne, [])

    fourchettes = any((par.get(n) or {}).get("fourchette") for n in noms)

    def bornes(titre: str, cle: str) -> str:
        valeurs = []
        for n in noms:
            f = ((par.get(n) or {}).get("fourchette") or {}).get(cle)
            valeurs.append("" if not f or f["bas"] is None and f["haut"] is None else
                           f"{'' if f['bas'] is None else f['bas']} à {'' if f['haut'] is None else f['haut']}")
        return f"{titre:<40}" + "".join(f"{v:>15}" for v in valeurs)

    d_ou = " (coûts donnés par l'étude et coûts de référence demandés)" if fourchettes else " (coûts donnés par l'étude)"
    lignes = ["", f"Retour sur investissement, face à « {rendu['reference']} »{d_ou}",
              f"{'':<40}" + "".join(f"{en_tetes.get(n, n):>15}" for n in noms),
              ligne("investissement en plus, €", "investissement_eur"),
              ligne("entretien en plus, € par an", "entretien_en_plus_eur_an"),
              ligne("dépense d'énergie évitée, € par an", "depense_evitee_eur_an"),
              ligne("gain net, € par an", "gain_net_eur_an"),
              ligne("retour simple, ans", "retour_simple_ans"),
              ligne("retour carbone, ans", "retour_carbone_ans")]
    if fourchettes:
        lignes[4:4] = [bornes("  fourchette, bas à haut, €", "investissement_eur")]
        lignes.insert(lignes.index(ligne("retour simple, ans", "retour_simple_ans")) + 1,
                      bornes("  fourchette, bas à haut, ans", "retour_simple_ans"))
    if any(valeur(n, "valeur_actuelle_nette_eur") is not None for n in noms):
        lignes += [ligne("durée de vie, ans", "duree_de_vie_ans"),
                   ligne("valeur actuelle nette, €", "valeur_actuelle_nette_eur")]
        if fourchettes:
            lignes.append(bornes("  fourchette, bas à haut, €", "valeur_actuelle_nette_eur"))
    if any(valeur(n, "ecart_puissance_requise_kw") for n in noms):
        lignes.append(ligne("puissance de générateur requise, écart kW", "ecart_puissance_requise_kw"))
    if prix:
        return lignes + _dire_le_prix(prix, noms, ligne, [(n, par[n]) for n in noms if n in par],
                                      rendu["hypotheses"])
    for n in noms:
        if par[n].get("remarque"):
            sans = "pas de retour simple : " if par[n].get("retour_simple_ans") is None else ""
            lignes.append(f"  - « {n} » : {sans}{par[n]['remarque']}")
    lignes += [f"  - {d}" for d in rendu["hypotheses"]]
    return lignes


def _dire_le_prix(prix: dict, noms: List[str], ligne: Callable[[str, str], str], retours: List[Tuple[str, dict]],
                  dits_du_retour: Sequence[str] = ()) -> List[str]:
    """Les lignes du prix maximal dans le tableau du retour, puis les remarques du retour et du prix, puis leurs
    hypothèses, sans redire ce que le retour a déjà dit."""
    n = prix["retour_vise_ans"]
    lignes = [ligne(f"prix maximal en {n:g} ans, simple, €", "prix_maximal_eur")]
    if prix["taux_d_actualisation"] is not None and prix["derive_du_prix_de_l_energie"] is not None:
        lignes.append(ligne(f"prix maximal en {n:g} ans, actualisé, €", "prix_maximal_actualise_eur"))
    for nom, retour in retours:
        if retour.get("remarque"):
            sans = "pas de retour simple : " if retour.get("retour_simple_ans") is None else ""
            lignes.append(f"  - « {nom} » : {sans}{retour['remarque']}")
    lignes += [f"  - « {nom} » : {prix['scenarios'][nom]['remarque']}" for nom in noms
               if prix["scenarios"][nom]["remarque"]]
    lignes += [f"  - {d}" for d in dits_du_retour]
    lignes += [f"  - {d}" for d in prix["hypotheses"] if d not in dits_du_retour]
    return lignes
