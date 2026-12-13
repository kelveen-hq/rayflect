"""Les séries horaires lues dans un fichier (ticket 24) : la consigne de chauffage (rayflect.consignes_horaires) et
l'albédo du sol (rayflect.exterieur), sans EnergyPlus. Ce que l'essai tient : la lecture et ses refus, le texte écrit
pour EnergyPlus, et le fichier d'étude qui les porte."""

import pytest

from rayflect import consignes_horaires as ch, etude, exterieur, extensions

LIEU = '''[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 2
vitrage_m2 = { S = 12.0, N = 8.0 }
[lieu]
latitude = 44.84
longitude = -0.57
'''


def _csv(tmp_path, valeurs, nom="serie.csv", colonne="valeur"):
    fichier = tmp_path / nom
    fichier.write_text(f"date,{colonne}\n" + "\n".join(f"{k},{v}" for k, v in enumerate(valeurs)) + "\n",
                       encoding="utf-8")
    return fichier


def _ecrire(tmp_path, texte):
    fichier = tmp_path / "etude.toml"
    fichier.write_text(texte, encoding="utf-8")
    return fichier


@pytest.fixture
def modele():
    pytest.importorskip("honeybee_energy")
    from honeybee_energy.load.setpoint import Setpoint
    from honeybee_energy.hvac.idealair import IdealAirSystem
    from honeybee_energy.schedule.ruleset import ScheduleRuleset
    import honeybee_energy.lib.scheduletypelimits as limites
    from rayflect.io import releve_par_chiffres as chiffres, releve_vers_honeybee

    releve = chiffres.lire(20, 10, niveaux=2, vitrage_m2={"S": 12.0, "N": 8.0})
    m, rendu = releve_vers_honeybee.convertir(releve, "pave")
    chaud = ScheduleRuleset.from_constant_value("chauffage", 19.0, limites.temperature)
    froid = ScheduleRuleset.from_constant_value("froid", 26.0, limites.temperature)
    for piece in m.rooms:
        piece.properties.energy.setpoint = Setpoint("consignes", chaud, froid)
        piece.properties.energy.hvac = IdealAirSystem(f"air_{piece.identifier}")
    return m, rendu


# --- La consigne horaire ------------------------------------------------------------------------------------

def test_une_consigne_se_lit_et_se_refuse_hors_de_0_a_40_degres(tmp_path):
    valeurs = [19.0 if 6 <= k % 24 < 22 else 16.0 for k in range(8760)]
    assert ch.lire(ch.ConsigneHoraire(str(_csv(tmp_path, valeurs)), "valeur")) == valeurs
    with pytest.raises(ValueError, match="heure 9 : 45 °C n'est pas une consigne"):
        ch.lire(ch.ConsigneHoraire(str(_csv(tmp_path, [19.0] * 8 + [45.0] + [19.0] * 8751)), "valeur"))
    with pytest.raises(ValueError, match="pas de colonne « c »"):
        ch.lire(ch.ConsigneHoraire(str(_csv(tmp_path, valeurs)), "c"))
    with pytest.raises(ValueError, match="rang d'un niveau"):
        ch.ConsigneHoraire("a.csv", "c", niveau=-1)


def test_la_consigne_remplace_le_chauffage_du_niveau_demande_et_garde_le_froid(tmp_path, modele):
    m, rendu = modele
    fichier = _csv(tmp_path, [18.0] * 8760)
    contexte = {"dossier": tmp_path / "scenario", "rendu": rendu, "scenario": "s"}
    assert ch.poser(m, ch.ConsigneHoraire(str(fichier), "valeur", niveau=1), contexte) == ""
    bas, haut = sorted(m.rooms, key=lambda p: rendu.etiquettes[p.identifier][0])
    assert bas.properties.energy.setpoint.heating_schedule.identifier == "chauffage"
    assert haut.properties.energy.setpoint.heating_schedule.identifier == "consigne_horaire_1"
    assert haut.properties.energy.setpoint.cooling_schedule.identifier == "froid"
    ecrit = (tmp_path / "scenario" / "consigne_horaire_1.csv").read_text(encoding="utf-8").splitlines()
    assert ecrit[0] == "consigne_c" and ecrit[1] == "18.0" and len(ecrit) == 8761
    assert "sur le niveau de rang 1 (1 pièce) : de 18,0 à 18,0 °C" in contexte["a_dire"][0]
    with pytest.raises(ValueError, match="en reçoit déjà une"):
        ch.poser(m, ch.ConsigneHoraire(str(fichier), "valeur", niveau=1), contexte)
    with pytest.raises(ValueError, match="aucun niveau de rang 5"):
        ch.poser(m, ch.ConsigneHoraire(str(fichier), "valeur", niveau=5), contexte)
    ch.poser(m, ch.ConsigneHoraire(str(fichier), "valeur", niveau=0), contexte)
    assert bas.properties.energy.setpoint.heating_schedule.identifier == "consigne_horaire_2"


