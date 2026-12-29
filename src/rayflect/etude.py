"""Une étude : une maquette, un lieu, un usage, et des scénarios de protection à comparer.

Une étude s'écrit dans un fichier TOML, pour être rejouée et partagée telle quelle :

    maquette = "ecole.ifc"              # chemin relatif au fichier d'étude ; ou un plan .dxf, ou un bâtiment
                                        # commun .json (voir rayflect.io.lecture_batiment_commun)
    usage = "enseignement"              # bureau, enseignement, logement, sante, activite, hebergement, commerce ou
                                        # industrie_3x8
    periode = "1975_1988"               # période de construction, voir rayflect.hypotheses
    fenetres = "ouvrables"              # fermees, ouvrables ou nuit
    type_d_ouvrant = "francaise"        # francaise (le défaut), anglaise, italienne, soufflet, oscillo_battant ou
                                        # coulissant : l'aire que l'ouvrant libère, Th-BCE tableau 44 (rayflect.aeration)
    zones = false                       # découper les grands plateaux en zones de façade et noyau
    planchers_adiabatiques = false      # true : le plancher entre 2 niveaux chauffés ne conduit pas la chaleur,
                                        # le calcul d'avant le ticket 30 ; par défaut il la conduit
    voisins = true                      # entourer le bâtiment de ceux de la BD TOPO (France)
    fourchette_des_occupants = false    # true : chaque scénario joué 3 fois, jamais, mesuré, toujours (rayflect.fourchette)
    fourchette_bureaux_loi_de_rijal = true  # en option : un bureau non climatisé joue au point mesuré la loi de
                                            # Rijal et al. 2008, à la place des 60 % des jours ouverts ; le chauffage
                                            # en sort en borne haute (rayflect.fourchette)

    [lieu]
    adresse = "12 rue des Écoles, Bordeaux"     # ou latitude = 44.84 et longitude = -0.57

    [ventilation]
    double_flux = false
    surventilation = false
    # recuperation = 0.5                # avec double_flux = true : l'échangeur, de 0 à 1 (exclu) ; sans cette clé, 0,73,
                                        # le minimum du règlement (UE) n° 1253/2014 ; une autre clé est refusée

    [[scenario]]
    nom = "sans"

    [[scenario]]
    nom = "casquettes de 1,2 m et toit clair"
    [[scenario.element]]
    type = "casquette"
    profondeur_m = 1.2
    [[scenario.element]]
    type = "toit"
    absorption_solaire = 0.35

Sans maquette ni plan, le bâtiment se décrit par ses chiffres, à la place de `maquette` :

    [batiment]
    longueur_m = 30.0
    largeur_m = 12.0
    niveaux = 3
    hauteur_d_etage_m = 3.2                 # ou une par niveau : hauteurs_d_etage_m = [3.5, 3.0, 3.0]
    azimut_avant_deg = 180                  # vers où regarde la façade avant, un des 2 grands côtés
    vitrage_m2 = { S = 60.0, N = 30.0 }     # pour tout le bâtiment, par orientation
    # et au besoin : allege_m, hauteur_de_baie_m, largeur_de_baie_m
    niveaux_non_chauffes = [0]              # un atelier non chauffé sous les bureaux
    mitoyennes = ["E"]                      # la façade est touche un voisin
    [[batiment.baie]]                       # ou des baies une par une (après les clés de [batiment]) : une
    nom = "porte-fenêtre du séjour"         # orientation qui en a n'a qu'elles, vitrage_m2 garde les autres
    orientation = "O"
    niveau = 0                              # le rang, 0 pour le plus bas
    largeur_m = 1.23                        # et hauteur_m ; ou aire_m2 seule, à hauteur_de_baie_m
    hauteur_m = 1.54
    # allege_m (celle de [batiment] sinon), position_m (bord gauche vu du dehors, depuis le bout gauche de la
    # façade ; réparties régulièrement sinon), nombre, u_vitrage et g_vitrage (baie entière ; ceux de [parois] sinon)

Un toit à 2 pans fait du dernier niveau des combles chauffés sous les rampants (pignons, murs d'égout, 2 pans) ; sa
hauteur vient du toit, et hauteurs_d_etage_m ne donne alors que les niveaux du dessous :

    [batiment.toit]                         # avant les [[batiment.baie]]
    pente_deg = 30                          # de 0 (un toit plat à la hauteur d'égout) à moins de 60
    faitage = "longueur"                    # le faîtage le long de longueur_m (le défaut) ou de largeur_m
    hauteur_d_egout_m = 0.6                 # le mur d'égout, au-dessus du plancher des combles ; 0 par défaut
    [[batiment.baie]]                       # un châssis de toit
    nom = "châssis du séjour"
    paroi = "toit"                          # dans le pan qui regarde vers son orientation
    orientation = "S"
    largeur_m = 1.24                        # le long de l'égout
    hauteur_m = 1.20                        # dans la pente
    allege_m = 1.73                         # depuis l'égout, dans la pente ; au milieu du rampant sans elle
    position_m = 2.40                       # bord gauche vu du dehors, le long de l'égout
    # Les combles n'ont que leurs baies données. Un châssis de toit se vise par son nom (une orientation désigne
    # une façade) : bso, lames_pilotees, fermeture ou store_toile ; casquette, joues et lames fixes sont refusées.

Une protection ou une fermeture se pose aussi par niveau ou par baie donnée (casquette, joues, lames, bso, fermeture,
store_toile) : `niveaux = [0]` (les rangs) s'ajoute aux orientations ; `baies = ["porte-fenêtre du séjour"]` vise des
baies données par leur nom, quelle que soit leur orientation. Une fermeture se ferme à toute heure avec
`en_permanence = true`.

Le sol, le vent sur les parois et la météo se règlent aussi :

    convection_exterieure = "iso_6946"      # energyplus (le défaut) ou iso_6946 : h = 4 + 4 v
    terrain = "Suburbs"                     # ce qui freine le vent autour du bâtiment : Country (dégagé), Suburbs,
                                            # City (le défaut), Ocean ou Urban

    [sol]                                   # sans [sol] ni local : Ue de la 3CL sur terre-plein contre air_amorti
    temperatures_c = [10, 10, 11, 13, 15, 17, 18, 18, 17, 15, 12, 11]    # de janvier à décembre
    # ou : loi = "constante" avec temperature_c = 18.0, ou loi = "air_amorti" ; [sol] donné, le plancher garde son
    # Upb (le calcul d'avant le 19/12/2026 : loi = "constante" seule). Voir rayflect.exterieur, LE DÉFAUT

    [local_sous_le_plancher]                # à la place de [sol] : une cave, un vide sanitaire, un parking
    nom = "cave"                            # ce qu'est le local, pour le compte rendu
    temperature_c = 12.0                    # une constante ; ou temperatures_c = [12 valeurs, janvier à décembre] ;
                                            # ou fichier = "cave.csv" et colonne = "temperature_c" (8 760 heures,
                                            # heure normale, le format d'apport_horaire)
    resistance_superficielle_m2k_w = 0.04   # facultatif : l'échange sous le plancher (0,04 par défaut, [D])

    [lieu]
    meteo = "bordeaux_2019.epw"             # un fichier météo donné, à la place de l'année type de PVGIS
    climat = "futur"                        # type (le défaut), une année réelle (2022), ete_le_plus_chaud
                                            # (depuis 2000), futur (une année ordinaire de 2040-2049) ou
                                            # futur_chaud (l'été le plus chaud, décalé vers 2040-2049) ;
                                            # type_mesuree : 12 mois réels de 2010-2024 à la station Météo-France
                                            # la plus proche, choisis selon EN ISO 15927-4, la température à la
                                            # station la plus proche par défaut (rayflect.io.annee_type_mesuree) ;
                                            # une liste les compare : ["type", "futur", "futur_chaud"]
    source_de_l_annee_reelle = "station"    # avec climat = 2022 : open_meteo (le défaut, gratuit
                                            # pour un usage non commercial seulement) ou station (mesurée par la
                                            # station Météo-France la plus proche, complétée par NASA POWER ;
                                            # rayflect.io.annee_mesuree) ; les autres climats restent sur Open-Meteo
    temperature_a_la_station_la_plus_proche = false  # avec la source station ou type_mesuree, vrai par défaut : la
                                            # température de
                                            # l'air à la station la plus proche qui la mesure (souvent celle du
                                            # centre-ville, sans rayonnement), le reste à la station complète ;
                                            # faux : tout à la station complète (souvent l'aéroport)
    heure_des_horaires = "legale"           # l'heure des occupants : legale (le défaut, heure d'été comprise) ou
                                            # normale (celle de la météo toute l'année) ; la météo et le soleil
                                            # restent à l'heure normale (rayflect.horloge)
    jours_feries = true                     # les 11 jours fériés fermés, en France, pour un usage aux jours ouvrés
    albedo_du_sol = 0.16                    # la part du soleil que le sol renvoie vers les façades, de 0 à 1, la même
                                            # les 12 mois ; sans cette clé EnergyPlus garde 0,2 (rayflect.exterieur)
    albedo_du_sol_horaire = { fichier = "albedo.csv", colonne = "albedo" }   # ou "meteo" : la colonne d'albédo de la
                                            # météo ; heure par heure, sur les parois extérieures seulement : la
                                            # lumière du jour et le photovoltaïque gardent albedo_du_sol (rayflect.exterieur)
    fuseau = "Europe/Berlin"                # hors de France, pour avoir l'heure d'été : le fuseau IANA du lieu
    annee_du_calendrier = 2019              # l'année des week-ends, des jours fériés et de l'heure d'été ; par
                                            # défaut celle de la météo quand elle en a une seule (une année
                                            # réelle, ete_le_plus_chaud, futur_chaud), sinon 2017, la convention
                                            # (rayflect.horloge)
    vacances_scolaires = true               # enseignement : fermé pendant les vacances de sa zone, chauffé à 7 °C
                                            # (RE2020) ; false : l'ancien comportement, fermé du 7 juillet au 31 août
    zone_scolaire = "B"                     # A, B ou C ; par défaut déduite du département (son académie)

Le carbone des matériaux ajoutés se règle (rayflect.carbone) :

    [carbone]
    facteurs = { aluminium = 2.3 }          # kg CO2e par kg, pour un matériau fait autrement
    masses_kg_m2 = { bois = 18.0 }          # kg par m² de protection
    facteurs_m2_r = { fibre_de_bois = 2.3 } # un isolant : kg CO2e par m² et par m².K/W
    materiaux = { casquette = "bois" }      # et dans un scénario : [scenario.carbone], ou carbone_kg = 950

Le retour sur investissement d'un scénario se compte sur le coût que l'étude donne (rayflect.rentabilite) ; aucun coût,
aucun taux, aucune dérive n'est supposé, et sans [scenario.cout] rien n'est rendu :

    [scenario.cout]
    investissement_eur = 12000              # obligatoire dans la table ; entretien_eur_an, duree_de_vie_ans
    # et dans [energie], pour la valeur actuelle nette, par exemple : taux_d_actualisation = 0.04 et
    # derive_du_prix_de_l_energie = 0.02 (fractions par an, à choisir soi-même)

La question se retourne sans aucun coût : jusqu'à quel prix un scénario se rembourse-t-il en N ans, face au premier ?
Le prix maximal sort pour chaque scénario, gain net par an × N, et actualisé avec taux et dérive (rayflect.rentabilite) ;
il ne compte que l'énergie, pas le confort :

    [energie]
    retour_vise_ans = 20                    # plus de 0 et 100 au plus ; [scenario.cout] peut alors ne donner que
                                            # entretien_eur_an, qui baisse ce prix

Des coûts de référence publiés (ADEME, CSTB, Plante & Cité ; non actualisés, année dite ou « non dit »)
se demandent mesure par mesure, avec la quantité que l'étude donne ; le retour sort alors en fourchette
(rayflect.couts_de_reference) :

    [scenario.cout]
    prix_de_reference = { isolation_murs_par_l_exterieur_m2 = 420, fenetres = 24 }

Les 8 usages suivent les scénarios conventionnels de la RE2020 (rayflect.hypotheses) : bureau, enseignement (primaire,
fermé pendant les vacances scolaires de sa zone), logement (collectif), sante (établissement sanitaire avec
hébergement, occupé jour et nuit), activite (industrie ou artisanat de 8 h à 18 h : atelier, entrepôt chauffé, sans
apport de procédé), hebergement (hôtel, partie nuit des chambres), commerce (du lundi au samedi, de 7 h à 22 h) et
industrie_3x8 (industrie ou artisanat occupé jour et nuit, sans apport de procédé). L'usage se règle, quand on en sait plus
que ses valeurs par défaut (les machines d'un atelier : apports_w_m2, un élément `appareil` ou `apport_horaire`) :

    [usage_regle]
    apports_w_m2 = 12.0                     # en occupation
    air_neuf_m3_h_m2 = 1.5
    heures = [8, 19]
    chauffage_c = 20.0                      # ou une température mesurée du catalogue : "cnl2_chambre_hiver", ou
                                            # "cnl2_chambre_hiver:p90" (rayflect.comportements), mesurée en logement
    chauffage_reduit_c = 16.0               # hors occupation
    air_neuf_reduit_m3_h_m2 = 0.5           # hors occupation ; sans cela l'air neuf est coupé
    air_neuf_avance_h = 2                   # mis en marche 2 heures avant l'occupation
    air_neuf_maintien_h = 1                 # maintenu 1 heure après
    froid_reduit_c = "re2020"               # avec climatisation = true : le froid en occupation seule, 30 °C hors
                                            # occupation (RE2020, Th-BCE 2020 p. 24 et 25), ou une consigne en °C, de
                                            # froid_c à 50 (aucun froid hors occupation) ; sans cette clé, la consigne
                                            # de froid tient à toute heure, nuit et week-end compris
    chauffage_vacances_c = 12.0             # enseignement : le chauffage pendant les vacances scolaires ; sans cette
                                            # clé, 7 °C, le réduit long de la RE2020 (Th-BCE 2020 p. 24)
    # et : froid_c, part_hors_occupation, jours_ouvres_seuls, ferme_l_ete

La maquette peut aussi être un plan DXF. Ce qu'un plan en 2D ne dit pas se donne alors dans [plan] :

    maquette = "rdc.dxf"
    [plan]
    etages = ["etage.dxf", "etage.dxf"]     # les niveaux au-dessus, du bas vers le haut
    hauteur_d_etage_m = 3.2
    allege_m = 1.0
    hauteur_de_baie_m = 1.4
    nord_deg = 15                           # angle du nord par rapport au haut du dessin, sens horaire
    # et au besoin : unite = "mm", calques_murs = ["GO"], calques_baies = ["MEN_EXT"], calque_emprise = "EMPRISE"

Le bâtiment se décrit plus finement, et ses besoins se convertissent en énergie, en CO2 et en euros :

    climatisation = true                    # refroidi à 26 °C : le résultat devient un besoin de froid en kWh ; à toute
                                            # heure, sauf avec [usage_regle] froid_reduit_c (en occupation seule) ; les
                                            # fenêtres restent fermées tant qu'il fait plus chaud dehors que la consigne
                                            # de froid (rayflect.aeration)
    fenetres_ouvertes_sous_climatisation = true     # l'ancienne règle : les seuils de la RE2020 seuls, même quand il
                                            # fait plus chaud dehors que la consigne de froid
    consigne = "ressentie"                 # air (le défaut) ou ressentie : ce que le thermostat tient
    emetteur = "radiateurs_a_eau"           # l'émetteur de chauffage, voir rayflect.emetteur.EMETTEURS : soufflage
                                            # (0), convecteurs_electriques (0,1), radiateurs_a_eau (0,3),
                                            # plancher_chauffant (0,5), panneaux_rayonnants (0,67), tubes_radiants
                                            # (0,9) ; sans cette clé, l'émetteur type de l'usage
    part_rayonnante = 0.25                  # ou la part rayonnante seule, de 0 à 1 ; elle prime sur celle de l'émetteur

    [parois]                                # tout ce qui n'est pas donné vient de la période de construction
    isolation_des_murs = "interieure"       # aucune, interieure ou exterieure
    isolant_des_murs_cm = 10
    isolant_du_toit_cm = 20
    vitrage = "double_peu_emissif"          # simple, double, double_peu_emissif, triple, controle_solaire
    inertie = "lourde"                      # lourde ou legere
    # ou directement : u_mur, u_toit, u_plancher, u_vitrage, g_vitrage, n50 ; u_plancher est un Upb, la dalle
    # seule : sans [sol] ni local, il passe par le tableau Ue de la 3CL du terre-plein (rayflect.exterieur)
    absorption_interieure = 0.3             # facultatif : la face intérieure de toutes les parois opaques
    [[parois.paroi]]                        # facultatif : un mur, un toit ou un plancher donné par ses couches
    quoi = "mur"                            # mur, toit ou plancher
    nom = "brique isolée par l'extérieur"
    [[parois.paroi.couches]]                # une table par couche, de l'intérieur vers le dehors ; ou u = 0.25
    nom = "brique"                          # dans [[parois.paroi]], à la place des couches
    epaisseur_m = 0.24
    conductivite_w_m_k = 0.68
    masse_volumique_kg_m3 = 1700
    chaleur_massique_j_kg_k = 1000          # une lame d'air : nom et resistance_m2k_w seuls
    # avant ses couches, la paroi peut dire : u_source = 0.24 (dit à côté du U recalculé) ; orientations = ["N"]
    # (murs) et niveau = 0, pour ces faces seulement ; absorption_exterieure, absorption_interieure ; rsi_m2k_w,
    # rse_m2k_w (sinon NF EN ISO 6946)
    # Sans orientation ni niveau, la paroi remplace u_mur (u_toit, u_plancher) et l'isolant en cm, refusés avec elle ;
    # une face prend la paroi la plus précise qui la vise. Voir rayflect.hypotheses, UNE PAROI DONNÉE.

    [[air_entre_niveaux]]                   # de l'air qui passe d'un niveau à l'autre (rayflect.air_entre_niveaux)
    nom = "trappe des combles"
    niveaux = [0, 1]                        # 2 niveaux voisins, le bas d'abord ; une zone par niveau
    largeur_m = 0.57                        # une trémie : le débit suit l'écart de température (Cooper 1989), quand
    longueur_m = 1.39                       # le bas est plus chaud ; ou aire_m2 seule (carrée) ; ou debit_m3_h, le
    # même débit dans les 2 sens à toute heure ; profondeur_m se dit, son effet n'est pas repris

    [ponts_thermiques]                      # les ponts thermiques sont comptés par défaut (rayflect.ponts_thermiques,
                                            # 3CL §3.4) ; ponts_thermiques = false, avant toute table, rend l'ancien
                                            # calcul, sans eux ; cette table dit ce qu'on en sait
    logements = 16                          # un immeuble de logements : la longueur forfaitaire des refends ; sans
                                            # elle, les refends ne sont pas comptés et le compte rendu la demande
    # et au besoin : murs, plancher_bas, plancher_haut ("non_isole", "iti", "ite", "itr" pour les murs),
    # menuiseries ("nu_exterieur", "tunnel", "nu_interieur"), dormant_cm (5 ou 10), retour_d_isolant,
    # plafond_de_la_norme = false (après 2012, ne pas borner les ponts par la RT2012 ou la RE2020)
    # Ou, d'après une étude de ponts, la liste des liaisons, qui remplace les forfaits de la 3CL :
    # dimensions = "exterieures"            # à dire : interieures ou exterieures, les ψ en dépendent
    # [[ponts_thermiques.liaison]]
    # nom = "angles sortants"
    # psi_w_m_k = -0.095
    # regle = "angles_sortants"             # ou longueur_m ; règles : ponts_thermiques.REGLES ; niveau, orientations
    # vers = "dehors"                       # dehors, sol, local (le local sous le plancher)
    # [[ponts_thermiques.ponctuel]]
    # nom = "poteaux"
    # chi_w_k = 0.656
    # nombre = 4
    # vers = "local"

    [energie]                             # sans cette table, le résultat reste en besoins
    chauffage = "gaz"                       # gaz, gaz_ancien, fioul, propane, bois, electrique, pac,
                                            # reseau_de_chaleur
    # rendement_chauffage = 0.92, rendement_climatisation = 3.2
    # prix_chauffage_eur_kwh = 0.11, prix_electricite_eur_kwh = 0.19    (sinon : Eurostat, électricité et gaz)
    # tarif_du_surplus_eur_kwh = ...        le prix payé pour le surplus photovoltaïque ; aucun n'est supposé
    # facteur_chauffage_kgco2_kwh = 0.12    (réseau de chaleur, ou hors de France)
    # pays = "FR"
    # Ou une installation décrite (rayflect.systemes) : chauffage = "pac_air_eau", "pac_air_air",
    # "chaudiere_gaz_condensation"... (systemes.GENERATEURS), puis :
    # [energie.installation]
    # emetteur = "radiateurs"               # radiateurs_basse_temperature, plancher_chauffant, soufflage...
    # puissance_generateur_kw = 12          # PAC : à +7 °C dehors (et 35 °C de départ pour l'air-eau) ; sinon
                                            # dimensionnée sur la référence
    # puissance_par_la_convention = true    # PAC air-eau : la convention de la Th-BCE (un majorant) prise pour le calcul,
                                            # au lieu de la régression sur des machines certifiées
    # puissance_par_la_courbe_air_air = true  # PAC air-eau : l'ancienne courbe d'une PAC air-air, avant le 10/12/2026
    # scop = 3.2, temperature_de_depart_c = 55, annee_du_generateur = 2018, reseau = "collectif"
    # climatiseur = "split"                 # vrv, eau_glacee : EER de l'heure ; seer = 6.0

Un scénario peut aussi changer le bâtiment lui-même, pour mesurer un choix de conception :

    [[scenario]]
    nom = "façade sud en bandeau vitré, triple vitrage"
    [scenario.parois]                       # les mêmes clés que [parois] ; ce qui n'est pas donné vient de l'étude
    vitrage = "triple"
    [[scenario.element]]
    type = "facade"
    orientations = ["S"]
    part_vitree = 0.6                       # ou baies_fois = 1.5 : l'aire de chaque baie multipliée

Un scénario change aussi l'air : les fenêtres qu'on ouvre (rayflect.aeration) et la ventilation mécanique.
Chacun de ces 2 éléments vaut pour tout le bâtiment et remplace, dans son scénario, le réglage de l'étude.

    [[scenario]]
    nom = "fenêtres ouvertes la nuit, en traversant"
    [[scenario.element]]
    type = "ouvrants"
    heures = [22, 6]                        # sans cette clé : aux heures d'occupation ; [0, 24] : jour et nuit
    traversant = true                       # des ouvrants sur 2 façades, et rien entre elles
    assiduite = 0.5                         # 1 nuit sur 2 ; sans cette clé, chaque jour (rayflect.aeration)
    aussi_en_occupation = true              # et aux heures d'occupation, chaque jour, comme l'étude

Un comportement mesuré se donne par son nom (rayflect.comportements), et le compte rendu cite sa source :

    [[scenario.element]]
    type = "ouvrants"
    heures = [22, 6]
    part_des_occupants = "renoptim_nuit_ete_classique"  # 37 % des fenêtres ouvertes la nuit (logement) ; ou un nombre
    # à l'essai : loi = "haldi_robinson_2009"   la part trouvée ouverte selon la température du dehors (bureaux) ;
    # traduite en aire ouverte [H], elle surestime l'air d'hiver (rayflect.aeration)

Un scénario peut avoir sa consigne de chauffage, un nombre ou une température mesurée du catalogue :

    [[scenario]]
    nom = "chauffé comme le parc"
    chauffage_c = "cnl2_chambre_hiver"      # 18,9 °C mesurés dans les chambres en hiver (CNL2) ; ou ":p10", ":p90"...

La part des fenêtres ouvertes la nuit peut suivre la canicule : `part_des_occupants = "renoptim_nuit_selon_canicule"`
(37 % les nuits ordinaires, 50 % les nuits de canicule). Le compte rendu de la météo dit toujours combien de jours de
canicule porte la météo jouée, par les indicateurs biométéorologiques du département, seuils de 2005
(rayflect.canicule) ; une année type n'en porte d'ordinaire aucun.

Les BSO manœuvrés par les occupants suivent une population de comportements sourcée (config/system_constants.py) ;
l'étude peut donner la sienne :

    [[scenario.element]]
    type = "bso"
    pilotage = "occupants"
    population = [["jamais_baisse", 0.65], ["toujours_baisse", 0.35]]    # parts des baies, qui somment à 1
    # et : orientations, part_ouvrable, part_de_hauteur, seuil_interieur_c, exterieur_minimal_c, ecart_minimal_k

    [[scenario]]
    nom = "double flux et surventilation de nuit"
    [[scenario.element]]
    type = "ventilation"
    double_flux = true
    surventilation_vol_h = 4.0

L'idée fausse, ouvrir l'après-midi même quand il fait plus chaud dehors, se dit avec les mêmes clés : heures =
[13, 18] et ecart_minimal_k = -50 (exemples/comportements).

Un appareil qui chauffe les locaux à heures fixes se décrit en quelques clés (rayflect.appareils), sans fichier
de 8 760 heures ; plusieurs se posent dans un scénario, avec ou sans `apport_horaire` :

    [[scenario.element]]
    type = "appareil"
    nom = "four"                            # pour le compte rendu, qui dit aussi les kWh apportés dans l'année
    puissance_w = 2500                      # à donner : la chaleur cédée aux locaux quand il marche
    heures = [19, 21]                       # à l'heure des occupants ; [22, 6] passe minuit
    # et : jours (tous, ouvres, week_end), mois = [6, 8], niveau, part_radiative

Un ventilateur de plafond (rayflect.ventilateur_de_plafond) ne refroidit pas l'air : sa chaleur entre dans le calcul,
et les degrés-heures « avec l'air en mouvement » relèvent le seuil d'inconfort de ses heures de marche (NF EN 16798-1 :
1,2 K dès 0,6 m/s d'air au poste), à côté des degrés-heures sans lui, qui restent ceux de la température opérative.
Son électricité entre dans la dépense du scénario avec une table [energie] :

    [[scenario.element]]
    type = "ventilateur_de_plafond"
    puissance_w = 40                        # à donner : électrique, par appareil
    vitesse_d_air_m_s = 0.9                 # au poste ; 0,6 par défaut [H]
    # et : nombre (1 par 15 m² couverts sinon), part_couverte, temperature_de_marche_c (25), heures, mois, niveau

Une série mesurée heure par heure se lit toujours de la même façon : `fichier` (relatif au fichier d'étude, une ligne
d'en-tête puis 8 760 lignes) et `colonne`. La ligne k est l'heure qui finit à k heures, en heure normale, comme la
météo ; l'horodatage du fichier n'est pas lu (rayflect.apports). Ainsi un apport (`apport_horaire`), la température
d'un local sous le plancher ([local_sous_le_plancher]), l'albédo du sol ([lieu] albedo_du_sol_horaire) et une
consigne de chauffage, pour rejouer une température mesurée (rayflect.consignes_horaires) :

    [[scenario.element]]
    type = "consigne_horaire"
    fichier = "mesures.csv"
    colonne = "rdc_c"                       # en °C ; elle remplace la consigne de l'usage et ses réduits
    niveau = 0                              # facultatif : sinon toutes les pièces chauffées ; un élément par niveau

La puissance de chauffage mesurée se donne par un `apport_horaire` du niveau (part_radiative = 0.3 pour des
convecteurs) ; avec une consigne horaire hors de portée (5 °C), le calcul rend alors la température.

Du photovoltaïque en toiture (rayflect.protections_solaires, rayflect.autoconsommation) : sans réglage, une nappe à plat
au-dessus du toit ; avec une inclinaison, des rangées dont EnergyPlus calcule l'ombre de l'une sur l'autre :

    [[scenario.element]]
    type = "photovoltaique"
    inclinaison_deg = 30                    # sans cette clé : la nappe à plat, 0,3 m au-dessus du toit, couverture 0,5
    azimut_deg = 180                        # vers où regardent les panneaux : 180 le sud (le défaut), 90 l'est
    couverture = 0.5                        # en rangées : profondeur dans la pente / entraxe des rangées
    # est_ouest = true                      # 2 pans dos à dos, vers azimut_deg (90 par défaut) et à l'opposé
    # et : profondeur_de_rangee_m (1,0), retrait_m (0,5), hauteur_m, rendement, pertes_du_systeme ;
    # consommation_en_plus_kw = 2.0         # une consommation constante que le calcul ne connaît pas (serveurs)

Un toit frais (rayflect.protections_solaires, rayflect.toit_frais) : le revêtement du toit, sa couleur et son émissivité.

    [[scenario.element]]
    type = "toit"
    absorption_solaire = 0.35               # sans cette clé : 0,35, un blanc vieilli 3 ans ; ou par son état :
    # etat = "vieilli"                      # neuf, vieilli (3 ans sans entretien, formule de Sleiman) ou entretenu
    # absorption_neuve = 0.20               # avec etat : l'absorption du revêtement neuf (0,20 par défaut, [S] CARB)
    # emissivite = 0.25                     # la part de l'infrarouge que le toit rayonne vers le ciel ; sans cette
                                            # clé, 0,9 (EnergyPlus et Honeybee) ; un métal nu rayonne peu : à donner

« entretenu » sans `absorption_solaire` mesurée après nettoyage prend l'absorption neuve : une borne haute, dite comme
telle, car aucune source lue ne chiffre ce qu'un nettoyage rend. Pour chaque scénario qui change le toit, le compte
rendu met côte à côte, face au même scénario sans ce changement (sinon le premier), le froid évité (ou, sans
climatisation, les degrés-heures évités) et le chauffage en plus, le net en kWh, en euros et en CO2 avec [energie], et
dit « à savoir » quand le net est négatif ou proche de 0. La puissance de chauffage n'en change pas : le jour de base se
joue sans soleil (exemples/toit_frais).

Une toiture végétalisée extensive (rayflect.toiture_vegetalisee, Material:RoofVegetation d'EnergyPlus) : un substrat de
sédums posé SUR tous les toits, l'isolant gardé. Un seul par scénario ; refusée avec `toit` ou `photovoltaique`, et sur
un toit de plus de 10° de pente. Le compte rendu la lit comme un toit frais, et dit la charge saturée à faire vérifier.

    [[scenario.element]]
    type = "toiture_vegetalisee"
    eau = "seche"                           # seche (borne basse), pluie (avec pluie_mm_par_mois) ou arrosee (borne
                                            # haute : avril à octobre, arrosage_mm_par_jour, 5 par défaut)
    # pluie_mm_par_mois = [86.9, 66.9, 63.3, 75.6, 71.1, 70.4, 48.6, 56.7, 81.2, 83.3, 114.5, 106.4]
    #                                       # les normales du lieu (ici Bordeaux-Mérignac 1991-2020, Météo-France) :
    #                                       # les fichiers météo de Rayflect ne portent pas la pluie
    # et : epaisseur_m (0,10), indice_foliaire (2,5), hauteur_m (0,10), resistance_stomatique_min_s_m (300),
    # conductivite_seche_w_mk (0,20), masse_volumique_seche_kg_m3 (750), teneur_saturation (0,45), teneur_initiale...

Chaque scénario photovoltaïque rend, heure par heure, sa production après l'onduleur, la consommation électrique que
le calcul connaît (les équipements de l'usage ; le chauffage et la climatisation électriques avec [energie] ; les
appareils déclarés `electrique = true`), le consommé sur place = min(production, consommation), le surplus et l'acheté,
sans batterie ; par mois et par an. Ce qui n'est pas compté (éclairage, ventilateurs, eau chaude...) est dit. Avec
[energie], l'achat évité se chiffre en euros et en CO2 ; le surplus vaut 0 € sans `tarif_du_surplus_eur_kwh` donné
dans [energie] : aucun tarif n'est supposé.

Un capteur solaire à air en façade (rayflect.capteur_solaire_a_air) : une tôle sombre au soleil, l'air du dehors qui
se réchauffe derrière elle et entre dans le bâtiment comme air neuf. Un seul par scénario, pour tout le bâtiment :

    [[scenario.element]]
    type = "capteur_solaire_a_air"
    tole = "perforee"                       # à donner : perforee (l'air la traverse) ou pleine (il longe la face arrière,
                                            # À L'ESSAI : efficacité d'échange supposée, aucune mesure lue ; la donner)
    orientations = ["S"]                    # le sud par défaut ; plusieurs façades se partagent la surface
    # surface_m2 = 40.0, ou part_de_la_facade = 0.3 ; sans les 2 : 1 m² pour 73,2 m³/h d'air neuf (fiche FEMP)
    # debit_m3_h_m2 = 73.2                  # par m² de capteur (fiche FEMP) ; absorption = 0.9, emissivite = 0.9
    # efficacite_d_echange = ...            # sinon calculée : Kutscher (perforée), McAdams dans la lame (pleine)
    # lame_m = 0.1, hauteur_du_trajet_m     # tôle pleine : la lame d'air et la longueur que l'air y parcourt
    # marche = "besoin"                     # à toute heure de besoin ; par défaut aux heures de ventilation
    # ecart_minimal_k = 2.0                 # l'air doit sortir au moins 2 K plus chaud que dehors pour être soufflé
    # puissance_specifique_w_m3_h = ...     # le ventilateur, en W par m³/h ; aucune valeur n'est supposée

Le capteur ne change rien au calcul du bâtiment : il se calcule heure par heure après lui, sur le soleil qu'EnergyPlus
donne à ses murs (masques compris), la météo, le besoin de chauffage et la température des pièces. Son air remplace
d'abord l'air neuf, puis n'apporte que ce qui dépasse la température des pièces ; la chaleur utile de chaque heure est
bornée par le besoin de cette heure, le reste est compté « non utilisé ». Le besoin de chauffage du tableau reste celui
du bâtiment sans le capteur ; le chauffage évité, sa part, la chaleur non utilisée et le ventilateur sont rendus à part,
par mois et par an, en euros et en CO2 avec [energie] ; la puissance à installer ne baisse pas (jour de base sans
soleil). Ce qui n'est pas compté est dit (exemples/capteur_solaire_a_air).

Un mur Trombe (rayflect.trombe) et un champ de sondes géothermiques (rayflect.sondes) se posent de même :

    [[scenario.element]]
    type = "mur_trombe"                     # l'allège des façades sud devient un mur sombre derrière une vitre
    tablette_m = 0.4                        # et : orientations, hauteur_m, epaisseur_m, vitrage, ouverture_d_ete_c

    [[scenario.element]]
    type = "sondes"
    rangees = [2, 3]                        # 6 sondes en grille
    profondeur_m = 100                      # et : entraxe_m, conductivite_du_sol_w_m_k, cop_chauffage, froid, annees

Une serre accolée, non chauffée (rayflect.serre) : les baies et le mur de la façade couverte donnent sur elle. Sa
surface n'entre pas dans les m² chauffés ; ses températures et son bilan d'énergie sortent à part, jamais dans les
heures chaudes des pièces. Refusée avec un autre élément sur sa façade, une façade mitoyenne, une maquette IFC :

    [[scenario.element]]
    type = "serre"
    orientation = "S"                       # et : profondeur_m (2), niveaux ([0]), vitrage (double ou simple),
    ouverture_c = 26.0                      # toute l'année ; mois_d_ouverture pour la restreindre ; et : toit
    store_d_ete = true                      # (vitre ou opaque), part_opaque_du_toit, sol (lourd ou leger),
                                            # infiltration_vol_h (0,5) ; echange = "prechauffage" : l'air de la
                                            # serre entre l'hiver quand elle est plus chaude (borne haute)

Et suivre une plantation au fil des ans : un scénario par âge, à partir du même dessin.

    [[scenario]]
    nom = "tilleuls"
    annees = [1, 5, 15, 30]                 # donne « tilleuls, à 1 an », « tilleuls, à 5 ans »...
    [[scenario.element]]
    type = "arbre"
    est_m = 6.0
    nord_m = -8.0
    essence = "tilleul"                     # voir vegetation.ESSENCES ; la taille suit alors l'âge

Une plante grimpante (`grimpante`) ombre les murs pleins, et le mur voit son feuillage au lieu du ciel ; la
fraîcheur par évaporation des arbres, des pergolas et des grimpantes n'est pas comptée, sa borne est dite au compte
rendu (rayflect.vegetation). L'hiver, le ciel diffus derrière une plante nue reste caché comme en été : le besoin de
chauffage est surestimé de 2 à 4 %, mesuré et dit au compte rendu.

La puissance à installer est rendue avec chaque scénario. Le chauffage se dimensionne au jour de base :

    [dimensionnement]
    temperature_de_base_c = -5.0            # celle du lieu ; sinon elle est tirée de la météo, et demandée

L'étude écrit, dans son dossier de sortie : `resultats.json` ; et, par scénario, `temperatures_horaires_<scénario>.csv`
(rayflect.temperatures_horaires) : les 8 760 heures, en heure normale du lieu, avec par pièce chauffée ou occupée la
température d'air et la température ressentie, en °C. Le fichier est cité dans `resultats.json`, clé `temperatures_horaires`.
Un scénario photovoltaïque écrit aussi `photovoltaique_horaire_<scénario>.csv` (rayflect.autoconsommation), cité dans
`resultats.json`, clé `photovoltaique`, avec son bilan par mois et par an. Un scénario à capteur solaire à air écrit
`capteur_solaire_a_air_horaire_<scénario>.csv`, cité dans `resultats.json`, clé `capteur_solaire_a_air`.

Chaque élément a un `type` (voir TYPES) ; ses autres clés sont les paramètres de ce type, tous facultatifs.
Sans aucun scénario, les 6 scénarios de SCENARIOS_PAR_DEFAUT sont comparés.
"""

