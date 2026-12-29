# Journal des versions

Les versions de Rayflect, de la plus récente à la plus ancienne. Le texte complet de chacune est sur la page de sa
version GitHub, liée en titre. Pour retrouver les chiffres d'une étude faite avec une version précédente, citer et
installer cette version.

## [0.7.1](../../releases/tag/v0.7.1), 29/12/2026

**Des chiffres changent dans 1 cas** : une étude de période `2013_2020` ou `2021_et_apres`, ponts thermiques comptés.
`plafond_de_la_norme = false` dans `[ponts_thermiques]` rend l'ancien calcul. Le reste met à jour des pages d'exemples et
les bancs de vérification, et corrige un texte du compte rendu.

- **Changement de défaut, des chiffres changent : après 2012, les ponts thermiques sont bornés par la norme.** La 3CL ne
  distingue pas après 2001 et donnait à un bâtiment neuf les ponts d'un bâtiment de 2005. Le ψ plancher intermédiaire /
  mur ne dépasse plus 0,6 W/m.K, ni l'ensemble des ponts 0,28 W/K par m² de plancher chauffé (RT2012 [S : arrêtés du
  26/10/2010, article 19, et du 28/12/2012, article 16]) ou 0,33 (RE2020 [S : arrêté du 04/08/2021, article 22, II]).
  La surface de rapport est une hypothèse [H], un peu haute face à la Sref. Une liste de liaisons données n'est pas
  bornée. Effet à Bordeaux, année type de PVGIS, le 29/12/2026 [M] :

  | Étude de 2013 à 2020 | Ponts, W/K | Chauffage de l'année, kWh |
  |---|---|---|
  | logements, 25 × 20 m, 4 niveaux | 380 puis 293 | 25 702 puis 23 600 (-8 %) |
  | bureaux, 30 × 12 m, 2 niveaux | 200 puis 173 | 4 877 puis 4 380 (-10 %) |
  | maison, 10 × 6 m, 2 niveaux | 76 puis 34 | 4 247 puis 3 171 (-25 %) |

  Depuis 2021, seule la maison diffère : 40 W/K et 3 327 kWh (-22 %).
  Les lignes `2013_2020` de `verification/plancher_bas` datent d'avant et ne sont pas rejouées (dit dans la page).
- **Les exemples encore marqués « pas rejoué » le sont, le 24/12/2026**, avec les réglages par défaut de la 0.7.0
  (ponts thermiques, plancher entre niveaux conducteur, plancher bas au Ue de la 3CL) : volets roulants, capteur solaire
  à air, variantes du toit frais, 2 anciens calculs des systèmes, loi de Rijal et retours aux anciens calculs des
  comportements, 6 autres cas du comparatif, et les 2 bancs de `verification/toit_frais`.
- **Une lecture change** : isoler les murs par l'extérieur aggrave un peu l'été dans les 5 cas de bureaux du comparatif
  (de 5 à 17 %). Avec l'ancien plancher bas, l'écart y allait de -1 à +10 %.
- **Une erreur de texte corrigée** : `planchers_adiabatiques = true` avec l'ancien plancher bas rend 739 °C.h, pas 1204,
  dans l'exemple des comportements.
- **Le compte rendu ne dit plus « la mesure n'évite pas de CO2 » quand elle en évite** sans rien ajouter au bâtiment
  (fermer des volets déjà là, ouvrir la nuit) : il dit qu'il n'y a pas de retour à calculer (`rayflect.carbone.dire`).
- **Les bancs de vérification le sont aussi, le 24/12/2026** : `toiture_vegetalisee`, `ilot_de_chaleur` et
  `consommations_mesurees`, ce dernier sur les 60 bâtiments. Tel que Rayflect se lance, la médiane du rapport
  calculé / mesuré est 0,53 en Gironde et 0,90 en Loire-Atlantique ; 27 % et 30 % des bâtiments tiennent le critère,
  pour 50 % visés : le banc ne tient toujours pas (partie 11 de son LISEZMOI ; ses 7 bâtiments d'après 2012 sont
  rejoués le 29/12/2026 avec les ponts bornés). Les README citaient 0,44 et 20 %, le
  calcul sans ponts thermiques du 09/12/2026 ; sans ponts, ce chiffre serait aujourd'hui 0,45 et 20 %.
- **Reste d'avant le 19/12/2026**, et le dit : la ligne de La Rochelle du toit frais (PVGIS en maintenance).

## [0.7.0](../../releases/tag/v0.7.0), 23/12/2026

**Des chiffres changent dans 3 cas.** Une étude au plancher bas sur terre-plein sans `[sol]` ni
`[local_sous_le_plancher]` prend un nouveau plancher ; `[sol]` avec `loi = "constante"` rend l'ancien. Un logement relevé
par adresse ou par emprise sans part vitrée connue prend un nouveau vitrage supposé ; `--part-vitree` le remplace. Une
étude à store banne ou à lames de saison se calcule sans les reflets du soleil : c'est une correction, sans retour.