def test_une_consigne_qui_atteint_celle_du_froid_est_refusee(tmp_path, modele):
    m, rendu = modele
    with pytest.raises(ValueError, match="atteint la consigne de froid"):
        ch.poser(m, ch.ConsigneHoraire(str(_csv(tmp_path, [26.0] * 8760)), "valeur"),
                 {"dossier": tmp_path, "rendu": rendu, "scenario": "s"})


def test_la_retouche_ecrit_le_planning_a_l_heure_normale_sans_son_chemin(tmp_path, modele):
    m, rendu = modele
    contexte = {"dossier": tmp_path / "scenario", "rendu": rendu, "scenario": "s"}
    pose = ch.ConsigneHoraire(str(_csv(tmp_path, [20.0] * 8760)), "valeur")
    ch.poser(m, pose, contexte)
    texte = m.to.idf(m, schedule_directory=str(tmp_path / "plannings"))
    assert "Schedule:File" in texte and "consigne_horaire_1" in texte
    retouche = ch.retoucher(texte, pose, contexte)
    assert ("Schedule:File,\n  consigne_horaire_1, Temperature, consigne_horaire_1.csv, 1, 1, 8760, Comma, No, 60, No;"
            in retouche)
    assert str(tmp_path / "plannings") not in retouche
    assert ch.retoucher(retouche, pose, contexte) == retouche            # une 2e retouche ne change rien
    with pytest.raises(ValueError, match="n'a pas été trouvé"):
        ch.retoucher("Version, 25.2;", pose, contexte)


def test_le_fichier_d_etude_lit_une_consigne_horaire_et_trouve_son_fichier(tmp_path):
    lue = etude.lire(_ecrire(tmp_path, LIEU + '''[[scenario]]
nom = "mesuré"
[[scenario.element]]
type = "consigne_horaire"
fichier = "mesures/consigne.csv"
colonne = "rdc_c"
niveau = 0
'''))
    pose = lue.scenarios[0].elements[0]
    assert pose == ch.ConsigneHoraire(str((tmp_path / "mesures" / "consigne.csv").resolve()), "rdc_c", 0)
    assert extensions.trouver(pose).nom == "consigne_horaire"


# --- L'albédo horaire ---------------------------------------------------------------------------------------

def test_l_albedo_horaire_se_lit_dans_un_fichier_ou_dans_la_meteo(tmp_path):
    lu = exterieur.albedo_horaire({"fichier": str(_csv(tmp_path, [0.2] * 4000 + [0.7] * 4760)), "colonne": "valeur"})
    assert lu.valeurs[0] == 0.2 and lu.valeurs[-1] == 0.7 and "colonne « valeur »" in lu.origine
    meteo = tmp_path / "m.epw"
    ligne = ",".join(["0"] * 32 + ["0.25", "0", "0"])
    meteo.write_text("\n".join(["en-tete"] * 8 + [ligne] * 8760) + "\n", encoding="utf-8")
    assert set(exterieur.albedo_horaire("meteo", meteo).valeurs) == {0.25}
    meteo.write_text("\n".join(["en-tete"] * 8 + [ligne.replace("0.25", "999")] * 8760) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="pas d'albédo à l'heure 1"):
        exterieur.albedo_horaire("meteo", meteo)