from __future__ import annotations

import dataclasses
import json
import threading
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from rayflect import aeration
from rayflect import air_entre_niveaux
from rayflect import autoconsommation
from rayflect import apports  # noqa: F401    importé pour déclarer le type « apport_horaire »
from rayflect import consignes_horaires  # noqa: F401    importé pour déclarer le type « consigne_horaire »
from rayflect import appareils             # déclare le type « appareil » ; ses appareils électriques consomment
from rayflect import ventilateur_de_plafond as ventilateurs   # déclare le type « ventilateur_de_plafond »
from rayflect import canicule as canicules
from rayflect import fermetures              # déclare les types « fermeture » et « store_toile »
from rayflect import capteur_solaire_a_air as capteurs
from rayflect import comportements
from rayflect import cache, climat, emetteur as emetteurs, energie as energies, exterieur, extensions, hypotheses as hyp
from rayflect import lieu as lieux
from rayflect import bilan as bilan_de_chaleur
from rayflect import carbone as carbone_construit
from rayflect import confort
from rayflect import horloge as horloges
from rayflect import lumiere
from rayflect import moteur
from rayflect import resultats as format_des_resultats
from rayflect import trajectoire
from rayflect.io import climats
from rayflect.config import calendrier as calendrier_scolaire
from rayflect import rentabilite
from rayflect import serre as serres
from rayflect import sondes
from rayflect import systemes
from rayflect import temperatures_horaires
from rayflect import toit_frais
from rayflect import toiture_vegetalisee as tveg
from rayflect import trombe
from rayflect import ponts_thermiques as ponts
from rayflect import protections_solaires as ps, puissance, variantes, vegetation, ventilation

T_RESSENTIE = "Zone Operative Temperature"
T_AIR = temperatures_horaires.AIR
CHAUFFAGE = "Zone Ideal Loads Supply Air Total Heating Energy"
# LE CHAUFFAGE EST LA SOMME du système idéal et du radiateur rayonnant, quand l'étude en a un (rayflect.emetteur).
CHAUFFAGES = (CHAUFFAGE, emetteurs.SORTIE)
FROID = "Zone Ideal Loads Supply Air Total Cooling Energy"             # avec la vapeur d'eau condensée
FROID_SENSIBLE = "Zone Ideal Loads Supply Air Sensible Cooling Energy"  # ce qui baisse la température
EQUIPEMENTS_JOUES = "Zone Electric Equipment Electricity Energy"     # les apports de l'usage, occupants compris
SEUIL_DE_CHALEUR_C = 26.0           # [S] code de l'énergie, art. R241-30
FENETRES = ("fermees", "ouvrables", "nuit")

TYPES = {
    "casquette": ps.Casquette, "joues": ps.Joues, "lames_horizontales": ps.LamesHorizontales,
    "lames_verticales": ps.LamesVerticales, "lames_saisonnieres": ps.LamesSaisonnieres,
    "lames_pilotees": ps.LamesPilotees, "bso": ps.BSO, "balcon": ps.Balcon, "toit": ps.Toit,
    "photovoltaique": ps.PhotovoltaiqueEnToiture, "arbre": vegetation.Arbre, "pergola": vegetation.Pergola,
    "grimpante": vegetation.Grimpante, "mur_vegetal": vegetation.MurVegetal, "facade": variantes.Facade,
    "ouvrants": aeration.Ouvrants, "ventilation": ventilation.Mecanique,
    "capteur_solaire_a_air": capteurs.CapteurSolaireAAir, "toiture_vegetalisee": tveg.ToitureVegetalisee,
}
_VEGETAL = (vegetation.Arbre, vegetation.Pergola, vegetation.Grimpante)


def _s_efface(element) -> bool:
    """L'élément pose-t-il une surface d'ombre qui s'efface à certaines heures, en restant dans le modèle ?"""
    return (isinstance(element, ps.LamesSaisonnieres)
            or isinstance(element, fermetures.StoreToile) and element.pose == "banne")


def _reglage_des_masques(elements) -> Tuple[bool, bool, bool]:
    """Pour les éléments de tous les scénarios : (un masque laisse passer le soleil, un masque s'efface, les reflets se
    coupent). Des plantes devant les murs les font garder : voir environnement.regler_pour_des_masques_transparents."""
    elements = list(elements)
    s_efface = any(_s_efface(e) for e in elements)
    plantes = any(isinstance(e, _VEGETAL + (vegetation.MurVegetal,)) for e in elements)
    return s_efface or any(isinstance(e, _VEGETAL) for e in elements), s_efface, s_efface and not plantes


CALCULS_AU_PLUS = 64                        # [H] garde-fou de saisie, pas une limite du moteur


class EtudeInvalide(ValueError):
    """Le fichier d'étude ne peut pas être joué tel quel : le message dit quoi corriger."""


@dataclass
class Scenario:
    nom: str
    elements: List[Any] = field(default_factory=list)       # protections et plantes, posées dans l'ordre
    parois: Dict[str, Any] = field(default_factory=dict)    # ce que ce scénario change aux parois de l'étude
    carbone_kg: Optional[float] = None                      # le carbone construit, donné ; sinon estimé (rayflect.carbone)
    carbone: Dict[str, Any] = field(default_factory=dict)   # [scenario.carbone] : s'ajoute à la table [carbone]
    famille: Optional[str] = None                           # la plantation dont ce scénario est un âge (annees)
    age: Optional[float] = None                             # son âge depuis la plantation, en années
    chauffage_c: Any = None                                 # la consigne de ce scénario : un nombre, ou une
                                                            # température mesurée du catalogue (rayflect.comportements)
    cout: Optional[Any] = None                              # [scenario.cout], donné : rayflect.rentabilite.Cout

    @property
    def est_la_reference(self) -> bool:
        """Vrai pour le bâtiment tel qu'il est : ni protection, ni plante, ni variante, ni consigne à lui."""
        return not self.elements and not self.parois and self.chauffage_c is None