- **Changement de défaut, des chiffres changent : le plancher bas sur terre-plein.** Une étude sans `[sol]` ni
  `[local_sous_le_plancher]` ne pose plus le U de la dalle (Upb) contre un sol à 18 °C toute l'année : le plancher sur
  terre-plein prend le Ue de la 3CL [S : 3CL-DPE 2021, annexe 1, §3.2.2, tableau « Si le plancher donne sur
  terre-plein », p. 18 de la copie lue], selon Upb et 2S/P (S l'aire du plancher bas des pièces chauffées, P son périmètre donnant
  sur l'extérieur ou un local non chauffé), interpolé en ligne droite, avant ou depuis 2001 selon la période ; le sol
  derrière suit la loi `air_amorti`. `u_plancher`, quand il est donné, est un Upb et passe par le même tableau. Le
  compte rendu dit le Ue retenu, sa source et le moyen de revenir à l'ancien calcul
  (`rayflect.hypotheses.ue_terre_plein`, `rayflect.exterieur.poser_le_terre_plein`,
  `tests/test_plancher_terre_plein.py`).
  - **Pourquoi** : face au calcul de Kiva (EnergyPlus) sur 18 cas, Upb contre 18 °C sous-estimait le chauffage de 13 %
    et le froid de 24 %, les degrés-heures de 37 % ; ce défaut ramène les écarts à 7, 13 et 16 % [M :
    `verification/plancher_bas/LISEZMOI.md`, parties 6 et 11].
  - **Le bureau du guide** (`docs/INSTALLATION.md` §4, climatisé, ombres chaque jour) : Ue 0,31 W/m².K pour Upb 0,86,
    2S/P 9 ; froid à toute heure tel quel de 6 463 à 8 578 kWh (+33 %), en occupation seule de 4 205 à 5 285 kWh ;
    chauffage de 19 120 à 20 357 kWh (+6 %), 48,6 à 49,5 kW au jour de base. Les ponts thermiques y pèsent 14 % des
    pertes par l'enveloppe au lieu de 12 % : ils ne changent pas, le plancher au Ue perd moins.
  - **L'ancien calcul** : une table `[sol]` avec `loi = "constante"` (18 °C) rend le fichier d'EnergyPlus d'avant, à
    l'octet près (vérifié). Une étude qui donne `[sol]` ou `[local_sous_le_plancher]` ne change pas : son fichier sort
    identique (essai). Holzkirchen (`verification/maisons_jumelles`) ne bouge pas : son étude donne `[sol]`, et son
    script n'écrit pas par l'étude.
  - **Limites** : le vide sanitaire et le sous-sol non chauffé restent hors du défaut (`[local_sous_le_plancher]`) ; un
    plancher décrit sur vide sanitaire est lu comme un terre-plein. Le tableau se lit pour le plancher bas entier. Les
    ponts du pied de mur (kpb) restent posés dans le U des murs (`ponts_thermiques.poser`), pas sur le plancher : rien
    n'est compté 2 fois ; la 3CL ne dit pas si son Ue contient la rive.
  - **Rejoué le 19/12/2026** : `docs/INSTALLATION.md` §4 et sa version anglaise, `docs/NIVEAU_DE_DETAIL.md`, les README,
    les exemples `ponts_thermiques`, `couts_de_reference`, `systemes`, `photovoltaique` et `toit_frais` (tableau
    principal et « Ce qu'on en lit »), `comportements` (sauf la loi de Rijal), `comparer_les_dispositifs` (sauf les 6
    autres cas), `verification/plancher_bas` (variante `defaut`, mêmes chiffres que `ue_aa`) et
    `verification/poids_des_hypotheses.py` : les poids de `rayflect.hypotheses` changent (étanchéité de −19 à +41 %
    devient −18 à +38 % ; apports ×2, degrés-heures +102 % devient +124 % ; inertie légère +115 % devient +140 %), et
    avec eux la note de confiance d'un relevé par adresse (Mérignac sans le DPE : 78 devient 74). Sur
    `exemples/toit_frais`, le net en besoins du toit blanc passe de −164 à +371 kWh ; en euros et en CO2, l'année reste
    plus chère (−45 €, −638 kg).
  - **Pas rejoué** (marqué dans chaque fichier) : les autres sections de `exemples/toit_frais`, les retours air-air et
    l'ancienne PAC de `exemples/systemes`,
    `exemples/capteur_solaire_a_air`, `exemples/volets_roulants`, la loi de Rijal de `exemples/comportements`, les 6
    autres cas de `exemples/comparer_les_dispositifs`, `verification/consommations_mesurees` (30 bâtiments, plus de 30
    minutes), `verification/toit_frais`, `verification/ilot_de_chaleur`, `verification/toiture_vegetalisee`.
    `verification/vraisemblance.py` n'est pas touché : il lance EnergyPlus sans passer par l'étude.
    `resultats.schema.json` ne change pas.
- **Correction : les ponts thermiques d'un mur non isolé.** Le forfait de ponts thermiques (et un balcon) ôte au mur
  la résistance qu'il faut pour monter son U de ΔU, pris jusqu'ici dans sa seule couche la plus résistante ; une étude
  était refusée quand cette couche n'en avait pas assez, alors que le mur entier en avait. Mesuré le 18/12/2026 sur un
  mur creux non isolé des années 1930 (cas de Loughborough, `verification/etes_mesures`) : le ΔU de 0,69 W/m².K de la
  période `avant_1948` demande d'ôter 0,196 m².K/W, la lame d'air n'en a que 0,180, les 4 couches 0,476. Le reste se
  prend désormais dans les couches suivantes, par résistance décroissante. Aucun chiffre ne change pour une étude qui
  passait : sa construction sort identique ; seules des études refusées passent.
- **Changement de défaut, des chiffres changent : le vitrage supposé d'un logement relevé par adresse ou par emprise.**
  Un relevé (`rayflect releve --adresse`, `rayflect releve emprise.geojson`) sans part vitrée donnée ni lue dans un DPE,
  dont le type de logement se lit (maison ou logement collectif), ne pose plus 0,14 ou 0,19 de chaque façade libre :
  les baies valent 1/6 de la surface habitable [S : arrêté du 26 octobre 2010 (RT2012), article 20, un minimum du neuf
  pris par défaut], estimée à emprise × niveaux × un coefficient du type et du nombre de niveaux (ci-dessous),
  réparties sur les façades libres au prorata de leur aire, la part plafonnée à 1/3 [S : même article], et c'est dit.
  La part reste supposée et demandée (`--part-vitree`), le coefficient employé dit. Une part donnée, une part lue dans
  un DPE, le tertiaire et le type inconnu (0,2 de la façade [H]) ne changent pas. `PARTS_VITREES_PAR_TYPE` est retirée
  (`io/depuis_adresse.py`).
  - **Pourquoi** : la part de façade donnait à une maison mitoyenne moins de baies qu'isolée, à surface habitable égale.
    À 3 m par niveau : plain-pied isolée de 10 × 10 m, 16,8 m² de baies avant, 13,3 après ; R+1 isolée de 8 × 8 m, 26,9
    puis 11,7 ; R+1 de 6 × 10 m mitoyenne sur ses 2 longs côtés, 10,1 puis 11,0 ; maison de 3 niveaux de 6 × 8 m
    isolée, 12,0 après ; immeuble collectif de 12 × 40 m, 4 niveaux, isolé, 176 après.
  - **Le coefficient surface habitable / (emprise × niveaux)** (`HABITABLE_SUR_EMPRISE`) [S : médianes arrondies à
    0,05, tirage de la BDNB du 20/12/2026, `verification/part_vitree_bdnb.py` partie 4 : surface habitable du DPE /
    (`s_geom_groupe` × `nb_niveau`), groupes d'un seul polygone, un seul logement pour une maison] : maison à 1 niveau
    0,80 (109 maisons, quartiles 0,66 et 0,95), à 2 niveaux 0,55 (144 ; 0,47 et 0,69), à 3 et plus 0,50 (84 ; 0,41 et
    0,61) ; logement collectif de 1 à 4 niveaux 0,55 (73 immeubles ; 0,46 et 0,76), de 5 et plus 0,60 (31 ; 0,35 et
    0,71). Le critère posé avant le calcul (30 bâtiments par classe, sinon la classe voisine) est tenu. Il remplace un
    0,8 unique sans source, posé le même jour : avec lui, R+1 isolée de 8 × 8 m 17,1 m², mitoyenne de 6 × 10 m 16,0,
    3 niveaux de 6 × 8 m 19,2, immeuble de 12 × 40 m 256. Réserves : les niveaux du tirage sont ceux des fichiers
    fonciers (`nb_niveau` de la BDNB), Rayflect prend d'abord ceux de la BD TOPO, dont la définition n'est pas relue ;
    les 2 médianes du collectif (0,573 et 0,583) ne diffèrent que par l'arrondi.
  - **Ce que la mesure dit, et ne dit pas** [D : `verification/part_vitree_bdnb.py`, 400 DPE de la BDNB le 20/12/2026] :
    médianes de baies / surface habitable 0,158 (maisons), 0,153 (appartements), 0,164 (immeubles). Le critère posé
    avant le calcul (une dispersion par la surface habitable plus faible d'au moins 15 % que par la façade, sur les
    maisons) n'est pas tenu (−6 %) ; le changement a été décidé malgré cela, sur un recoupement par tiers fait après ce
    résultat et sur la règle du 1/6.
- **Correction, des chiffres existants changent : le store banne et les lames de saison.** Le calcul des reflets du soleil
  d'EnergyPlus les prend pour des obstacles pleins, même effacés. Une étude dont les seuls masques transparents sont une
  banne ou des lames de saison se calcule désormais sans les reflets, et le compte rendu le dit. Une étude qui a aussi
  des plantes les garde, et le dit : sans eux, le mur derrière une plante recevrait tout le soleil renvoyé par le sol.
  - Mesuré les 21 et 22/12/2026 (EnergyPlus 25.2, bureau de 200 m² à Bordeaux) : un store banne jamais déployé ôtait
    74 kWh de froid, il en ôte 0. Le prix : le froid évité par des lames en place passe de 1 480 à 1 422 kWh (−4 %).
  - Avec les voisins, une étude à store banne partait avec la méthode de la carte graphique, qu'EnergyPlus refuse pour un
    masque transparent : elle prend la méthode géométrique.
- **Correction : le mur Trombe avec un volet roulant ou un store vertical.** Quand la fenêtre de la façade portait un
  volet ou un store, la vitre du mur citait une construction absente du fichier, et EnergyPlus s'arrêtait. Elle s'écrit
  maintenant sous son propre nom, avec le verre nu de la fenêtre. Aucun chiffre ne change pour une étude qui passait.
- **Correction : 2 plantes différentes dans un même scénario.** Un arbre et une pergola, par exemple, écrivaient 2
  calendriers de feuillage du même nom, et EnergyPlus s'arrêtait. Le nom vient maintenant des valeurs du calendrier. Même
  correction pour 2 jeux de lames de saison aux dates différentes. Aucun chiffre ne change pour une étude qui passait.
- Documentation : `exemples/demonstration` rejoué, degrés-heures de la pièce la plus chaude tel quel, avec BSO, fenêtres
  jour et nuit : année type 779, 460 et 327 (avant : 566, 324 et 290) ; 2022 à Mérignac 1 914, 1 330 et 877 (1 440, 989 et
  808) ; 2022 en ville 2 220, 1 586 et 1 064 (1 681, 1 190 et 981). Même classement.

## [0.6.2](../../releases/tag/v0.6.2), 17/12/2026

**Des chiffres changent dans 2 cas.** Une étude sous une année réelle mesurée (`source_de_l_annee_reelle = "station"`)
prend désormais la température de la station la plus proche ; `temperature_a_la_station_la_plus_proche = false` rend les
anciens. Une étude avec une plante grimpante compte plus de chauffage qu'avant : c'est une correction, sans retour.
Les autres études rendent les mêmes chiffres.

- Documentation : `exemples/photovoltaique` rejoué le 17/12/2026. La production et la part consommée sur place ne changent
  pas ; degrés-heures à l'étage, tel quel 511 (avant : 780), sous la nappe 399 (544), sous les rangées serrées 311 (382).
  `exemples/demonstration` rejoué aussi : la figure sort identique.
- Nouvel exemple : `exemples/comparer_les_dispositifs`, 16 dispositifs et 10 combinaisons sur le bureau du guide, avec et
  sans climatisation, classés par l'inconfort, le chauffage et le prix maximal ; le classement rejoué sur 6 autres cas.
- Nouveau, en option : `[lieu] climat = "type_mesuree"` (rayflect.io.annee_type_mesuree), une année type de 12 mois
  réels mesurés par Météo-France de 2010 à 2024, choisis à la station complète la plus proche par la statistique de
  Finkelstein-Schafer (EN ISO 15927-4 d'après ses résumés, texte non lu), avec la température de la station proche
  quand elle a mesuré le mois, sinon la station complète plus l'écart moyen ; raccords lissés sur 8 h ; refusée sans
  station complète de 10 années entières. Sur 6 villes, écart absolu moyen à la moyenne des années mesurées
  (degrés-heures > 26 °C, nuits > 20 °C, DJU) de 16 % contre 42 % pour PVGIS ; encore 7 à 18 % de degrés-heures en
  moins dans 4 villes, 66 % de trop à Nantes. Bureau de `docs/INSTALLATION.md` à Bordeaux : de 26 à 35 % d'inconfort et
  de 27 à 32 % de froid en plus, 13 % de chauffage en moins que sous PVGIS. `temperature_a_la_station_la_plus_proche`
  vaut aussi pour elle. Aucun défaut ne change. Vérification : `verification/annee_type_mesuree.py`.
- **Correction, des chiffres existants changent : la plante grimpante (`grimpante`).** Derrière elle, le mur voyait
  le ciel comme si la vigne était en pleines feuilles toute l'année : EnergyPlus calcule une seule fois la part de
  ciel cachée par un masque, avec le feuillage d'été (mesuré le 17/12/2026 : facteur de vue du ciel de 0,05 à 0,09
  l'hiver comme l'été, 0,354 pour un mur nu). Le mur voit désormais, au lieu du ciel, le feuillage à la température
  de l'air et le ciel par ses trous, jour par jour (SurfaceProperty:SurroundingSurfaces) : 0,18 l'hiver par les
  branches nues, 0,01 l'été. Bureau de 2 niveaux à Bordeaux, l'étage : grimpante adulte, 263 → 273 °C.h, chauffage
  22 155 → 23 199 kWh (+1 596 → +2 640 face à « tel quel ») ; grimpante à 2 ans, 437 → 441 °C.h, 21 148 → 21 532 kWh.
- **Correction : les masques découpés autour des baies (grimpante, mur végétalisé).** La coupe d'un mur à travers ses
  baies rendait parfois un morceau qui repassait par un même point, non convexe et posé sur un autre ; EnergyPlus le
  refusait (« casting surfaces [...] non-convex »), selon l'ordre des sommets du mur (le logement de 3 niveaux au sud
  échouait, le même à l'ouest passait). `geometrie.convexes` découpe désormais la face percée elle-même en bandes :
  morceaux convexes, baies dégagées, sans trou ni recouvrement, même aire. Les autres masques (balcon, panneaux,
  tablette du mur Trombe, toits de voisins) sont des faces sans baie et ne passaient pas par cette coupe.
- La fraîcheur par évaporation des arbres, des pergolas et des grimpantes reste non comptée ; sa borne, calculée
  depuis des mesures lues, est écrite dans `vegetation` et dite au compte rendu. Feuilles : mesurées plus chaudes
  que l'air au soleil, l'évaporation d'une grimpante gagne au plus 8 °C.h sur 273 (bureau de Bordeaux, l'étage).
  Air : 1,1 K plus frais le jour sous un couvert dense (mesure lue) ferait 511 → 378 °C.h si tout le bâtiment y
  baignait ; c'est un effet de rue, hors du calcul du bâtiment, qui se joue par une météo de rue.
- Le soleil diffus d'hiver derrière une plante nue (grimpante, pergola, arbre caduc) reste caché comme en été par le
  calcul des ombres par défaut d'EnergyPlus : mesuré, le besoin de chauffage est surestimé de 2 à 4 % (bureau de
  Bordeaux : 940 kWh avec la grimpante adulte, 365 à 2 ans, 480 avec la pergola, 690 avec un tilleul), le confort
  d'été n'est pas touché. Non corrigé, écrit dans `vegetation` et dit au compte rendu : le calcul détaillé
  d'EnergyPlus rend le ciel entier en infrarouge à toutes les surfaces dès qu'un masque varie. Aucun chiffre ne change.