@pytest.mark.parametrize("donnee, attendu", [
    ("neige", "\"meteo\", ou une table"),
    ({"fichier": "a.csv"}, "donner fichier et colonne"),
    ({"fichier": "a.csv", "colonne": "a", "pas": 1}, "clés inconnues : pas"),
])
def test_un_albedo_horaire_mal_donne_dit_ce_qui_ne_va_pas(donnee, attendu):
    with pytest.raises(ValueError, match=attendu):
        exterieur.albedo_horaire(donnee)


def test_un_albedo_hors_de_0_a_1_est_refuse(tmp_path):
    with pytest.raises(ValueError, match="heure 2 : 1.5 n'est pas un albédo"):
        exterieur.albedo_horaire({"fichier": str(_csv(tmp_path, [0.2, 1.5] + [0.2] * 8758)), "colonne": "valeur"})


@pytest.mark.parametrize("sommets, vue", [
    ([0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1], 0.5),          # un mur
    ([0, 0, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1], 0.0),          # un toit plat, vu du dessus
    ([0, 0, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0], 1.0),          # un plancher, vu du dessous
])
def test_le_facteur_de_vue_vers_le_sol_suit_l_inclinaison(sommets, vue):
    assert exterieur._vue_du_sol([str(v) for v in sommets]) == pytest.approx(vue)


def test_l_albedo_horaire_eclaire_chaque_paroi_exterieure_par_son_inclinaison(tmp_path, modele):
    m, _rendu = modele
    texte = m.to.idf(m)
    parois = exterieur.parois_au_soleil(texte)
    murs = [n for n, v in parois if v == 0.5]
    assert len(murs) >= 8 and any(v == 0.0 for _n, v in parois)            # 8 murs, 2 baies au moins, le toit
    lu = exterieur.AlbedoHoraire(tuple([0.3] * 8760), "essai")
    ecrit = exterieur.texte_de_l_albedo_horaire(texte, lu, tmp_path / "scenario")
    ajout = ecrit[len(texte):]
    assert ajout.count("SurfaceProperty:LocalEnvironment,") == len(parois)
    assert ajout.count("SurfaceProperty:GroundSurfaces,") == len({v for _n, v in parois})
    assert "albedo_du_sol_horaire.csv, 1, 1, 8760, Comma, No, 60, No;" in ajout
    assert (tmp_path / "scenario" / "albedo_du_sol_horaire.csv").read_text(encoding="utf-8").startswith("albedo\n0.3\n")
    # Une paroi qui a déjà son environnement (un mur végétal) le garde.
    avec = texte + f"\nSurfaceProperty:LocalEnvironment,\n  modules_0, {murs[0]}, , dos_0, , ;\n"
    ajout = exterieur.texte_de_l_albedo_horaire(avec, lu, tmp_path / "scenario")[len(avec):]
    assert ajout.count("SurfaceProperty:LocalEnvironment,") == len(parois) - 1 and murs[0] + "," not in ajout
    with pytest.raises(ValueError, match="aucune paroi extérieure"):
        exterieur.texte_de_l_albedo_horaire("Version, 25.2;", lu, tmp_path)


def test_l_albedo_horaire_se_lit_dans_lieu_et_se_refuse_mal_donne(tmp_path):
    lue = etude.lire(_ecrire(tmp_path, LIEU + 'albedo_du_sol_horaire = { fichier = "albedo.csv", colonne = "a" }\n'))
    assert lue.albedo_du_sol_horaire == {"fichier": str((tmp_path / "albedo.csv").resolve()), "colonne": "a"}
    assert etude.lire(_ecrire(tmp_path, LIEU + 'albedo_du_sol_horaire = "meteo"\n')).albedo_du_sol_horaire == "meteo"
    with pytest.raises(etude.EtudeInvalide, match="albedo_du_sol_horaire"):
        etude.lire(_ecrire(tmp_path, LIEU + 'albedo_du_sol_horaire = 0.3\n'))


def test_l_albedo_horaire_est_dit_avec_ce_qui_le_suit():
    dit = exterieur.dire_l_albedo_horaire(exterieur.AlbedoHoraire(tuple([0.2] * 8000 + [0.8] * 760), "lu dans a.csv"))
    assert "de 0,20 à 0,80, 0,25 en moyenne ; lu dans a.csv" in dit and "le photovoltaïque gardent" in dit