@dataclass
class Etude:
    maquette: Optional[Path] = None                         # ou `batiment` : l'un des 2
    usage: str = "bureau"
    periode: str = "1975_1988"
    fenetres: str = "ouvrables"
    zones: bool = False
    planchers_adiabatiques: bool = False
    voisins: bool = False
    adresse: Optional[str] = None
    coordonnees: Optional[Tuple[float, float]] = None
    double_flux: bool = False
    surventilation: bool = False
    recuperation: Optional[float] = None                    # [ventilation] : None, celle d'un double flux par défaut
    scenarios: List[Scenario] = field(default_factory=list)
    plan: Dict[str, Any] = field(default_factory=dict)      # paramètres de lecture d'un plan DXF
    climatisation: bool = False
    parois: hyp.Parois = field(default_factory=hyp.Parois)
    energie: Optional[energies.Energie] = None              # None : le résultat reste en besoins
    temperature_de_base_c: Optional[float] = None           # None : tirée de la météo, et demandée
    consigne: str = "air"                                   # air ou ressentie, voir rayflect.puissance
    batiment: Dict[str, Any] = field(default_factory=dict)  # le bâtiment par ses chiffres, sans maquette
    sol: Dict[str, Any] = field(default_factory=dict)       # voir rayflect.exterieur
    # Un local à température donnée sous le plancher bas, à la place du sol (rayflect.exterieur) ; vide : le sol.
    local_sous_le_plancher: Dict[str, Any] = field(default_factory=dict)
    convection_exterieure: str = "energyplus"
    albedo_du_sol: Optional[float] = None                   # [lieu] : None, EnergyPlus garde 0,2 et rien n'est écrit
    albedo_du_sol_horaire: Any = None                       # [lieu] : "meteo" ou { fichier, colonne } (rayflect.exterieur)
    terrain: Optional[str] = None                           # None : « City », celui d'EnergyPlus ; un autre est
                                                            # proposé d'après la commune, jamais posé d'office

    @property
    def le_terrain(self) -> str:
        return self.terrain or exterieur.TERRAIN_PAR_DEFAUT
    meteo: Optional[Path] = None                            # un fichier météo donné ; sinon l'année type de PVGIS
    carbone: Any = field(default_factory=lambda: carbone_construit.Reglages())   # la table [carbone]
    parois_donnees: Tuple[str, ...] = ()                    # les clés de [parois] écrites dans le fichier
    objectifs: Dict[str, Any] = field(default_factory=dict)     # [objectifs], voir rayflect.propositions
    propositions: Dict[str, Any] = field(default_factory=dict)  # [propositions]
    climat: Any = "type"                                    # voir rayflect.io.climats ; une liste : calculer_par_climat
    source_de_l_annee_reelle: str = climats.SOURCE_PAR_DEFAUT  # open_meteo ou station (rayflect.io.annee_mesuree)
    temperature_a_la_station_la_plus_proche: bool = True    # sans effet hors de la source station (annee_mesuree)
    reglages_d_usage: Dict[str, Any] = field(default_factory=dict)
    # Les ombres se recalculent chaque jour. Entouré de nombreux masques, le calcul s'allonge beaucoup : on peut
    # alors l'espacer, au prix d'une ombre moins juste (voir rayflect.moteur).
    ombres_tous_les_n_jours: int = moteur.OMBRES_TOUS_LES_N_JOURS
    calculs_en_meme_temps: Optional[int] = None             # None : la moitié des processeurs du poste
    # L'heure des horaires des occupants et leurs jours fériés (rayflect.horloge) : [lieu] heure_des_horaires,
    # jours_feries et fuseau. La météo et le soleil restent à l'heure normale.
    heure_des_horaires: str = horloges.HEURE_PAR_DEFAUT
    jours_feries: bool = horloges.FERIES_PAR_DEFAUT
    fuseau: Optional[str] = None                            # None : déduit du lieu (la France, par l'IGN)
    annee_du_calendrier: Optional[int] = None               # None : celle de la météo, sinon la convention
    # Les vacances scolaires d'un usage qui les suit (l'enseignement) : [lieu] vacances_scolaires (false : l'ancien
    # comportement) et zone_scolaire (A, B ou C ; None : déduite du département). Voir rayflect.horloge.
    vacances_scolaires: bool = True
    zone_scolaire: Optional[str] = None
    # L'émetteur de chauffage et sa part rayonnante (rayflect.emetteur) ; None : l'émetteur type de l'usage.
    emetteur: Optional[str] = None
    part_rayonnante: Optional[float] = None
    # Le type d'ouvrant des fenêtres (rayflect.hypotheses.OUVRANTS) : à la française par défaut, l'ancien comportement.
    type_d_ouvrant: str = "francaise"
    dits_de_la_consigne: List[str] = field(default_factory=list)    # ce qu'il faut dire d'une consigne mesurée
    # La fourchette des occupants (rayflect.fourchette) : chaque scénario joué « jamais », « mesure », « toujours ».
    fourchette_des_occupants: bool = False
    # True : les fenêtres d'une étude climatisée suivent la seule règle de la RE2020, même quand il fait plus chaud dehors
    # que la consigne de froid (l'ancienne règle) ; voir rayflect.aeration, SOUS CLIMATISATION.
    fenetres_ouvertes_sous_climatisation: bool = False
    # En option, avec la fourchette : un bureau non climatisé joue au point « mesure » la loi de Rijal et al. 2008 à
    # la place des 60 % des jours ouverts (rayflect.fourchette).
    fourchette_bureaux_loi_de_rijal: bool = False
    # Les ponts thermiques de liaison (rayflect.ponts_thermiques), comptés par défaut ; None (ponts_thermiques = false
    # dans l'étude) : non comptés, l'ancien calcul. `ponts_thermiques_donnes` : la clé est dans l'étude, à vrai.
    ponts_thermiques: Optional[ponts.PontsThermiques] = field(default_factory=ponts.PontsThermiques)
    ponts_thermiques_donnes: bool = False
    # L'air qui passe d'un niveau à l'autre ([[air_entre_niveaux]], rayflect.air_entre_niveaux) ; vide : aucun.
    air_entre_niveaux: Tuple[Any, ...] = ()
    point_des_occupants: Optional[str] = None               # le point joué ; None : les comportements du fichier

    def la_vmc(self) -> ventilation.VMC:
        """La ventilation mécanique de l'étude ([ventilation]). Lève ValueError."""
        if self.recuperation is not None and not self.double_flux:
            raise ValueError("recuperation ne vaut que pour un double flux : ajouter double_flux = true")
        if self.recuperation is not None and (isinstance(self.recuperation, bool)
                                              or not isinstance(self.recuperation, (int, float))):
            raise ValueError(f"recuperation = {self.recuperation!r} : une part, de 0 à 1 (exclu)")
        rendement = 0.0
        if self.double_flux:
            rendement = ventilation.RENDEMENT_DOUBLE_FLUX if self.recuperation is None else float(self.recuperation)
        return ventilation.VMC("choisie", rendement,
                               ventilation.SURVENTILATION_VOL_H if self.surventilation else 0.0)

    def dire_la_vmc(self) -> Optional[str]:
        """Ce que le compte rendu dit de [ventilation], quand elle n'est pas une simple flux sans surventilation."""
        vmc = self.la_vmc()
        if not (vmc.recuperation or vmc.surventilation_vol_h):
            return None
        morceaux = []
        if vmc.recuperation:
            morceaux.append(f"double flux, échangeur à {vmc.recuperation * 100:.0f} % ("
                            + ("donné dans l'étude, [ventilation] recuperation" if self.recuperation is not None else
                               "[S] règlement (UE) n° 1253/2014, annexe III, minimum d'un double flux non résidentiel ; "
                               "à donner par [ventilation] recuperation") + ")")
        if vmc.surventilation_vol_h:
            debut, fin = vmc.heures_de_surventilation
            morceaux.append(f"surventilation de {vmc.surventilation_vol_h:g} vol/h de {debut} h à {fin} h "
                            f"(rayflect.ventilation)")
        return "ventilation mécanique de l'étude : " + " ; ".join(morceaux)

    @property
    def nom(self) -> str:
        return self.maquette.name if self.maquette is not None else "bâtiment décrit par ses chiffres"

    def baies_donnees(self) -> list:
        """Les baies données une par une ([[batiment.baie]]), lues : voir releve_par_chiffres.baies_donnees."""
        if not self.batiment or not self.batiment.get("baie"):
            return []
        from rayflect.io import releve_par_chiffres

        try:
            return releve_par_chiffres.baies_du_batiment(self.batiment)
        except (ValueError, TypeError) as erreur:
            raise EtudeInvalide(f"[batiment] : {erreur}") from erreur

    def conflits_des_baies(self, parois: Dict[str, Any], elements: list) -> List[str]:
        """Ce qu'un scénario (ses [scenario.parois], ses éléments) ferait aux baies données sans pouvoir le faire
        proprement : vide si rien. Les propositions écartent une mesure qui en a ; un scénario écrit est refusé."""
        donnees = self.baies_donnees()
        noms = {d[0] for d in donnees}
        conflits = []
        for pose in elements:
            visees = getattr(pose, "baies", None)
            if visees is not None:
                inconnues = sorted(set(visees) - noms)
                if inconnues:
                    conflits.append(f"baies {', '.join(inconnues)} : aucune baie donnée ne s'appelle ainsi ; "
                                    + (f"connues : {', '.join(sorted(noms))}" if noms else
                                       "baies vise des baies données une par une ([[batiment.baie]] nom)"))
                de_toit = sorted(d[0] for d in donnees if d[9] == "toit" and d[0] in visees)
                if de_toit and isinstance(pose, (ps.Casquette, ps.Joues, ps.LamesHorizontales, ps.LamesVerticales,
                                                 ps.LamesSaisonnieres)):
                    conflits.append(f"{type(pose).__name__} : {', '.join(de_toit)} est un châssis de toit ; une "
                                    f"casquette, des joues ou des lames fixes se posent devant une baie de façade")
            if isinstance(pose, variantes.Facade):
                touchees = sorted({d[1] for d in donnees if d[9] == "mur" and (
                    pose.orientations is None or d[1] in pose.orientations)})
                if touchees:
                    conflits.append(f"facade : les baies {', '.join(touchees)} sont données une par une ; la variante "
                                    f"les redessinerait sans elles (leur nom, leur vitrage) : changer [[batiment.baie]]")
        propres = [d[0] for d in donnees if d[7] is not None or d[8] is not None]
        changes = [c for c in ("vitrage", "u_vitrage", "g_vitrage") if c in parois and parois[c] != getattr(self.parois, c)]
        if propres and changes:
            conflits.append(f"{', '.join(changes)} changerait le vitrage commun, pas celui des baies qui donnent le leur "
                            f"({', '.join(propres)}) : décrire ce vitrage dans une étude dont les baies le portent")
        return conflits

    def __post_init__(self):
        if (self.maquette is None) == (not self.batiment):
            raise EtudeInvalide("il faut une maquette ou une table [batiment], l'une des 2")
        if self.maquette is not None:
            self.maquette = Path(self.maquette)
        if self.usage not in hyp.USAGES:
            raise EtudeInvalide(f"usage inconnu : « {self.usage} ». Connus : {', '.join(hyp.USAGES)}")
        if isinstance(self.reglages_d_usage.get("chauffage_c"), str):
            try:
                valeur, self.dits_de_la_consigne = consigne_lue(self.reglages_d_usage["chauffage_c"], self.usage)
            except ValueError as erreur:
                raise EtudeInvalide(f"[usage_regle] chauffage_c : {erreur}") from erreur
            self.reglages_d_usage = {**self.reglages_d_usage, "chauffage_c": valeur}
        if self.type_d_ouvrant not in hyp.OUVRANTS:
            raise EtudeInvalide(f"type_d_ouvrant : « {self.type_d_ouvrant} » inconnu. Connus : {', '.join(hyp.OUVRANTS)}")
        if not isinstance(self.fourchette_des_occupants, bool):
            raise EtudeInvalide("fourchette_des_occupants : true ou false")
        if self.fourchette_bureaux_loi_de_rijal and not (self.fourchette_des_occupants and self.usage == "bureau"
                                                         and not self.climatisation):
            pourquoi = ("sans fourchette des occupants (fourchette_des_occupants = true ou --fourchette)"
                        if not self.fourchette_des_occupants else
                        f"hors bureau (usage = \"{self.usage}\" : la loi est mesurée dans des bureaux)"
                        if self.usage != "bureau" else
                        "sous climatisation (la source exclut ses bâtiments climatisés)")
            raise EtudeInvalide(f"fourchette_bureaux_loi_de_rijal : refusé {pourquoi} ; il ne change que le point « mesuré » "
                                f"de la fourchette d'un bureau non climatisé")
        if self.fenetres_ouvertes_sous_climatisation and not self.climatisation:
            raise EtudeInvalide("fenetres_ouvertes_sous_climatisation : sans climatisation, il ne change rien ; à retirer, "
                                "ou à garder avec climatisation = true")
        if self.ponts_thermiques_donnes and self.ponts_thermiques is not None and any(
                isinstance(e, ps.Balcon) and e.le_psi is not None for s in self.scenarios for e in s.elements):
            raise EtudeInvalide("ponts_thermiques et un balcon qui porte son pont thermique (psi_w_m_k ou "
                                "isolation_du_mur) : la liaison plancher intermédiaire / mur serait comptée 2 fois ; "
                                "garder l'un ou l'autre")
        for scenario in self.scenarios:
            conflits = self.conflits_des_baies(dict(scenario.parois), scenario.elements)
            if conflits:
                raise EtudeInvalide(f"scénario « {scenario.nom} » : " + " ; ".join(conflits))
        if self.point_des_occupants not in (None, "jamais", "mesure", "toujours"):
            raise EtudeInvalide(f"point des occupants : « {self.point_des_occupants} » n'est pas jamais, mesure ou toujours")
        try:
            hyp.usage_regle(self.usage, self.reglages_d_usage)
        except ValueError as erreur:
            raise EtudeInvalide(f"[usage_regle] : {erreur}") from erreur
        if "froid_reduit_c" in self.reglages_d_usage and not self.climatisation:
            raise EtudeInvalide("[usage_regle] froid_reduit_c : la consigne de froid hors occupation demande "
                                "climatisation = true ; sans climatisation, rien n'est refroidi")
        try:
            self.la_vmc()
        except ValueError as erreur:
            raise EtudeInvalide(f"[ventilation] : {erreur}") from erreur
        if self.periode not in hyp.PAROIS_PAR_PERIODE:
            raise EtudeInvalide(
                f"période inconnue : « {self.periode} ». Connues : {', '.join(hyp.PAROIS_PAR_PERIODE)}")
        if self.convection_exterieure not in exterieur.CONVECTIONS:
            raise EtudeInvalide(f"convection_exterieure : « {self.convection_exterieure} » n'est pas dans "
                                f"{', '.join(exterieur.CONVECTIONS)}")
        if self.terrain is not None and self.terrain not in exterieur.TERRAINS:
            raise EtudeInvalide(f"terrain : « {self.terrain} » n'est pas dans {', '.join(exterieur.TERRAINS)}")
        if self.albedo_du_sol is not None:
            try:
                exterieur.verifier_l_albedo(self.albedo_du_sol)
            except ValueError as erreur:
                raise EtudeInvalide(f"[lieu] : {erreur}") from erreur
        if self.albedo_du_sol_horaire is not None and self.albedo_du_sol_horaire != "meteo" and (
                not isinstance(self.albedo_du_sol_horaire, dict)
                or set(self.albedo_du_sol_horaire) != {"fichier", "colonne"}):
            raise EtudeInvalide(f"[lieu] albedo_du_sol_horaire : {self.albedo_du_sol_horaire!r} ; \"meteo\" (la colonne "
                                f"d'albédo du fichier météo), ou {{ fichier = \"albedo.csv\", colonne = \"albedo\" }}")
        inconnues = sorted(set(self.sol) - {"temperatures_c", "loi", "temperature_c"})
        if inconnues:
            raise EtudeInvalide(f"[sol] : clés inconnues : {', '.join(inconnues)}. Connues : temperatures_c, loi, "
                                f"temperature_c")
        inconnues = sorted(set(self.local_sous_le_plancher) - set(exterieur.CLES_DU_LOCAL))
        if inconnues:
            raise EtudeInvalide(f"[local_sous_le_plancher] : clés inconnues : {', '.join(inconnues)}. Connues : "
                                f"{', '.join(exterieur.CLES_DU_LOCAL)}")
        if self.local_sous_le_plancher and self.sol:
            raise EtudeInvalide("[sol] et [local_sous_le_plancher] ensemble : le plancher bas est posé sur le sol ou sur "
                                "un local, pas les 2 ; avec un local, retirer [sol]")
        n = self.ombres_tous_les_n_jours
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= moteur.OMBRES_AU_PLUS_TOUS_LES_N_JOURS:
            raise EtudeInvalide(f"ombres_tous_les_n_jours = {n} : un nombre entier de jours, de 1 à "
                                f"{moteur.OMBRES_AU_PLUS_TOUS_LES_N_JOURS}")
        n = self.calculs_en_meme_temps
        if n is not None and (isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= CALCULS_AU_PLUS):
            raise EtudeInvalide(f"calculs_en_meme_temps = {n} : un nombre entier de calculs, de 1 à {CALCULS_AU_PLUS}")
        if self.consigne not in puissance.CONSIGNES:
            raise EtudeInvalide(f"consigne : « {self.consigne} » n'est pas dans {', '.join(puissance.CONSIGNES)}")
        if self.fenetres not in FENETRES:
            raise EtudeInvalide(f"fenêtres : « {self.fenetres} » n'est pas dans {', '.join(FENETRES)}")
        if self.heure_des_horaires not in horloges.HEURES:
            raise EtudeInvalide(f"[lieu] heure_des_horaires : « {self.heure_des_horaires} » n'est pas dans "
                                f"{', '.join(horloges.HEURES)}")
        if not isinstance(self.jours_feries, bool):
            raise EtudeInvalide("[lieu] jours_feries : vrai ou faux")
        if not isinstance(self.vacances_scolaires, bool):
            raise EtudeInvalide("[lieu] vacances_scolaires : vrai ou faux")
        if self.source_de_l_annee_reelle not in climats.SOURCES:
            raise EtudeInvalide(f"[lieu] source_de_l_annee_reelle : « {self.source_de_l_annee_reelle} » n'est pas "
                                f"{' ou '.join(climats.SOURCES)}")
        if self.zone_scolaire is not None and self.zone_scolaire not in calendrier_scolaire.ZONES_SCOLAIRES:
            raise EtudeInvalide(f"[lieu] zone_scolaire : « {self.zone_scolaire} » n'est pas A, B ou C (la Corse et "
                                f"l'outre-mer ont leur propre calendrier, non couvert)")
        if self.zone_scolaire is not None and not hyp.USAGES[self.usage].suit_les_vacances_scolaires:
            raise EtudeInvalide(f"[lieu] zone_scolaire : l'usage {self.usage} ne suit pas les vacances scolaires (seul "
                                f"l'enseignement les suit) ; à retirer")
        if self.fuseau is not None:
            try:
                horloges.decalage_normal_h(str(self.fuseau))
            except Exception as erreur:         # zoneinfo lève plusieurs sortes d'erreurs pour un nom inconnu
                raise EtudeInvalide(f"[lieu] fuseau : « {self.fuseau} » n'est pas un fuseau de la base IANA, par "
                                    f"exemple « Europe/Paris »") from erreur
        if self.annee_du_calendrier is not None and not horloges.annee_valide(self.annee_du_calendrier):
            raise EtudeInvalide(f"[lieu] annee_du_calendrier = {self.annee_du_calendrier!r} : une année entière, de "
                                f"{horloges.ANNEES_DU_CALENDRIER[0]} à {horloges.ANNEES_DU_CALENDRIER[1]}")
        try:
            emetteurs.retenu(self.usage, self.climatisation, self.emetteur, self.part_rayonnante)
        except ValueError as erreur:
            raise EtudeInvalide(str(erreur)) from erreur
        if not self.scenarios:
            self.scenarios = scenarios_par_defaut()
        noms = [s.nom for s in self.scenarios]
        if len(set(noms)) != len(noms):
            raise EtudeInvalide("2 scénarios portent le même nom")
        self.scenarios.sort(key=lambda s: not s.est_la_reference)      # les références d'abord, l'ordre gardé sinon


def scenarios_par_defaut() -> List[Scenario]:
    return [Scenario("sans"), Scenario("casquettes", [ps.Casquette(orientations=ps.COTE_SOLEIL)]),
            Scenario("BSO soleil", [ps.BSO("soleil")]), Scenario("BSO chaleur", [ps.BSO("chaleur")]),
            Scenario("BSO manuels", [ps.BSO("occupants")]), Scenario("BSO baissés", [ps.BSO("toujours")])]


SCENARIOS_RAPIDES = ("sans", "BSO chaleur", "BSO manuels")


def types_connus() -> Dict[str, type]:
    """Les types du dépôt, et ceux que d'autres paquets ont déclarés (rayflect.extensions)."""
    return {**TYPES, **{nom: fiche.classe for nom, fiche in extensions.types().items()}}


def booleen(valeur, ou: str) -> bool:
    """Une clé vrai ou faux du fichier d'étude : true ou false en TOML, rien d'autre. Une chaîne « "false" » serait
    vraie pour Python (toute chaîne non vide l'est) : elle est refusée, avec ce qu'il faut écrire."""
    if not isinstance(valeur, bool):
        raise EtudeInvalide(f"{ou} = {valeur!r} : il faut true ou false, sans guillemets")
    return valeur


def _albedo_horaire_lu(ou: Dict[str, Any], dossier: Path) -> Any:
    """La clé albedo_du_sol_horaire de [lieu], son `fichier` cherché depuis le dossier du fichier d'étude s'il est
    relatif."""
    donnee = ou.get("albedo_du_sol_horaire")
    if isinstance(donnee, dict):
        donnee = dict(donnee)
        if isinstance(donnee.get("fichier"), str):
            donnee["fichier"] = str((dossier / donnee["fichier"]).resolve())
    return donnee


def _local_lu(donnees: Dict[str, Any], dossier: Path) -> Dict[str, Any]:
    """La table [local_sous_le_plancher], son `fichier` cherché depuis le dossier du fichier d'étude s'il est relatif."""
    local = donnees.get("local_sous_le_plancher", {})
    if not isinstance(local, dict):
        raise EtudeInvalide("local_sous_le_plancher : une table, [local_sous_le_plancher]")
    local = dict(local)
    if isinstance(local.get("fichier"), str):
        local["fichier"] = str((dossier / local["fichier"]).resolve())
    return local


def element(fiche: Dict[str, Any], dossier: Optional[Path] = None):
    """Un élément de scénario depuis sa fiche : {"type": "casquette", "profondeur_m": 1.2}.

    `dossier` : celui du fichier d'étude ; un paramètre `fichier` y est cherché s'il est relatif.
    """
    fiche = dict(fiche)
    nom = fiche.pop("type", None)
    connus_ici = types_connus()
    if nom not in connus_ici:
        raise EtudeInvalide(f"type d'élément inconnu : « {nom} ». Connus : {', '.join(connus_ici)}")
    classe = connus_ici[nom]
    if dossier is not None and isinstance(fiche.get("fichier"), str):
        fiche["fichier"] = str((Path(dossier) / fiche["fichier"]).resolve())
    connus = {f.name for f in dataclasses.fields(classe)}
    inconnus = sorted(set(fiche) - connus)
    if inconnus:
        raise EtudeInvalide(
            f"« {nom} » n'a pas de paramètre {', '.join(inconnus)}. Il a : {', '.join(sorted(connus))}")
    if "feuillage" in fiche:
        feuillage = getattr(vegetation, str(fiche["feuillage"]).upper(), None)
        if not isinstance(feuillage, vegetation.Feuillage):
            catalogue = [n for n, v in vars(vegetation).items() if isinstance(v, vegetation.Feuillage)]
            raise EtudeInvalide(f"feuillage inconnu : « {fiche['feuillage']} ». Connus : {', '.join(catalogue)}")
        fiche["feuillage"] = feuillage
    vrai_ou_faux = {f.name for f in dataclasses.fields(classe) if f.type in (bool, "bool", "Optional[bool]", "bool | None")}
    for cle in vrai_ou_faux & set(fiche):
        booleen(fiche[cle], f"« {nom} » : {cle}")
    for cle, valeur in fiche.items():
        if isinstance(valeur, dict):
            raise EtudeInvalide(f"« {nom} » : le paramètre {cle} ne se règle pas encore depuis un fichier d'étude")
        if isinstance(valeur, list):
            fiche[cle] = tuple(valeur)
    try:
        pose = classe(**fiche)
        if "niveaux" in fiche or "baies" in fiche:
            # Une protection posée par niveau ou par baie (rayflect.protections_solaires.visees).
            niveaux, baies = ps.controler_la_portee(fiche.get("niveaux"), fiche.get("baies"))
            champs = {f.name for f in dataclasses.fields(classe)}
            pose = dataclasses.replace(pose, **{cle: valeur for cle, valeur in (("niveaux", niveaux), ("baies", baies))
                                                if cle in champs})
        return pose
    except (TypeError, ValueError) as erreur:
        raise EtudeInvalide(f"« {nom} » : {erreur}") from erreur


UNE_FOIS_PAR_SCENARIO = (aeration.Ouvrants, ventilation.Mecanique)       # posés à part, avant les autres éléments
# Ceux-là se posent avec les autres, mais un seul par scénario : un second écrirait les mêmes noms dans le fichier.
UN_SEUL_PAR_SCENARIO = UNE_FOIS_PAR_SCENARIO + (trombe.MurTrombe, sondes.Sondes, capteurs.CapteurSolaireAAir,
                                                tveg.ToitureVegetalisee, serres.Serre)
# La toiture végétalisée recouvre le toit : un revêtement `toit` dessous n'aurait plus d'effet, et des panneaux au-dessus
# (leur ombre sur les plantes, la fraîcheur qu'elles leur donnent) ne sont pas traités par le modèle d'EnergyPlus.
PAS_AVEC_LA_TOITURE_VEGETALISEE = {ps.Toit: "toit", ps.PhotovoltaiqueEnToiture: "photovoltaique"}


def lire(chemin, texte: Optional[str] = None) -> Etude:
    """L'étude écrite dans un fichier TOML. Les chemins y sont relatifs au fichier.

    `texte` : le contenu du fichier, quand il n'est pas encore écrit (le serveur MCP contrôle une étude avant de
    l'écrire) ; `chemin` dit alors où il le sera."""
    chemin = Path(chemin).resolve()
    try:
        donnees = tomllib.loads(chemin.read_text(encoding="utf-8") if texte is None else texte)
    except OSError as erreur:
        raise EtudeInvalide(f"fichier d'étude illisible : {erreur}") from erreur
    except tomllib.TOMLDecodeError as erreur:
        raise EtudeInvalide(f"{chemin.name} n'est pas du TOML valide : {erreur}") from erreur
    connues = {"maquette", "usage", "periode", "fenetres", "zones", "voisins", "lieu", "ventilation", "scenario",
               "plan", "climatisation", "parois", "energie", "dimensionnement", "consigne", "batiment", "usage_regle", "sol",
               "local_sous_le_plancher", "convection_exterieure", "terrain", "ombres_tous_les_n_jours",
               "calculs_en_meme_temps", "carbone", "objectifs", "propositions", "emetteur", "part_rayonnante",
               "type_d_ouvrant", "fourchette_des_occupants",
               "fenetres_ouvertes_sous_climatisation", "ponts_thermiques", "fourchette_bureaux_loi_de_rijal",
               "air_entre_niveaux", "planchers_adiabatiques"}
    inconnues = sorted(set(donnees) - connues)
    if inconnues:
        raise EtudeInvalide(f"clés inconnues : {', '.join(inconnues)}. Connues : {', '.join(sorted(connues))}")
    if "maquette" in donnees and "batiment" in donnees:
        raise EtudeInvalide("une maquette et une table [batiment] : il faut choisir l'une des 2")
    if "maquette" not in donnees and "batiment" not in donnees:
        raise EtudeInvalide("il manque la maquette : maquette = \"batiment.ifc\", ou le bâtiment par ses chiffres "
                            "dans une table [batiment]")
    ou = donnees.get("lieu", {})
    coordonnees = None
    if ("latitude" in ou) != ("longitude" in ou):
        raise EtudeInvalide("[lieu] : latitude et longitude vont ensemble")
    if "latitude" in ou:
        coordonnees = (float(ou["latitude"]), float(ou["longitude"]))
    inconnues = sorted(set(ou) - CLES_DU_LIEU)
    if inconnues:
        raise EtudeInvalide(f"[lieu] : clés inconnues : {', '.join(inconnues)}. Connues : {', '.join(sorted(CLES_DU_LIEU))}")
    air = donnees.get("ventilation", {})
    inconnues = sorted(set(air) - CLES_DE_LA_VENTILATION)
    if inconnues:
        raise EtudeInvalide(f"[ventilation] : clés inconnues : {', '.join(inconnues)}. Connues : "
                            f"{', '.join(sorted(CLES_DE_LA_VENTILATION))} ; le reste (débit et heures de "
                            f"surventilation...) se règle dans un élément « ventilation » de scénario")
    plan = dict(donnees.get("plan", {}))
    inconnues = sorted(set(plan) - PARAMETRES_DU_PLAN)
    if inconnues:
        raise EtudeInvalide(
            f"[plan] : clés inconnues : {', '.join(inconnues)}. Connues : {', '.join(sorted(PARAMETRES_DU_PLAN))}")
    plan["etages"] = [(chemin.parent / e).resolve() for e in plan.get("etages", [])]
    try:
        parois = hyp.Parois(**donnees.get("parois", {}))
    except (TypeError, ValueError) as erreur:
        raise EtudeInvalide(f"[parois] : {erreur}") from erreur
    try:
        les_ponts = ponts.lire(donnees.get("ponts_thermiques"))
    except ValueError as erreur:
        raise EtudeInvalide(f"ponts_thermiques : {erreur}") from erreur
    try:
        les_passages = tuple(air_entre_niveaux.lire(donnees.get("air_entre_niveaux", [])))
    except ValueError as erreur:
        raise EtudeInvalide(f"air_entre_niveaux : {erreur}") from erreur
    try:
        energie = energies.Energie(**donnees["energie"]) if "energie" in donnees else None
    except (TypeError, ValueError) as erreur:
        raise EtudeInvalide(f"[energie] : {erreur}") from erreur
    taille = donnees.get("dimensionnement", {})
    inconnues = sorted(set(taille) - {"temperature_de_base_c"})
    if inconnues:
        raise EtudeInvalide(f"[dimensionnement] : clés inconnues : {', '.join(inconnues)}. "
                            f"Connue : temperature_de_base_c")
    de_base = taille.get("temperature_de_base_c")
    if de_base is not None and (isinstance(de_base, bool) or not isinstance(de_base, (int, float))
                                or not -50.0 <= de_base <= 15.0):
        raise EtudeInvalide(f"[dimensionnement] : temperature_de_base_c = {de_base} n'est pas une température "
                            f"extérieure de base (de -50 à 15 °C)")
    try:
        carbone = carbone_construit.lire_les_reglages(donnees.get("carbone"))
    except ValueError as erreur:
        raise EtudeInvalide(str(erreur)) from erreur
    climat = ou.get("climat", "type")
    for un in climat if isinstance(climat, list) else [climat]:
        if not climats.nom_valide(un):
            raise EtudeInvalide(f"[lieu] climat = {un!r} : type, type_mesuree, ete_le_plus_chaud, futur, futur_chaud, "
                                "ou une année (2022)")
    if isinstance(climat, list) and not climat:
        raise EtudeInvalide("[lieu] climat : une liste vide")
    # Lu ici et non dans Etude : calculer_par_climat rejoue l'étude climat par climat, "type" compris.
    source = ou.get("source_de_l_annee_reelle", climats.SOURCE_PAR_DEFAUT)
    if source != climats.SOURCE_PAR_DEFAUT and not any(
            climats.est_une_annee(un) for un in (climat if isinstance(climat, list) else [climat])):
        raise EtudeInvalide(f"[lieu] source_de_l_annee_reelle = \"{source}\" : sans année réelle dans [lieu] climat "
                            f"(par exemple 2022), elle ne change rien ; à retirer, ou à garder avec une année")
    # L'année type mesurée vient toujours de Météo-France : la clé de source ne la concerne pas, celle de la
    # température si, vraie par défaut comme avec une année mesurée.
    mesuree = source == "station" or "type_mesuree" in (climat if isinstance(climat, list) else [climat])
    proche = ou.get("temperature_a_la_station_la_plus_proche", mesuree)    # par défaut avec une station mesurée
    if not isinstance(proche, bool):
        raise EtudeInvalide("[lieu] temperature_a_la_station_la_plus_proche : vrai ou faux")
    if proche and not mesuree:
        raise EtudeInvalide("[lieu] temperature_a_la_station_la_plus_proche = true ne vaut qu'avec "
                            "source_de_l_annee_reelle = \"station\" (une année mesurée par Météo-France) ou climat = "
                            "\"type_mesuree\" ; à retirer, ou à garder avec l'une des 2")
    scenarios = []
    for fiche in donnees.get("scenario", []):
        if "nom" not in fiche:
            raise EtudeInvalide("un scénario n'a pas de nom")
        scenarios += _scenarios(fiche, parois, chemin.parent,
                                entretien_seul=energie is not None and energie.retour_vise_ans is not None)
    if str(donnees.get("maquette", "")).lower().endswith(".ifc") and any(
            isinstance(e, serres.Serre) for s in scenarios for e in s.elements):
        raise EtudeInvalide("serre : une maquette IFC n'est pas traitée (façades et baies à vérifier) ; décrire le "
                            "bâtiment par ses chiffres ([batiment])")
    return Etude(
        maquette=(chemin.parent / donnees["maquette"]).resolve() if "maquette" in donnees else None,
        batiment=dict(donnees.get("batiment", {})), reglages_d_usage=dict(donnees.get("usage_regle", {})),
        sol=dict(donnees.get("sol", {})), local_sous_le_plancher=_local_lu(donnees, chemin.parent),
        convection_exterieure=str(donnees.get("convection_exterieure", "energyplus")),
        terrain=str(donnees["terrain"]) if "terrain" in donnees else None, albedo_du_sol=ou.get("albedo_du_sol"),
        albedo_du_sol_horaire=_albedo_horaire_lu(ou, chemin.parent),
        meteo=(chemin.parent / ou["meteo"]).resolve() if "meteo" in ou else None, climat=climat, carbone=carbone,
        source_de_l_annee_reelle=source, temperature_a_la_station_la_plus_proche=proche,
        objectifs=dict(donnees.get("objectifs", {})), propositions=dict(donnees.get("propositions", {})),
        parois_donnees=tuple(donnees.get("parois", {})),
        type_d_ouvrant=str(donnees.get("type_d_ouvrant", "francaise")),
        usage=donnees.get("usage", "bureau"), periode=donnees.get("periode", "1975_1988"),
        fenetres=donnees.get("fenetres", "ouvrables"), zones=booleen(donnees.get("zones", False), "zones"),
        planchers_adiabatiques=booleen(donnees.get("planchers_adiabatiques", False), "planchers_adiabatiques"),
        voisins=booleen(donnees.get("voisins", False), "voisins"), adresse=ou.get("adresse"), coordonnees=coordonnees,
        double_flux=booleen(air.get("double_flux", False), "[ventilation] double_flux"),
        surventilation=booleen(air.get("surventilation", False), "[ventilation] surventilation"),
        recuperation=air.get("recuperation"),
        scenarios=scenarios, plan=plan, climatisation=booleen(donnees.get("climatisation", False), "climatisation"),
        parois=parois, energie=energie, temperature_de_base_c=de_base, consigne=str(donnees.get("consigne", "air")),
        ombres_tous_les_n_jours=donnees.get("ombres_tous_les_n_jours", moteur.OMBRES_TOUS_LES_N_JOURS),
        calculs_en_meme_temps=donnees.get("calculs_en_meme_temps"),
        heure_des_horaires=str(ou.get("heure_des_horaires", horloges.HEURE_PAR_DEFAUT)),
        jours_feries=ou.get("jours_feries", horloges.FERIES_PAR_DEFAUT),
        fuseau=str(ou["fuseau"]) if "fuseau" in ou else None, annee_du_calendrier=ou.get("annee_du_calendrier"),
        vacances_scolaires=ou.get("vacances_scolaires", True),
        zone_scolaire=str(ou["zone_scolaire"]).upper() if "zone_scolaire" in ou else None,
        emetteur=donnees.get("emetteur"), part_rayonnante=donnees.get("part_rayonnante"),
        fourchette_des_occupants=donnees.get("fourchette_des_occupants", False),
        fenetres_ouvertes_sous_climatisation=booleen(donnees.get("fenetres_ouvertes_sous_climatisation", False),
                                                     "fenetres_ouvertes_sous_climatisation"),
        fourchette_bureaux_loi_de_rijal=booleen(donnees.get("fourchette_bureaux_loi_de_rijal", False),
                                                "fourchette_bureaux_loi_de_rijal"),
        ponts_thermiques=les_ponts, air_entre_niveaux=les_passages,
        ponts_thermiques_donnes=donnees.get("ponts_thermiques", False) is not False)