- Nouveau, en option : l'élément `ventilateur_de_plafond` (rayflect.ventilateur_de_plafond). Il ne refroidit pas
  l'air : sa chaleur entre dans le calcul, aux heures où il tourne (marche automatique sur la température opérative,
  dès 25 °C par défaut, jamais au-dessus de 35 °C d'air), et son électricité dans la dépense du scénario avec une
  table [energie]. Les degrés-heures « avec l'air en mouvement » (clé `air_en_mouvement`, pièce par pièce) relèvent
  le seuil d'inconfort de ses heures de marche selon la vitesse d'air au poste, 1,2 K dès 0,6 m/s, 1,8 dès 0,9, 2,2
  dès 1,2 (NF EN 16798-1, lue par sa transcription pythermalcomfort ; mêmes paliers dans ASHRAE 55). `dh`, les
  classements, la fourchette, les propositions et le prix maximal restent sur la température opérative. Le
  format de `resultats.json` gagne des clés facultatives (nouvelle empreinte, même version). Aucun chiffre ne change
  pour une étude sans ventilateur.
- Nouveau : 6 coûts de référence **à une seule valeur** (jamais des quartiles), relus le 16/12/2026 : un mur végétalisé
  (700 € HT/m², Plante & Cité, 2013, enquête de 2012 ; l'entretien lu, environ 60 € HT/m² par an, est dit et n'est pas
  ajouté), une toiture végétalisée extensive (60 €/m²) et un arbre planté (1 000 €), ADEME 2021, espace urbain public, et
  le toit clair en 3 gammes (20, 25 et 35 € HT/m², durées de vie de 5, 8 et 20 ans, CSTB 2024) : des prix de fournisseur
  repris par un rapport public, pas des prix de chantier. L'année des prix et les taxes que la source ne dit pas
  sont rendues « non dit par la source », jamais supposées. Casquette, brise-soleil orientable, store, volet roulant et
  serre restent refusés (recherche refaite le 16/12/2026) ; les prix américains, le ventilateur (fourniture sans pose),
  la pergola (espace public) et le mur Trombe ne sont pas repris. Aucun prix existant ne change.
- **Le format de `resultats.json` change** : `prix_de_reference[].annee_des_prix` peut être `null` (année non dite par la
  source) au lieu d'un entier ; même version de format, nouvelle empreinte du schéma (0f56cb1638b47942). Un lecteur qui
  suppose un entier doit accepter `null`.
- Vérification, sans option nouvelle : `verification/ilot_de_chaleur/ilot_dans_l_annee_type.py` mesure ce que vaudrait
  l'écart moyen centre moins aéroport (Météo-France, 2020 à 2024) ajouté à l'année type de PVGIS. Il n'est pas ajouté :
  l'année type, tirée d'ERA5, n'est ni l'aéroport ni la ville (plus chaude que l'aéroport la nuit dans 4 villes sur 6,
  plus fraîche l'après-midi dans 5), la correction compte 2 fois la nuit dans 3 villes sur 5 et rapproche l'année type
  du centre dans 11 cas sur 19 seulement (0 sur 4 à Marseille). Détail : `verification/ilot_de_chaleur/LISEZMOI.md`,
  partie 8. Aucun code ne change dans `src/`.
- Nouvel élément `toiture_vegetalisee` (`rayflect.toiture_vegetalisee`) : une toiture extensive à sédums, substrat de
  10 cm posé sur le toit existant (isolant gardé), par le modèle d'EnergyPlus Material:RoofVegetation (Sailor 2008).
  Réglages sourcés ou marqués [H]. L'eau est explicite : `eau = "seche"` (le défaut, borne basse : les fichiers météo de
  Rayflect ne portent pas la pluie, EnergyPlus n'en compte aucune), `"pluie"` avec `pluie_mm_par_mois` (les normales du
  lieu, en bruine), `"arrosee"` (avril à octobre, borne haute). Le compte rendu dit la charge saturée (120 kg/m² sans
  drainage) comme une alerte à faire vérifier, et ce qui n'est pas compté (fraîcheur du quartier, eau retenue). Refusée
  sur un toit de plus de 10°, avec `toit` ou `photovoltaique`, et 2 fois dans un scénario. Le bilan du toit frais
  (`toit_frais`) la lit face au même scénario sans elle. Sur le bureau de docs/INSTALLATION.md §4, le 16/12/2026 :
  froid 6 466 → 5 911 (sèche) à 5 486 kWh (arrosée), chauffage −1 644 à −2 383 kWh ; le toit clair vieilli fait
  4 607 kWh de froid et +1 843 de chauffage ([verification/toiture_vegetalisee](verification/toiture_vegetalisee/LISEZMOI.md)).
  Aucun chiffre ne change pour une étude existante.
