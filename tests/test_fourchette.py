"""La fourchette des occupants, sans EnergyPlus : ce que chaque point manœuvre, le classement, le format, l'opt-in.

La preuve par EnergyPlus est dans test_fourchette_energyplus.py.
"""

import copy
import json

import pytest

pytest.importorskip("honeybee_energy")
from rayflect import aeration, bso_occupants, etude, fourchette, horloge as horloges, hypotheses as hyp  # noqa: E402
from rayflect import protections_solaires as ps, resultats  # noqa: E402
from test_resultats import bilan_minimal  # noqa: E402

BUREAU = hyp.USAGES["bureau"]
HORLOGE = horloges.Horloge()
NUITS = aeration.Ouvrants(heures=(18, 8), aussi_en_occupation=True, assiduite=0.5)


def _ouvertes(fiche):
    return aeration.ouvertures(fiche, BUREAU, HORLOGE)[0]


def test_sans_la_cle_rien_ne_change():
    """L'opt-in : une étude sans la clé n'a ni fourchette ni point ; les ouvertures d'un élément sans
    `assiduite_en_occupation` sont celles d'avant la clé, heure par heure."""
    sans = etude.Etude(batiment={"longueur_m": 10.0}, scenarios=[etude.Scenario("a")])
    assert sans.fourchette_des_occupants is False and sans.point_des_occupants is None
    for fiche in (NUITS, aeration.Ouvrants(heures=(22, 6), aussi_en_occupation=True, part_des_occupants=0.37)):
        occupe = horloges.occupees(BUREAU, HORLOGE)
        plage = aeration.ouvertures(aeration.Ouvrants(heures=fiche.heures, assiduite=fiche.assiduite,
                                                      part_des_occupants=fiche.part_des_occupants), BUREAU, HORLOGE)[0]
        assert _ouvertes(fiche) == [1 if o else v for v, o in zip(plage, occupe)]
    # « toujours » rend les fenêtres de l'étude telles quelles : leur fichier ne change pas.
    de_l_etude = aeration.Ouvrants()
    assert fourchette.ouvrants(de_l_etude, "toujours") == de_l_etude
    assert not fourchette.ouvrants(de_l_etude, "toujours").a_son_planning


def test_jamais_ferme_tout_meme_en_occupation():
    for fiche in (NUITS, aeration.Ouvrants(), aeration.Ouvrants(loi="haldi_robinson_2009"),
                  aeration.Ouvrants(heures=(0, 24))):
        assert sum(_ouvertes(fourchette.ouvrants(fiche, "jamais"))) == 0