def consigne_lue(donnee, usage: Optional[str] = None) -> Tuple[float, List[str]]:
    """Une consigne de chauffage : un nombre, ou le nom d'une température mesurée du catalogue (« cnl2_chambre_hiver »,
    « cnl2_chambre_hiver:p90 »). Rend (la consigne en °C, ce que le compte rendu doit en dire). Lève ValueError."""
    if isinstance(donnee, bool) or not isinstance(donnee, (int, float, str)):
        raise ValueError(f"{donnee!r} : une consigne en °C, ou le nom d'une température mesurée du catalogue")
    if not isinstance(donnee, str):
        if not 0.0 <= donnee <= 40.0:
            raise ValueError(f"{donnee!r} n'est pas une consigne, de 0 à 40 °C")
        return float(donnee), []
    valeur, entree, quoi = comportements.temperature(donnee)
    dit = [f"consigne de chauffage : {valeur:g} °C, {quoi} de « {entree.nom} » ; {comportements.dire(entree)}",
           f"à savoir : {valeur:g} °C est une température d'air mesurée dans une pièce (la pièce et la saison sont dites "
           f"ci-dessus), pas le réglage d'un thermostat : elle est prise comme consigne [H] ; elle vaut pour le "
           f"logement, et ne se ventile pas par type de logement dans les sources lues"]
    avertir = comportements.avertissement(entree, usage)
    if avertir:
        dit.append(avertir)
    return valeur, dit


def _scenarios(fiche: Dict[str, Any], parois_de_l_etude: hyp.Parois, dossier: Optional[Path] = None,
               entretien_seul: bool = False) -> List[Scenario]:
    """Le ou les scénarios d'une fiche : un seul, ou un par âge quand elle porte `annees`."""
    inconnues = sorted(set(fiche) - {"nom", "element", "parois", "annees", "carbone_kg", "carbone", "chauffage_c",
                                     "cout"})
    if inconnues:
        raise EtudeInvalide(f"scénario « {fiche['nom']} » : clés inconnues : {', '.join(inconnues)}")
    nom, elements = str(fiche["nom"]), [element(e, dossier) for e in fiche.get("element", [])]
    for classe in UN_SEUL_PAR_SCENARIO:
        if sum(isinstance(e, classe) for e in elements) > 1:
            en_clair = next(n for n, c in types_connus().items() if c is classe)
            raise EtudeInvalide(f"scénario « {nom} » : un seul élément « {en_clair} » par scénario, il vaut pour "
                                f"tout le bâtiment")
    if any(isinstance(e, tveg.ToitureVegetalisee) for e in elements):
        for classe, en_clair in PAS_AVEC_LA_TOITURE_VEGETALISEE.items():
            if any(isinstance(e, classe) for e in elements):
                raise EtudeInvalide(
                    f"scénario « {nom} » : « toiture_vegetalisee » et « {en_clair} » ensemble : "
                    + ("le revêtement serait sous le substrat, sans effet" if classe is ps.Toit else
                       "des panneaux au-dessus des plantes ne sont pas traités par le modèle d'EnergyPlus"))
    for pose in elements:
        if isinstance(pose, serres.Serre):
            refus = serres.conflits(pose, elements, types_connus())
            if refus:
                raise EtudeInvalide(f"scénario « {nom} », serre : " + " ; ".join(refus))
    changees = dict(fiche.get("parois", {}))
    try:
        dataclasses.replace(parois_de_l_etude, **changees)
    except (TypeError, ValueError) as erreur:
        raise EtudeInvalide(f"scénario « {nom} », [scenario.parois] : {erreur}") from erreur
    conflits = hyp.conflits_du_scenario(parois_de_l_etude, changees)
    if conflits:
        raise EtudeInvalide(f"scénario « {nom} », [scenario.parois] : " + " ; ".join(conflits))
    donne = fiche.get("carbone_kg")
    if donne is not None and (isinstance(donne, bool) or not isinstance(donne, (int, float)) or donne < 0):
        raise EtudeInvalide(f"scénario « {nom} » : carbone_kg = {donne!r} : un nombre de kg CO2e, positif")
    propre = dict(fiche.get("carbone", {}))
    try:
        carbone_construit.lire_les_reglages(propre)
    except ValueError as erreur:
        raise EtudeInvalide(f"scénario « {nom} », [scenario.carbone] : {erreur}") from erreur
    cout = None
    if "cout" in fiche:
        try:
            cout = rentabilite.lire_cout(fiche["cout"], entretien_seul)
        except rentabilite.CoutInvalide as erreur:
            raise EtudeInvalide(f"scénario « {nom} », [scenario.cout] : {erreur}") from erreur
    consigne = fiche.get("chauffage_c")
    if consigne is not None:
        try:
            consigne_lue(consigne)
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {nom} », chauffage_c : {erreur}") from erreur
    if "annees" not in fiche:
        return [Scenario(nom, elements, changees, donne, propre, chauffage_c=consigne, cout=cout)]
    annees = fiche["annees"]
    if not isinstance(annees, list) or not annees or any(
            isinstance(a, bool) or not isinstance(a, (int, float)) or a < 0 for a in annees):
        raise EtudeInvalide(f"scénario « {nom} » : annees est une liste d'âges en années, par exemple [1, 5, 15]")
    if not any(isinstance(e, _VEGETAL) for e in elements):
        raise EtudeInvalide(f"scénario « {nom} » : annees ne vaut que pour un scénario qui porte une plante")
    suite = []
    for age in annees:
        try:
            vieillis = [vegetation.a_l_age(e, float(age)) if isinstance(e, _VEGETAL) else e for e in elements]
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {nom} » : {erreur}") from erreur
        suite.append(Scenario(f"{nom}, à {age:g} an{'s' if age >= 2 else ''}", vieillis, changees, donne, propre,
                              famille=nom, age=float(age), chauffage_c=consigne, cout=cout))
    return suite


# Les clés que lisent les tables [lieu] et [ventilation] : une autre est refusée, au lieu d'être ignorée en silence.
CLES_DU_LIEU = {"adresse", "latitude", "longitude", "meteo", "climat", "albedo_du_sol", "albedo_du_sol_horaire",
                "heure_des_horaires",
                "jours_feries", "fuseau", "annee_du_calendrier", "vacances_scolaires", "zone_scolaire",
                "source_de_l_annee_reelle", "temperature_a_la_station_la_plus_proche"}
CLES_DE_LA_VENTILATION = {"double_flux", "surventilation", "recuperation"}
PARAMETRES_DU_PLAN = {"etages", "hauteur_d_etage_m", "allege_m", "hauteur_de_baie_m", "nord_deg", "unite",
                      "calques_murs", "calques_baies", "calque_emprise"}


def relever(etude: Etude):
    """Le relevé du bâtiment de l'étude : maquette IFC, plans DXF, bâtiment commun (JSON) ou ses chiffres."""
    if etude.batiment:
        from rayflect.io import releve_par_chiffres

        ou = dict(zip(("latitude", "longitude"), etude.coordonnees)) if etude.coordonnees else {}
        try:
            return releve_par_chiffres.lire(**etude.batiment, **ou)
        except TypeError as erreur:
            raise EtudeInvalide(f"[batiment] : {str(erreur).split(') ')[-1]}") from erreur
        except releve_par_chiffres.ChiffresInvalides as erreur:
            raise EtudeInvalide(f"[batiment] : {erreur}") from erreur
    absents = [f for f in [etude.maquette] + list(etude.plan.get("etages", [])) if not Path(f).exists()]
    if absents:
        raise EtudeInvalide(f"maquette introuvable : {', '.join(str(f) for f in absents)}")
    if etude.maquette.suffix.lower() == ".json":
        from rayflect.io import lecture_batiment_commun

        try:
            return lecture_batiment_commun.lire(etude.maquette)
        except lecture_batiment_commun.BatimentNonLu as erreur:
            raise EtudeInvalide(f"bâtiment non lu : {erreur}") from erreur
    if etude.maquette.suffix.lower() in (".dxf", ".dwg"):
        from rayflect.io import lecture_dxf

        parametres = {c: v for c, v in etude.plan.items() if c != "etages"}
        try:
            return lecture_dxf.lire([etude.maquette] + list(etude.plan.get("etages", [])), **parametres)
        except lecture_dxf.PlanNonLu as erreur:
            raise EtudeInvalide(f"plan non lu : {erreur}") from erreur
    from rayflect.io import lecture_ifc

    try:
        return lecture_ifc.lire(etude.maquette)
    except lecture_ifc.FormatNonLu as erreur:
        raise EtudeInvalide(f"maquette non lue : {erreur}") from erreur


MODELE = '''# Une étude Rayflect. La lancer : rayflect etude ce_fichier.toml
maquette = "batiment.ifc"           # chemin relatif à ce fichier
usage = "bureau"                    # bureau, enseignement, logement, sante, activite, hebergement, commerce ou
                                    # industrie_3x8
periode = "1975_1988"               # avant_1948, 1949_1974, 1975_1988, 1989_2000, 2001_2005, 2006_2012,
                                    # 2013_2020 ou 2021_et_apres
fenetres = "ouvrables"              # fermees, ouvrables ou nuit (ouvertes aussi la nuit)
zones = false                       # true : zones de façade et noyau sur les grands plateaux
planchers_adiabatiques = false      # true : le plancher entre 2 niveaux chauffés ne conduit pas la chaleur, l'ancien calcul
voisins = false                     # true : ombre des bâtiments voisins (BD TOPO, France)
climatisation = false               # true : refroidi à 26 °C, le résultat devient un besoin de froid en kWh ;
                                    # à toute heure, sauf avec [usage_regle] froid_reduit_c ; fenêtres fermées
                                    # quand il fait plus chaud dehors que la consigne de froid
consigne = "air"                  # air : un thermostat courant ; ressentie : air et parois, la lecture haute
# emetteur = "radiateurs_a_eau"     # par défaut celui de l'usage ; soufflage, convecteurs_electriques,
                                    # radiateurs_a_eau, plancher_chauffant, panneaux_rayonnants ou tubes_radiants
# part_rayonnante = 0.3             # ou la part de la chaleur rayonnée vers les parois, de 0 à 1
# ombres_tous_les_n_jours = 7       # 1 par défaut ; à espacer si le calcul est trop long (voisins, arbres)
# calculs_en_meme_temps = 2         # par défaut la moitié des processeurs du poste ; 1 : l'un après l'autre

[lieu]
adresse = "1 place de la Bourse, Bordeaux"
# ou, hors de France :
# latitude = 44.841
# longitude = -0.570

[ventilation]
double_flux = false
surventilation = false
# recuperation = 0.5                # avec double_flux = true ; sans cette clé, 0,73 (règlement (UE) n° 1253/2014)

# Ce qu'on sait des parois. Tout ce qui n'est pas donné vient de la période de construction.
# [parois]
# isolation_des_murs = "interieure"     # aucune, interieure ou exterieure
# isolant_des_murs_cm = 10
# isolant_du_toit_cm = 20
# vitrage = "double_peu_emissif"        # simple, double, double_peu_emissif, triple, controle_solaire
# inertie = "lourde"                    # lourde ou legere

# Pour avoir l'énergie achetée, le CO2 et les euros. Sans cette table, le résultat reste en besoins.
# [energie]
# chauffage = "gaz"                     # gaz, gaz_ancien, fioul, propane, bois, electrique, pac, reseau_de_chaleur
# prix_chauffage_eur_kwh = 0.11         # sinon : prix moyen d'Eurostat pour l'électricité et le gaz
# retour_vise_ans = 20                  # le prix maximal de chaque scénario pour se rembourser en 20 ans, par
                                        # l'énergie seule ; aucun coût supposé (rayflect.rentabilite)
# Ou une installation décrite, rendement calculé heure par heure ou par la 3CL-DPE 2021 (rayflect.systemes) :
# chauffage = "pac_air_eau"             # pac_air_air, chaudiere_gaz_condensation, effet_joule, sous_station...
# [energie.installation]
# emetteur = "plancher_chauffant"       # radiateurs, radiateurs_basse_temperature, soufflage, convecteurs...
# climatiseur = "split"                 # vrv, eau_glacee

# Sans maquette ni plan : le bâtiment par ses chiffres, à la place de la ligne `maquette`.
# [batiment]
# longueur_m = 30.0
# largeur_m = 12.0
# niveaux = 3
# hauteur_d_etage_m = 3.2
# azimut_avant_deg = 180                # vers où regarde la façade avant, un des 2 grands côtés
# vitrage_m2 = { S = 60.0, N = 30.0 }   # pour tout le bâtiment, par orientation

# Ce qu'on sait de l'usage, au-delà de ses valeurs par défaut.
# [usage_regle]
# apports_w_m2 = 12.0                   # et : air_neuf_m3_h_m2, heures = [8, 19], chauffage_c, froid_c,
# chauffage_reduit_c = 16.0             # part_hors_occupation, jours_ouvres_seuls, ferme_l_ete
# froid_reduit_c = "re2020"             # climatisé en occupation seule : 30 °C hors occupation, comme la RE2020 ;
                                        # sans cette clé, la climatisation tient sa consigne à toute heure

# Pour la puissance de chauffage à installer : la température extérieure de base du lieu.
# [dimensionnement]
# temperature_de_base_c = -5.0          # sinon : tirée de la météo de l'étude, trop douce, et demandée

[[scenario]]
nom = "sans"

[[scenario]]
nom = "casquettes"
[[scenario.element]]
type = "casquette"
profondeur_m = 0.8                  # jouée telle quelle ; "regle" : calculée baie par baie (baies au sud seulement)
orientations = ["SE", "S", "SO"]
# au_dessus_m = 0.3                 # l'écart entre le haut de la baie et la casquette ; 0 par défaut

[[scenario]]
nom = "BSO pilotés"
[[scenario.element]]
type = "bso"
pilotage = "chaleur"                # chaleur, soleil, toujours ou occupants
# population = [["jamais_baisse", 0.65], ["toujours_baisse", 0.35]]   # avec occupants : la population des baies

# Un choix de conception : changer le bâtiment lui-même, et le comparer à la maquette.
# [[scenario]]
# nom = "sud en bandeau"
# [scenario.parois]                     # les mêmes clés que [parois]
# vitrage = "controle_solaire"
# [[scenario.element]]
# type = "facade"
# orientations = ["S"]
# part_vitree = 0.6                     # de 0 à 0.95 ; ou baies_fois = 1.5

# L'air : les fenêtres qu'on ouvre, la ventilation mécanique. Un seul de chaque par scénario.
# [[scenario]]
# nom = "fenêtres ouvertes la nuit"
# [[scenario.element]]
# type = "ouvrants"
# heures = [22, 6]                      # sans cette clé : en occupation ; [0, 24] : jour et nuit
# traversant = false                    # true : des ouvrants sur 2 façades, et rien entre elles
#
# [[scenario]]
# nom = "surventilation de nuit"
# [[scenario.element]]
# type = "ventilation"
# surventilation_vol_h = 4.0            # et : double_flux = true
#
# Un ventilateur de plafond : il ne refroidit pas l'air, il relève le seuil d'inconfort (rayflect.ventilateur_de_plafond).
# [[scenario]]
# nom = "ventilateurs de plafond"
# [[scenario.element]]
# type = "ventilateur_de_plafond"
# puissance_w = 40                      # à donner : électrique, par appareil, à la vitesse réglée
# vitesse_d_air_m_s = 0.6               # au poste, de 0.6 à 2 ; et : nombre, part_couverte, temperature_de_marche_c,
#                                       # heures, mois, niveau

# Un mur Trombe : l'allège des façades sud devient un mur sombre derrière une vitre.
# [[scenario]]
# nom = "mur Trombe"
# [[scenario.element]]
# type = "mur_trombe"
# tablette_m = 0.4                      # une saillie au-dessus de la vitre, contre le soleil d'été
#
# Une serre accolée au sud, non chauffée, ouverte au-dessus de 26 °C toute l'année (rayflect.serre).
# [[scenario]]
# nom = "serre"
# [[scenario.element]]
# type = "serre"
# profondeur_m = 2.0
# ouverture_c = 26.0                    # et : mois_d_ouverture, niveaux, vitrage, toit, sol, store_d_ete, echange
#
# Des sondes géothermiques posées sur les besoins du scénario : la température de l'eau, suivie 10 ans.
# [[scenario]]
# nom = "sondes"
# [[scenario.element]]
# type = "sondes"
# rangees = [2, 3]                      # 6 sondes en grille
# profondeur_m = 100
# froid = "geocooling"                  # geocooling, machine ou aucun

# Un mur végétalisé : des modules plantés à 5 cm des murs pleins (rayflect.vegetation, d'après des mesures).
# [[scenario]]
# nom = "mur végétal"
# [[scenario.element]]
# type = "mur_vegetal"
# orientations = ["S", "O"]
# lame_d_air = "ventilee"               # ventilee (l'ordinaire) ou fermee ; ou resistance_m2k_w d'un système mesuré
# systeme = "bacs"                      # bacs ou panneaux, pour l'évaporation ; ou kc d'un système mesuré
# arrose = true                         # arrosé d'avril à octobre ; false : aucune évaporation

# Une toiture végétalisée extensive : un substrat de sédums de 10 cm sur le toit (rayflect.toiture_vegetalisee).
# [[scenario]]
# nom = "toiture végétalisée"
# [[scenario.element]]
# type = "toiture_vegetalisee"
# eau = "arrosee"                       # seche (sans eau, par défaut), pluie (pluie_mm_par_mois à donner) ou arrosee

# Une plantation suivie dans le temps : un calcul par âge, compté depuis la plantation. Le compte rendu la suit âge par
# âge (rayflect.trajectoire) : sa taille, l'ombre qu'elle fait en janvier et en juillet, ce qu'elle change. Une 2e
# plantation de tilleul_lent donne l'autre bord de la pousse.
# [[scenario]]
# nom = "tilleuls"
# annees = [1, 15, 30]
# [[scenario.element]]
# type = "arbre"
# est_m = 6.0                           # position du tronc, en mètres depuis l'origine de la maquette
# nord_m = -8.0
# essence = "tilleul"                   # tilleul, tilleul_lent, robinier ou platane
#
# Une plante grimpante devant les murs pleins : son ombre, et le mur qui voit ses feuilles au lieu du ciel.
# [[scenario]]
# nom = "vigne vierge"
# [[scenario.element]]
# type = "grimpante"
# age_ans = 2                           # la plante monte encore ; sans âge, le mur est couvert jusqu'en haut
'''


def _carte_des_voisins(latitude: float, longitude: float, rayon_m: float) -> dict:
    """La carte autour du lieu, gardée dans le cache pour ne pas la redemander."""
    from rayflect import environnement

    fichier = cache.dossier("voisins") / f"bdtopo_{latitude:.5f}_{longitude:.5f}_{rayon_m:.0f}.json"
    if fichier.exists():
        return json.loads(fichier.read_text(encoding="utf-8"))
    carte = environnement.telecharger(latitude, longitude, rayon_m)
    cache.deposer(fichier, json.dumps(carte).encode("utf-8"))
    return carte


def _reglages(epw, avec_production: bool, ombres_tous_les_n_jours: int = moteur.OMBRES_TOUS_LES_N_JOURS,
              horloge=None):
    from honeybee_energy.simulation.control import SimulationControl
    from honeybee_energy.simulation.parameter import SimulationParameter

    from rayflect import lumiere

    p = SimulationParameter()
    p.location = epw.location
    p.timestep = puissance.PAS_PAR_HEURE           # la pointe relit la météo à ce pas (rayflect.puissance)
    p.shadow_calculation.calculation_frequency = ombres_tous_les_n_jours
    p.simulation_control = SimulationControl(
        do_zone_sizing=False, do_system_sizing=False, do_plant_sizing=False,
        run_for_sizing_periods=False, run_for_run_periods=True)
    p.output.reporting_frequency = "Hourly"
    for sortie in (T_RESSENTIE, T_AIR, CHAUFFAGE, FROID, FROID_SENSIBLE) + lumiere.SORTIES:
        p.output.add_output(sortie)
    if avec_production:
        p.output.add_output(ps.PRODUCTION_PHOTOVOLTAIQUE)
        p.output.add_output(ps.PRODUCTION_ALTERNATIVE)
        p.output.add_output(EQUIPEMENTS_JOUES)  # de quoi vérifier l'heure des équipements (rayflect.autoconsommation)
    if horloge is not None:
        horloge.regler(p)                   # l'heure d'été des plannings, s'il y en a une
    return p


@dataclass(frozen=True)
class Avancement:
    """Où en est le calcul d'une étude, à l'instant où il est rendu."""
    etapes: Tuple[str, ...]                 # toutes les étapes de l'étude, dans l'ordre
    rang: int                               # l'étape en cours, à partir de 1
    part: float                             # la part du calcul faite, de 0 à 1
    reste_s: Optional[float]                # le temps restant estimé, ou None tant qu'on ne peut pas le dire
    en_cours: Dict[str, Optional[float]]    # les scénarios de l'étape : la part de leur année faite, ou None
                                            # pour celui qui attend qu'un processeur se libère

    @property
    def etape(self) -> str:
        return self.etapes[self.rang - 1]


PART_AVANT_D_ANNONCER = 0.03                # [H] en dessous, le temps restant ne serait qu'un tirage au sort


class _Suivi:
    """Tient le compte de ce qui est fait, et le rend à qui suit le calcul. Appelé depuis plusieurs fils."""

    def __init__(self, etude: Etude, a_la_fois: int, suivre: Optional[Callable[[Avancement], None]]) -> None:
        references = [s.nom for s in etude.scenarios if s.est_la_reference]
        autres = [s.nom for s in etude.scenarios if not s.est_la_reference]
        self.etapes = ["lire le bâtiment", "trouver le lieu et la météo"]
        self.etapes += [f"calculer « {nom} », le bâtiment tel qu'il est" for nom in references]
        if len(autres) == 1:
            self.etapes.append(f"calculer le scénario « {autres[0]} »")
        elif autres:
            self.etapes.append(f"calculer les {len(autres)} autres scénarios, {min(a_la_fois, len(autres))} à la fois"
                               if references else
                               f"calculer les {len(autres)} scénarios, {min(a_la_fois, len(autres))} à la fois")
        self.etapes.append("écrire le bilan")
        self._lots = [[nom] for nom in references] + ([autres] if autres else [])
        self._a_la_fois, self._suivre, self._verrou = a_la_fois, suivre, threading.Lock()
        self._parts = {s.nom: 0.0 for s in etude.scenarios}
        self._rang, self._lot, self._debut_du_lot, self._duree_d_un_seul = 0, [], 0.0, None
        self._partis: set = set()

    def etape(self, rang: int, lot: Sequence[str] = ()) -> None:
        """Passe à l'étape `rang`. `lot` : les scénarios qu'elle calcule."""
        with self._verrou:
            if self._lot and len(self._lot) == 1 and self._duree_d_un_seul is None:
                self._duree_d_un_seul = time.time() - self._debut_du_lot
            for nom in self._lot:
                self._parts[nom] = 1.0
            self._rang, self._lot, self._debut_du_lot = rang, list(lot), time.time()
            self._rendre()

    def scenario(self, nom: str, part: float) -> None:
        """Le scénario `nom` en est à `part` de son année. 0 : son calcul vient de partir."""
        with self._verrou:
            self._partis.add(nom)
            self._parts[nom] = max(self._parts[nom], min(part, 1.0))
            self._rendre()

    def _reste(self) -> Optional[float]:
        if not self._lot:
            return None if any(p < 1.0 for p in self._parts.values()) else 0.0
        fait = sum(self._parts[nom] for nom in self._lot) / len(self._lot)
        if fait < PART_AVANT_D_ANNONCER:
            return None
        reste = (time.time() - self._debut_du_lot) * (1.0 - fait) / fait
        for lot in self._lots:
            if lot == self._lot or all(self._parts[nom] >= 1.0 for nom in lot):
                continue
            if self._duree_d_un_seul is None:
                return None
            ensemble = min(self._a_la_fois, len(lot))
            reste += self._duree_d_un_seul * len(lot) / ensemble * (moteur.RALENTI_ENSEMBLE if ensemble > 1 else 1.0)
        return reste

    def _rendre(self) -> None:
        if self._suivre is None:
            return
        part = sum(self._parts.values()) / max(1, len(self._parts))
        if self._rang == len(self.etapes):
            part = 1.0
        self._suivre(Avancement(tuple(self.etapes), self._rang, part, self._reste(),
                                {nom: self._parts[nom] if nom in self._partis else None for nom in self._lot}))


@dataclass
class _Cadre:
    """Ce qui vaut pour tous les scénarios d'une étude : le bâtiment relevé, le lieu, la météo, l'usage."""
    etude: Etude
    sortie: Path
    releve: Any
    lieu: Any
    chemin_epw: Path
    controle: Any                           # ce que le contrôle de la météo a trouvé
    epw: Any
    choix: hyp.Hypotheses
    occupe: List[bool]
    vmc: ventilation.VMC
    base: Any                               # la température extérieure de base, voir rayflect.puissance
    le_sol: Any
    carte: Optional[dict]                   # la carte des voisins, ou None
    masques: Tuple[bool, bool, bool]        # voir _reglage_des_masques, sur tous les scénarios
    horloge: Any = None                     # l'heure et les jours fériés des horaires humains (rayflect.horloge)
    canicule: Any = None                    # les jours de canicule de la météo jouée (rayflect.canicule)
    local: Any = None                       # le local sous le plancher (rayflect.exterieur.Local), ou None : le sol
    albedo: Any = None                      # l'albédo du sol heure par heure (rayflect.exterieur.AlbedoHoraire), ou None


