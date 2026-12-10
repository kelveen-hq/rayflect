"""Le poids des hypothèses lourdes prises par défaut : dit quand elles manquent, tu quand elles sont données."""

from rayflect import etude, hypotheses as hyp


def _lourdes(parois=hyp.Parois(), donnees=(), usage=None):
    return hyp.hypotheses_lourdes_non_donnees("1975_1988", parois, "H2", donnees, usage or {})


def test_tout_par_defaut_cite_les_5_hypotheses_lourdes():
    lignes = _lourdes()
    assert len(lignes) == 5
    assert lignes[0].startswith("hypothèse prise par défaut, faute d'être donnée : l'étanchéité à l'air. Elle pèse lourd "
                                "(divisée par 2 ou doublée : chauffage de -19 à +41 %")
    assert all("[D : verification/poids_des_hypotheses.py" in ligne for ligne in lignes)
    assert any("l'inertie. Elle pèse lourd (légère plutôt que lourde : chauffage +15 %, degrés-heures +115 %" in ligne
               for ligne in lignes)


def test_une_hypothese_donnee_n_est_plus_citee():
    donnees = hyp.Parois(n50=3.0, u_mur=0.4, isolant_du_toit_cm=10.0, inertie="lourde")
    lignes = _lourdes(donnees, donnees=("n50", "u_mur", "isolant_du_toit_cm", "inertie"), usage={"apports_w_m2": 15.0})
    assert lignes == []


def test_le_plancher_ne_pese_pas_assez_pour_etre_cite():
    assert all("plancher" not in ligne for ligne in _lourdes())


def test_l_etude_garde_les_cles_de_parois_ecrites(tmp_path):
    fichier = tmp_path / "etude.toml"
    fichier.write_text('usage = "bureau"\n[batiment]\nlongueur_m = 10.0\nlargeur_m = 10.0\n[parois]\ninertie = "legere"\n',
                       encoding="utf-8")
    assert etude.lire(fichier).parois_donnees == ("inertie",)


def test_les_poids_de_la_note_de_confiance_sont_tous_mesures():
    from rayflect.io import confiance

    assert all(source.startswith("[D : verification/poids_des_hypotheses.py")
               for _poids, source in confiance.POIDS_DES_VALEURS_CLES.values())
    # Le poids d'une valeur est le plus grand écart, du chauffage ou des degrés-heures, de ses variantes (÷2 ou ×2).
    poids = {nom: p for nom, (p, _s) in confiance.POIDS_DES_VALEURS_CLES.items()}
    assert poids["hauteur"] == 0.94 and "sur le chauffage" in confiance.POIDS_DES_VALEURS_CLES["hauteur"][1]
    assert poids["vitrage"] == 0.19 and "sur les degrés-heures" in confiance.POIDS_DES_VALEURS_CLES["vitrage"][1]
    assert poids["usage"] == 1.02                                                     # apports ×2 : +102 % en été
    assert poids["année de construction"] == 1.20                                     # 0,47 + 0,32 + 0,41, au chauffage
    assert poids["position"] == 0.01                                                  # 111 m : moins de 1 %