def test_mesure_prend_le_catalogue_la_nuit_et_le_jour():
    nuit = fourchette.ouvrants(NUITS, "mesure")
    assert nuit.part_des_occupants == fourchette.NUIT and nuit.la_assiduite == 1.0
    assert nuit.assiduite_en_occupation == fourchette.JOUR and nuit.la_assiduite_en_occupation == pytest.approx(0.60)
    valeurs = _ouvertes(nuit)
    occupe = horloges.occupees(BUREAU, HORLOGE)
    jours_occupes = {k // 24 for k, o in enumerate(occupe) if o}
    jours_ouverts = {k // 24 for k, (o, v) in enumerate(zip(occupe, valeurs)) if o and v == 1}
    assert len(jours_ouverts) == round(0.60 * len(jours_occupes))       # 60 % des jours occupés, sans hasard
    nuits = [v for v, o in zip(valeurs, occupe) if not o and v > 0]
    assert set(nuits) == {0.37}                                          # année sans canicule : 37 % chaque nuit
    jour = fourchette.ouvrants(aeration.Ouvrants(heures=(13, 18)), "mesure")
    assert jour.assiduite == fourchette.JOUR and jour.part_des_occupants is None
    sans_loi = fourchette.ouvrants(aeration.Ouvrants(loi="haldi_robinson_2009"), "mesure")
    assert sans_loi.loi is None and sans_loi.assiduite == fourchette.JOUR


def test_toujours_ouvre_chaque_occasion_et_garde_la_plage():
    toujours = fourchette.ouvrants(NUITS, "toujours")
    assert (toujours.la_assiduite, toujours.la_part, toujours.la_assiduite_en_occupation) == (1.0, 1.0, 1.0)
    assert toujours.heures == (18, 8) and toujours.aussi_en_occupation
    attendu = _ouvertes(aeration.Ouvrants(heures=(18, 8), aussi_en_occupation=True))
    assert _ouvertes(toujours) == attendu


def test_l_assiduite_en_occupation_se_controle():
    with pytest.raises(ValueError, match="aussi_en_occupation"):
        aeration.Ouvrants(heures=(18, 8), assiduite_en_occupation=0.5)
    with pytest.raises(ValueError, match="assiduite_en_occupation"):
        aeration.Ouvrants(heures=(18, 8), aussi_en_occupation=True, assiduite_en_occupation=1.5)
    with pytest.raises(ValueError, match="part de journees|part d|comportement"):
        aeration.Ouvrants(heures=(18, 8), aussi_en_occupation=True, assiduite_en_occupation="renoptim_nuit_canicule")


def test_les_bso_manuels_et_rien_d_autre():
    manuel = ps.BSO("occupants", population=(("jamais_baisse", 0.6), ("toujours_baisse", 0.4)))
    assert fourchette.element(manuel, "jamais").population == fourchette.BSO_JAMAIS
    assert fourchette.element(manuel, "mesure").population is None          # celle du dépôt, selon l'usage
    assert fourchette.element(manuel, "toujours").population == fourchette.BSO_TOUJOURS
    for autre in (ps.BSO("chaleur"), ps.Casquette(), ps.LamesPilotees()):
        assert fourchette.element(autre, "jamais") is autre


def test_a_chaque_occasion_baisse_au_soleil_quand_il_fait_chaud_et_releve_sinon():
    soleil = [300.0 if 8 <= k % 24 < 18 else 0.0 for k in range(8760)]
    chaud = [30.0] * 8760
    frais = [20.0] * 8760
    baisse = bso_occupants.parts_baissees(BUREAU, False, "a_chaque_occasion", soleil, chaud, horloge=HORLOGE)
    leve = bso_occupants.parts_baissees(BUREAU, False, "a_chaque_occasion", soleil, frais, horloge=HORLOGE)
    occupe = horloges.occupees(BUREAU, HORLOGE)
    assert max(leve) == 0.0
    au_soleil = [b for b, o, s in zip(baisse, occupe, soleil) if o and s > 0]
    assert au_soleil and min(au_soleil) == 1.0


def _etude(**cles):
    return etude.Etude(batiment={"longueur_m": 10.0}, fourchette_des_occupants=True, **cles)


def test_ce_qui_est_manoeuvre_se_dit_et_rien_ne_se_refuse():
    dits = fourchette.manoeuvres(_etude(scenarios=[
        etude.Scenario("tel quel"), etude.Scenario("nuits", [NUITS]),
        etude.Scenario("bso", [ps.BSO("occupants")]), etude.Scenario("casquette", [ps.Casquette()])]))
    assert dits[0] == "« tel quel » : fenêtres de l'étude en occupation"
    assert "remplacés : assiduite = 0.5" in dits[1] and "fenêtres de l'étude" not in dits[1]
    assert dits[2].startswith("« bso » : fenêtres de l'étude en occupation ; BSO manuels")
    fermee = _etude(fenetres="fermees", scenarios=[etude.Scenario("a"), etude.Scenario("c", [ps.Casquette()])])
    with pytest.raises(etude.EtudeInvalide, match="rien dans cette étude n'est manœuvré"):
        fourchette.calculer(fermee, "inutile", dire=lambda _t: None)


def test_l_etude_lit_sa_cle(tmp_path):
    texte = 'fourchette_des_occupants = {}\n[batiment]\nlongueur_m = 10.0\nlargeur_m = 8.0\nniveaux = 1\n'
    (tmp_path / "a.toml").write_text(texte.format("true"), encoding="utf-8")
    assert etude.lire(tmp_path / "a.toml").fourchette_des_occupants is True
    (tmp_path / "b.toml").write_text(texte.format('"oui"'), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="true ou false"):
        etude.lire(tmp_path / "b.toml")
    (tmp_path / "c.toml").write_text("fourchette = true\n" + texte.format("false"), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="clés inconnues : fourchette"):
        etude.lire(tmp_path / "c.toml")


@pytest.mark.parametrize("valeurs, tient", [
    ({"a": (1, 2, 3), "b": (4, 5, 6)}, True),
    ({"a": (1, 2, 3), "b": (1, 5, 6)}, True),                   # une égalité n'inverse rien
    ({"a": (1, 2, 3), "b": (0, 5, 6)}, False),
    ({"a": (5, 2, 3)}, True),
])
def test_le_classement_tient_ou_s_inverse(valeurs, tient):
    par_scenario = {s: dict(zip(fourchette.POINTS, v)) for s, v in valeurs.items()}
    rendu = fourchette.classement(par_scenario, "chauffage")
    assert rendu["tient"] is tient
    if not tient:
        assert rendu["inversions"][0] == {"a": "a", "b": "b", "a_mieux_quand": "mesure", "b_mieux_quand": "jamais",
                                          "ecart": 3}
        assert "« a » fait mieux que « b » comme mesuré (2 contre 5), moins bien personne ne manœuvre" in rendu["phrase"]


def _bilans():
    """Les bilans de 3 points, aux chiffres choisis : le chauffage tient, les heures chaudes s'inversent."""
    rendus = {}
    for point, chauffage, heures in (("jamais", (100, 100), (500, 500)), ("mesure", (110, 105), (400, 450)),
                                     ("toujours", (120, 108), (300, 280))):
        bilan = bilan_minimal()
        bilan["chauffage_kwh"] = dict(zip(("sans", "avec"), chauffage))
        bilan["heures_au_dessus_de_26"] = {"0 | rdc | entier": dict(zip(("sans", "avec"), heures))}
        rendus[point] = bilan
    return rendus


def test_la_fourchette_s_ecrit_au_format_et_se_dit(monkeypatch, tmp_path):
    rendus = _bilans()
    joues = []

    def calculer(joue, sortie, dire, suivre):
        joues.append((joue.point_des_occupants, sortie.name, [s.elements for s in joue.scenarios]))
        return copy.deepcopy(rendus[joue.point_des_occupants])

    monkeypatch.setattr(etude, "calculer", calculer)
    a_jouer = _etude(scenarios=[etude.Scenario("sans"), etude.Scenario("avec", [NUITS])])
    bilan = fourchette.calculer(a_jouer, tmp_path, dire=lambda _t: None)
    assert [(p, d) for p, d, _e in joues] == [("mesure", tmp_path.name), ("jamais", "occupants_jamais"),
                                              ("toujours", "occupants_toujours")]
    assert joues[1][2][1][0].la_assiduite == 0.0 and a_jouer.scenarios[1].elements[0] is NUITS   # le fichier reste
    assert resultats.erreurs(bilan) == []
    assert json.loads((tmp_path / "resultats.json").read_text(encoding="utf-8")) == bilan
    f = bilan["fourchette_des_occupants"]
    assert set(f["grandeurs"]) == {"chauffage_kwh", "heures_au_dessus_de_26"}      # ni froid ni degrés-heures ici
    assert f["grandeurs"]["chauffage_kwh"]["tient"] is True
    heures = f["grandeurs"]["heures_au_dessus_de_26"]
    assert heures["tient"] is False and heures["par_scenario"]["avec"] == {
        "jamais": 500, "mesure": 450, "toujours": 280, "dans_l_etendue": True}
    assert f["phrase"].startswith("Le classement des scénarios s'inverse dans la fourchette des occupants pour : heures")
    texte = etude.presenter(bilan)
    assert "La fourchette des occupants : la valeur mesurée, et l'étendue [jamais ; toujours]" in texte
    assert "[100 ; 120]" in texte and "hors de l'étendue" not in texte
    abime = copy.deepcopy(bilan)
    abime["fourchette_des_occupants"]["grandeurs"]["chauffage_kwh"]["par_scenario"]["sans"]["autre"] = 1
    assert any("clé hors du format" in e for e in resultats.erreurs(abime))


def test_le_froid_et_les_degres_heures_quand_l_etude_les_a():
    rendus = _bilans()
    for k, point in enumerate(fourchette.POINTS):
        rendus[point]["froid_kwh"] = {"sans": 50 + k, "avec": 40 + k}
        rendus[point]["confort_d_ete"] = {"pieces": {"0 | rdc | entier": {
            s: {"dh": dh, "heures": 1, "heures_plus_1": 0, "heures_plus_2": 0, "dh_nuit": None}
            for s, dh in (("sans", 400 - k), ("avec", 300 - k))}}, "periode": None, "comment": []}
    f = fourchette.assembler(rendus, ["« sans » : fenêtres de l'étude en occupation"])
    assert list(f["grandeurs"]) == ["chauffage_kwh", "froid_kwh", "dh", "heures_au_dessus_de_26"]
    assert f["grandeurs"]["froid_kwh"]["par_scenario"]["avec"] == {"jamais": 40, "mesure": 41, "toujours": 42,
                                                                   "dans_l_etendue": True}
    assert f["grandeurs"]["dh"]["tient"] and f["grandeurs"]["dh"]["par_scenario"]["sans"]["mesure"] == 399


def test_hors_de_l_etendue_se_dit():
    rendus = _bilans()
    rendus["mesure"]["chauffage_kwh"]["sans"] = 130
    f = fourchette.assembler(rendus, ["« sans » : fenêtres de l'étude en occupation"])
    assert f["grandeurs"]["chauffage_kwh"]["par_scenario"]["sans"]["dans_l_etendue"] is False
    assert any("hors de l'étendue" in ligne for ligne in fourchette.dire(f))


def test_l_etude_delegue_et_la_commande_a_son_option(monkeypatch, tmp_path):
    appels = []
    monkeypatch.setattr(fourchette, "calculer", lambda e, s, d, v: appels.append(e) or {"rendu": True})
    assert etude.calculer(_etude(scenarios=[etude.Scenario("a")]), tmp_path) == {"rendu": True}
    with pytest.raises(etude.EtudeInvalide, match="fourchette"):
        etude.proposer(_etude(scenarios=[etude.Scenario("a")]), tmp_path)
    from rayflect import cli

    (tmp_path / "e.toml").write_text('[batiment]\nlongueur_m = 10.0\nlargeur_m = 8.0\nniveaux = 1\n', encoding="utf-8")
    monkeypatch.setattr(etude, "presenter", lambda bilan: "compte rendu")
    assert cli.main(["etude", str(tmp_path / "e.toml"), "--fourchette", "--sortie", str(tmp_path / "s")]) == 0
    assert appels[-1].fourchette_des_occupants is True


# --- En option, la loi des bureaux non climatisés (Rijal et al. 2008) au point « mesure » ---

def test_l_option_des_bureaux_joue_la_loi_de_rijal_le_jour():
    assert fourchette.loi_des_bureaux("bureau", False, True)
    assert not fourchette.loi_des_bureaux("bureau", False)                       # le défaut : la part fixe
    assert not fourchette.loi_des_bureaux("bureau", True, True) and not fourchette.loi_des_bureaux("logement", False, True)
    de_l_etude = fourchette.ouvrants(aeration.Ouvrants(), "mesure", bureaux=True)
    assert (de_l_etude.loi, de_l_etude.la_assiduite, de_l_etude.part_des_occupants) == (fourchette.BUREAUX, 1.0, None)
    nuit = fourchette.ouvrants(NUITS, "mesure", bureaux=True)
    assert (nuit.part_des_occupants, nuit.loi, nuit.loi_en_occupation) == (fourchette.NUIT, None, fourchette.BUREAUX)
    assert nuit.la_assiduite_en_occupation == 1.0
    seuils = fourchette.ouvrants(aeration.Ouvrants(seuil_interieur_c=22.0), "mesure", bureaux=True)
    assert seuils.loi == fourchette.BUREAUX and seuils.seuil_interieur_c == hyp.OUVERTURE_T_INTERIEURE_MIN_C
    # Une plage « jour et nuit » : la loi aux heures occupées seules, le reste garde ses 60 % des jours et ses seuils.
    jour_et_nuit = fourchette.ouvrants(aeration.Ouvrants(heures=(0, 24), seuil_interieur_c=22.0), "mesure", bureaux=True)
    assert (jour_et_nuit.loi, jour_et_nuit.loi_en_occupation) == (None, fourchette.BUREAUX)
    assert jour_et_nuit.assiduite == fourchette.JOUR and jour_et_nuit.seuil_interieur_c == 22.0
    jour_et_occupation = fourchette.ouvrants(aeration.Ouvrants(heures=(6, 22), aussi_en_occupation=True), "mesure",
                                             bureaux=True)
    assert jour_et_occupation.assiduite == fourchette.JOUR and jour_et_occupation.loi_en_occupation == fourchette.BUREAUX
    # Les 2 bornes ne changent pas, et ne gardent pas la loi.
    for point in ("jamais", "toujours"):
        assert fourchette.ouvrants(NUITS, point, bureaux=True) == fourchette.ouvrants(NUITS, point)
        assert fourchette.ouvrants(nuit, point).loi_en_occupation is None
    # Sans l'option : le point mesuré de toujours.
    assert fourchette.ouvrants(aeration.Ouvrants(), "mesure").assiduite == fourchette.JOUR


def test_un_bureau_garde_la_part_fixe_sauf_avec_l_option():
    bureau = _etude(scenarios=[etude.Scenario("nuits", [NUITS])])
    assert fourchette.scenarios(bureau, "mesure")[0].elements[0].assiduite_en_occupation == fourchette.JOUR
    assert fourchette.scenarios(bureau, "mesure")[0].elements[0].loi_en_occupation is None
    option = _etude(scenarios=[etude.Scenario("nuits", [NUITS])], fourchette_bureaux_loi_de_rijal=True)
    assert fourchette.scenarios(option, "mesure")[0].elements[0].loi_en_occupation == fourchette.BUREAUX
    f = fourchette.assembler(_bilans(), ["x"], bureaux=True)
    assert "rijal" in f["definitions"]["mesure"] and "borne haute" in f["definitions"]["mesure"]
    assert "rijal" not in fourchette.assembler(_bilans(), ["x"])["definitions"]["mesure"]


def test_l_option_se_refuse_hors_d_un_bureau_non_climatise_et_dit_pourquoi(tmp_path):
    for cles, pourquoi in ((dict(fourchette_des_occupants=False), "sans fourchette"),
                           (dict(usage="logement"), "hors bureau"), (dict(climatisation=True), "sous climatisation")):
        with pytest.raises(etude.EtudeInvalide, match=f"fourchette_bureaux_loi_de_rijal : refusé {pourquoi}"):
            etude.Etude(batiment={"longueur_m": 10.0}, **{"fourchette_des_occupants": True, **cles},
                        fourchette_bureaux_loi_de_rijal=True)
    texte = ('fourchette_des_occupants = true\nfourchette_bureaux_loi_de_rijal = {}\n[batiment]\nlongueur_m = 10.0\n'
             'largeur_m = 8.0\nniveaux = 1\n')
    (tmp_path / "a.toml").write_text(texte.format("true"), encoding="utf-8")
    assert etude.lire(tmp_path / "a.toml").fourchette_bureaux_loi_de_rijal is True
    (tmp_path / "b.toml").write_text(texte.format('"oui"'), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="true ou false"):
        etude.lire(tmp_path / "b.toml")