@dataclass
class _Pret:
    """Un scénario dont le fichier d'EnergyPlus est écrit : il n'y a plus qu'à le lancer."""
    scenario: Scenario
    dossier: Path
    idf: Path
    noms: Dict[str, Any]                    # par pièce : son étiquette (rang de niveau, nom, orientation)
    dit: List[str]                          # ce que le compte rendu dira de ce scénario
    reglages: Dict[str, object]             # les réglages du calcul, en clair
    aire_m2: float
    etendus: List[Tuple[Any, Any]]          # (type étendu, élément) : ceux qui retouchent le fichier ou lisent
    mesures: List[Any] = field(default_factory=list)    # ce que chaque élément a ajouté, voir rayflect.carbone
    aire_equipee_m2: float = 0.0            # le plancher des pièces qui ont les équipements de l'usage
    puissance_crete_kw: float = 0.0         # celle des panneaux photovoltaïques posés
    capteur: Optional[dict] = None          # le capteur solaire à air : l'élément, ses murs, l'air neuf qu'il remplace
    ponts: Optional[Tuple[List[str], dict]] = None  # les ponts thermiques : ce qu'on en dit, le décompte en W/K


@dataclass
class _Lu:
    """Ce qu'on a lu du calcul d'un scénario."""
    puissance: dict
    chauffage_kwh: int
    froid_kwh: int
    froid_avec_vapeur_kwh: int
    production_kwh: Optional[int]
    heures_chaudes: Dict[Any, int]          # par pièce : les heures d'occupation au-dessus du seuil
    autonomie: Dict[Any, Any]               # par pièce : la part des heures d'occupation à 300 lux
    temperatures: Dict[str, List[float]]    # par pièce : la température ressentie de l'année
    des_extensions: Dict[str, Any]
    chaleur: dict = dataclasses.field(default_factory=dict)    # le bilan par poste, voir rayflect.bilan
    confort_d_ete: Dict[Any, dict] = dataclasses.field(default_factory=dict)   # par pièce, voir rayflect.confort
    lumiere: Dict[Any, dict] = dataclasses.field(default_factory=dict)         # par pièce, voir rayflect.lumiere
    chauffage_radiateur_kwh: int = 0        # la part du chauffage que fournit le radiateur (rayflect.emetteur)
    air: Dict[str, List[float]] = dataclasses.field(default_factory=dict)   # par pièce : la température d'air de l'année
    instants: List[Any] = dataclasses.field(default_factory=list)          # les 8 760 heures (normales) de ces séries
    # Avec du photovoltaïque, heure par heure : la production alternative, le chauffage et le froid (vapeur comprise)
    # du bâtiment entier, pour l'autoconsommation (rayflect.autoconsommation).
    horaire_pv: Dict[str, List[float]] = dataclasses.field(default_factory=dict)
    instants_pv: List[Any] = dataclasses.field(default_factory=list)
    # Avec un capteur solaire à air, heure par heure : le soleil sur ses murs par orientation, et le chauffage du
    # bâtiment entier (rayflect.capteur_solaire_a_air).
    horaire_capteur: Dict[str, Any] = dataclasses.field(default_factory=dict)
    instants_capteur: List[Any] = dataclasses.field(default_factory=list)
    # Avec une installation décrite dans [energie] : chauffage et froid de l'année heure par heure, jour de base par
    # pièce et par niveau (rayflect.systemes).
    horaire_systeme: Dict[str, Any] = dataclasses.field(default_factory=dict)
    # Avec un ventilateur de plafond (rayflect.ventilateur_de_plafond) : son résumé, et son électricité heure par heure.
    ventilateur: Dict[str, Any] = dataclasses.field(default_factory=dict)
    ventilateur_horaire: List[float] = dataclasses.field(default_factory=list)


def _cadrer(etude: Etude, sortie, dire: Callable[[str], None],
            etape: Callable[[int], None] = lambda rang: None) -> _Cadre:
    """Le relevé, le lieu, la météo et l'usage : tout ce qui se décide avant le premier scénario."""
    from ladybug.epw import EPW

    from rayflect.io import meteo, releve as releves

    sortie = Path(sortie).resolve()
    etape(1)
    releve = relever(etude)
    dire(releves.resume(releve))
    etape(2)
    if etude.meteo is not None and not etude.meteo.exists():
        raise EtudeInvalide(f"fichier météo introuvable : {etude.meteo}")
    coordonnees = etude.coordonnees
    if etude.meteo is not None and not etude.adresse and coordonnees is None:
        coordonnees = exterieur.position_de_la_meteo(EPW(str(etude.meteo)))     # le lieu est celui du fichier
    try:
        lieu = lieux.choisir(etude.adresse, coordonnees, releve)
    except lieux.LieuIntrouvable as erreur:
        raise EtudeInvalide(f"lieu à demander : {erreur}") from erreur
    lieux.completer(lieu)                   # commune, département, altitude : sans réponse, le calcul continue
    dire(f"lieu : {lieu.resume()}")
    for ligne in lieu.fiche():
        dire(f"lieu, {ligne}")
    for remarque in lieu.remarques:
        dire(f"lieu, à savoir : {remarque}")
    if etude.meteo is not None:
        chemin_epw, controle = etude.meteo, meteo.controler(etude.meteo)
        controle.remarques.insert(0, f"fichier météo donné : {etude.meteo.name}")
    else:
        chemin_epw, controle = meteo.preparer(lieu.latitude, lieu.longitude, cache.dossier("meteo"))
    if not controle.bon:
        raise EtudeInvalide("météo inutilisable : " + " ; ".join(controle.defauts))
    if isinstance(etude.climat, list):
        raise EtudeInvalide("plusieurs climats : les jouer par calculer_par_climat")
    autre = None
    if etude.climat != "type":
        try:
            autre = climats.preparer(etude.climat, lieu.latitude, lieu.longitude, chemin_epw, cache.dossier("meteo"),
                                     etude.source_de_l_annee_reelle, lieu.departement, lieu.altitude_m,
                                     etude.temperature_a_la_station_la_plus_proche)
        except climats.ClimatIndisponible as erreur:
            raise EtudeInvalide(f"climat « {etude.climat} » : {erreur}") from erreur
        chemin_epw = autre.chemin
        controle = meteo.controler(chemin_epw)
        if not controle.bon:
            raise EtudeInvalide(f"climat « {autre.nom} » inutilisable : " + " ; ".join(controle.defauts))
        controle.remarques = [f"climat : {autre.nom}"] + autre.remarques + controle.remarques
    for remarque in controle.remarques:
        dire(f"météo, à savoir : {remarque}")

    epw = EPW(str(chemin_epw))
    annee, origine = horloges.annee_par_defaut(etude.annee_du_calendrier, *annee_de_la_meteo(etude.meteo, autre))
    la_canicule = canicules.de_la_meteo(list(epw.dry_bulb_temperature.values), lieu.departement, annee)
    controle.remarques.append(la_canicule.dit)
    dire(f"météo, à savoir : {la_canicule.dit}")
    try:
        horloge = horloges.de_l_etude(etude.heure_des_horaires, etude.jours_feries, etude.fuseau, lieu.departement,
                                      float(epw.location.time_zone),
                                      hyp.usage_regle(etude.usage, etude.reglages_d_usage), annee, origine,
                                      etude.vacances_scolaires, etude.zone_scolaire)
    except ValueError as erreur:
        raise EtudeInvalide(f"[lieu] : {erreur}") from erreur
    for ligne in horloge.dits:
        dire(f"heure des horaires : {ligne}")
    choix = hyp.Hypotheses(etude.usage, etude.periode, etude.fenetres != "fermees", etude.fenetres == "nuit",
                           etude.climatisation, etude.parois, tuple(sorted(
                               (c, tuple(v) if isinstance(v, list) else v) for c, v in etude.reglages_d_usage.items())),
                           zone=climat.zone(lieu.departement), feries=horloge.feries_du_planning(),
                           emetteur=etude.emetteur, part_rayonnante=etude.part_rayonnante,
                           jours_ouvres_avant_mars=horloge.jours_ouvres_avant_mars(),
                           vacances=horloge.vacances_du_planning())
    vmc = etude.la_vmc()
    carte = _carte_des_voisins(lieu.latitude, lieu.longitude, 200.0) if etude.voisins else None
    # Un seul réglage des ombres pour tous les scénarios comparés : sinon l'écart entre 2 méthodes se lit
    # comme un effet de la protection. La méthode rapide prend tout masque pour opaque : dès qu'un scénario
    # porte un feuillage, des lames de saison ou un store banne, tous passent par la méthode géométrique ; et sans les
    # reflets pour les 2 derniers, sauf si l'étude porte aussi des plantes.
    masques = _reglage_des_masques(e for s in etude.scenarios for e in s.elements)
    base = puissance.base_du_lieu(epw, etude.temperature_de_base_c)
    du_lieu = climat.temperature_de_base(lieu.departement, lieu.altitude_m)
    if etude.temperature_de_base_c is None and du_lieu is not None:
        # Le département et l'altitude en disent plus que l'année type, qui ne contient pas de vague de froid.
        base = puissance.Base(du_lieu[0], du_lieu[1], f"température extérieure de base : {du_lieu[0]:g} °C pris "
                                                      f"pour le {du_lieu[1]}")
    try:
        # Sans [sol] ni local : air_amorti derrière le Ue de la 3CL (posé par scénario, exterieur.poser_le_terre_plein).
        le_sol = (exterieur.sol(epw, **etude.sol) if etude.sol or etude.local_sous_le_plancher
                  else exterieur.sol_par_defaut(epw))
    except (TypeError, ValueError) as erreur:
        raise EtudeInvalide(f"[sol] : {erreur}") from erreur
    local = None
    if etude.local_sous_le_plancher:
        try:
            local = exterieur.local_sous_le_plancher(**etude.local_sous_le_plancher)
        except (TypeError, ValueError) as erreur:
            raise EtudeInvalide(f"[local_sous_le_plancher] : {erreur}") from erreur
    albedo = None
    if etude.albedo_du_sol_horaire is not None:
        try:
            albedo = exterieur.albedo_horaire(etude.albedo_du_sol_horaire, chemin_epw)
        except ValueError as erreur:
            raise EtudeInvalide(f"[lieu] albedo_du_sol_horaire : {erreur}") from erreur
    # Les heures occupées que le calcul joue, à l'heure des plannings : celles que les sorties relisent.
    occupe = hyp.heures_occupees(choix.l_usage(), horloge=horloge)
    return _Cadre(etude, sortie, releve, lieu, chemin_epw, controle, epw, choix, occupe, vmc, base, le_sol, carte,
                  masques, horloge, la_canicule, local, albedo)


def annee_de_la_meteo(meteo_donnee: Optional[Path], autre: Optional[climats.Climat]) -> Tuple[Optional[int], str]:
    """L'année de la météo d'une étude quand elle en a une seule, sinon None ; et ce qui en décide (rayflect.horloge).

    `autre` : le climat préparé quand ce n'est pas l'année type ; `meteo_donnee` : le fichier de [lieu] meteo."""
    if autre is not None:
        if autre.annee is not None:
            return autre.annee, f"{autre.nom}, dont les jours sont ceux de {autre.annee}"
        return None, f"{autre.nom} mêle 12 mois de 12 années, aucun calendrier réel ne lui correspond"
    if meteo_donnee is not None:
        return horloges.annee_d_un_fichier(meteo_donnee)
    return None, "l'année type mêle 12 mois de 12 années, aucun calendrier réel ne lui correspond"


def _construire(cadre: _Cadre, scenario: Scenario, contexte: Dict[str, Any]):
    """Le bâtiment d'un scénario et les réglages de son calcul.

    Rend (modèle, compte rendu de la conversion, réglages, textes à ajouter au fichier, ce qu'il faut en dire,
    éléments étendus posés).
    """
    from rayflect import environnement, lumiere
    from rayflect.io import releve_vers_honeybee

    etude = cadre.etude
    nom_du_modele = etude.maquette.stem if etude.maquette is not None else "batiment"
    modele, rendu = releve_vers_honeybee.convertir(cadre.releve, nom_du_modele, "linteau" if etude.zones else None,
                                                   coupler_les_niveaux=not etude.planchers_adiabatiques)
    dossier = cadre.sortie / nom_de_dossier(scenario.nom)
    dossier.mkdir(parents=True, exist_ok=True)
    # Les réglages d'abord : un élément étendu peut ainsi les lire et les changer (contexte["reglages"]).
    reglages = _reglages(cadre.epw, any(isinstance(e, ps.PhotovoltaiqueEnToiture) for e in scenario.elements),
                         etude.ombres_tous_les_n_jours, cadre.horloge)
    puissance.ajouter_le_jour_de_base(reglages, cadre.epw, cadre.base)
    reglages.terrain_type = etude.le_terrain
    if cadre.carte is not None:
        environnement.regler_le_calcul_des_ombres(reglages)
    if cadre.masques[0]:
        environnement.regler_pour_des_masques_transparents(reglages, sans_reflets=cadre.masques[2])
    # Un mur Trombe ou une serre demande de suivre le soleil jusqu'au mur. Dès qu'un scénario en porte un, tous sont calculés
    # ainsi : sinon l'écart entre 2 répartitions du soleil se lirait comme un effet du mur.
    if any(isinstance(e, (trombe.MurTrombe, serres.Serre)) for s in etude.scenarios for e in s.elements):
        trombe.suivre_le_soleil_dedans(reglages)
    # La latitude, pour la règle des casquettes ; leurs poses, notées pour une seule ligne par scénario.
    contexte.update(dossier=dossier, rendu=rendu, scenario=scenario.nom, reglages=reglages,
                    latitude=getattr(cadre.lieu, "latitude", None), casquettes_posees=[])
    ajouts, etendus = [], []
    # Les variantes de conception d'abord : les parois, l'aération et les protections se règlent sur les baies.
    dit = []
    mesures: List[carbone_construit.Mesure] = []
    contexte["mesures_carbone"] = mesures
    for pose in scenario.elements:
        if isinstance(pose, variantes.Facade):
            avant_vitrage = _aire_des_baies(modele)
            dit += variantes.poser(modele, pose)
            mesures.append(carbone_construit.Mesure("facade", max(0.0, _aire_des_baies(modele) - avant_vitrage),
                                                    "m² de vitrage ajoutés"))
    du_scenario = cadre.choix
    if scenario.parois:
        conflits = hyp.conflits_du_scenario(etude.parois, dict(scenario.parois))
        if conflits:
            raise EtudeInvalide(f"scénario « {scenario.nom} », [scenario.parois] : " + " ; ".join(conflits))
        try:
            du_scenario = dataclasses.replace(cadre.choix, parois=dataclasses.replace(etude.parois, **scenario.parois))
        except (TypeError, ValueError) as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} », [scenario.parois] : {erreur}") from erreur
        avant = hyp.parois_retenues(etude.periode, etude.parois, cadre.choix.zone)
        apres = hyp.parois_retenues(etude.periode, du_scenario.parois, cadre.choix.zone)
        dit += [f"{cle} : {avant[cle][0]:g} dans l'étude, {apres[cle][0]:g} ici ({apres[cle][1]})"
                for cle in avant if avant[cle][0] != apres[cle][0]]
        dit += [f"{cle} : {getattr(etude.parois, cle) or 'non donné'} dans l'étude, {scenario.parois[cle]} ici"
                for cle in ("isolation_des_murs", "inertie")
                if cle in scenario.parois and scenario.parois[cle] != getattr(etude.parois, cle)]
        if "paroi" in scenario.parois:
            dit += [f"parois données ([[parois.paroi]]) : {len(du_scenario.parois.paroi)} ici, à la place des "
                    f"{len(etude.parois.paroi)} de l'étude"] + [d.en_clair() for d in du_scenario.parois.paroi]
    if scenario.chauffage_c is not None:
        try:
            consigne, a_dire = consigne_lue(scenario.chauffage_c, etude.usage)
            reglages_d_usage = {**dict(du_scenario.reglages_d_usage), "chauffage_c": consigne}
            hyp.usage_regle(etude.usage, reglages_d_usage)
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} », chauffage_c : {erreur}") from erreur
        du_scenario = dataclasses.replace(du_scenario, reglages_d_usage=tuple(sorted(reglages_d_usage.items())))
        dit += a_dire or [f"consigne de chauffage : {consigne:g} °C, donnée pour ce scénario"]
    try:
        hyp.appliquer(modele, du_scenario, {piece: e[0] for piece, e in rendu.etiquettes.items()})
    except ValueError as erreur:
        raise EtudeInvalide(f"scénario « {scenario.nom} », parois : {erreur}") from erreur
    dit += hyp.dire_les_planchers_intermediaires(modele, du_scenario.parois)
    dit += [f"plancher entre niveaux non relié, {ligne}" for ligne in rendu.planchers_non_relies]
    # Un local sous le plancher : avant les ponts, qui comptent alors un « plancher bas / mur », pas « sur le sol ».
    if cadre.local is not None and not exterieur.poser_le_local(modele):
        raise EtudeInvalide("[local_sous_le_plancher] : le bâtiment n'a aucun plancher posé sur le sol à mettre sur ce "
                            "local")
    # Le défaut, sans [sol] ni local : le plancher sur terre-plein porté de Upb à son Ue de la 3CL (verification/plancher_bas).
    if cadre.local is None and not etude.sol:
        try:
            terre_plein = exterieur.poser_le_terre_plein(modele, etude.periode, tuple(rendu.non_chauffees))
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} », plancher sur terre-plein : {erreur}") from erreur
        if terre_plein is not None:
            contexte.setdefault("terre_plein", {})[scenario.nom] = terre_plein
    if etude.ponts_thermiques is not None:
        try:
            # Un balcon qui porte son propre pont l'emporte sur la liaison plancher / mur sous sa dalle.
            balcons = [e for e in scenario.elements if isinstance(e, ps.Balcon) and e.le_psi is not None]
            dits_des_ponts, decompte = ponts.poser(modele, etude.ponts_thermiques, etude.periode, du_scenario.parois,
                                                   etude.usage, tuple(rendu.non_chauffees), balcons,
                                                   {piece: e[0] for piece, e in rendu.etiquettes.items()})
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} » : {erreur}") from erreur
        contexte.setdefault("ponts_thermiques", {})[scenario.nom] = (dits_des_ponts, decompte)
    if scenario.parois:
        if etude.parois.paroi or du_scenario.parois.paroi:
            # Des parois données par orientation ou par niveau : l'isolant ajouté se compte face par face.
            rangs = {piece: e[0] for piece, e in rendu.etiquettes.items()}
            aire_par_r = _isolant_ajoute_par_face(
                modele, hyp.u_des_faces(modele, etude.periode, etude.parois, cadre.choix.zone, rangs),
                hyp.u_des_faces(modele, etude.periode, du_scenario.parois, cadre.choix.zone, rangs))
        else:
            aire_par_r = _isolant_ajoute(modele, avant, apres)
        if aire_par_r > 0:
            mesures.append(carbone_construit.Mesure("isolant", aire_par_r, "m² × m².K/W (aire des parois × résistance "
                                                                           "ajoutée)"))
        if any(scenario.parois.get(c) != getattr(etude.parois, c) for c in ("vitrage", "u_vitrage", "g_vitrage")
               if c in scenario.parois):
            mesures.append(carbone_construit.Mesure("vitrage", _aire_des_baies(modele), "m² de vitrage remplacés"))
        if any(scenario.parois.get(c) != getattr(etude.parois, c) for c in ("absorption_des_murs",)
               if c in scenario.parois):
            mesures.append(carbone_construit.Mesure("teinte", 1.0, ""))
    for piece in modele.rooms:
        if piece.identifier in rendu.non_chauffees:
            hyp.ne_pas_chauffer(piece)
    if etude.air_entre_niveaux:
        try:
            ajouts.append(air_entre_niveaux.texte(etude.air_entre_niveaux,
                                                  {piece: e[0] for piece, e in rendu.etiquettes.items()}))
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} », {erreur}") from erreur
        dit += [d for passage in etude.air_entre_niveaux for d in passage.en_clair()]
        if etude.planchers_adiabatiques:
            dit.append("air entre niveaux : le plancher entre 2 niveaux chauffés reste sans échange de chaleur par "
                       "conduction (planchers_adiabatiques) ; seul l'air passe")
    # La ventilation mécanique et les fenêtres sont celles de l'étude, sauf si le scénario dit les siennes.
    vmc = cadre.vmc
    for pose in scenario.elements:
        if isinstance(pose, ventilation.Mecanique):
            mesures.append(carbone_construit.Mesure("ventilation", 1.0, "machine"))
            vmc = pose.vmc()
            dit.append(f"ventilation mécanique : {vmc.justification()}")
    ventilation.poser(modele, vmc)
    les_siens = [pose for pose in scenario.elements if isinstance(pose, aeration.Ouvrants)]
    # Sous climatisation, les fenêtres se ferment quand il fait plus chaud dehors que la consigne de froid (aeration).
    fermer = du_scenario.climatisation and not etude.fenetres_ouvertes_sous_climatisation
    if les_siens:
        mesures.append(carbone_construit.Mesure("ouvrants", 1.0, ""))
        try:
            texte, a_dire = aeration.poser(modele, les_siens[0], du_scenario.l_usage(), cadre.horloge,
                                           contexte["dossier"], list(cadre.epw.dry_bulb_temperature.values),
                                           cadre.canicule, etude.type_d_ouvrant, fermer)
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} », ouvrants : {erreur}") from erreur
        ajouts.append(texte)
        dit += a_dire
        heures = les_siens[0].heures
        if (du_scenario.fenetres_ouvrables and heures is not None and tuple(heures) != (0, 24)
                and not les_siens[0].aussi_en_occupation):
            # Le piège : des ouvrants de nuit seuls ferment les fenêtres que l'étude ouvrait le jour.
            dit.append(f"à savoir : ces ouvrants remplacent ceux de l'étude ; hors de {heures[0]} h à {heures[1]} h, les "
                       f"fenêtres restent fermées, même en occupation. Pour ouvrir aussi le jour : heures = [0, 24], "
                       f"ou aussi_en_occupation = true")
    elif du_scenario.fenetres_ouvrables:
        # Les fenêtres de l'étude passent par les mêmes formules : une seule façade, aux heures de l'étude.
        de_l_etude = aeration.Ouvrants(heures=(0, 24) if du_scenario.aeration_nocturne else None)
        if etude.point_des_occupants is None:
            ajouts.append(aeration.poser(modele, de_l_etude, du_scenario.l_usage(), type_par_defaut=etude.type_d_ouvrant,
                                         fermer_sous_climatisation=fermer)[0])
        else:                               # la fourchette des occupants manœuvre aussi les fenêtres de l'étude
            from rayflect import fourchette
            bureaux = fourchette.loi_des_bureaux(etude.usage, etude.climatisation, etude.fourchette_bureaux_loi_de_rijal)
            texte, a_dire = aeration.poser(modele, fourchette.ouvrants(de_l_etude, etude.point_des_occupants, bureaux),
                                           du_scenario.l_usage(), cadre.horloge, contexte["dossier"],
                                           list(cadre.epw.dry_bulb_temperature.values), cadre.canicule,
                                           etude.type_d_ouvrant, fermer)
            ajouts.append(texte)
            dit += a_dire
    arbres = [pose for pose in scenario.elements if isinstance(pose, vegetation.Arbre)]
    if arbres:
        mesures.append(carbone_construit.Mesure("arbre", float(len(arbres)), "arbres"))
        modele.add_shades(vegetation.masques(arbres, rendu.z_du_sol_m))
    for pose in dans_l_ordre_de_pose(scenario.elements):
        if isinstance(pose, (variantes.Facade, vegetation.Arbre) + UNE_FOIS_PAR_SCENARIO):
            continue
        etendu = extensions.trouver(pose)
        type_ = etendu.nom if etendu is not None else _type_de(pose)
        ombres, baies = _aire_des_ombres(modele), _constructions_des_baies(modele)
        if isinstance(pose, ps.PhotovoltaiqueEnToiture):
            mesures.append(carbone_construit.Mesure("photovoltaique", 1.0, "toit"))
        if etendu is not None:
            try:
                ajouts.append(etendu.poser(modele, pose, contexte) or "")
                dit += contexte.pop("a_dire", [])
            except ValueError as erreur:
                raise EtudeInvalide(f"scénario « {scenario.nom} », {etendu.nom} : {erreur}") from erreur
            etendus.append((etendu, pose))
        elif isinstance(pose, vegetation.MurVegetal):
            dit += vegetation.poser_le_mur_vegetal(modele, pose)
        elif isinstance(pose, tveg.ToitureVegetalisee):
            try:
                texte_de_l_eau, a_dire = tveg.poser(modele, pose)
            except ValueError as erreur:
                raise EtudeInvalide(f"scénario « {scenario.nom} », toiture_vegetalisee : {erreur}") from erreur
            ajouts.append(texte_de_l_eau)
            dit += a_dire
            if (scenario.parois or {}).get("absorption_du_toit") is not None:
                dit.append("toiture végétalisée : absorption_du_toit est sans effet, le toit est sous le substrat")
            aire = sum(f.area - sum(b.area for b in f.apertures) for f in ps.toits(modele))
            mesures.append(carbone_construit.Mesure(type_, aire, "m² de toit"))
            continue
        elif isinstance(pose, _VEGETAL):
            vegetation.poser(modele, pose)
        elif isinstance(pose, capteurs.CapteurSolaireAAir):
            # Rien ne change dans le bâtiment : le capteur se calcule après coup, sur le soleil que reçoivent ses murs.
            murs = capteurs.murs_vises(modele, pose.orientations, rendu.z_du_sol_m)
            if not murs:
                raise EtudeInvalide(f"scénario « {scenario.nom} », capteur solaire à air : aucun mur extérieur opaque "
                                    f"sur les façades {', '.join(pose.orientations)}")
            ajouts.append(capteurs.texte_des_sorties(murs))
            contexte.setdefault("capteurs_a_air", {})[scenario.nom] = murs
            dit.append("capteur solaire à air : calculé heure par heure après le calcul du bâtiment ; le besoin de "
                       "chauffage du tableau ne le compte pas, voir la partie du capteur")
        else:
            if isinstance(pose, ps.Toit):
                dehors = next((f.properties.energy.construction.materials[0] for f in ps.toits(modele)), None)
                if dehors is not None:
                    dit += pose.en_clair(dehors.solar_absorptance, dehors.thermal_absorptance)
            poses = ps.poser(modele, pose, contexte)
            dit += contexte.pop("a_dire", [])
            if isinstance(pose, ps.PhotovoltaiqueEnToiture):
                dit.append(_dire_les_panneaux(pose, poses, _aire_des_ombres(modele) - ombres))
        if not isinstance(pose, ps.PhotovoltaiqueEnToiture):
            mesures.append(_mesurer(type_, modele, ombres, baies))
    dit += ps.dire_les_casquettes(contexte.pop("casquettes_posees", []))
    lumiere.poser_les_capteurs(modele)
    if cadre.carte is not None:
        contexte["voisins"] = environnement.entourer(
            modele, rendu.emprise_m, cadre.lieu.latitude, cadre.lieu.longitude, z_du_sol_m=rendu.z_du_sol_m,
            carte=cadre.carte)
    return modele, rendu, reglages, ajouts, dit, etendus