- Nouvel élément `serre` : une serre ou une véranda non chauffée accolée à une façade d'un bâtiment décrit par ses
  chiffres (orientation, profondeur, niveaux couverts, vitrage simple ou double, toit vitré ou plein, sol lourd ou léger,
  fuites, ouverture au-dessus d'un seuil toute l'année ou les mois donnés, store d'été ou part opaque du toit,
  préchauffage de l'air en option). Le compte rendu dit les heures au-dessus de 40 °C d'une serre sans ouverture, et
  celles où la serre s'ouvre dehors pendant qu'elle préchauffe les pièces.
  C'est une zone d'EnergyPlus de plus, hors des m² chauffés ; les baies et le mur couverts donnent sur elle. Ses
  degrés-heures sortent à part, avec son bilan (soleil entré = vitrage + air + parois et sol + cédé au logement +
  écart, de 1 à 7 % sur les études essayées). Refusée : mur mitoyen, façade sans pièce, décrochement, mur Trombe,
  casquette, BSO ou autre élément sur la même façade, maquette IFC. Le cas 960 de l'ASHRAE 140 écrit par l'élément
  rend le calcul écrit à la main à 0,00 %. Aucun défaut ne change pour une étude existante.
- Documentation : `exemples/demonstration` ne demande plus rien à Open-Meteo, dont l'usage gratuit est réservé au non
  commercial. Elle joue l'année type, puis 2022 mesurée par Météo-France à l'aéroport de Mérignac, et une 2e étude,
  `etude_en_ville.toml`, prend la température à Bordeaux-Paulin. Rejouée le 16/12/2026 : 566 / 324 / 290 °C.h sous
  l'année type, sans changement ; 1 440 / 989 / 808 en 2022 (1 576 / 1 099 / 886 par Open-Meteo) ; 1 681 / 1 190 / 981
  en ville. Le classement des scénarios est le même. Le climat de 2040 à 2049 quitte la figure, la notice dit comment
  le jouer. Le README ne dit plus « bureaux réels à Bordeaux » : la maquette est celle d'un bâtiment
  d'Aix-la-Chapelle. Aucun code ne change dans `src/`.
- **Changement de défaut** : avec `source_de_l_annee_reelle = "station"`, la température de l'air vient par défaut de la
  station Météo-France la plus proche qui la mesure, souvent celle du centre-ville, le reste de la station complète.
  Une étude déjà écrite avec cette source change de résultats ; `[lieu] temperature_a_la_station_la_plus_proche = false`
  rend les anciens. À Bordeaux en 2022 : 17 % de froid en plus, 7 % de chauffage en moins. Une station de centre peut être
  dans un parc : à Strasbourg et à Marseille, elle donne 16 et 25 % de degrés-heures de moins que l'aéroport (2020 à
  2024). Le compte rendu dit la station et comment revenir. L'année type et Open-Meteo ne changent pas.
- Documentation : `exemples/comportements` rejoué le 16/12/2026, ponts thermiques comptés et plancher entre niveaux qui
  conduit. Étage, tel quel : 511 °C.h (avant : 780) ; nuits ouvertes toutes 321 (avant : 398) ; ne jamais ouvrir 1374
  (avant : 2611), soit 2,7 fois le tel quel et non plus plus de 3 fois ; oscillo-battants 797 (avant : 1436) ; sous
  l'été le plus chaud, tel quel 1507 (avant : 2178). Fourchette (« jamais » ; « toujours »), tel quel : 784 [1374 ; 511]
  (avant : 1204 [2197 ; 739]). Les nuits ouvertes ne devancent plus la casquette que de peu au point mesuré (473
  contre 493). La section de la loi de Rijal n'est pas rejouée : ses chiffres, datés du 10/12/2026, restent à part.
  `ponts_thermiques = false` et `planchers_adiabatiques = true` redonneraient ceux du 07/12 (non rejoué).