def dans_l_ordre_de_pose(elements: Sequence[Any]) -> List[Any]:
    """Les éléments dans l'ordre du fichier, la serre en dernier : posée avant, son toit et ses côtés vitrés
    recevraient le toit clair, les sédums ou les stores destinés au bâtiment."""
    return sorted(elements, key=lambda e: isinstance(e, serres.Serre))


NOM_DE_DOSSIER_MAX = 60


def nom_de_dossier(nom: str) -> str:
    """Le dossier de calcul d'un scénario : son nom, lettres et chiffres seulement.

    Raccourci au-delà de 60 caractères, avec 8 caractères de son empreinte pour rester unique : sous Windows, un chemin
    de plus de 260 caractères empêche EnergyPlus d'écrire ses fichiers, et le calcul s'arrête sans rien dire de clair
    (une combinaison de 3 propositions y suffisait, le 23/11/2026).
    """
    import hashlib

    propre = "".join(c if c.isalnum() else "_" for c in nom)
    if len(propre) <= NOM_DE_DOSSIER_MAX:
        return propre
    return f"{propre[:NOM_DE_DOSSIER_MAX - 9]}_{hashlib.sha1(nom.encode('utf-8')).hexdigest()[:8]}"


def _dire_les_panneaux(pose, poses: int, aire_m2: float) -> str:
    """Ce que le compte rendu dit des panneaux photovoltaïques posés."""
    kwc = aire_m2 * ps.PART_ACTIVE * pose.rendement
    crete = (f"{aire_m2:.0f} m² de panneaux, {kwc:.1f} kWc (aire × {ps.PART_ACTIVE:g} de surface active × rendement "
             f"{pose.rendement:g})")
    if not pose.en_rangees:
        return (f"photovoltaïque : une nappe à plat, {pose.hauteur_m:g} m au-dessus du toit, {pose.couverture:g} de "
                f"l'aire du toit ; {crete}")
    sens = (f"est-ouest, 2 pans dos à dos vers {pose.l_azimut:g}° et {(pose.l_azimut + 180) % 360:g}°" if pose.est_ouest
            else f"tournées vers {pose.l_azimut:g}°")
    return (f"photovoltaïque : {poses} pans de rangées inclinés de {pose.inclinaison_deg:g}°, {sens}, "
            f"{pose.la_profondeur:g} m dans la pente, couverture au sol {pose.couverture:g}, à {pose.le_retrait:g} m des "
            f"bords, bord bas à {pose.hauteur_m:g} m du toit ; {crete} ; l'ombre entre rangées est calculée par "
            f"EnergyPlus")


def _type_de(pose) -> str:
    """Le nom d'un élément, tel qu'il s'écrit dans le fichier d'étude."""
    return next((nom for nom, classe in types_connus().items() if isinstance(pose, classe)), type(pose).__name__)


def _aire_des_ombres(modele) -> float:
    return sum(ombre.area for ombre in modele.shades)


def _aire_des_baies(modele) -> float:
    return sum(baie.area for baie in modele.apertures)


def _constructions_des_baies(modele) -> Dict[str, str]:
    return {baie.identifier: baie.properties.energy.construction.identifier for baie in modele.apertures}


def _mesurer(type_: str, modele, ombres_avant: float, baies_avant: Dict[str, str]):
    """Ce qu'un élément vient d'ajouter : des ombres (m²), ou des baies équipées d'un store (m²)."""
    ajoutees = _aire_des_ombres(modele) - ombres_avant
    if ajoutees > 1e-6:
        return carbone_construit.Mesure(type_, ajoutees, "m² de protection")
    equipees = sum(baie.area for baie in modele.apertures
                   if baie.properties.energy.construction.identifier != baies_avant.get(baie.identifier))
    return carbone_construit.Mesure(type_, equipees, "m² de baies équipées")


def _isolant_ajoute(modele, avant: Dict[str, tuple], apres: Dict[str, tuple]) -> float:
    """L'isolant ajouté pour passer de U à U' : (1/U' − 1/U) × l'aire des parois, en m² × m².K/W.

    Une épaisseur donnée (isolant_des_murs_cm...) est déjà passée en U par la conductivité du modèle,
    hypotheses.CONDUCTIVITE_ISOLANT (0,040 W/m.K, Th-U Ex) : la résistance ajoutée en découle."""
    from honeybee.boundarycondition import Ground, Outdoors
    from honeybee_energy.boundarycondition import OtherSideTemperature

    aires = {"u_mur": 0.0, "u_toit": 0.0, "u_plancher": 0.0}
    for face in modele.faces:
        if not isinstance(face.boundary_condition, (Outdoors, Ground, OtherSideTemperature)):
            continue
        nom = type(face.type).__name__
        cle = "u_mur" if nom == "Wall" else "u_toit" if nom == "RoofCeiling" else "u_plancher" if nom == "Floor" else None
        if cle is not None:
            aires[cle] += face.area - sum(baie.area for baie in face.apertures)
    aire_par_r = 0.0
    for cle, aire in aires.items():
        if cle in avant and cle in apres and 0 < apres[cle][0] < avant[cle][0]:
            aire_par_r += (1.0 / apres[cle][0] - 1.0 / avant[cle][0]) * aire
    return aire_par_r


def _isolant_ajoute_par_face(modele, avant: Dict[str, tuple], apres: Dict[str, tuple]) -> float:
    """Comme _isolant_ajoute, face par face : Σ (1/U' − 1/U) × aire opaque, sur les faces dont le U baisse.
    `avant`, `apres` : hypotheses.u_des_faces."""
    aire_par_r = 0.0
    for face in modele.faces:
        if face.identifier in avant and face.identifier in apres:
            u, u_prime = avant[face.identifier][1], apres[face.identifier][1]
            if 0 < u_prime < u:
                aire_par_r += (1.0 / u_prime - 1.0 / u) * (face.area - sum(baie.area for baie in face.apertures))
    return aire_par_r


def _ecrire(cadre: _Cadre, scenario: Scenario, contexte: Dict[str, Any]) -> _Pret:
    """Construit le scénario et écrit son fichier d'EnergyPlus.

    LE FICHIER SE RETOUCHE ICI, ET NULLE PART AILLEURS : le texte entier, une fois assemblé, passe par la fonction
    `retoucher` de chaque élément étendu qui en déclare une (voir rayflect.extensions).
    """
    etude = cadre.etude
    modele, rendu, reglages, ajouts, dit, etendus = _construire(cadre, scenario, contexte)
    mesures = contexte.pop("mesures_carbone", [])
    dossier = contexte["dossier"]
    part_rayonnante = cadre.choix.l_emetteur().part_rayonnante
    # L'année du calendrier : Honeybee écrit toujours 2017 dans le RunPeriod (rayflect.horloge).
    du_calcul = reglages.to_idf()
    # Honeybee nomme les fichiers horaires qu'il écrit (les BSO des occupants) par leur chemin entier : EnergyPlus ne
    # les trouve pas quand ce chemin porte un accent (« Étude d'été », mesuré le 09/12/2026 sur EnergyPlus 25.2). Ils
    # sont nommés depuis le dossier du calcul, d'où EnergyPlus est lancé (rayflect.moteur).
    plannings = str(dossier / "plannings")
    texte = ((cadre.horloge.au_calendrier(du_calcul) if cadre.horloge is not None else du_calcul) + "\n\n"
             + modele.to.idf(modele, schedule_directory=plannings).replace(plannings, "plannings")
             + puissance.consigne_ressentie(modele, etude.consigne == "ressentie")
             # Avec un local sous le plancher, aucune paroi ne touche le sol : sa température n'est pas écrite.
             + (exterieur.texte_du_sol(cadre.le_sol) if cadre.local is None else "")
             + exterieur.texte_de_l_albedo(etude.albedo_du_sol)
             + (exterieur.texte_de_la_convection(modele, cadre.epw, dossier, etude.le_terrain)
                if etude.convection_exterieure == "iso_6946" else "")
             + "".join(ajouts)
             + bilan_de_chaleur.texte_des_sorties(avec_radiateur=part_rayonnante > 0)
             + vegetation.texte_des_murs_vegetaux(modele, cadre.epw, dossier))
    if cadre.local is not None:                 # la température du local, sous les planchers posés dessus
        texte = exterieur.texte_du_local(texte, cadre.local, dossier, exterieur.faces_sur_le_local(modele))
    texte = lumiere.retoucher(texte, modele)    # le capteur du bord de baie et l'éblouissement
    dit += vegetation.dire_l_eau_des_murs(modele, cadre.epw)
    for etendu, pose in etendus:
        if etendu.retoucher is None:
            continue
        try:
            texte = etendu.retoucher(texte, pose, contexte)
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} », {etendu.nom} : {erreur}") from erreur
        if not isinstance(texte, str) or not texte.strip():
            raise EtudeInvalide(f"scénario « {scenario.nom} », {etendu.nom} : la retouche doit rendre le texte "
                                f"du fichier")
        dit += contexte.pop("a_dire", [])
    # L'albédo du sol heure par heure, sur toutes les parois extérieures, celles des éléments comprises.
    if cadre.albedo is not None:
        try:
            texte = exterieur.texte_de_l_albedo_horaire(texte, cadre.albedo, dossier)
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} », albédo horaire : {erreur}") from erreur
    # L'émetteur rayonnant, en dernier : il remplace le système idéal de chaque pièce chauffée par ses objets
    # développés, radiateur compris. À une part nulle, le texte ne change pas.
    try:
        texte, _equipees = emetteurs.retoucher(texte, part_rayonnante)
    except ValueError as erreur:
        raise EtudeInvalide(f"scénario « {scenario.nom} », émetteur rayonnant : {erreur}") from erreur
    idf = dossier / "in.idf"
    idf.write_text(texte, encoding="utf-8")
    aire_equipee = sum(p.floor_area for p in modele.rooms if p.properties.energy.electric_equipment is not None)
    dit += [ligne for pose in scenario.elements if isinstance(pose, _VEGETAL) for ligne in vegetation.dire(pose)]
    dit += vegetation.dire_la_fraicheur(scenario.elements) + vegetation.dire_l_hiver(scenario.elements)
    # Les zones non chauffées ne comptent ni dans les heures chaudes ni dans la lumière : personne n'y travaille.
    noms = {identifiant.upper(): etiquette for identifiant, etiquette in rendu.etiquettes.items()
            if identifiant not in rendu.non_chauffees}
    return _Pret(scenario, dossier, idf, noms, dit, moteur.reglages_en_clair(reglages), modele.floor_area, etendus,
                 mesures, aire_equipee, ps.puissance_crete_kw(modele), _du_capteur(cadre, scenario, modele, contexte),
                 contexte.get("ponts_thermiques", {}).pop(scenario.nom, None))


def _du_capteur(cadre: _Cadre, scenario: Scenario, modele, contexte: Dict[str, Any]) -> Optional[dict]:
    """Ce que le calcul du capteur solaire à air demandera : l'élément, ses murs, le plancher qui reçoit l'air neuf
    (les pièces chauffées, rayflect.ventilation) et la récupération de la ventilation du scénario."""
    murs = contexte.get("capteurs_a_air", {}).pop(scenario.nom, None)
    if murs is None:
        return None
    pose = next(e for e in scenario.elements if isinstance(e, capteurs.CapteurSolaireAAir))
    vmc = cadre.vmc
    for e in scenario.elements:
        if isinstance(e, ventilation.Mecanique):
            vmc = e.vmc()
    return {"element": pose, "murs": murs, "recuperation": vmc.recuperation,
            "aire_ventilee_m2": sum(p.floor_area for p in modele.rooms if p.properties.energy.hvac is not None)}


def _lancer(cadre: _Cadre, pret: _Pret, suivre: Optional[Callable[[float], None]] = None):
    """Lance EnergyPlus sur un scénario écrit. Rend (résultats SQL, journal, durée en secondes)."""
    debut = time.time()
    try:
        sql, journal = moteur.lancer(pret.idf, cadre.chemin_epw, suivre)
    except moteur.CalculFautif as erreur:
        raise EtudeInvalide(f"scénario « {pret.scenario.nom} » : {erreur}") from erreur
    return sql, journal, round(time.time() - debut, 1)


def _lire(cadre: _Cadre, pret: _Pret, sql, contexte: Dict[str, Any]) -> _Lu:
    """Lit les résultats d'un scénario.

    TOUT CE QUI LIT L'ANNÉE PASSE PAR `puissance.Annee` : le calcul joue aussi un jour de base, dont les 24 heures
    ne doivent entrer dans aucun total. Les éléments étendus lisent par le même objet.
    """
    from ladybug.sql import SQLiteResult

    from rayflect import lumiere

    scenario = pret.scenario
    resultats = puissance.Annee(SQLiteResult(sql))
    try:
        resultats.verifier((T_RESSENTIE, T_AIR, FROID, FROID_SENSIBLE) + CHAUFFAGES)
    except ValueError as erreur:
        raise EtudeInvalide(f"scénario « {scenario.nom} » : {erreur}. Résultats : {sql}") from erreur

    def total(*noms: str) -> int:
        return round(sum(sum(c.values) for nom in noms for c in resultats.data_collections_by_output_name(nom)))

    avec_production = any(isinstance(e, ps.PhotovoltaiqueEnToiture) for e in scenario.elements)
    # LE BESOIN DE FROID EST LE FROID SENSIBLE, celui qui baisse la température : c'est lui que changent une
    # protection solaire ou un vitrage. Un air soufflé froid condense aussi de la vapeur d'eau ; cette part
    # dépend de la machine plus que du bâtiment. Elle est rendue à côté, et comptée dans l'énergie achetée.
    lu = _Lu(puissance.lire(resultats, cadre.epw, cadre.base, CHAUFFAGES, FROID, pret.aire_m2),
             total(*CHAUFFAGES), total(FROID_SENSIBLE), total(FROID),
             total(ps.PRODUCTION_PHOTOVOLTAIQUE) if avec_production else None, {}, {}, {}, {},
             chauffage_radiateur_kwh=total(emetteurs.SORTIE))
    if cadre.etude.energie is not None and cadre.etude.energie.detaille:
        lu.horaire_systeme = systemes.lire(resultats, CHAUFFAGES, FROID, pret.noms)
    if avec_production:
        alternative = resultats.data_collections_by_output_name(ps.PRODUCTION_ALTERNATIVE)
        if not alternative:
            raise EtudeInvalide(f"scénario « {scenario.nom} » : pas de production en sortie de l'onduleur. Résultats : {sql}")
        lu.instants_pv = list(alternative[0].datetimes)
        chauffages = [s for n in CHAUFFAGES for s in resultats.data_collections_by_output_name(n)]
        lu.horaire_pv = {"production": _somme_horaire(alternative), "chauffage": _somme_horaire(chauffages),
                         "froid": _somme_horaire(resultats.data_collections_by_output_name(FROID))}
    if pret.capteur is not None:
        soleil = resultats.data_collections_by_output_name(capteurs.SOLEIL_SUR_LA_FACADE)
        try:
            par_cote = capteurs.soleil_par_orientation(soleil, pret.capteur["murs"])
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} » : {erreur}. Résultats : {sql}") from erreur
        chauffages = [s for n in CHAUFFAGES for s in resultats.data_collections_by_output_name(n)]
        lu.horaire_capteur = {"soleil": par_cote, "chauffage": _somme_horaire(chauffages)}
        lu.instants_capteur = list(soleil[0].datetimes)
    for serie in resultats.data_collections_by_output_name(T_RESSENTIE):
        zone = str(serie.header.metadata.get("Zone", "?")).upper()
        if zone.startswith((trombe.PREFIXE.upper(), serres.PREFIXE.upper())) or zone not in pret.noms:
            continue                        # la lame d'un mur Trombe, une serre, une zone non chauffée : pas des pièces
        lu.temperatures[zone] = list(serie.values)
        lu.instants = list(serie.datetimes)
        en_occupation = [t for t, o in zip(serie.values, cadre.occupe) if o]
        lu.heures_chaudes[pret.noms.get(zone, (0, zone, "?"))] = sum(1 for t in en_occupation if t > SEUIL_DE_CHALEUR_C)
    parts = aeration.parts_de_la_loi(resultats)
    if parts:                               # la loi de la pièce (rayflect.aeration) : ce qu'elle a ouvert, par saison
        pret.dit.append(aeration.dire_les_parts(parts))
    for serie in resultats.data_collections_by_output_name(T_AIR):
        zone = str(serie.header.metadata.get("Zone", "?")).upper()
        if zone in lu.temperatures:
            lu.air[zone] = list(serie.values)
    baies_a_2_etats = contexte.get(fermetures.BAIES_A_2_ETATS, {}).get(scenario.nom)
    for zone, jour in lumiere.lire(resultats, cadre.occupe, baies_a_2_etats).items():
        if zone.upper() not in pret.noms:
            continue
        lu.autonomie[pret.noms.get(zone.upper(), (0, zone, "?"))] = jour["autonomie_300_lux"]
        lu.lumiere[pret.noms.get(zone.upper(), (0, zone, "?"))] = jour
    if not cadre.etude.climatisation:       # la RE2020 calcule le DH sans climatisation : une étude climatisée n'en a pas
        froid_c, habitation = cadre.choix.les_consignes()[1], hyp.USAGES[cadre.etude.usage].habitation
        legales = cadre.horloge.heures_legales() if cadre.horloge is not None and cadre.horloge.ete else None
        seuils = confort.seuils(list(cadre.epw.dry_bulb_temperature.values), froid_c, habitation, legales)
        for zone, valeurs in lu.temperatures.items():
            lu.confort_d_ete[pret.noms[zone]] = confort.indicateurs(valeurs, seuils, cadre.occupe, habitation, legales)
    du_ventilateur = contexte.get(ventilateurs.CLE_DU_CONTEXTE, {}).get(scenario.nom)
    if du_ventilateur is not None:
        _lire_le_ventilateur(cadre, lu, pret, resultats, du_ventilateur)
    try:
        lu.chaleur = bilan_de_chaleur.lire(sql, pret.noms, trombe.PREFIXE)
    except ValueError as erreur:
        raise EtudeInvalide(f"scénario « {scenario.nom} » : {erreur}. Résultats : {sql}") from erreur
    # Le contexte est commun à l'étude : le dossier et le nom qu'il porte sont ceux du dernier scénario écrit.
    du_scenario = {**contexte, "dossier": pret.dossier, "scenario": scenario.nom}
    for etendu, pose in pret.etendus:
        if etendu.lire is None:
            continue
        try:
            lu.des_extensions.setdefault(etendu.nom, []).append(etendu.lire(resultats, pose, du_scenario))
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {scenario.nom} », {etendu.nom} : {erreur}") from erreur
    return lu


def _lire_le_ventilateur(cadre: _Cadre, lu: _Lu, pret: _Pret, resultats, du_ventilateur: dict) -> None:
    """Le ventilateur de plafond d'un scénario : sa marche lue heure par heure, son électricité, et, sans
    climatisation, les degrés-heures avec l'air en mouvement à côté de ceux sans (rayflect.ventilateur_de_plafond).
    La température opérative n'est pas touchée : seul le seuil d'inconfort des heures en marche est relevé."""
    try:
        marche = ventilateurs.lire_la_marche(resultats, du_ventilateur)
    except ValueError as erreur:
        raise EtudeInvalide(f"scénario « {pret.scenario.nom} » : {erreur}") from erreur
    habitation = hyp.USAGES[cadre.etude.usage].habitation
    lu.ventilateur = ventilateurs.resumer(du_ventilateur, marche, cadre.etude.climatisation, habitation)
    lu.ventilateur_horaire = ventilateurs.electricite_horaire(marche, du_ventilateur["watts"])
    if lu.horaire_pv:                       # l'autoconsommation la compte avec les appareils électriques
        lu.horaire_pv["ventilateur"] = lu.ventilateur_horaire
    if cadre.etude.climatisation:
        return
    froid_c = cadre.choix.les_consignes()[1]
    legales = cadre.horloge.heures_legales() if cadre.horloge is not None and cadre.horloge.ete else None
    seuils = confort.seuils(list(cadre.epw.dry_bulb_temperature.values), froid_c, habitation, legales)
    vitesse = du_ventilateur["pose"].vitesse_d_air_m_s
    for zone, parts in marche.items():
        if zone not in lu.temperatures or zone not in lu.air:
            continue
        operative = lu.temperatures[zone]
        releves = ventilateurs.seuils_releves(seuils, parts, operative, lu.air[zone], vitesse)
        avec = confort.indicateurs(operative, releves, cadre.occupe, habitation, legales)
        sans = lu.confort_d_ete[pret.noms[zone]]
        sans["air_en_mouvement"] = ventilateurs.melanger(avec, sans, du_ventilateur["part"])


def _somme_horaire(series) -> List[float]:
    """La somme de plusieurs séries de l'année, heure par heure ; 8 760 zéros sans série."""
    if not series:
        return [0.0] * horloges.HEURES_DE_L_ANNEE
    return [sum(valeurs) for valeurs in zip(*(s.values for s in series))]


def _emetteur(cadre: _Cadre, lus: Dict[str, _Lu], ordre: Sequence[str]) -> dict:
    """L'émetteur de chauffage retenu, et la part du chauffage que fournit son radiateur, par scénario."""
    retenu = cadre.choix.l_emetteur()
    rendu = {"nom": retenu.nom, "part_rayonnante": retenu.part_rayonnante, "origine": retenu.origine}
    if retenu.rayonne:
        rendu["radiateur_kwh"] = {nom: lus[nom].chauffage_radiateur_kwh for nom in ordre}
    return rendu


def dossier_de_sortie(fichier, suffixe: str = "") -> Path:
    """Où vont les résultats d'une étude quand rien n'est dit : sorties/<nom de l'étude> à côté de son fichier."""
    fichier = Path(fichier)
    return fichier.parent / "sorties" / f"{fichier.stem}{suffixe}"


def calculer(etude: Etude, sortie, dire: Callable[[str], None] = print,
             suivre: Optional[Callable[[Avancement], None]] = None) -> dict:
    """Joue l'étude : un calcul EnergyPlus par scénario. Rend les résultats et les écrit dans `sortie`.

    `dire(texte)` reçoit ce que l'étude a à dire en chemin. `suivre(avancement)` reçoit, à mesure, où en est le
    calcul : la liste des étapes, celle en cours, la part faite et le temps restant estimé (voir `Avancement`).

    En 4 temps par scénario : construire le bâtiment, écrire le fichier d'EnergyPlus, le lancer, lire ses
    résultats. Le bâtiment tel qu'il est se calcule d'abord, seul : ses températures servent aux occupants des
    scénarios suivants. Les autres scénarios sont écrits l'un après l'autre, puis lancés ensemble.

    Lève `EtudeInvalide` quand il manque de quoi calculer (maquette, lieu, météo saine).

    Avec `fourchette_des_occupants`, chaque scénario est joué 3 fois : voir rayflect.fourchette.
    """
    if etude.fourchette_des_occupants and etude.point_des_occupants is None:
        from rayflect import fourchette
        return fourchette.calculer(etude, sortie, dire, suivre)
    ensemble = etude.calculs_en_meme_temps or moteur.calculs_en_meme_temps()
    suivi = _Suivi(etude, ensemble, suivre)
    cadre = _cadrer(etude, sortie, dire, suivi.etape)
    try:
        version = moteur.exiger_energyplus()
    except moteur.CalculFautif as erreur:
        raise EtudeInvalide(str(erreur)) from erreur
    contexte: Dict[str, Any] = {"epw": cadre.epw, "usage": etude.usage, "chemin_epw": cadre.chemin_epw, "dire": dire,
                                "horloge": cadre.horloge, "occupe": cadre.occupe}
    prets: Dict[str, _Pret] = {}
    lus: Dict[str, _Lu] = {}
    durees: Dict[str, float] = {}
    avertissements: Dict[str, int] = {}

    rang = [2]

    def jouer(scenarios: List[Scenario]) -> None:
        if not scenarios:
            return
        rang[0] += 1
        suivi.etape(rang[0], [scenario.nom for scenario in scenarios])
        lot = [_ecrire(cadre, scenario, contexte) for scenario in scenarios]

        def lancer(pret: _Pret):
            suivi.scenario(pret.scenario.nom, 0.0)
            return _lancer(cadre, pret, lambda part, nom=pret.scenario.nom: suivi.scenario(nom, part))

        for pret, (sql, journal, duree) in zip(lot, moteur.ensemble(lancer, lot, ensemble)):
            nom = pret.scenario.nom
            prets[nom], durees[nom], avertissements[nom] = pret, duree, journal.avertissements
            lus[nom] = _lire(cadre, pret, sql, contexte)
            if pret.scenario.est_la_reference:
                contexte.setdefault("temperatures", {}).update(lus[nom].temperatures)
            dire(f"calculé : {nom} ({duree:.0f} s)")
            if (duree > moteur.CALCUL_LONG_S and etude.ombres_tous_les_n_jours == 1
                    and pret.scenario is etude.scenarios[0]):
                dire("calcul long : les ombres sont recalculées chaque jour. Les espacer le raccourcit, au prix d'une "
                     "ombre moins juste : ombres_tous_les_n_jours = 7 dans le fichier d'étude")

    # Les scénarios sont rangés références d'abord (voir Etude). Chaque référence se joue seule, avant la suite.
    for scenario in etude.scenarios:
        if scenario.est_la_reference:
            jouer([scenario])
    jouer([scenario for scenario in etude.scenarios if not scenario.est_la_reference])
    suivi.etape(len(suivi.etapes))
    return _assembler(cadre, version, ensemble, prets, lus, durees, avertissements, contexte)


def _dit_des_fenetres(etude: Etude) -> List[str]:
    """La règle des fenêtres sous climatisation, dite une fois pour l'étude ; rien sans climatisation."""
    if not etude.climatisation:
        return []
    if etude.fenetres_ouvertes_sous_climatisation:
        return ["fenêtres ouvertes selon la seule règle de la RE2020, même quand il fait plus chaud dehors que la "
                "consigne de froid (fenetres_ouvertes_sous_climatisation = true) : l'air chaud qui entre est retiré "
                "par la climatisation, qui en sort surestimée"]
    return [aeration.DIT_SOUS_CLIMATISATION]


def _assembler(cadre: _Cadre, version, ensemble: int, prets: Dict[str, _Pret], lus: Dict[str, _Lu],
               durees: Dict[str, float], avertissements: Dict[str, int], contexte: Dict[str, Any]) -> dict:
    """Le bilan de l'étude, tous scénarios lus. L'écrit dans `resultats.json`."""
    etude, lieu, base, le_sol = cadre.etude, cadre.lieu, cadre.base, cadre.le_sol
    ordre = [s.nom for s in etude.scenarios]
    chauffages = {nom: lus[nom].chauffage_kwh for nom in ordre}
    froids = {nom: lus[nom].froid_kwh for nom in ordre}
    froids_avec_vapeur = {nom: lus[nom].froid_avec_vapeur_kwh for nom in ordre}
    productions = {nom: lus[nom].production_kwh for nom in ordre if lus[nom].production_kwh is not None}
    chaud: Dict[Any, Dict[str, int]] = {}
    clair: Dict[Any, Dict[str, Any]] = {}
    for nom in ordre:
        for piece, heures in lus[nom].heures_chaudes.items():
            chaud.setdefault(piece, {})[nom] = heures
        for piece, part in lus[nom].autonomie.items():
            clair.setdefault(piece, {})[nom] = part
    changements = {nom: list(dict.fromkeys(prets[nom].dit)) for nom in ordre if prets[nom].dit}
    # Les ponts thermiques : 1 ligne dans les hypothèses, celle du premier scénario ; un scénario dont les ponts
    # diffèrent (une isolation par l'extérieur) le dit dans ce qu'il change.
    des_ponts = [(nom, prets[nom].ponts) for nom in ordre if prets[nom].ponts is not None]
    dits_des_ponts = ([des_ponts[0][1][0][0] + (f" (« {des_ponts[0][0]} »)" if len(ordre) > 1 else "")]
                      if des_ponts else [])
    for nom, (_ligne, decompte) in des_ponts[1:]:
        if abs(decompte["ponts"] - des_ponts[0][1][1]["ponts"]) >= 0.5:
            changements.setdefault(nom, []).append(
                f"ponts thermiques : {decompte['ponts']:.0f} W/K ici, {des_ponts[0][1][1]['ponts']:.0f} dans "
                f"« {des_ponts[0][0]} »")
    du_calcul = prets[ordre[-1]].reglages
    rendu = contexte["rendu"]

    a_demander = list(cadre.releve.manques) + [f"non repris du bâtiment : {m}" for m in cadre.releve.non_lus]
    a_demander += list(lieu.remarques) + ([base.a_demander] if base.a_demander else [])
    a_demander += [le_sol.a_demander] if le_sol.a_demander else []
    # Le poids d'un défaut lourd se dit, pas seulement sa source : l'étanchéité par défaut a déplacé de 25 % le chauffage
    # d'une étude qui ne la donnait pas (parité des bureaux, 24/11/2026).
    a_demander += hyp.hypotheses_lourdes_non_donnees(etude.periode, etude.parois, cadre.choix.zone, etude.parois_donnees,
                                                     etude.reglages_d_usage)
    if (des_ponts and etude.usage == "logement" and etude.ponts_thermiques is not None
            and etude.ponts_thermiques.logements is None and not etude.ponts_thermiques.liste):
        a_demander.append("nombre de logements : sans lui, les refends ne sont pas comptés dans les ponts thermiques "
                          "([ponts_thermiques] logements = ...)")
    sur_la_version = moteur.remarque_sur_la_version(version)
    if sur_la_version:
        a_demander.append(sur_la_version)
    connues = moteur.versions()
    propose = climat.terrain_propose(lieu.population)
    if etude.terrain is None and propose is not None and propose[0] != etude.le_terrain:
        a_demander.append(f"terrain autour du bâtiment : « {etude.le_terrain} » est pris par défaut ; « {propose[0]} » "
                          f"conviendrait mieux ({propose[1]}) [H]. Le fixer par terrain = \"{propose[0]}\"")
    terre_plein = contexte.get("terre_plein", {})
    for nom in ordre[1:]:
        if nom in terre_plein and ordre[0] in terre_plein and terre_plein[nom].ue.ue != terre_plein[ordre[0]].ue.ue:
            ici, la = (f"{terre_plein[n].ue.ue:.2f}".replace(".", ",") for n in (nom, ordre[0]))
            changements.setdefault(nom, []).append(f"plancher sur terre-plein : Ue {ici} ici, {la} dans « {ordre[0]} »")
    du_dehors = [
        exterieur.dire_le_local(cadre.local) if cadre.local is not None else
        "sol sous le plancher, de janvier à décembre : " + ", ".join(f"{t:g}" for t in le_sol.temperatures_c)
        + f" °C ; {le_sol.origine}"]
    if ordre[0] in terre_plein:
        du_dehors.append(exterieur.dire_le_terre_plein(terre_plein[ordre[0]]))
    du_dehors += [
        exterieur.dire_la_convection(etude.convection_exterieure, etude.le_terrain),
        exterieur.dire_l_albedo(etude.albedo_du_sol)
        + ("" if cadre.albedo is None else " ; " + exterieur.dire_l_albedo_horaire(cadre.albedo)),
        moteur.dire_les_reglages(du_calcul, connues)]
    if cadre.masques[1] and cadre.carte is None:
        du_dehors.append(
            "reflets du soleil non comptés, dans aucun scénario : l'un d'eux porte un store banne ou des lames de saison, "
            "qu'EnergyPlus prendrait pour un obstacle plein même effacés ; les chiffres d'une étude sans eux, reflets "
            "comptés, ne se comparent pas à ceux-ci" if cadre.masques[2] else
            "à savoir : un store banne ou des lames de saison, même effacés, arrêtent dans ce calcul une part du soleil "
            "renvoyé par le sol (de l'ordre de 2 % du froid) ; les reflets sont gardés pour les plantes de l'étude. Pour "
            "l'éviter, mettre les plantes et ces protections dans 2 études")
    voisinage = None
    if cadre.releve.provenances:
        du_dehors.append("d'où vient le bâtiment : " + " ; ".join(
            f"{p} {n}" for p, n in sorted(_compter(cadre.releve.provenances.values()).items())))
    if "voisins" in contexte:
        v = contexte["voisins"]
        a_demander += v["manques"]
        voisinage = {"batiments_sur_la_carte": v["batiments_sur_la_carte"], "tri": v["tri"],
                     "faces_de_masque": v["faces_de_masque"], "maquette_reconnue": bool(v["calage"].sur)}
    comptes, comment, prix, du_systeme = {}, [], {}, None
    if etude.energie is not None:
        reference = etude.scenarios[0].nom
        rendements = {nom: (None, None) for nom in ordre}
        if etude.energie.detaille:              # l'installation décrite (rayflect.systemes), réglée sur la référence
            try:
                du_systeme = systemes.calculer(
                    etude.energie.chauffage, etude.energie.installation, ordre,
                    {nom: lus[nom].horaire_systeme for nom in ordre},
                    {nom: lus[nom].puissance.get("chauffage_au_jour_de_base_kw") for nom in ordre},
                    list(cadre.epw.dry_bulb_temperature.values), base.temperature_c, cadre.choix.zone, etude.periode,
                    etude.climatisation)
            except systemes.SystemeInvalide as erreur:
                raise EtudeInvalide(f"[energie] : {erreur}") from erreur
            rendements = du_systeme["rendements"]
            etude.energie.retenir(*rendements[reference])
            a_demander += du_systeme["a_demander"]
        prix = energies.prix_de_l_etude(
            etude.energie, energies.consommations(chauffages[reference], froids_avec_vapeur[reference],
                                                  etude.energie, *rendements[reference]),
            menage=etude.usage == "logement")
        comptes = {nom: energies.bilan(chauffages[nom], froids_avec_vapeur[nom], etude.energie, prix, *rendements[nom])
                   for nom in chauffages}
        comment = energies.justification(etude.energie, prix, etude.climatisation,
                                         du_systeme["dits"] if du_systeme else None)
        a_demander += [ligne[len("À DEMANDER : "):] for ligne in comment if ligne.startswith("À DEMANDER : ")]
    ventilos = {nom: lus[nom].ventilateur for nom in ordre if lus[nom].ventilateur}
    if ventilos and etude.energie is not None:
        prix = _compter_les_ventilateurs(etude, ventilos, comptes, prix, a_demander)
    pieces = sorted(set(chaud) | set(clair))
    fichiers_horaires = {nom: _ecrire_les_temperatures(cadre, prets[nom], lus[nom]) for nom in ordre}
    photovoltaique, a_dire_du_pv = _photovoltaique(cadre, prets, lus, ordre, prix)
    a_demander += a_dire_du_pv
    capteurs_a_air, a_dire_du_capteur = _capteurs_a_air(cadre, prets, lus, ordre, prix)
    a_demander += a_dire_du_capteur
    # Le carbone du photovoltaïque se compte sur l'électricité livrée, après l'onduleur.
    livrees = {nom: pv["production_kwh"] for nom, pv in photovoltaique.items()}
    bilan = {
        "format": format_des_resultats.entete(),
        "pieces": [{"cle": " | ".join(map(str, p)), "rang": int(p[0]), "niveau": str(p[1]), "cote": str(p[2])}
                   for p in pieces],
        "maquette": etude.nom, "lieu": lieu.resume(), "lieu_fiche": lieu.fiche(), "meteo": cadre.chemin_epw.name,
        "climat": str(etude.climat),
        "meteo_a_savoir": cadre.controle.remarques,
        "hypotheses": (cadre.choix.justification() + list(etude.dits_de_la_consigne) + _dit_des_fenetres(etude)
                       + [ligne for ligne in [etude.dire_la_vmc()] if ligne]
                       + list(cadre.horloge.dits if cadre.horloge else ()) + du_dehors + dits_des_ponts),
        "heures_d_occupation": int(sum(cadre.occupe)), "scenarios": ordre,
        "repris": {"zones": rendu.zones, "baies": rendu.baies_reposees, "aire_reposee_m2": rendu.aire_reposee_m2,
                   "aire_relevee_m2": rendu.aire_relevee_m2, "baies_ecartees": len(rendu.baies_ecartees),
                   "niveaux_ecartes": rendu.niveaux_ecartes,
                   "niveaux_non_chauffes": [n.nom for n in cadre.releve.niveaux if not n.chauffe],
                   "murs_mitoyens": rendu.murs_mitoyens, "aire_mitoyenne_m2": rendu.aire_mitoyenne_m2},
        "voisins": voisinage, "bso_manuels": contexte.get("bilan_bso_manuels"), "a_demander": a_demander,

        "heures_au_dessus_de_26": {" | ".join(map(str, k)): v for k, v in sorted(chaud.items())},
        "autonomie_300_lux": {" | ".join(map(str, k)): v for k, v in sorted(clair.items())},
        "chauffage_kwh": chauffages, "emetteur": _emetteur(cadre, lus, ordre),
        "froid_kwh": froids if etude.climatisation else {},
        "froid_avec_vapeur_kwh": froids_avec_vapeur if etude.climatisation else {},
        "energie": comptes, "energie_comment": [ligne for ligne in comment if not ligne.startswith("À DEMANDER")],
        "production_pv_kwh": productions, "duree_s": {nom: durees[nom] for nom in ordre}, "changements": changements,
        "puissance": {nom: lus[nom].puissance for nom in ordre},
        "puissance_comment": puissance.expliquer(base, etude.climatisation, etude.consigne,
                                                 cadre.choix.le_froid_hors_occupation()[0]),
        "bilan_de_chaleur": {nom: lus[nom].chaleur for nom in ordre},
        "confort_d_ete": _confort_d_ete(cadre, lus, ordre),
        "lumiere": _lumiere(lus, ordre),
        "carbone": _carbone(etude, prets, lus, ordre, comptes, {**productions, **livrees}),
        "moteur": {"versions": connues, "reglages": du_calcul,
                   "avertissements": {nom: avertissements[nom] for nom in ordre}, "calculs_en_meme_temps": ensemble},
    }
    if getattr(cadre.releve, "confiance", None):     # un bâtiment relevé par adresse (rayflect.io.confiance)
        bilan["confiance_du_releve"] = cadre.releve.confiance
    du_toit = toit_frais.resumer(bilan, etude.scenarios)
    if du_toit:
        bilan["toit_frais"] = du_toit
    trajectoires = trajectoire.assembler(etude.scenarios, bilan)
    if trajectoires:
        bilan["trajectoires"] = trajectoires
    if any(fichiers_horaires.values()):
        bilan["temperatures_horaires"] = {nom: f for nom, f in fichiers_horaires.items() if f}
    if photovoltaique:
        bilan["photovoltaique"] = photovoltaique
    if capteurs_a_air:
        bilan["capteur_solaire_a_air"] = capteurs_a_air
    if ventilos:
        bilan["ventilateur_de_plafond"] = ventilos
    if du_systeme:
        bilan["systemes"] = du_systeme["resultats"]
    retours = rentabilite.calculer(
        {s.nom: s.cout for s in etude.scenarios}, ordre, {nom: c.get("euros") for nom, c in comptes.items()},
        photovoltaique, capteurs_a_air,
        etude.energie.taux_d_actualisation if etude.energie is not None else None,
        etude.energie.derive_du_prix_de_l_energie if etude.energie is not None else None,
        bilan.get("systemes"), bilan["carbone"], etude.usage)
    if retours:
        bilan["rentabilite"] = retours
    plafonds = rentabilite.prix_maximal(
        {s.nom: s.cout for s in etude.scenarios}, ordre, {nom: c.get("euros") for nom, c in comptes.items()},
        photovoltaique, capteurs_a_air,
        etude.energie.taux_d_actualisation if etude.energie is not None else None,
        etude.energie.derive_du_prix_de_l_energie if etude.energie is not None else None,
        etude.energie.retour_vise_ans if etude.energie is not None else None)
    if plafonds:
        bilan["prix_maximal"] = plafonds
    des_extensions = {nom: lus[nom].des_extensions for nom in ordre if lus[nom].des_extensions}
    if des_extensions:
        bilan["extensions"] = des_extensions
    if des_ponts:       # les ponts thermiques, par scénario : le détail liaison par liaison, le décompte en W/K
        bilan["ponts_thermiques"] = {nom: {"dit": dits, "w_k": {cle: round(v, 1) for cle, v in decompte.items()}}
                                     for nom, (dits, decompte) in des_ponts}
    # UN RÉSULTAT QUI NE SUIT PAS SON FORMAT N'EST PAS ÉCRIT (rayflect.resultats) : un autre logiciel le lirait de
    # travers sans que rien ne le dise.
    format_des_resultats.controler(bilan)
    (cadre.sortie / "resultats.json").write_text(json.dumps(bilan, indent=2, ensure_ascii=False), encoding="utf-8")
    return bilan


def postes_electriques(cadre: _Cadre, pret: _Pret, horaire: Dict[str, List[float]]) -> Tuple[Dict[str, List[float]], List[str],
                                                                                              List[str]]:
    """La consommation électrique que le calcul connaît, poste par poste, heure par heure (rayflect.autoconsommation).

    Rend (postes, ce qui est compté et d'où, ce qui ne l'est pas)."""
    etude, scenario = cadre.etude, pret.scenario
    usage = cadre.choix.l_usage()
    en_occupation, hors, origine = hyp.equipements_retenus(usage)
    postes = {"equipements": autoconsommation.equipements(cadre.occupe, pret.aire_equipee_m2, en_occupation, hors)}
    comptes = [f"équipements de l'usage {usage.nom} : {en_occupation:g} W/m² en occupation, {hors:g} hors occupation, "
               f"sur {pret.aire_equipee_m2:.0f} m² de plancher, aux heures d'occupation que le calcul joue (heure "
               f"légale en été, rangée en heure normale) ; {origine}"]
    non_comptes = list(autoconsommation.NON_COMPTES)
    energie = etude.energie
    if energie is not None and energie.energie_de_chauffage == "electricite":
        postes["chauffage"] = [h / energie.rendement_de_chauffage for h in horaire["chauffage"]]
        comptes.append(f"chauffage électrique : le besoin de chaque heure divisé par {energie.rendement_de_chauffage:g} "
                       f"(rayflect.energie)")
    elif energie is None:
        non_comptes.append("le chauffage (sans table [energie], son énergie n'est pas connue)")
    if etude.climatisation and energie is not None:
        postes["climatisation"] = [f / energie.rendement_de_climatisation for f in horaire["froid"]]
        comptes.append(f"climatisation : le froid de chaque heure, vapeur condensée comprise, divisé par "
                       f"{energie.rendement_de_climatisation:g} (rayflect.energie)")
    elif etude.climatisation:
        non_comptes.append("la climatisation (sans table [energie], son rendement n'est pas connu)")
    electriques = [e for e in scenario.elements if isinstance(e, appareils.Appareil) and e.electrique]
    if electriques:
        serie = [0.0] * horloges.HEURES_DE_L_ANNEE
        for appareil in electriques:
            for k, marche in enumerate(appareils.marche(appareil, cadre.horloge)):
                serie[k] += marche * appareil.puissance_w / 1000.0
        postes["appareils"] = serie
        comptes.append("appareils déclarés électriques : " + ", ".join(
            f"« {a.nom} » {a.puissance_w:g} W" for a in electriques) + " [D], à leurs heures de marche")
    if horaire.get("ventilateur"):          # le ventilateur de plafond, à ses heures de marche lues dans le calcul
        serie = postes.get("appareils", [0.0] * horloges.HEURES_DE_L_ANNEE)
        postes["appareils"] = [a + v for a, v in zip(serie, horaire["ventilateur"])]
        comptes.append("ventilateur de plafond : son électricité à ses heures de marche, lue dans le calcul, avec les "
                       "appareils")
    if any(isinstance(e, appareils.Appareil) and not e.electrique for e in scenario.elements):
        non_comptes.append("les appareils non déclarés électriques (electrique = true pour les compter)")
    en_plus = sum(e.consommation_en_plus_kw for e in scenario.elements if isinstance(e, ps.PhotovoltaiqueEnToiture))
    if en_plus > 0:
        postes["en_plus"] = [en_plus] * horloges.HEURES_DE_L_ANNEE
        comptes.append(f"consommation en plus : {en_plus:g} kW toute l'année, donnée [D]")
    return postes, comptes, non_comptes


def _compter_les_ventilateurs(etude: Etude, ventilos: Dict[str, dict], comptes: Dict[str, dict], prix: dict,
                              a_demander: List[str]) -> dict:
    """L'électricité des ventilateurs de plafond, en euros et en CO2, ajoutée à la dépense et au CO2 de leur scénario :
    le délai de retour et le prix maximal la comptent en moins. Rend les prix, celui de l'électricité compris."""
    if prix.get("electricite") is None:
        plus = max(1.0, max(v["electricite_kwh"] for v in ventilos.values()))
        prix = {**prix, **energies.prix_de_l_etude(etude.energie, {"electricite": plus}, menage=etude.usage == "logement")}
        if prix.get("electricite") is None:
            a_demander.append("le prix du kWh d'électricité, pour les ventilateurs de plafond")
    du_kwh = prix.get("electricite")
    facteur = etude.energie.facteur_electricite_kgco2_kwh
    if facteur is None and etude.energie.pays == energies.PAYS_DES_FACTEURS:
        facteur = energies.FACTEURS_KGCO2_KWH["electricite_refroidissement"]      # [H] il tourne aux heures chaudes
    for nom, un in ventilos.items():
        kwh = un["electricite_kwh"]
        un["euros"] = round(kwh * du_kwh.eur_kwh) if du_kwh is not None else None
        un["kgco2"] = round(kwh * facteur) if facteur is not None else None
        if du_kwh is not None:
            un["dits"].append(f"prix du kWh d'électricité : {du_kwh.eur_kwh:.4g} €, {du_kwh.origine}")
        if facteur is not None:
            un["dits"].append(f"CO2 de son électricité : {facteur:g} kg par kWh, "
                              + ("donné" if etude.energie.facteur_electricite_kgco2_kwh is not None else
                                 f"celui du refroidissement, {energies.SOURCE_DES_FACTEURS} [H : il tourne aux heures "
                                 f"chaudes]"))
        compte = comptes.get(nom)
        if compte is None:
            continue
        compte["ventilateur_de_plafond_kwh"] = kwh
        compte["euros"] = None if compte["euros"] is None or un["euros"] is None else compte["euros"] + un["euros"]
        compte["kgco2"] = None if compte["kgco2"] is None or un["kgco2"] is None else compte["kgco2"] + un["kgco2"]
    return prix


def _photovoltaique(cadre: _Cadre, prets: Dict[str, _Pret], lus: Dict[str, _Lu], ordre: Sequence[str],
                    prix: dict) -> Tuple[Dict[str, dict], List[str]]:
    """Le bilan heure par heure de chaque scénario photovoltaïque, et son fichier horaire. Rend (bilans, à demander)."""
    etude = cadre.etude
    rendu: Dict[str, dict] = {}
    a_demander: List[str] = []
    avec = [nom for nom in ordre if lus[nom].horaire_pv]
    if not avec:
        return rendu, a_demander
    annee = cadre.horloge.annee if cadre.horloge is not None else horloges.ANNEE_DE_CONVENTION
    commentaire: List[str] = []
    if etude.energie is not None:
        if prix.get("electricite") is None:
            # La tranche du prix d'Eurostat : sur la consommation comptée du premier scénario photovoltaïque.
            postes, _c, _n = postes_electriques(cadre, prets[avec[0]], lus[avec[0]].horaire_pv)
            prix = {**prix, **energies.prix_de_l_etude(
                etude.energie, {"electricite": max(1.0, sum(autoconsommation.consommation(postes)))},
                menage=etude.usage == "logement")}
        commentaire = energies.justification_photovoltaique(etude.energie, prix)
        a_demander += [ligne[len("À DEMANDER : "):] for ligne in commentaire if ligne.startswith("À DEMANDER : ")]
    for nom in avec:
        pret, lu = prets[nom], lus[nom]
        postes, comptes, non_comptes = postes_electriques(cadre, pret, lu.horaire_pv)
        production = lu.horaire_pv["production"]
        un_an = autoconsommation.bilan(production, autoconsommation.consommation(postes))
        fichier = autoconsommation.nom_du_fichier(nom_de_dossier(nom))
        autoconsommation.ecrire(cadre.sortie / fichier,
                                temperatures_horaires.libelles_des_heures(lu.instants_pv, annee), production, postes)
        kwc = round(pret.puissance_crete_kw, 2)
        bilan_pv = {"fichier": fichier, "puissance_crete_kw": kwc, "production_dc_kwh": lu.production_kwh,
                    **un_an, "kwh_par_kwc": round(un_an["production_kwh"] / kwc) if kwc > 0 else None,
                    "postes_kwh": {p: round(sum(v)) for p, v in postes.items()},
                    "comptes": comptes, "non_comptes": non_comptes,
                    "dits": [f"onduleur : ElectricLoadCenter:Inverter:PVWatts d'EnergyPlus, rendement nominal 0,96, "
                             f"rapport DC/AC 1,10 [S : défauts d'EnergyPlus 25.2] ; {un_an['production_kwh']} kWh "
                             f"alternatifs pour {lu.production_kwh} kWh continus"]}
        if etude.energie is not None:
            bilan_pv["euros"] = energies.bilan_photovoltaique(un_an["consomme_sur_place_kwh"], un_an["surplus_kwh"],
                                                              etude.energie, prix)
            bilan_pv["dits"] += [ligne for ligne in commentaire if not ligne.startswith("À DEMANDER")]
        else:
            bilan_pv["dits"].append("sans table [energie], ni euros ni chauffage électrique : le bilan reste en kWh")
        rendu[nom] = bilan_pv
    return rendu, a_demander