- Nouveau, en option : le prix maximal. `[energie] retour_vise_ans = 20` (plus de 0 et 100 au plus, aucun défaut)
  retourne la question du retour sans supposer aucun coût : pour chaque scénario autre que la référence, avec ou sans
  `[scenario.cout]`, jusqu'à quel prix il se rembourse en N ans. Prix maximal = gain net par an × N, retour simple,
  sans actualisation ni dérive [D], le gain net étant la dépense d'énergie évitée moins l'entretien en plus (compté
  nul s'il n'est pas donné, et c'est dit). Avec `taux_d_actualisation` et `derive_du_prix_de_l_energie`, s'y ajoute
  le prix maximal actualisé, l'investissement qui rend la valeur actuelle nette nulle sur N ans. Un gain net nul ou
  négatif ne donne aucun prix. Le compte rendu rappelle que ce prix ne compte que l'énergie, pas le confort : un
  dispositif d'été dans un bâtiment non climatisé n'évite presque aucune dépense. Avec la clé seulement,
  `[scenario.cout]` peut ne donner que `entretien_eur_an`. Sans la clé, rien ne change.
- **Le format de `resultats.json` gagne une clé facultative**, `prix_maximal` : même version de format, nouvelle
  empreinte du schéma (0f56cb1638b47942).
- Documentation : le guide d'installation (français et anglais) et `docs/NIVEAU_DE_DETAIL.md` sont rejoués le 16/12/2026
  avec le calcul de la 0.6.0. Froid à toute heure : 6 463, 4 567, 3 625 et 2 854 kWh (avant : 6 988, 5 185, 3 705 et
  2 913) ; chauffage tel quel : 19 120 kWh (avant : 19 461). Le classement des 4 scénarios ne change pas.
  `planchers_adiabatiques = true` redonne les anciens chiffres au kWh près : l'écart vient du plancher entre 2 niveaux.
  Aucun code ne change.
- Documentation : `exemples/systemes`, sur le même bâtiment, rejoué le 16/12/2026. Chauffage acheté tel quel 7 965 kWh
  (avant : 8 107), climatisation 1 140 kWh (avant : 1 223), puissance de PAC requise 90,38 kW (avant : 90,36) ; isoler
  les murs évite 675 € par an (avant : 648), retour simple 88,9 ans (avant : 92,6), toujours au-delà des 30 ans.
- Casquette : un repère pour choisir sa profondeur, sans jamais la corriger. La règle de l'ombre à midi au solstice
  d'été, plein sud, profondeur = (hauteur de la baie + écart au-dessus) / tan(90° - latitude + 23,44°) [D], donne
  0,55 m à Bordeaux pour une baie de 1,40 m. Une casquette posée sur une baie au sud (secteur S) qui la dépasse de
  plus de 25 % [H] le fait dire au compte rendu et à `resultats.json` (`changements`), une ligne par scénario ; la
  profondeur donnée est jouée telle quelle. La règle n'est pas un optimum : sur un bureau à Bordeaux, le bilan
  chauffage + froid d'EnergyPlus est presque plat de 0,40 à 1 m. `profondeur_m = "regle"` la calcule baie par baie
  (baies au sud, latitude du lieu au nord du tropique) et le compte rendu dit les profondeurs retenues ; un autre
  texte, une profondeur nulle ou négative sont refusés. Nouveau paramètre `au_dessus_m` (0 par défaut) : la casquette
  posée plus haut que la baie ; à 0, le fichier d'EnergyPlus est celui d'avant. Le défaut de 0,8 m ne change pas.
- Documentation : les 2 dernières sections de la notice de `exemples/toit_frais` sont rejouées le 13/12/2026 avec le
  calcul de la 0.6.0, et les 3 hypothèses de tête de notice avec elles. Sous des panneaux photovoltaïques, le toit
  blanc évite 142 et 145 °C.h à l'étage au lieu de 277 sur le toit nu (avant : 267 et 274 au lieu de 541) ; le bilan
  de la face extérieure du toit en hiver ne change pas. Face au rapport du CSTB, le froid évité par m² de toit passe
  de 9,06 à 7,07 kWh, et le bureau ancien du rapport rebâti dans Rayflect de 1,92 à 1,64 kWh/m² à Bordeaux (0,65 à
  0,54 sur la météo de La Rochelle), pour environ 1,6 dans le rapport. Avec `planchers_adiabatiques = true` et
  `ponts_thermiques = false`, les chiffres d'avant se retrouvent (9,05 kWh/m² au banc, le tableau des panneaux à
  l'unité près). Aucun code ne change.
- Vérification : les 2 contre-études du toit frais entrent dans le dépôt et se rejouent
  (`verification/toit_frais_cstb.py`, `verification/toit_frais_panneaux.py`, notice `verification/toit_frais/LISEZMOI.md`).
  Le bureau ancien du rapport du CSTB y est écrit valeur par valeur, source ou hypothèse dite ; aucune météo ni aucun
  résultat n'est dans le dépôt. Mesuré en les rangeant : le banc, les ombres gardées chaque jour, redonne l'exemple à
  1 kWh près (l'écart de 1 % sur le chauffage venait des ombres tous les 30 jours) ; avec l'ancien calcul,
  `convection_exterieure = "iso_6946"` redonne les 45 % écrits le 10/12/2026.

## [0.6.1](../../releases/tag/v0.6.1), 13/12/2026

Aucun chiffre d'étude ne change : le calcul est celui de la 0.6.0, seuls 2 exemples sont rejoués avec lui.

- Documentation : la figure de `exemples/demonstration` et la notice de `exemples/toit_frais` sont rejouées le
  13/12/2026 avec le calcul de la 0.6.0 (plancher entre 2 niveaux qui conduit, ponts thermiques comptés). La figure
  passe de 908 / 541 / 348 à 566 / 324 / 290 °C.h sous l'année type ; avec `planchers_adiabatiques = true` et
  `ponts_thermiques = false`, les 9 chiffres d'avant se retrouvent au degré-heure près. Le toit neuf de l'exemple
  évite 2 543 kWh de froid au lieu de 3 263, pour 2 707 kWh de chauffage en plus au lieu de 3 047 : le net passe de
  +216 à −164 kWh. Non rejoué : les sections « Sous des panneaux photovoltaïques » et « Face au rapport du CSTB » de
  la notice, qui le disent. Aucun code ne change. Le LISEZMOI des maisons jumelles dit que la stratification mesurée
  reste une variante.

## [0.6.0](../../releases/tag/v0.6.0), 13/12/2026

Les études de plusieurs niveaux chauffés changent (ticket 30, ci-dessous) ; `planchers_adiabatiques = true` rend
l'ancien calcul, fichier d'EnergyPlus identique.

- Changé (ticket 30) : le plancher entre 2 niveaux chauffés conduit la chaleur. C'était 2 demi-planchers
  adiabatiques, le plafond du bas pris pour le toit et le sol du haut pour le plancher bas, chacun avec ses 15 cm de
  béton derrière un isolant : la dalle comptée 2 fois en masse, aucun échange. C'est maintenant une paroi partagée
  par les 2 zones (comme déjà autour d'un niveau non chauffé), une dalle de béton armé de 20 cm (conductivité 2,0 W/m.K et chaleur massique 1 000 J/kg.K [S : règles Th-bât,
  fascicule Matériaux, bétons pleins] ; épaisseur [H], dans la classe « lourd » de 15 cm ou plus ; U 3,33 W/m².K avec
  Rsi 0,10 des 2 côtés), dite dans les hypothèses, ou un `plancher_intermediaire` donné par `[[parois.paroi]]` (ses
  couches du haut vers le bas, `niveau` celui du dessus). Le lien se fait aussi par zones (`zones = true`), sous des
  combles en pente et quand une maquette laisse l'épaisseur de la dalle entre 2 volumes (jusqu'à 0,5 m [H] : c'est
  le cas des IFC, dont les niveaux non chauffés n'étaient pas reliés non plus). Une paire de niveaux n'est reliée
  que si le modèle reste valide (Model.check_all de Honeybee) : en coupant les planchers l'un par l'autre, puis en
  retirant les éclats de la coupe et en laissant sans échange les faces aux contours différents, puis sans coupe,
  puis morceau par morceau (la partie commune calculée une fois en plan et posée des 2 côtés) ;
  sinon elle reste adiabatique, et l'aire non reliée est dite dans les hypothèses. Sur les 6 maquettes d'exemple,
  l'aire de plancher reliée : 100 % sur 5 (à 0,5 m² près sur Esplanades), 99,7 % sur TalTech (2 contours
  presque confondus laissent des éclats que Honeybee refuse) ; avant, un niveau non chauffé de TalTech rendait un modèle invalide (une face dégénérée), il
  est maintenant valide. Les longueurs des ponts thermiques ne bougent pas ; une étude par chiffres à niveau non
  chauffé garde un fichier d'EnergyPlus identique. Ce que ça change, météo de Denver, 1975-1988 : le chauffage de
  −0,2 à +0,9 % en logement (5 études, dont une maquette IFC), −0,6 à −2,1 % sur un bureau ; le froid d'un bâtiment
  climatisé de −4 à −10 % (le rez-de-chaussée, plus frais, prend la chaleur de l'étage) ; les heures au-dessus de 26
  °C passent du dernier niveau aux niveaux du dessous (pavé de 2 niveaux : 769 et 2 425 h, puis 1 985 et 2 233 h).
  Une consigne par niveau (`consigne_horaire`, 22 et 16 °C) fait passer la chaleur : le chauffage du rez-de-chaussée
  monte de 48 %, celui de l'étage baisse de 43 %. EnergyPlus fait passer 0,66 fois le U conventionnel × l'écart
  d'air (ses échanges de surface, pas la dalle). Sur les maisons jumelles, le plafond du rez-de-chaussée vaut celui
  du modèle du script, 43,4 W/K, avec les couches du classeur ; la dalle par défaut en ferait 351. Les chiffres d'effet
  ci-dessus sont ceux d'une dalle à U 3,11 ; à 3,33 le chauffage d'un logement de 2 niveaux bouge de moins de 0,1 %
  (+0,6 % au rez-de-chaussée, −0,3 % à l'étage).
- Corrigé : une fenêtre ouvrable tournée vers 359,95° ou plus écrivait un angle de 360,0 qu'EnergyPlus refuse ; le
  calcul de la maquette TalTech de Tallinn s'arrêtait. L'angle est arrondi puis ramené sous 360.
- Nouveau (ticket 26) : l'air qui passe d'un niveau à l'autre. Une liste `[[air_entre_niveaux]]` (`niveaux` : 2
  rangs voisins, le bas d'abord ; `debit_m3_h`, le même débit dans les 2 sens à toute heure ; ou une trémie,
  `largeur_m` et `longueur_m` ou `aire_m2`, et `profondeur_m` qui se dit sans être reprise). Le débit d'une trémie
  suit l'écart de température quand le bas est plus chaud : l'échange par flottabilité de Cooper (NISTIR 89-4052,
  1989, d'après Epstein 1988), au diamètre hydraulique comme le composant HorizontalOpening d'EnergyPlus, rendu par
  des ZoneCrossMixing par paliers d'écart (à 11 % de la corrélation). Une zone par niveau ; le plancher entre 2
  niveaux chauffés conduit en plus la chaleur depuis le ticket 30. Sur les maisons jumelles de Holzkirchen, la
  trappe ouverte (1,39 × 0,57 m) laisse passer 8 m³/h pour l'écart mesuré de 0,155 K : la répartition du chauffage
  entre les niveaux ne bouge pas. Sans cette clé, rien ne change (fichier d'EnergyPlus identique).
- Nouveau (ticket 20) : un toit en pente, des combles chauffés et des châssis de toit, pour un bâtiment décrit par ses
  chiffres. Dans `[batiment]`, `hauteurs_d_etage_m` (une hauteur par niveau, à la place de `hauteur_d_etage_m`) et
  une table `[batiment.toit]` (`pente_deg` de 0 à moins de 60, `faitage` le long de la « longueur » ou de la
  « largeur », `hauteur_d_egout_m`) : le dernier niveau devient des combles sous 2 pans, un seul volume (pignons en
  pentagone, ou en triangle sans mur d'égout), à son volume exact ; `debord_m` est refusé (pas encore posé). Une
  pente nulle redonne le pavé à toit plat. Des `[[batiment.baie]]` avec `paroi = "toit"` : un châssis dans le pan
  qui regarde vers son orientation, placé le long de l'égout et dans la pente, avec son vitrage propre. Les combles
  n'ont que leurs baies données, contrôlées sous les rampants. Un châssis de toit ne se vise que par son nom : bso,
  lames pilotées, fermeture et store en toile s'y posent ; casquette, joues et lames fixes sont refusées. Les
  panneaux en toiture prennent `orientations` (les pans couverts ; tous sans elle). Les ponts thermiques : sous un
  toit en pente, `plancher_haut` mesure l'égout et les rives des pignons, et une règle `rives_du_toit` isole les
  rives. La maison des maisons jumelles de Holzkirchen se décrit ainsi, à la géométrie du modèle du script près
  (essai `tests/test_toit_en_pente.py`). Sans ces clés, rien ne change (fichier d'EnergyPlus identique).
- Nouveau (ticket 25) : des baies données une par une, et des protections par niveau et par baie. Dans `[batiment]`,
  des `[[batiment.baie]]` (`nom`, `orientation`, `niveau`, `largeur_m` et `hauteur_m` ou `aire_m2`, `allege_m`,
  `position_m` le long de la façade vue du dehors, `nombre`, et au besoin `u_vitrage` et `g_vitrage` propres, rapportés
  à la baie entière ; `paroi` vaut « mur » ; les baies de toit : ticket 20, plus haut). Une orientation
  qui a des baies données n'a qu'elles ; `vitrage_m2` garde les autres. Une baie qui sort de son mur ou en chevauche
  une autre est refusée. Les protections devant la baie (casquette, joues, lames, bso) et les fermetures et stores en
  toile prennent `niveaux` (les rangs) et `baies` (des noms) ; une fermeture prend `en_permanence`. Les ponts
  thermiques par règle, la lumière du jour, l'ouverture des fenêtres et le carbone lisent les baies posées. Refusés
  avec un message : une variante `facade` sur une orientation aux baies données, un vitrage commun changé par un
  scénario quand une baie a le sien (écarté aussi des propositions), un nom de baie inconnu, des BSO manœuvrés par
  les occupants posés par niveau. Sans ces clés, rien ne change (fichier d'EnergyPlus identique).
- Nouveau (ticket 21) : des parois décrites couche par couche. Dans `[parois]`, des `[[parois.paroi]]` (`quoi` : mur,
  toit ou plancher ; `couches`, de l'intérieur vers le dehors : `nom`, `epaisseur_m`, `conductivite_w_m_k`,
  `masse_volumique_kg_m3`, `chaleur_massique_j_kg_k`, ou `resistance_m2k_w` seule pour une lame d'air ; ou `u` à la
  place des couches). Une paroi vaut pour toutes les faces de son type, ou pour une orientation (murs) et un niveau :
  la plus précise l'emporte, 2 aussi précises sur une face sont refusées. Le U recalculé est dit dans les hypothèses
  avec les résistances superficielles retenues (NF EN ISO 6946 : Rsi 0,13, 0,10 ou 0,17 selon le flux, Rse 0,04, ou
  données) et l'écart au `u_source`. `absorption_exterieure` et `absorption_interieure` par paroi, et
  `[parois] absorption_interieure` pour la face intérieure de toutes les parois opaques. Les ponts thermiques vont
  dans la couche la plus isolante, comme avant ; un scénario ou une mesure proposée qui changerait la paroi commune
  (isolant, U, inertie) sans toucher les parois données est refusé, ou écarté des propositions ; l'isolant ajouté se
  compte face par face pour le carbone. Sans ces clés, rien ne change (fichier d'EnergyPlus identique).
- Nouveau (ticket 22) : les ponts thermiques donnés liaison par liaison, d'après une étude de ponts. Dans
  `[ponts_thermiques]`, `dimensions` (interieures ou exterieures, à dire : les ψ en dépendent, rappelé dans les
  hypothèses avec ce qu'il implique sur le modèle de Rayflect, qui est entre les 2), des `[[ponts_thermiques.liaison]]`
  (`nom`, `psi_w_m_k`, négatif possible, `longueur_m` ou `regle` : planchers bas, intermédiaire et haut de la 3CL,
  menuiserie, tour des baies ou ses tableaux, linteaux et appuis, tour des portes, angles sortants ou rentrants ;
  `niveau`, `orientations` ; `vers` : dehors, sol ou local sous le plancher) et des `[[ponts_thermiques.ponctuel]]`
  (`nom`, `chi_w_k`, `nombre`, `vers`). La liste remplace les forfaits de la 3CL. Chaque destination va dans le U de
  ses parois (murs extérieurs, planchers sur le sol, planchers sur le local), et sa somme est dite en W/K. Une somme
  négative est bornée : elle ne retire pas plus de la moitié du U d'une paroi [H], au-delà l'étude est refusée. Les
  ponts des maisons jumelles de Holzkirchen, donnés ainsi, rendent le total par destination de leur contrôle
  statique ; une liste qui recopie les forfaits rend le même chauffage. Sans liste, rien ne change.
- Nouveau (ticket 24) : des séries horaires mesurées lues dans un fichier. Un élément `consigne_horaire` (`fichier`,
  `colonne`, `niveau` facultatif) donne la consigne de chauffage heure par heure, à la place de celle de l'usage et
  de ses réduits : une température relevée se rejoue pour prédire le besoin. `[lieu] albedo_du_sol_horaire` (un
  fichier, ou `"meteo"` : la colonne d'albédo de la météo) donne l'albédo du sol heure par heure aux parois
  extérieures (SurfaceProperty:GroundSurfaces, par inclinaison) ; la lumière du jour et le photovoltaïque gardent
  `albedo_du_sol`. EnergyPlus 25.2 ne lit pas la colonne d'albédo de la météo (mesuré). La puissance de chauffage
  injectée se donne déjà par `apport_horaire` (`niveau`, `part_radiative`) : pas de clé de plus. Une seule convention
  pour toutes ces séries, écrite dans `rayflect.apports` : une ligne d'en-tête, 8 760 lignes, heure normale, la ligne
  k pour l'heure qui finit à k h ; l'horodatage du fichier n'est pas lu. Sur une étude de Denver, une consigne de
  19 °C ou un réduit de nuit écrits en série et un albédo de 0,5 en série rendent le chauffage de leur équivalent
  natif au kWh près. Un modèle construit à la main appelle `rayflect.exterieur.texte_de_l_albedo_horaire`.
- Nouveau (ticket 23) : `[local_sous_le_plancher]`, un local à température donnée sous le plancher bas (cave, vide
  sanitaire, parking) à la place du sol : `temperature_c` (constante), `temperatures_c` (12 mois) ou `fichier` et
  `colonne` (8 760 heures, heure normale), `nom`, et `resistance_superficielle_m2k_w` (0,04 par défaut [D]). Le
  plancher échange avec l'air du local (SurfaceProperty:OtherSideCoefficients) ; ses ponts de pied de mur passent en
  « plancher bas / mur ». Refusé avec `[sol]`. Sans la table, le fichier d'EnergyPlus et les chiffres ne changent pas.
  Un modèle construit à la main appelle `rayflect.exterieur.texte_du_local`. Le coefficient b conventionnel (3CL,
  Th-bât) n'est pas proposé : sa table n'est pas dans le dépôt.
- Nouveau : des coûts de référence, seulement à la demande de l'étude (`[scenario.cout] prix_de_reference`,
  `rayflect.couts_de_reference`) : 14 prix publiés par l'ADEME (isolation, fenêtres, ventilation, pompes à chaleur,
  photovoltaïque ; prix de 2018 ou de 2022, non actualisés), cités avec leur page ; le retour sort alors en
  fourchette. Les protections solaires, le toit frais, la végétation et le triple vitrage n'en ont pas, faute de
  source publique : leur coût se demande. `exemples/couts_de_reference`.
- Nouveau (ticket 15) : une année réelle mesurée, sans restriction d'usage commercial
  (`[lieu] source_de_l_annee_reelle = "station"`) : la station Météo-France la plus proche (Licence Ouverte 2.0)
  pour la température, l'humidité, le vent et le rayonnement global, NASA POWER pour le partage direct et diffus et le
  ciel. Open-Meteo reste le défaut. Refus dits en clair : pas de station à moins de 25 km, pas de rayonnement mesuré.
  L'été le plus chaud et le climat des années 2040 restent sur Open-Meteo. `verification/annee_mesuree.py`.
- Nouveau : un fichier météo écrit depuis les mesures d'une station de site (`rayflect.io.meteo_mesuree.ecrire`,
  ticket 27) : température, humidité, pression, vent, global et diffus horizontaux, infrarouge du ciel, neige et
  albédo s'ils existent, horodatage en début ou en fin d'heure ; un fichier EPW entier, complété hors des dates
  mesurées par l'année réelle d'ERA5 (ou, sans réseau, par la même heure du premier ou du dernier jour mesuré), et le
  calage de l'heure contrôlé par le midi solaire. Une étude le cite par `[lieu] meteo`. Les maisons jumelles de
  Holzkirchen (`verification/maisons_jumelles*.py`) y passent : même fichier météo ligne pour ligne, hors de son
  commentaire d'en-tête ; les chiffres du cas ont changé depuis pour d'autres raisons, dites dans son LISEZMOI.
- **Le format de `resultats.json` gagne 2 clés facultatives** par scénario de `rentabilite`, `fourchette` et
  `prix_de_reference` : même version de format, nouvelle empreinte du schéma (3caecdbc1213d351).
- Nouveau, en option : `[lieu] temperature_a_la_station_la_plus_proche = true`, avec `source_de_l_annee_reelle =
  "station"` seulement : la température de l'air vient de la station Météo-France la plus proche qui la mesure (souvent
  celle du centre-ville, sans rayonnement), le reste de la station complète ; rosée gardée, humidité recalculée. Sans
  la clé, rien ne change. Bordeaux 2022, `exemples/volets_roulants` : +23 % d'inconfort d'été, +17 % de froid, -7 % de
  chauffage (`verification/ilot_de_chaleur/LISEZMOI.md`).
- Vérifié : la chaleur d'été d'Open-Meteo contre les stations (8 villes, 2020 à 2024) et l'îlot de chaleur entre
  stations de centre et de périphérie (6 villes) ; le README dit maintenant que les années réelles par défaut
  sous-estiment la chaleur d'été (`verification/chaleur_d_ete_des_sources`, `verification/ilot_de_chaleur`). Degrés-heures
  au-dessus de 26 °C d'Open-Meteo rapportés à la station, 2020 à 2024 : de 0,56 (Strasbourg) à 0,98 (Toulouse) ; le
  manque est dans les après-midi et vient de la température d'ERA5-Land.

## [0.5.0](../../releases/tag/v0.5.0), 11/12/2026

Aucun chiffre d'étude ne change dans cette version.

- Nouveau (ticket 12) : `rayflect mcp <dossier>`, un serveur MCP par stdio sur un seul dossier de travail (relevé,
  écrire une étude, la jouer, son état ou ses résultats), paquet facultatif `rayflect[mcp]` ; INSTALLATION.md, point 9.
- Vérifié (ticket 7, suite) : le banc au compteur rejoué entier sur la Loire-Atlantique, mêmes règles
  (`verification/consommations_mesurees/banc_44.json`, partie 10 du LISEZMOI). Logements de 1975 et après : 0,46
  contre 0,08 en Gironde ; l'écart des récents est en partie propre à la Gironde, en partie commun aux 2 départements.

## [0.4.0](../../releases/tag/v0.4.0), 10/12/2026

**Un chiffre change : les ponts thermiques sont comptés par défaut.** Les ponts thermiques de liaison de la 3CL-DPE
2021 (plancher bas, intermédiaire et haut, refend, menuiserie), jusqu'ici à la demande, entrent dans toute étude ; les
ψ sont ceux des logements, empruntés hors logement [H]. Sur l'étude du guide d'installation : 166 W/K, 12 % des
pertes par l'enveloppe ; chauffage 16 338 → 19 461 kWh tel quel (+19 %), puissance au jour de base 44,7 → 48,6 kW
(+9 %), froid de −1 à +5 %. L'ancien calcul se retrouve par `ponts_thermiques = false`. Les chiffres de
`exemples/toit_frais` et le tableau principal de `exemples/volets_roulants` restent ceux d'avant, et leur LISEZMOI le dit.

**Le format de `resultats.json` gagne 2 clés facultatives**, `confiance_du_releve` et
`puissance_requise_par_convention_kw` : même version de format, nouvelle empreinte du schéma (465126c8c03819fd).

**Un chiffre change : la lumière du jour derrière les volets et les stores verticaux** (ticket 5). EnergyPlus calculait
la lumière d'une baie à 2 états avec l'état du moment de son calcul, souvent une nuit volets fermés ; elle se calcule
désormais baie ouverte, puis se corrige heure par heure de ce que la fermeture arrête. Sur exemples/volets_roulants,
part des heures d'occupation à 300 lux : fermés la nuit 0 → 36 % (volets ouverts : 36 %), fermés aussi à la chaleur
0 → 31 %. Le détour met les baies à l'état ouvert pendant l'heure où EnergyPlus recalcule ses ombres : chauffage +4 et
+5 kWh sur 19 659 et 19 663 (0,02 %), soleil entré inchangé ; avec `ombres_tous_les_n_jours = 1`, de l'ordre de 0,2 %.
La transmission lumineuse d'un tablier ou d'une toile reste prise égale à sa transmission solaire.

**Un chiffre change : les écoles.** Une étude d'enseignement ferme pendant les vacances scolaires de sa zone (A, B ou
C, déduite du département ou donnée par `[lieu] zone_scolaire`), chauffée à 7 °C et climatisée à 30 °C comme le veut
la RE2020, et non plus seulement du 7 juillet au 31 août. L'ancien calcul se retrouve par
`[lieu] vacances_scolaires = false`. Les autres usages ne changent pas.

**Un chiffre change : le carbone des isolants.** Un isolant se compte par m² de paroi et par m².K/W de résistance
ajoutée, comme le déclarent les FDES et les données environnementales par défaut du ministère (base INIES), et non
plus par kg. La laine minérale prend la donnée par défaut n° 29165 (laine de verre, 1,63 kg CO2e par m² et par m².K/W),
la fibre de bois la n° 47649 (3,66, hors carbone stocké) ; le polystyrène reste pris par kg. Pour 10 cm sur 200 m² de
murs : 810 → 815 kg CO2e en laine minérale, 1 188 → 1 830 en fibre de bois. Une donnée par défaut est majorée : la
fiche collective de laine de verre donne 15 % de moins, la fiche d'un fabricant de fibre de bois 37 % de moins ; une
FDES se donne dans `[carbone] facteurs_m2_r`.

**Un chiffre change : la puissance de PAC air-eau requise** (ticket 10). La puissance d'une PAC air-eau selon le dehors
et le départ d'eau suit une régression sur des mesures de certification (hplib, modèle générique à vitesse fixe, base
sous licence CC BY 4.0), rapportée à 7 °C dehors et 35 °C de départ, à chaque heure comme au jour de base, et non plus
la courbe d'une PAC air-air d'EnergyPlus, empruntée, la même quel que soit le départ. Par -5 °C dehors et 45 °C de
départ, la machine garde 0,63 de sa puissance au lieu de 0,65 : sur l'exemple des systèmes, la puissance requise du
bâtiment tel quel passe de 87,24 à 90,36 kW, l'écart des murs isolés de -13,97 à -14,47 kW. Le compte rendu donne à
côté la puissance requise par la convention réglementaire, faute d'essai : la matrice par défaut de la méthode Th-BCE
2020 (§8.23.3.3.1, les mêmes coefficients que la Th-BCE 2012), pénalisante par construction, un majorant (138,77 kW),
nouvelle clé facultative `puissance_requise_par_convention_kw` de `resultats.json` (même version, nouvelle empreinte).
Le chauffage acheté de l'exemple ne change pas (aucun appoint). La régression n'est lue que de 35 à 55 °C de départ et
de -15 à 20 °C dehors : au-dessus de 55 °C (des radiateurs anciens) ou sous -15 °C dehors, où sa valeur au bord serait
optimiste, la convention la remplace, plafonnée par cette valeur (par -5 °C : 0,53 à 55 °C, 0,19 à 65 °C), à chaque
heure comme au jour de base ; sous 35 °C de départ, la valeur du bord, prudente, reste. `[energie.installation]
puissance_par_la_convention = true` prend la convention pour le calcul partout ; l'ancien calcul se retrouve par
`puissance_par_la_courbe_air_air = true`.

- Ajouté : 3 usages de la RE2020, `hebergement` (hôtel, partie nuit), `commerce` (du lundi au samedi) et
  `industrie_3x8` (occupée jour et nuit, sans apport de procédé), avec leurs valeurs et leurs pages ; le calendrier
  scolaire des zones B et C, et la zone de chaque département de métropole ; `[usage_regle] chauffage_vacances_c`.
- Limites : l'émetteur type des 3 nouveaux usages est posé par analogie [H] ; la Corse et l'outre-mer n'ont pas
  leur calendrier scolaire ; l'école reste fermée en juillet et août, où la RE2020 la tient occupée à 50 %.
- Ajouté : partir d'une emprise GeoJSON (`rayflect releve emprise.geojson`, ticket 18) : un polygone en WGS 84 et ses
  attributs (noms de la BD TOPO, d'OpenStreetMap ou de la BDNB) deviennent le même bâtiment commun que par adresse,
  par le même chemin et sans réseau. Les valeurs lues ont la provenance « autre_source » et comptent comme données
  dans la note de confiance ; ce qui manque est à demander. Un fichier de plusieurs bâtiments se refuse tant que
  `--batiment` n'en désigne pas un, dont les autres disent les murs mitoyens. Le relevé par adresse dit maintenant
  les cours intérieures d'un contour, qu'il couvrait sans le dire.
- Ajouté : une note de confiance sur 100 en tête du compte rendu de `rayflect releve --adresse`, écrite dans
  `resultats.json` (`confiance_du_releve`, nouvelle empreinte du format, même version) par l'étude qui joue ce
  bâtiment : chaque valeur clé y compte selon son poids sur le chauffage ou la surchauffe (le plus grand
  des 2), mesuré par
  `verification/poids_des_hypotheses.py`, qui fait maintenant varier aussi l'emprise, la hauteur d'étage, les
  niveaux, la part vitrée, un mur mitoyen et la position (`hypotheses.POIDS_DE_LA_GEOMETRIE`) ; une valeur que 2
  sources contredisent ne compte pas.
- Ajouté : l'année de construction d'un relevé par adresse est recoupée par le DPE représentatif des logements de la
  BDNB ; un désaccord de période est à demander. À l'hôtel de ville de Mérignac : 2017 contre 1948-1974.
- Vérifié (ticket 7) : 3 pistes côté compteur pour les logements récents du banc au compteur
  (`verification/consommations_mesurees_compteur.py`, plan écrit avant, partie 9 du LISEZMOI), sans rien changer à
  Rayflect. L'eau chaude collective de la 3CL-DPE 2021 explique 16 à 25 % de l'écart des récents (0,59 à 0,67 toutes
  causes ensemble), mais pas ce qui leur est propre ; le rattachement du compteur ne départage rien ; l'année 2020
  n'a pas pu être jouée (téléchargement refusé sur le poste, script prêt).
- Ajouté : la part vitrée d'un relevé par adresse est lue dans le DPE représentatif du groupe de la BDNB quand il la
  porte (ticket 9) : recalculée sur 32 DPE, elle vaut baies / (murs opaques + baies + portes), le dénominateur de
  Rayflect ; elle compte comme lue dans la note de confiance et reste à confirmer (la part d'un logement ou de
  l'immeuble du groupe). Une valeur absente, nulle ou hors de 0,05 à 0,60 n'est pas reprise, et c'est dit. Sans elle,
  la part supposée suit le type de logement : 0,14 pour une maison, 0,19 pour un logement collectif (médianes d'un
  tirage de 80 DPE chacun, `verification/part_vitree_bdnb.py`), 0,2 sinon. À l'hôtel de ville de Mérignac, 0,185 au
  lieu de 0,2 : la note de confiance passe de 49 à 53 (de 74 à 78 sans le DPE, par le même champ du groupe).
- Ajouté : une mesure en bureaux, en option (ticket 11). Au catalogue des comportements, `rijal_2008` : la loi de
  Rijal et al. 2008, mesurée dans des bureaux non climatisés du Royaume-Uni en toutes saisons, la part des fenêtres
  ouvertes selon la température opérative de la pièce et celle du dehors (forme `loi_t_interieure_exterieure`),
  jouée par un programme EMS d'EnergyPlus à chaque pas de temps, sans tirage au hasard ; la clé `loi_en_occupation`
  d'un élément `ouvrants` ; en tête d'étude, `fourchette_bureaux_loi_de_rijal = true`, qui la fait jouer au point
  « mesuré » de la fourchette d'un bureau non climatisé, aux heures d'occupation, à la place des 60 % des jours
  ouverts (refusée sans fourchette, hors bureau ou sous climatisation). Le compte rendu dit la part qu'elle a
  ouverte, par saison. Sans l'option, aucun chiffre ne change. Résultat de l'option sur
  `exemples/comportements/fourchette.toml` (bureaux du guide, Bordeaux), bâtiment tel quel : chauffage
  20 837 → 31 449 kWh, degrés-heures de l'étage 1204 → 733 °C.h ; la loi ouvre 14 % de l'aire ouvrable l'hiver,
  47 % en mi-saison, 80 % l'été (mesuré le 10/12/2026).
- Limites de l'option : une fenêtre « ouverte » l'est sur toute son aire ouvrable [H], quand la source relève un
  état et pas un angle : le chauffage en sort en borne haute, hors de l'étendue [jamais ; toujours] ; la bande morte
  de l'algorithme complet de la source n'est pas jouée ; la pluie, le bruit et la sécurité ne sont pas comptés.

## [0.3.1](../../releases/tag/v0.3.1), 10/12/2026

Aucun calcul ne change : les chiffres sont ceux de la 0.3.0. Le README est resserré, son détail passe dans
`docs/CONTENU.md` et `docs/DONNEES.md` ; s'ajoutent ce journal des versions, un modèle de demande de fusion et
`SECURITY.md`. La feuille de route renvoie aux tickets et aux jalons.

## [0.3.0](../../releases/tag/v0.3.0), 10/12/2026

**Un chiffre change : le froid des études climatisées.** Dans une étude climatisée, un ouvrant ne laisse plus entrer
d'air plus chaud que la consigne de froid de sa pièce ; les études non climatisées ne changent pas. Sur l'étude du
guide d'installation, le froid à toute heure passe de 7 335 à 6 886 kWh tel quel, et de 5 338 à 3 540 kWh avec la
nuit ouverte, dont la pointe passe de 71,4 à 24,2 kW. L'ancienne règle se retrouve par
`fenetres_ouvertes_sous_climatisation = true`.

- Ajouté : partir d'une adresse (`rayflect releve --adresse`, 4 services publics sans clé) ; des systèmes réels
  (pompe à chaleur au COP de chaque heure, chaudières, effet Joule, réseaux, poêles, climatiseur à l'EER de chaque
  heure) ; un retour sur investissement sur les coûts que l'étude donne, sans coût supposé ; les occupants en
  fourchette (`--fourchette`) ; un catalogue de comportements mesurés ; les fermetures que le bâtiment a déjà ;
  les ponts thermiques de la 3CL-DPE 2021, à la demande ; le photovoltaïque heure par heure ; le toit frais, le
  capteur solaire à air en façade, la climatisation aux heures d'occupation, la récupération réglable de la double flux.
- Calculé contre mesuré : `verification/consommations_mesurees/` confronte Rayflect au gaz relevé de 30 bâtiments de
  Gironde. Médiane du rapport calculé / mesuré 0,44 ; 20 % des bâtiments dans le critère, qui n'est donc pas tenu.
  Lire les chiffres absolus comme un ordre de grandeur, et comparer les scénarios entre eux.
- Corrigé : une clé booléenne écrite entre guillemets était prise pour vraie ; une étude dans un dossier au nom
  accentué échouait avec des BSO manuels ou des sondes ; les façades rentrantes d'un bâtiment commun en L ou en U
  étaient retournées ; le cache s'écrit d'un coup ; 6 modules sans appelant sont retirés.
- Limites : la lumière du jour est fausse dans un scénario à fermetures (dit dans le compte rendu) ; les rendements
  par défaut de la 3CL sont écrits pour le logement ; la part vitrée d'un bâtiment relevé par adresse est une
  hypothèse.

## [0.2.0](../../releases/tag/v0.2.0), 01/12/2026

**Les chiffres calculés sous l'année type changent.** La météo par défaut est l'année type de PVGIS 5.3 (SARAH3, 2005
à 2023), et non plus de la 5.2 (SARAH2, 2005 à 2020) : une année type est un tirage de 12 mois, changer de version
change le tirage. Sur l'étude du guide d'installation, le chauffage tel quel passe de 20 942 à 17 436 kWh et les
degrés-heures du dernier niveau de 941 à 780 °C.h ; le classement des scénarios ne change pas. La figure du README est
refaite.

- L'année type est lue en temps universel et écrite en heure normale du lieu : le décalage d'horloge n'est plus
  deviné.
- Un réglage de l'albédo du sol dans `[lieu]` (0,2 par défaut), que le compte rendu dit.
- Les poids des hypothèses lourdes, affichés dans les comptes rendus, sont remesurés.

## [0.1.0](../../releases/tag/v0.1.0), 01/12/2026

Première version publiée. Rayflect compare des choix de conception sobres sur un bâtiment, heure par heure, et confie
le calcul à EnergyPlus par Honeybee et Ladybug.

- Comparer des scénarios : protections solaires, arbres, pergolas, grimpantes et murs végétalisés, fenêtres qu'on
  ouvre, ventilation de nuit, parois, mur Trombe, sondes géothermiques.
- Lire le bâtiment depuis une maquette IFC, des plans DXF, quelques chiffres, ou le format JSON « bâtiment commun ».
- Rendre les degrés-heures d'inconfort à la façon de la RE2020, les besoins de chauffage et de froid, le bilan de
  chaleur, la lumière du jour et l'éblouissement, le carbone des matériaux ajoutés, une plantation âge par âge, les
  températures heure par heure.
- Jouer la même étude sous plusieurs climats ; partir du besoin avec `rayflect proposer` ; 5 usages tirés des
  scénarios conventionnels de la RE2020.
- Vérifié contre 8 cas de la norme ANSI/ASHRAE 140, la ventilation de nuit, la serre accolée, 16 cas de dalle sur
  terre-plein, un mur Trombe mesuré à Los Alamos et un banc de mur végétalisé à Würzburg.
- Pas encore : une interface, les murs-rideaux et la forme des toits dans les maquettes, la lumière point par point.