def _capteurs_a_air(cadre: _Cadre, prets: Dict[str, _Pret], lus: Dict[str, _Lu], ordre: Sequence[str],
                    prix: dict) -> Tuple[Dict[str, dict], List[str]]:
    """Le capteur solaire à air de chaque scénario qui en porte un, heure par heure, et son fichier horaire.
    Rend (bilans, à demander). Voir rayflect.capteur_solaire_a_air."""
    etude = cadre.etude
    rendu: Dict[str, dict] = {}
    a_demander: List[str] = []
    avec = [nom for nom in ordre if lus[nom].horaire_capteur]
    if not avec:
        return rendu, a_demander
    annee = cadre.horloge.annee if cadre.horloge is not None else horloges.ANNEE_DE_CONVENTION
    usage = cadre.choix.l_usage()
    # L'air neuf aux heures où le calcul le joue (l'heure légale des occupants, rangée en heure normale).
    fractions = capteurs.air_neuf_horaire(usage, cadre.horloge, *cadre.choix.l_air_neuf())
    t_dehors = list(cadre.epw.dry_bulb_temperature.values)
    vent = list(cadre.epw.wind_speed.values)
    infrarouge = list(cadre.epw.horizontal_infrared_radiation_intensity.values)
    for nom in avec:
        pret, lu = prets[nom], lus[nom]
        pose, murs = pret.capteur["element"], pret.capteur["murs"]
        air_neuf = usage.air_neuf_m3_h_m2 * pret.capteur["aire_ventilee_m2"]
        try:
            aires, origine = capteurs.surfaces(pose, murs, air_neuf)
            series, faces = capteurs.capteur_de_l_annee(pose, murs, aires, lu.horaire_capteur["soleil"], t_dehors, vent,
                                                        infrarouge, etude.le_terrain)
        except ValueError as erreur:
            raise EtudeInvalide(f"scénario « {nom} », capteur solaire à air : {erreur}") from erreur
        if not lu.air:
            raise EtudeInvalide(f"scénario « {nom} », capteur solaire à air : aucune température de pièce lue")
        dedans = [sum(v) / len(v) for v in zip(*lu.air.values())]
        surface = sum(aires.values())
        debit = surface * pose.debit_m3_h_m2
        besoin = lu.horaire_capteur["chauffage"]
        recuperation = pret.capteur["recuperation"]
        compte_le_ventilateur = pose.puissance_specifique_w_m3_h is not None
        couple = capteurs.coupler(debit, series["t_sortie_c"], t_dehors, dedans, [f * air_neuf for f in fractions],
                                  besoin, recuperation, pose.seuil_k(), pose.marche, pose.puissance_specifique_w_m3_h)
        un_an = capteurs.resumer(couple, besoin, series["soleil_wh"], compte_le_ventilateur)
        fichier = capteurs.nom_du_fichier(nom_de_dossier(nom))
        colonnes = {c: series[c] for c in ("soleil_w_m2", "t_tole_c", "t_sortie_c")}
        colonnes.update({c: couple[c] for c in ("en_marche", "debit_souffle_m3_h", "produite_kwh", "evite_kwh",
                                                "non_utilisee_kwh", "ventilateur_kwh")})
        colonnes.update(t_dehors_c=t_dehors, besoin_kwh=besoin)
        capteurs.ecrire(cadre.sortie / fichier, temperatures_horaires.libelles_des_heures(lu.instants_capteur, annee),
                        colonnes)
        conseille = pose.debit_m3_h_m2 == capteurs.DEBIT_CONSEILLE_M3_H_M2
        sombre = (pose.absorption, pose.emissivite) == (capteurs.ABSORPTION, capteurs.EMISSIVITE)
        fr = capteurs.fr
        dits = []
        if pose.tole == "pleine":
            dits.append(capteurs.A_L_ESSAI if pose.efficacite_d_echange is None else capteurs.A_L_ESSAI_DONNEE)
        dits += [f"surface : {surface:.0f} m², {origine} ; débit {fr(pose.debit_m3_h_m2)} m³/h par m², soit {debit:.0f} m³/h"
                + (" [S : fiche FEMP, 4 CFM par ft²]" if conseille else ", donné"),
                f"tôle {capteurs.tole_en_clair(pose.tole)}, absorption {fr(pose.absorption)}, émissivité {fr(pose.emissivite)}"
                + (" [S : Input Output Reference 25.2, une tôle peinte sombre]" if sombre else "")]
        dits += [f"façade {c} : {fr(f['surface_m2'])} m², {f['soleil_kwh_m2']} kWh/m² de soleil par an, masques compris, "
                 f"efficacité d'échange {fr(f['efficacite_d_echange'])} ({f['origine_de_l_efficacite']})"
                 for c, f in faces.items()]
        dits.append(f"air neuf du bâtiment : {air_neuf:.0f} m³/h aux heures de ventilation ({fr(usage.air_neuf_m3_h_m2)} "
                    f"m³/h par m² sur {pret.capteur['aire_ventilee_m2']:.0f} m² chauffés)"
                    + (f" ; double flux à {recuperation * 100:.0f} % : le capteur ne gagne que la part de l'écart que "
                       f"l'échangeur laisse" if recuperation else ""))
        dits.append(f"tourne {'aux heures de ventilation' if pose.marche == 'ventilation' else 'à toute heure de besoin'}"
                    f", si l'air sort au moins {fr(round(pose.seuil_k(), 2))} K plus chaud que dehors ; la chaleur utile "
                    f"de chaque heure est bornée par le besoin de chauffage de cette heure")
        dits.append("la puissance de chauffage à installer ne baisse pas : le jour de base se joue sans soleil")
        if not compte_le_ventilateur:
            dits.append("ventilateur non compté : aucune puissance spécifique n'est supposée ; la donner par "
                        "puissance_specifique_w_m3_h, en W par m³/h")
        un = {"fichier": fichier, "tole": pose.tole, "orientations": list(aires), "surface_m2": round(surface, 1),
              "debit_m3_h_m2": pose.debit_m3_h_m2, "debit_m3_h": round(debit), "air_neuf_m3_h": round(air_neuf),
              "recuperation": recuperation, "marche": pose.marche, "seuil_k": round(pose.seuil_k(), 2), "faces": faces,
              **un_an, "non_comptes": list(capteurs.NON_COMPTES), "dits": dits}
        if etude.energie is not None:
            ventilateur = sum(couple["ventilateur_kwh"]) if compte_le_ventilateur else None
            if ventilateur is not None and prix.get("electricite") is None:
                prix = {**prix, **energies.prix_de_l_etude(etude.energie, {"electricite": max(1.0, ventilateur)},
                                                           menage=etude.usage == "logement")}
                if prix.get("electricite") is None:
                    a_demander.append("le prix du kWh d'électricité, pour le ventilateur du capteur solaire à air")
            un["euros"] = energies.bilan_capteur_solaire_a_air(un_an["chauffage_evite_kwh"], ventilateur, etude.energie,
                                                               prix)
        rendu[nom] = un
    return rendu, a_demander


def _ecrire_les_temperatures(cadre: _Cadre, pret: _Pret, lu: _Lu) -> Optional[str]:
    """Écrit à côté de `resultats.json` les températures horaires des pièces d'un scénario ; rend le nom du fichier."""
    pieces = {pret.noms[zone]: (lu.air[zone], lu.temperatures[zone]) for zone in lu.temperatures if zone in lu.air}
    if not pieces or len(pieces) != len(lu.air):
        return None                         # rien à écrire, ou 2 zones sous un même nom de pièce : pas de colonne ambiguë
    annee = cadre.horloge.annee if cadre.horloge is not None else horloges.ANNEE_DE_CONVENTION
    nom = temperatures_horaires.nom_du_fichier(nom_de_dossier(pret.scenario.nom))
    temperatures_horaires.ecrire(cadre.sortie / nom, temperatures_horaires.libelles_des_heures(lu.instants, annee),
                                 pieces)
    return nom


def _carbone(etude: Etude, prets: Dict[str, _Pret], lus: Dict[str, _Lu], ordre: List[str], comptes: dict,
             productions: Dict[str, int]) -> dict:
    """Le carbone construit de chaque scénario, et, si l'énergie est décrite, le CO2 évité et le retour."""
    carbones = {s.nom: carbone_construit.chiffrer(prets[s.nom].mesures, etude.carbone.avec(s.carbone),
                                                 productions.get(s.nom), s.carbone_kg) for s in etude.scenarios}
    if comptes:
        facteur = etude.energie.facteur_electricite_kgco2_kwh
        if facteur is None and etude.energie.pays == energies.PAYS_DES_FACTEURS:
            facteur = energies.FACTEURS_KGCO2_KWH["electricite_refroidissement"]
        carbone_construit.evite(carbones, ordre, {n: c.get("kgco2") for n, c in comptes.items()}, productions, facteur)
    return carbones


def _lumiere(lus: Dict[str, _Lu], ordre: List[str]) -> Dict[str, Dict[str, dict]]:
    """Par pièce puis par scénario : la lumière au centre et au bord de baie, l'excès et l'éblouissement."""
    par_piece: Dict[Any, Dict[str, dict]] = {}
    for nom in ordre:
        for piece, jour in lus[nom].lumiere.items():
            par_piece.setdefault(piece, {})[nom] = jour
    return {" | ".join(map(str, k)): v for k, v in sorted(par_piece.items())}


def _dire_la_lumiere(lumiere_: Optional[dict], colonnes) -> List[str]:
    """Le trop de lumière et l'éblouissement, en bord de baie, là où une grande baie se fait refuser."""
    if not lumiere_:
        return []

    def part(cle):
        return lambda v: "" if v is None or v.get(cle) is None else f"{v[cle] * 100:.0f} %"

    lignes = _tableau(f"Part des heures d'occupation au-dessus de {lumiere.EXCES_LUX:.0f} lux, à "
                      f"{lumiere.DISTANCE_DU_BORD_M:g} m de la baie (trop de lumière)", lumiere_, colonnes,
                      part("bord_plus_de_3000_lux"))
    lignes += _tableau(f"Part des heures d'occupation où l'éblouissement dépasse l'indice {lumiere.EBLOUISSEMENT_MAXIMAL:g}, "
                       f"à {lumiere.DISTANCE_DU_BORD_M:g} m de la baie, regard le long de la façade", lumiere_, colonnes,
                       part("eblouissement_bord"))
    lignes.append(f"  - au-dessus de {lumiere.UTILE_JUSQU_A_LUX:.0f} à {lumiere.EXCES_LUX:.0f} lux, la lumière du jour "
                  f"éblouit et chauffe (Nabil et Mardaljevic) ; indice d'éblouissement {lumiere.EBLOUISSEMENT_MAXIMAL:g} : "
                  f"le maximum conseillé par EnergyPlus pour le bureau. Méthode simplifiée d'EnergyPlus : pour comparer "
                  f"des protections, pas pour certifier (Radiance pour la norme NF EN 17037)")
    lignes.append("  - l'indice d'éblouissement BAISSE devant une très grande baie, la pièce entière s'éclairant : il compare "
                  "des protections sur un même vitrage ; pour comparer des parts de vitrage, lire le trop de lumière")
    return lignes


def _confort_d_ete(cadre: _Cadre, lus: Dict[str, _Lu], ordre: List[str]) -> dict:
    """Les degrés-heures d'inconfort par pièce et par scénario, la période où ils se comptent, et ce qu'il faut en dire."""
    par_piece: Dict[Any, Dict[str, dict]] = {}
    for nom in ordre:
        for piece, valeurs in lus[nom].confort_d_ete.items():
            par_piece.setdefault(piece, {})[nom] = valeurs
    bornes = confort.periode(confort.moyennes_glissantes(list(cadre.epw.dry_bulb_temperature.values)))
    return {"pieces": {" | ".join(map(str, k)): v for k, v in sorted(par_piece.items())},
            "periode": None if bornes is None else {"premier_jour": bornes[0] + 1, "dernier_jour": bornes[1] + 1},
            "comment": confort.expliquer(bornes, cadre.choix.les_consignes()[1], hyp.USAGES[cadre.etude.usage].habitation,
                                         cadre.etude.climatisation)}


def calculer_par_climat(etude: Etude, sortie, climats_: Optional[Sequence[Any]] = None,
                        dire: Callable[[str], None] = print,
                        suivre: Optional[Callable[[Avancement], None]] = None) -> Dict[str, dict]:
    """Joue la même étude sous plusieurs climats, chacun dans son dossier. Rend {climat : bilan}.

    `climats_` : la liste à jouer ; par défaut celle de l'étude ([lieu] climat = [...]). Les mêmes scénarios, le même
    bâtiment : seul le climat change. C'est sous un été chaud et sous le climat qui vient que la ventilation de nuit,
    l'inertie et les protections solaires se départagent.
    """
    liste = list(climats_ if climats_ is not None else
                 (etude.climat if isinstance(etude.climat, list) else [etude.climat]))
    rendus: Dict[str, dict] = {}
    for un in liste:
        if not climats.nom_valide(un):
            raise EtudeInvalide(f"climat « {un} » : type, type_mesuree, ete_le_plus_chaud, futur, futur_chaud, "
                                "ou une année (2022)")
        dire(f"climat : {un}")
        rendus[str(un)] = calculer(dataclasses.replace(etude, climat=un), Path(sortie) / f"climat_{un}", dire, suivre)
    (Path(sortie)).mkdir(parents=True, exist_ok=True)
    (Path(sortie) / "comparaison_des_climats.txt").write_text(comparer_les_climats(rendus), encoding="utf-8")
    return rendus


def proposer(etude: Etude, sortie, dire: Callable[[str], None] = print,
             suivre: Optional[Callable[[Avancement], None]] = None) -> dict:
    """Cherche les mesures qui tiennent les objectifs de l'étude ([objectifs]) : voir rayflect.propositions.

    Les scénarios du fichier ne sont pas joués : la palette des propositions les remplace.
    """
    from rayflect import propositions

    if etude.fourchette_des_occupants:
        raise EtudeInvalide("propositions : pas encore de fourchette des occupants ; retirer fourchette_des_occupants")
    try:
        reglages = propositions.lire(etude.objectifs, etude.propositions)
    except propositions.PropositionsInvalides as erreur:
        raise EtudeInvalide(str(erreur)) from erreur
    if isinstance(etude.climat, list):
        raise EtudeInvalide("propositions : un seul climat ; climat = \"futur_chaud\" les cherche sous la canicule qui vient")
    if etude.climatisation and any(c in reglages.objectifs for c in ("dh_max",)):
        raise EtudeInvalide("propositions : un objectif de degrés-heures demande climatisation = false, comme la RE2020")

    def fabrique(nom, elements, parois):
        try:
            dataclasses.replace(etude.parois, **parois)
        except (TypeError, ValueError) as erreur:
            raise EtudeInvalide(f"proposition « {nom} » : {erreur}") from erreur
        return Scenario(nom, elements, parois)

    return propositions.proposer(etude, sortie, reglages, lambda e, s: calculer(e, s, dire, suivre),
                                 lambda fiche: element(fiche), fabrique, dire)


def _pire(par_piece: dict, scenario: str, lire) -> Optional[float]:
    valeurs = [lire(v[scenario]) for v in par_piece.values() if v.get(scenario) is not None]
    valeurs = [v for v in valeurs if v is not None]
    return max(valeurs) if valeurs else None


def comparer_les_climats(rendus: Dict[str, dict]) -> str:
    """Chaque scénario sous chaque climat : chauffage, froid, heures chaudes et degrés-heures de la pièce la plus chaude."""
    cles = list(rendus)
    premier = rendus[cles[0]]
    scenarios = premier["scenarios"]

    def nom_du_climat(bilan: dict) -> str:
        dit = [r[len("climat : "):] for r in bilan["meteo_a_savoir"] if r.startswith("climat : ")]
        return dit[0] if dit else "année type"

    noms = {c: nom_du_climat(rendus[c]) for c in cles}
    largeur = max(14, *(len(n) + 2 for n in noms.values()))
    lignes = ["Le même bâtiment sous plusieurs climats"]
    for cle, bilan in rendus.items():
        detail = [r for r in bilan["meteo_a_savoir"] if r.startswith(("été du fichier", "été 1", "été 2"))]
        lignes.append(f"  - {noms[cle]} : {bilan['meteo']}" + (f" ; {detail[0]}" if detail else ""))

    def tableau(titre: str, lire) -> None:
        lignes.extend(["", titre, f"{'scénario':<24}" + "".join(f"{noms[c]:>{largeur}}" for c in cles)])
        for s in scenarios:
            valeurs = [lire(rendus[c], s) for c in cles]
            lignes.append(f"{s[:23]:<24}" + "".join(f"{'' if v is None else round(v):>{largeur}}" for v in valeurs))

    tableau("besoin de chauffage, kWh par an", lambda b, s: b["chauffage_kwh"].get(s))
    if premier.get("froid_kwh"):
        tableau("besoin de froid, kWh par an", lambda b, s: b["froid_kwh"].get(s))
    tableau("heures d'occupation au-dessus de 26 °C, pièce la plus chaude",
            lambda b, s: _pire(b["heures_au_dessus_de_26"], s, lambda v: v) if b["heures_au_dessus_de_26"] else None)
    if any(b.get("confort_d_ete", {}).get("pieces") for b in rendus.values()):
        tableau("degrés-heures d'inconfort à la façon de la RE2020, °C.h, pièce la plus chaude",
                lambda b, s: _pire(b["confort_d_ete"]["pieces"], s, lambda v: v["dh"]) if b["confort_d_ete"]["pieces"]
                else None)
    return "\n".join(lignes)


def _compter(valeurs) -> Dict[str, int]:
    comptes: Dict[str, int] = {}
    for v in valeurs:
        comptes[v] = comptes.get(v, 0) + 1
    return comptes


LARGEUR_D_UN_NOM = 13


def _en_tetes(colonnes) -> Dict[str, str]:
    """L'en-tête de chaque scénario : son nom s'il tient dans la colonne, sinon un numéro pour tous.

    Un nom coupé trompe : « tilleuls, à 1 an » et « tilleuls, à 15 ans » se liraient pareil.
    """
    if all(len(c) <= LARGEUR_D_UN_NOM for c in colonnes):
        return {c: c for c in colonnes}
    return {c: f"({k + 1})" for k, c in enumerate(colonnes)}


def _tableau(titre: str, valeurs: dict, colonnes, forme) -> List[str]:
    noms = _en_tetes(colonnes)
    lignes = ["", titre, f"{'niveau':<20}{'côté':<12}" + "".join(f"{noms[c]:>15}" for c in colonnes)]
    for cle, ligne in valeurs.items():
        _rang, niveau, cote = (cle.split(" | ") + ["", ""])[:3]
        lignes.append(f"{niveau[:19]:<20}{cote:<12}" + "".join(f"{forme(ligne.get(c)):>15}" for c in colonnes))
    return lignes


def _dire_le_confort(confort_d_ete: Optional[dict], colonnes) -> List[str]:
    """Les degrés-heures d'inconfort de la RE2020, en ordre de grandeur, et la part de la nuit en logement."""
    if not confort_d_ete:
        return []
    pieces = confort_d_ete["pieces"]
    lignes = []
    if pieces:
        lignes += _tableau("Degrés-heures d'inconfort à la façon de la RE2020, °C.h par an (ordre de grandeur)", pieces,
                           colonnes, lambda v: "" if v is None else str(v["dh"]))
        lignes += _tableau("Heures d'occupation au-dessus du seuil d'inconfort + 2 °C", pieces, colonnes,
                           lambda v: "" if v is None else str(v["heures_plus_2"]))
        if any(v.get("dh_nuit") is not None for ligne in pieces.values() for v in ligne.values()):
            lignes += _tableau("Dont la nuit, de 22 h à 6 h, au-dessus de 26 °C, °C.h", pieces, colonnes,
                               lambda v: "" if v is None or v.get("dh_nuit") is None else str(v["dh_nuit"]))
        au_dessus = sorted({c for ligne in pieces.values() for c, v in ligne.items() if v["dh"] > confort.SEUIL_BAS_DH})
        if au_dessus:
            lignes.append(f"  - au-dessus du seuil bas de {confort.SEUIL_BAS_DH} °C.h dans au moins une pièce : "
                          + ", ".join(f"« {c} »" for c in colonnes if c in au_dessus))
        if any("air_en_mouvement" in v for ligne in pieces.values() for v in ligne.values()):
            # Le ventilateur de plafond : à côté, jamais à la place ; la température des pièces reste celle du calcul.
            def air(cle):
                return lambda v: "" if v is None or "air_en_mouvement" not in v else str(v["air_en_mouvement"][cle])

            lignes += _tableau("Avec l'air en mouvement des ventilateurs de plafond, degrés-heures, °C.h par an : le "
                               "seuil relevé aux heures de marche, la température des pièces ne baisse pas", pieces,
                               colonnes, air("dh"))
            lignes += _tableau("Avec l'air en mouvement, heures d'occupation au-dessus du seuil relevé + 2 °C", pieces,
                               colonnes, air("heures_plus_2"))
            lignes.append("  - vide : pas de ventilateur dans ce scénario. Les tableaux du dessus restent ceux de la "
                          "température opérative, chaleur du moteur comprise (rayflect.ventilateur_de_plafond)")
    elif not confort_d_ete["comment"]:
        return []
    if not pieces:
        lignes.append("")
        lignes.append("Degrés-heures d'inconfort à la façon de la RE2020")
    lignes += [f"  - {c}" for c in confort_d_ete["comment"]]
    return lignes


def presenter(bilan: dict) -> str:
    """Le compte rendu d'une étude, en texte : ce qui manque d'abord, les hypothèses, puis les tableaux."""
    colonnes = bilan["scenarios"]
    lignes = [f"{bilan['maquette']}, {bilan['lieu']}"]
    lignes += [f"  {ligne}" for ligne in bilan.get("lieu_fiche", [])]
    r = bilan["repris"]
    lignes.append(f"repris : {r['zones']} zones, {r['baies']} baies, {r['aire_reposee_m2']} m² de vitrage sur "
                  f"{r['aire_relevee_m2']} relevés ; {r['baies_ecartees']} baies écartées")
    if r.get("niveaux_non_chauffes"):
        lignes.append(f"non chauffé : {', '.join(r['niveaux_non_chauffes'])} ; ni heures chaudes ni lumière n'y sont "
                      f"comptées")
    if r.get("murs_mitoyens"):
        lignes.append(f"mitoyen : {r['murs_mitoyens']} murs, {r['aire_mitoyenne_m2']} m², sans échange avec le dehors "
                      f"(voisin supposé chauffé)")
    if bilan["a_demander"]:
        lignes.append("à demander ou à confirmer :")
        lignes += [f"  - {m}" for m in bilan["a_demander"]]
    lignes.append("hypothèses :")
    lignes += [f"  - {h}" for h in bilan["hypotheses"]]
    for nom, dits in bilan.get("changements", {}).items():
        lignes.append(f"ce que change « {nom} » :")
        lignes += [f"  - {d}" for d in dits]
    noms = _en_tetes(colonnes)
    if any(noms[c] != c for c in colonnes):
        lignes += ["", "scénarios comparés :"] + [f"  {noms[c]} {c}" for c in colonnes]
    titre = f"Heures au-dessus de 26 °C, sur {bilan['heures_d_occupation']} heures d'occupation par an"
    if bilan.get("froid_kwh"):
        # La climatisation tient l'air à sa consigne ; la température ressentie compte aussi les parois et
        # le vitrage chauds, et la dépasse encore.
        titre = (f"Heures où la température ressentie dépasse 26 °C malgré la climatisation, sur "
                 f"{bilan['heures_d_occupation']} heures d'occupation par an")
    lignes += _tableau(titre,
                       bilan["heures_au_dessus_de_26"], colonnes, lambda v: "" if v is None else str(v))
    lignes += _tableau("Part des heures d'occupation avec au moins 300 lux de lumière du jour",
                       bilan["autonomie_300_lux"], colonnes, lambda v: "" if v is None else f"{v * 100:.0f} %")
    lignes += _dire_la_lumiere(bilan.get("lumiere"), colonnes)
    lignes += _dire_le_confort(bilan.get("confort_d_ete"), colonnes)
    lignes.append("")
    if any(noms[c] != c for c in colonnes):
        lignes.append(f"{'':<32}" + "".join(f"{noms[c]:>15}" for c in colonnes))
    lignes.append(f"{'besoin de chauffage, kWh par an':<32}"
                  + "".join(f"{bilan['chauffage_kwh'][c]:>15}" for c in colonnes))
    if bilan.get("froid_kwh"):
        lignes.append(f"{'besoin de froid, kWh par an':<32}" + "".join(f"{bilan['froid_kwh'][c]:>15}" for c in colonnes))
        if bilan.get("froid_avec_vapeur_kwh"):
            lignes.append(f"{'  avec la vapeur condensée':<32}"
                          + "".join(f"{bilan['froid_avec_vapeur_kwh'][c]:>15}" for c in colonnes))
    if bilan.get("energie"):
        def ligne(titre, cle):
            valeurs = [bilan["energie"][c][cle] for c in colonnes]
            return f"{titre:<32}" + "".join(f"{'à demander' if v is None else v:>15}" for v in valeurs)

        achete = bilan["energie"][colonnes[0]]["energie_de_chauffage"].replace("_", " ")
        lignes += ["", "Énergie achetée pour le chauffage et la climatisation, par an",
                   ligne(f"chauffage ({achete}), kWh", "chauffage_kwh")]
        if bilan.get("froid_kwh"):
            lignes.append(ligne("climatisation (électricité), kWh", "climatisation_kwh"))
        if any("ventilateur_de_plafond_kwh" in bilan["energie"][c] for c in colonnes):
            lignes.append(f"{'ventilateurs de plafond, kWh':<32}" + "".join(
                f"{bilan['energie'][c].get('ventilateur_de_plafond_kwh', 0):>15}" for c in colonnes))
        lignes += [ligne("émissions, kg de CO2", "kgco2"), ligne("dépense, euros", "euros")]
        lignes += [f"  - {c}" for c in bilan.get("energie_comment", [])]
    if bilan.get("puissance"):
        lignes += puissance.tableau(bilan["puissance"], colonnes, noms)
        lignes += [f"  - {c}" for c in bilan.get("puissance_comment", [])]
    lignes += systemes.dire(bilan.get("systemes"), colonnes, noms)
    lignes += bilan_de_chaleur.dire(bilan.get("bilan_de_chaleur", {}), colonnes)
    lignes += toit_frais.dire(bilan.get("toit_frais", {}))
    lignes += carbone_construit.dire(bilan.get("carbone", {}), colonnes)
    lignes += rentabilite.dire(bilan.get("rentabilite"), noms, bilan.get("prix_maximal"))
    if bilan.get("trajectoires"):
        reference = colonnes[0]
        lignes += trajectoire.dire(bilan["trajectoires"], {
            "dh": trajectoire._pire((bilan.get("confort_d_ete") or {}).get("pieces") or {}, reference, lambda v: v["dh"]),
            "heures_au_dessus_de_26": trajectoire._pire(bilan["heures_au_dessus_de_26"], reference, lambda v: v),
            "chauffage_kwh": bilan["chauffage_kwh"].get(reference),
            "autonomie_300_lux": trajectoire._pire(bilan["autonomie_300_lux"], reference, lambda v: v, plus_haut=False)})
    for nom, un in bilan.get("ventilateur_de_plafond", {}).items():
        lignes += ["", f"Ventilateur de plafond, « {nom} »"] + [f"  - {d}" for d in un["dits"]]
        if un.get("euros") is not None:
            lignes.append(f"  - électricité : {un['electricite_kwh']} kWh, {un['euros']} euros par an, comptés dans la "
                          f"dépense du scénario")
    for nom, lues in bilan.get("extensions", {}).items():
        for champ in lues.get(sondes.NOM, []):
            lignes += ["", f"Sondes géothermiques, « {nom} »"] + [f"  {ligne}" for ligne in sondes.dire(champ)]
        for mur in lues.get(trombe.NOM, []):
            lignes += ["", f"Mur Trombe, « {nom} »"] + [f"  {ligne}" for ligne in trombe.dire(mur)]
        for une in lues.get(serres.NOM, []):
            lignes += ["", f"Serre, « {nom} »"] + [f"  {ligne}" for ligne in serres.dire(une)]
    if bilan["production_pv_kwh"]:
        lignes.append(f"{'production PV, kWh par an':<32}"
                      + "".join(f"{bilan['production_pv_kwh'].get(c, ''):>15}" for c in colonnes))
        lignes.append("  - en courant continu, avant l'onduleur ; après l'onduleur, voir plus bas")
    lignes += autoconsommation.dire(bilan.get("photovoltaique", {}), colonnes)
    lignes += capteurs.dire(bilan.get("capteur_solaire_a_air", {}), colonnes)
    if bilan.get("fourchette_des_occupants"):
        from rayflect import fourchette
        lignes += fourchette.dire(bilan["fourchette_des_occupants"])
    return "\n".join(lignes)
