# Calculé contre mesuré : les étés des maisons d'essai de Loughborough

Le cas de Holzkirchen (`verification/maisons_jumelles/`) confronte Rayflect à une maison isolée par l'extérieur,
étanche, mesurée surtout en hiver ; son été (20 jours d'évolution libre en 2019) a laissé une question ouverte : un
écart moyen qui tient (0,9 K) suffit à multiplier par 8 les heures chaudes. Ce cas cherche l'été d'un bâti ancien
anglais, non isolé et peu étanche, mesuré 5 mois sans chauffage, pour juger ce que Rayflect dit de la surchauffe.

Ce plan est écrit le 18/12/2026 AVANT tout calcul de ces maisons par Rayflect (ni EnergyPlus, ni étude). Les
parties 1 à 6 se figent au premier calcul (décisions et précisions du 18/12/2026 comprises, écrites avant lui) ; la
partie 7 donne les contrôles sur les données seules, puis le calcul, le verdict et les variantes. Un critère qui changerait se daterait à côté, avec sa raison. Ce qui a été lu dans les mesures intérieures
pour écrire ce plan : les noms des colonnes, les 1res et dernières lignes des fichiers et les dates de début des
sondes. Les températures des niveaux (moyennes, maxima, heures chaudes) n'ont été imprimées qu'après l'écriture des
critères de la partie 6, par le contrôle 3b.

## 1. Les sources, et leur droit

| Donnée | Source | Licence |
|---|---|---|
| Été 2021 : températures de l'air et des globes par pièce, températures de surface, apports de la maison East, météo horaire de l'année 2021, guide | B.M. Roberts, D. Allinson, B. Abel et K.J. Lomas, « Measured indoor temperature, weather, infiltration, and ventilation in synthetically occupied test houses: summer 2021, UK », Loughborough University, DOI 10.17028/rd.lboro.19308299, version 2 ; guide : « IMPROVE Guidance for modellers », version 2.0 du 16/05/2022 (16 pages) | CC BY 4.0 |
| Été 2017 : températures opératives de 5 pièces par maison (essai 2), météo du 16/06 au 06/07/2017, plans DXF, guide | B.M. Roberts, D. Allinson et K.J. Lomas, « Prediction of overheating in synthetically occupied UK homes: dataset for validating dynamic thermal models of buildings », Loughborough University, DOI 10.17028/rd.lboro.8094575, version 2 ; guide : « Guidance for modellers », version 1 condensée | CC BY 4.0 |

- La licence permet la redistribution, mais le dépôt ne reçoit aucune donnée mesurée (règle du projet) : les
  fichiers restent dans `verification/meteo/loughborough/dl2017/` et `dl2021/`, dossier ignoré par Git. Le dépôt ne
  reçoit que le script, ce plan et, après le calcul, le tableau des écarts, avec la citation des 2 sources.
- Les pages citées « guide 2019, p. N » sont les numéros imprimés du guide de 2017 (le PDF compte 1 page de plus) ;
  « guide 2022, p. N » sont les pages du PDF de 2021.
- **Non lu, et pas sur le disque** : l'article qui publie les modèles de 2017 et leurs erreurs (B.M. Roberts et al.,
  Building Services Engineering Research and Technology, 2019, vol. 40, n° 4, p. 512 à 552, cité par le guide 2022
  dans sa liste de références) ; aucun article qui exploiterait les mesures de 2021. Rien de ce qu'ils disent n'est
  repris ici.

## 2. Le bâtiment et l'expérience

**Les maisons.** 2 maisons jumelles des années 1930 à Loughborough (Angleterre), 207 (East) et 209 (West) Ashby
Road, 52,771071° N, 1,224264° O, façade avant au 160° (sud-sud-est) [S : guide 2019, p. 4]. Mitoyennes l'une de
l'autre ; d'autres maisons de même hauteur de toit à l'est et à l'ouest [S : guide 2019, p. 4]. 2 niveaux et un
comble [S : guide 2019, plans]. Hauteur sous plafond 2,5 m au rez-de-chaussée et 2,4 m à l'étage [S : guide 2019,
p. 9]. Rez-de-chaussée : séjour à baie en saillie sur l'avant, salle à manger, cuisine, entrée et escalier ; étage :
grande chambre avant (baie en saillie), chambre arrière, petite chambre avant (petite baie), salle de bains, palier,
toilettes [S : guide 2019, p. 12 à 22 et plans DXF]. Aire intérieure de la maison West d'environ 5,7 × 8,6 m par
niveau [D : plans DXF, cotes en mètres, échelle vérifiée sur la baie du séjour].

**Les parois** [S : guide 2019, p. 24, tableau 1.23] : mur creux non rempli (brique 105 mm, lame d'air 70 mm, brique
105 mm, plâtre 13 mm), U mesuré 1,57 W/m².K [S : guide 2022, p. 5] ; mur mitoyen plâtre, brique, lame d'air 70 mm,
brique, plâtre ; cloisons en brique enduite ; plancher bas suspendu en bois (vide sanitaire de 465 mm à la West,
480 mm à l'East, terre nue, 6 briques d'aération) et cuisine sur dalle de 175 mm (West) [S : guide 2022, p. 5 ;
guide 2019, p. 23] ; plancher intermédiaire bois sur solives ; plafond de l'étage en plaque de plâtre sous 100 mm
d'isolant entre solives et 200 mm par-dessus ; toit en tuiles sur écran, comble non isolé en rampant [S : guide 2019,
p. 23 et 24 ; le texte de la p. 23 dit isolé en rampant, le tableau 1.23 met l'isolant sur le plafond : le tableau
est retenu, voir partie 4]. Les fenêtres des pignons est et ouest sont bouchées (feuille et 50 mm de PIR, 3,24 m² par
maison) [S : guide 2019, p. 23].

**Les fenêtres** [S : guide 2019, p. 10 à 26] : double vitrage 4-20 argon-4 à faible émissivité (0,05), Ug 1,2
W/m².K, facteur solaire du vitrage 0,72, facteur solaire de la fenêtre 0,45, part vitrée 0,69, cadres de 60 mm ;
ouvrants à l'italienne. Rideaux et stores décrits (tableaux 1.26 et 1.27) mais ouverts tout l'été à la West en 2021.

**L'air** [S : guide 2019, p. 28, tableau 1.28] : n50 15,3 /h (West), 15,6 /h (East), entrées d'air fermées non
scellées, briques d'aération ouvertes. Infiltration mesurée au gaz traceur à la West le 16/07/2021 : 0,22 /h,
12,78 l/s [S : guide 2022, p. 13, tableau 7], plus bas que la règle « n50 divisé par 20 » (0,77 /h) [S et D].

**L'expérience de 2021** [S : guide 2022, p. 5 à 7] : 153 jours, du 01/05 au 30/09/2021, chaudières arrêtées,
entrées d'air fermées, portes extérieures fermées, aucune extraction. **West inoccupée** : aucun apport, aucune
fenêtre ouverte, portes intérieures calées ouvertes, occultations toujours ouvertes (correction de la version 2,
p. 2). **East occupée de façon synthétique** : apports par pièce selon un horaire (tableau 2), fenêtres du séjour
ouvertes de 9 h à 22 h, des chambres toujours ouvertes, occultations ouvertes de 8 h à 22 h, portes des chambres
ouvertes de 8 h à 22 h ; coupure de courant le 04/06 à 23 h 15 à l'étage. Vitres nettoyées le 15/07/2021. Heures en
heure d'été britannique (BST).

**Les mesures de 2021** [S : guide 2022, p. 8 à 12, tableaux 3 à 6] : air (thermistance) et globe noir de 40 mm au
centre de chaque pièce à 1,1 m, ±0,3 °C, pas de 1 min ; dans la grande chambre avant, 4 coins, 0,1 m et 2,2 m ;
surfaces ±1,0 °C au pas de 15 min ; apports de l'East (W·h par heure). Météo : 4 stations (TH, mât de 10 m au fond
du jardin nord : air, vent, global ; ABCE, toit du campus : air, humidité, vent, global, diffus, pluie, pression ;
GEOG ; CREST : global, diffus, direct). Le fichier météo publié est une année 2021 compilée : CIBSE DSY1 de Nottingham
avant avril et après septembre, ABCE en avril, TH de mai à septembre, le diffus CALCULÉ depuis le global de TH avec
la part diffuse d'ABCE, les trous comblés par CREST et ABCE ; sans pression [S : guide 2022, p. 12, §2.3 ; README].
Les moyennes horaires sont datées par le début de l'heure (12:00 = de 12:00 à 12:59) [S : guide 2022, p. 14, §4].

**L'expérience de 2017** [S : guide 2019, p. 31 à 39] : essai 2 du 16/06 au 06/07/2017, maison East fenêtres
fermées et rideaux ouverts de 8 h à 23 h, maison West avec ouverture des fenêtres selon TM59 ; apports synthétiques
(tableau 2.2) ; seule la température opérative de 5 pièces par maison est publiée, et la météo de ces 21 jours
seulement.

## 3. Ce qu'on compare, et ce qu'on ne compare pas

- **Le verdict : maison West 2021, inoccupée.** C'est le seul cas sans fenêtre manœuvrée, sans apport ni occultation
  qui bouge : l'air extérieur qui entre est l'infiltration mesurée au traceur, tout le reste est le bâtiment et la
  météo. Période du verdict : du 01/06/2021 0 h au 30/09/2021 24 h (heure d'été), 2 928 heures, toutes les sondes
  des niveaux en place (la salle de bains et le palier commencent le 29 et le 30/05) [M : contrôle 1]. Le calcul part
  du 01/01/2021 ; mai sert de mise en température.
- **Grandeur jugée : la température opérative de chaque niveau** (rez-de-chaussée, étage), moyenne des globes des
  pièces pondérée par leur aire au sol [D : plans DXF]. Rez-de-chaussée : séjour 14,96 m², salle à manger 15,25,
  cuisine 5,66, entrée et escalier 9,23 ; étage : grande chambre 15,04, chambre arrière 15,34, petite chambre 4,05,
  salle de bains 3,68, palier 6,62 (rectangles qui enveloppent chaque pièce, sans la baie). Le comble n'est pas un
  niveau jugé : sa température mesurée sert de condition (partie 4). La température de l'air est calculée et
  montrée, sans verdict.
- **Maison East 2021, sans verdict.** Les débits par les fenêtres ouvertes ne sont mesurés que 8 nuits (tableau 8
  du guide 2022) ; Rayflect les calculerait. On montre les mêmes grandeurs, et on compare le débit des fenêtres des
  chambres calculé à celui du traceur ces nuits-là, à titre d'information.
- **Été 2017, sans verdict.** La maison East de l'essai 2 (fenêtres fermées) est le seul cas comparable ; la météo
  ne couvre que 21 jours (pas d'année pour mettre la maison en température sans ERA5, interdit ici), et les erreurs
  des modèles publiés ne sont pas sur le disque (partie 1). À rejouer si l'article est fourni.
- **Exclus** : les pièces une à une (le modèle a une zone par niveau ; l'écart entre pièces d'un niveau est une
  limite du découpage, chiffrée au contrôle 3) ; les températures de surface (sondes posées en cours d'été, partie
  7) ; la stratification (montrée au contrôle 3, non jugée).

## 4. Comment la maison est décrite à Rayflect

**Par une étude**, aussi loin que ses clés vont (clés lues dans la documentation de `src/rayflect/etude.py`) :

- `[batiment]` : rectangle extérieur tiré de l'aire intérieure de 5,7 × 8,6 m plus les murs [D], `niveaux = 2`,
  `hauteurs_d_etage_m = [2,64 ; 2,4]` (2,5 m sous plafond plus 0,138 m de plancher, guide 2019, p. 9 et 24) [D],
  `azimut_avant_deg = 160` [S], `mitoyennes = ["E"]` (le mur mitoyen de la West regarde vers 70°) [D] ;
- `[[batiment.baie]]` une à une, avec `u_vitrage = 1.2` et `g_vitrage = 0.72` [S : guide 2019, tableau 1.25], les baies
  en saillie remises à plat dans la façade, même aire vitrée [H] ;
- `[parois]` par couches (tableau 1.23), `u_source` du mur creux 1,57 [S] ;
- `[local_sous_le_plancher]` : le vide sanitaire ventilé n'est pas mesuré dans les fichiers lus ; loi `air_amorti` de
  Rayflect [H] ;
- `[lieu] meteo = "loughborough_2021.epw"` (partie 7, contrôle 6), `albedo_du_sol = 0.2` [H], terrain « Suburbs » [H] ;
- `fenetres = "fermees"`, `[usage_regle]` avec `apports_w_m2 = 0`, `air_neuf_m3_h_m2 = 0` et `chauffage_c = 5` [H : hors
  d'atteinte, la maison ne descend pas sous 10 °C en été] ;
- `[[air_entre_niveaux]]` par la trémie de l'escalier (Cooper), portes ouvertes.

**Ce que le script ajoute au modèle**, une ligne par ajout (cette liste est un résultat du cas, comme à Holzkirchen) :

1. l'infiltration du traceur, 0,22 /h, au lieu de 0,07 × n50 = 1,07 /h que l'étude tirerait du n50 (contrôle 5) ;
2. la température mesurée du comble (globe BG40) comme autre face du plafond de l'étage ; variante : comble calculé ;
3. la température mesurée de la maison East, niveau par niveau, comme autre face du mur mitoyen ; variante :
   mitoyenneté sans échange (`mitoyennes`) ;
4. les fenêtres bouchées des pignons en paroi opaque (feuille et PIR) ;
5. les portes extérieures opaques (porte d'entrée avec son petit vitrage, porte de la cuisine vitrage bouché) ;
6. la masse des cloisons en brique, niveau par niveau ;
7. le débord du toit, 0,38 m (sous-face 0,27 et gouttière 0,11, guide 2019, p. 8) au-dessus des baies de l'étage, par
   l'élément `casquette` s'il se pose hors scénario, sinon en surface d'ombrage ;
8. les masques : maisons voisines, abris de jardin (1,3 × 2,1 × 2,4 m), arbres et haies du plan de site (guide 2019,
   p. 6, fig. 1.5) ;
9. l'heure : le fichier EPW en temps universel, et la mesure intérieure lue en heure d'été début d'heure (contrôle 2).

## 5. Les contrôles avant le calcul, sur les données seules

Ils se jouent par `verification/etes_mesures.py`, sans EnergyPlus. S'ils échouent, c'est la lecture des données ou
la description qui est fausse.

1. **Périodes et trous** de chaque sonde, contre les dates du tableau 4 du guide 2022 ; niveaux complets sur la
   période du verdict.
2. **L'horloge.** (a) Les apports de l'East changent-ils aux heures écrites (9 h, 18 h, 22 h, 0 h, heure d'été) ?
   (b) Le global de la météo de 2021 suit-il le soleil, et à quelle heure (centre des jours clairs et décalage qui
   l'accorde le mieux au ciel clair) ? (c) La même chose sur la station de 2017, minute par minute.
3. **La cohérence des sondes** : globe moins air par pièce (le soir, la nuit, au soleil), les 4 coins et les 3
   hauteurs de la grande chambre, ses 2 globes, l'écart entre pièces d'un niveau, l'effet du poids des aires, l'écart
   East moins West (ce que voit le mur mitoyen), le comble.
4. **Le bilan de la météo** : global contre ciel clair (Ineichen, pvlib, turbidité de Linke climatologique), heures
   au-dessus du ciel clair, diffus contre global, plages de l'air, de l'humidité et du vent, valeurs figées, origine
   des mois ; pour 2017, l'air de la station des maisons contre celui du campus.
5. **La description à la main** : U du mur creux tiré des couches contre les 1,57 mesurés (attendu à ±15 % [H]) ;
   infiltration de l'étude contre traceur.
6. **Le fichier météo EPW** : écrit seulement si les contrôles 2 et 4 le disent prêt.

## 6. Les critères, fixés avant le calcul

Maison West 2021, période du verdict du 01/06 au 30/09/2021 (2 928 heures), chaque niveau, température opérative
horaire calculée contre mesurée. L'incertitude des sondes est de ±0,3 °C [S : guide 2022, tableau 3].

| Grandeur | Tient si | D'où vient le seuil |
|---|---|---|
| écart moyen (calculé moins mesuré) | ±1,0 K | [S par Holzkirchen, partie 6 : ordre de grandeur des bons logiciels de l'annexe 58, sous-tâche 4a ; le rapport de l'annexe n'est pas relu ici] |
| écart quadratique moyen | 1,5 K au plus | [H] même seuil qu'à Holzkirchen |
| maximum de la période | ±1 K du mesuré | [H] même seuil qu'à Holzkirchen |
| moyenne des maxima journaliers | ±1 K | [H] |
| heures au-dessus de 26 °C | à 20 % près, ou à 10 h près si la mesure en compte moins de 50 | [H] règle de Holzkirchen |
| degrés-heures au-dessus de 26 °C | à 30 % près | [H] |
| amplitude journalière moyenne (maximum moins minimum du jour), calculée / mesurée | 0,8 à 1,2 | [H] |

Le seuil de 26 °C est un seuil de comparaison, pas de confort. Holzkirchen a montré que le compte des heures
au-dessus d'un seuil est dur pour un écart moyen qui tient (×8 pour 0,9 K) : les degrés-heures et l'amplitude sont
ajoutés pour dire si l'écart vient d'un décalage ou de la forme. Aucun critère ne se règle après le calcul.

Ce que le cas ne dira pas, quel que soit le résultat :

- rien sur l'ouverture des fenêtres par les occupants (la maison East est sans verdict) ;
- rien sur un immeuble, ni sur une maison isolée ou étanche ;
- rien sur la transposition du soleil sur les façades : aucune mesure verticale dans les fichiers lus.

Si un critère ne tient pas, l'ordre des causes à examiner est écrit d'avance : la météo (heure, soir coupé, diffus
calculé, contrôles 2 et 4), l'infiltration (0,22 du traceur un seul jour, contre 0,77 et 1,07 des règles), le comble
et le vide sanitaire, le découpage en 2 zones, les masques. Aucune valeur de la partie 2 ne se retouche pour faire
passer un critère.

**Questions au propriétaire du dépôt, avec ma recommandation :**

1. L'article de 2019 (erreurs des modèles publiés sur 2017) peut-il être mis sur le disque ? Je recommande oui : il
   donnerait un repère publié à côté du nôtre ; sans lui, 2017 reste sans verdict.
2. Le soir coupé du fichier météo (contrôle 2b) se corrige-t-il ? Je recommande de juger avec le fichier tel que les
   auteurs le donnent aux modélisateurs, l'heure seule remise d'aplomb, et de jouer en variante un soir comblé par
   l'indice de clarté de la dernière heure non nulle [H] : la perte est de 1,6 % du ciel clair de l'été [D].
3. Le facteur solaire : 0,72 (vitrage) ou 0,45 (fenêtre, cadre compris) ? Je recommande 0,72 avec une aire de baie
   ramenée à la part vitrée de 0,69 si Rayflect ne compte pas le cadre ; la façon dont Rayflect traite le cadre n'a
   pas été lue, la phase 2 la vérifie dans le code avant le calcul.
4. Le critère d'amplitude (0,8 à 1,2) devient étroit si l'amplitude mesurée est faible (contrôle 3b : environ 1,4 K,
   soit ±0,3 K, l'incertitude des sondes). Je recommande de le garder tel qu'écrit et de le dire dans le verdict,
   plutôt que de le changer après avoir vu la mesure.

**Décisions du propriétaire du dépôt, le 18/12/2026, avant tout calcul EnergyPlus :**

1. L'article de 2019 n'est pas sur le disque : 2017 reste sans verdict et ne se calcule pas.
2. Soir coupé : le verdict se rend avec le fichier tel que publié, l'heure seule remise d'aplomb ; le soir comblé par
   l'indice de clarté de la dernière heure non nulle est une variante, sans verdict.
3. Facteur solaire 0,72, l'aire des baies ramenée à la part vitrée de 0,69 si Rayflect ne compte pas le cadre.
   **Lu dans le code** : Rayflect pose sur toute l'ouverture de chaque baie un vitrage simplifié
   (`WindowMaterial:SimpleGlazingSystem` de U et g donnés) sans cadre ni diviseur ; la documentation de
   `src/rayflect/io/releve_par_chiffres.py` dit « u_vitrage, g_vitrage, rapportés à la baie entière, cadre compris ».
   Le cadre n'est donc pas compté : chaque baie de l'étude est la baie du guide réduite de √0,69 = 0,831 en largeur
   et en hauteur autour de son centre [D], soit 0,69 de son aire.
4. Le critère d'amplitude reste tel qu'écrit ; le verdict dit qu'il est au niveau de l'incertitude des sondes.

Aucun critère ni aucune valeur de la partie 2 ne change après le premier calcul. Un critère qui ne tient pas se
diagnostique dans l'ordre des causes ci-dessus, par des variantes, sans retoucher la base.

**Précisions de la description, écrites avant le 1er calcul** (ce que la partie 4 ne fixait pas, ou fixait mal) :

- le rectangle est pris aux cotes extérieures relevées sur `External_Ground.dxf` : 6,2 m le long de l'avant (du nu du
  pignon ouest à l'axe du mur mitoyen) et 8,61 m de profondeur [D], plutôt que l'aire intérieure plus les murs ;
- `ponts_thermiques = false` : le forfait de Rayflect (ΔU 0,69 W/m².K tiré des règles françaises pour un bâti d'avant
  1948) demande plus que la résistance de la couche la plus isolante du mur creux (lame d'air, 0,18 m².K/W) et
  l'étude est refusée ; le mur est décrit par ses couches, accordées au U mesuré (contrôle 5) ;
- le vide sanitaire : `air_amorti` est une loi de `[sol]`, pas de `[local_sous_le_plancher]` ; la loi est posée au
  sol (`[sol] loi = "air_amorti"`) ;
- l'infiltration de l'ajout 1 est le débit du traceur, 12,78 l/s, réparti entre les 2 niveaux par leur volume ; les
  variantes à 0,77 et 1,07 /h prennent le volume des auteurs (12,78 × 3,6 / 0,22 = 209 m³) [D] ;
- les apports, l'éclairage, les appareils et l'air neuf que l'usage « logement » poserait sont retirés de chaque
  zone par le script (ajout 9) ;
- l'albédo n'est pas joué en variante (la liste du 18/12 ne le demande pas) ; l'infiltration l'est.

## 7. Les résultats

### Les contrôles sur les données seules (18/12/2026, `verification/etes_mesures.py`)

Commande : `python verification/etes_mesures.py` (avec `PYTHONPATH=src`, environ 7 s). Les chiffres ci-dessous sont
ceux de sa sortie [M quand ils sont lus dans les mesures, D quand ils en sont tirés].

**Contrôle 1, périodes et trous.** Les 8 fichiers horaires de 2021 vont du 01/05 0 h au 30/09 23 h, 3 672 heures au
pas d'1 h, sans doublon [M]. Le 0 exact qui marque la 1re heure d'une sonde posée plus tard est pris pour une absence.
Sur la période du verdict, les niveaux de la West (globes et air) et le comble ont les 2 928 heures ; l'air de
l'étage de l'East en perd 10 (le 04/06 de 0 h à 9 h) [M]. Le tableau 4 (note c) met ce trou sur les sondes U14
à U19 et U37 de la West ; les fichiers le portent sur leurs équivalentes de l'East (U54 à U59, U83), la West est
complète : une erreur de maison dans le guide ou dans les fichiers, sans effet sur le verdict (les globes sont
complets) [S et M]. Écarts au tableau 4 : le globe de
la salle de bains de la West (BG36) commence le 29/05 à 8 h, pas le 01/05 ; les sondes posées les 28 à 30/05
commencent bien ces jours-là [M]. Les températures de surface commencent le 07/06 à 18 h et, pour la plupart, le
09/07 ou le 11/08 : elles ne couvrent pas la période et restent hors comparaison [M]. Les apports de la petite chambre
de l'East manquent jusqu'au 09/05 à 11 h, comme le guide le dit [M].

**Contrôle 2a, l'horloge des mesures intérieures.** La puissance moyenne du séjour de l'East par heure d'étiquette
vaut 45 W de 0 h à 8 h, 212 à 215 W de 9 h à 17 h, 403 à 409 W de 18 h à 21 h, 59 à 61 W à 22 h et 23 h [M] ; les 4
plus grands sauts tombent aux étiquettes 0, 9, 18 et 22, l'horaire écrit en heure d'été (tableau 2 : 45, 213, 407, 60
W) [S et M]. **Les étiquettes des fichiers intérieurs sont en heure d'été, début d'heure**, malgré le « Z » qui les
dit en temps universel [D].

**Contrôle 2b, l'horloge de la météo de 2021.** Sur 15 jours clairs de mai à septembre, le centre de gravité du
global tombe 100 min après le midi solaire en temps universel, étiquettes prises telles quelles (de 54 à 126 min selon
le jour) [D] ; attendu 90 pour des fins d'heure en heure d'été, 30 pour des débuts d'heure en heure d'été. Le
décalage qui accorde le mieux le global au ciel clair est de 120 min (corrélation 0,637, contre 0,543 à 60 min et
0,274 sans décalage) [D]. **La valeur étiquetée H couvre l'heure de H - 1 à H en heure d'été** : 1 h de retard sur ce
que le guide 2022 annonce (§4, début d'heure) et sur les fichiers intérieurs [D]. Le fichier n'a pas de changement
d'heure : ses 8 760 lignes se suivent de l'heure en heure du 01/01 au 31/12 [M] ; ses dates écrites perdent 1 minute
à partir de la ligne 101 (« 05/01/2021 03:59 ») et ne sont pas lues [M].

**Le soir est coupé** : de mai à septembre, la dernière heure où le global est positif est toujours l'étiquette 17,
18 ou 19, alors que le soleil se couche vers 21 h 30 en juin (le 01/06, 387 W/m² à l'étiquette 19 puis 0) [M et D].
Le ciel clair de ces heures du soir mises à 0 fait 15,8 kWh/m², 1,6 % du ciel clair de l'été [D]. Il touche la façade
arrière (nord-nord-ouest) et le pignon ouest. Le matin commence normalement (étiquette 6 au plus tôt) [M].

**Contrôle 2c, la station de 2017.** 30 240 minutes du 16/06/2017 0 h au 06/07/2017 23 h 59 [M]. Le centre du global
de 2 jours clairs tombe 59,8 min après le midi solaire en temps universel : la station est en heure d'été [D].

**Contrôle 3, cohérence des sondes** (période du verdict) [D] :

- globe moins air, West : de -0,08 K (salle à manger) à +0,13 K (petite chambre) en moyenne, centile 95 de jour au
  plus 0,40 K (séjour) ; East : jusqu'à +0,39 K (cuisine, où sont les apports), +0,31 à +0,32 K dans les chambres et
  le palier. À la West sans apport, globe et air se confondent à l'incertitude des sondes près ;
- grande chambre avant de la West : les 4 coins à 0,04 à 0,10 K du centre en écart absolu moyen, 2,2 m moins 0,1 m
  de +0,59 K en moyenne (centile 95 : 1,95 K), 2e globe moins 1er +0,02 K ; East : coins à 0,08 à 0,17 K, +0,75 K
  sur la hauteur ;
- étendue entre les pièces d'un niveau (maximum moins minimum de l'heure) : West 0,81 K au rez-de-chaussée et 0,65 K
  à l'étage en moyenne (centile 95 : 2,27 et 1,58 K) ; East 1,10 et 1,91 K. Le poids des aires change la moyenne du
  niveau de 0,03 K en moyenne, 0,31 K au plus : la pondération n'est pas un choix sensible ;
- East moins West, ce que voit le mur mitoyen : +0,26 K au rez-de-chaussée et +0,31 K à l'étage en moyenne, de -2,6
  à +2,7 K heure par heure ; le comble de la West va de 7,6 K sous l'étage à 14,0 K au-dessus ;
- aucune valeur hors de 5 à 50 °C.

**Contrôle 3b, les niveaux mesurés** (imprimés après l'écriture des critères) [D] :

| Maison, niveau | Moyenne | Maximum | Heures > 26 °C | Degrés-heures > 26 °C | Amplitude journalière moyenne |
|---|---|---|---|---|---|
| West, rez-de-chaussée | 20,70 °C | 26,89 °C | 51 | 23 | 1,39 K |
| West, étage | 21,78 °C | 29,47 °C | 174 | 307 | 1,44 K |
| West, comble | 21,37 °C | 40,49 °C | 483 | 2 024 | 9,83 K |
| East, rez-de-chaussée | 20,96 °C | 28,33 °C | 89 | 73 | 2,12 K |
| East, étage | 22,08 °C | 30,16 °C | 209 | 440 | 1,95 K |
| East, comble | 21,11 °C | 37,66 °C | 406 | 1 480 | 8,23 K |

Le rez-de-chaussée de la West compte 51 heures au-dessus de 26 °C, juste au-dessus de la limite de 50 de la règle :
le critère y vaut ±10 h (20 %) [D].

**Contrôle 4, le bilan de la météo de 2021** [M et D] :

- origine des mois lisible dans les valeurs : de janvier à mars et d'octobre à décembre, l'air n'a jamais plus d'une
  décimale (DSY1) ; d'avril à septembre, 597 à 666 heures par mois en ont plus (stations) ;
- global de mai à septembre : 130,0, 139,0, 142,7, 97,8 et 79,2 kWh/m² ; aucune valeur manquante sur l'année ;
- au décalage de 120 min, global sur ciel clair, soleil à plus de 10° : médiane 0,60, centile 99 1,35, 53 heures
  au-dessus de 1,2 (nuages qui réfléchissent, ou ciel clair sous-estimé) ; aucun global la nuit ;
- diffus jamais au-dessus du global ; part diffuse médiane 0,29 quand le ciel est presque clair (il est calculé, pas
  mesuré) ;
- air de mai à septembre de 1,1 à 30,4 °C, humidité de 20,6 à 85,1 % (la plus longue suite figée : 21 h), vent de 0,1
  à 6,6 m/s (moyenne 1,48), direction de 7,8 à 320,6° ; pas de pression : 1 007,3 hPa constants [D : atmosphère
  normalisée à 50 m d'altitude] ;
- le trou de la station des maisons du 17/06 18 h 15 au 18/06 15 h 06 (guide 2022, p. 11) est comblé sans saut
  visible (19,7 à 12,6 °C de 3 h en 3 h).

**Contrôle 4b, la météo de 2017** [M et D] : la pression vaut 900 hPa dans les 3 024 relevés (valeur figée, à ne pas
prendre) ; humidité de 29 à 79 % ; diffus jamais au-dessus du global ; global sur ciel clair, minutes au soleil à plus
de 10° : médiane 0,58, centile 99 1,47 ; l'air de la station des maisons est en moyenne 0,26 K sous celui du campus
(écart type 0,69 K, de -3,47 à +1,59 K).

**Contrôle 5, la description à la main** [D] : le mur creux non rempli donne U = 1,55 W/m².K avec des conductivités
conventionnelles (brique 0,77, plâtre 0,57, lame d'air 0,18 m².K/W, résistances de surface 0,13 et 0,04) [H : non
données par la source, citées de mémoire], 0,99 fois les 1,57 mesurés : la composition et la mesure s'accordent.
L'infiltration que l'étude tirerait du n50 (0,07 × 15,3 = 1,07 /h) fait 4,9 fois celle du traceur (0,22 /h) : d'où
l'ajout 1 de la partie 4.

**Contrôle 6, le fichier météo** (écrit après la décision 2 du 18/12). Le script écrit dans le dossier des données
(hors dépôt) `loughborough_2021.epw`, la base : heures ramenées au temps universel (décalage de -1 h) et datées par
leur fin, sans réseau ; 8 758 heures mesurées et 2 comblées par le repli (sorties de l'année par le décalage). Le
calage de Rayflect sur ce fichier trouve un horodatage de fin d'heure et une horloge juste à 12,8 min près sur 22
jours clairs [D]. La variante `loughborough_2021_soir_comble.epw` comble 387 heures du soir d'avril à septembre
(22,2 kWh/m² ajoutés) ; son calage trouve 23,8 min, le centre des jours clairs reculé par le soir ajouté [D]. La
pression manque (constante [H]) et l'infrarouge du ciel est recalculé par Rayflect depuis l'humidité et la clarté.

Le script écrit aussi, dans le dossier des données (hors dépôt), `niveaux_mesures_2021.csv` : les 12 séries de
niveaux (2 maisons, opérative et air, 3 niveaux) heure par heure.

### Le calcul (18/12/2026, `verification/etes_mesures_calcul.py`)

Commande : `python verification/etes_mesures_calcul.py <dossier court> --east` (avec `PYTHONPATH=src`, EnergyPlus
25.2, environ 8 min, réseau coupé par le script). Calcul du 01/01 au 31/12/2021 (le RunPeriod de Rayflect couvre
l'année), jugé du 01/06 au 30/09. Les 9 ajouts de la partie 4 sont posés par l'élément « ajouts_loughborough » ; le
journal du calcul les redit (infiltration : 12,78 l/s sur 269 m³ de zones chauffées, 0,171 /h dans le modèle ; 3 faces
sur une température mesurée ; 9 masques en 45 surfaces). EnergyPlus finit sans erreur grave (55 avertissements :
réflexion sur les masques, constructions inutilisées, température du sol hors de 15 à 25 °C).

Une erreur du script, trouvée à la lecture du 1er tableau et corrigée avant d'écrire le verdict : la moyenne des
maxima journaliers était calculée sur la 1re heure de chaque jour, pas sur son maximum (le chiffre sortait au-dessus
de la moyenne des maxima possibles). Le calcul d'EnergyPlus n'a pas changé ; aucun critère ni aucune valeur de la
partie 2 n'a bougé.

**Le verdict, maison West 2021, température opérative, du 01/06 au 30/09** [D : calculé contre mesuré] :

| Critère | Rez-de-chaussée | | Étage | |
|---|---|---|---|---|
| écart moyen (±1,0 K) | -3,07 K | ne tient pas | -0,91 K | tient |
| écart quadratique (1,5 K au plus) | 3,14 K | ne tient pas | 1,04 K | tient |
| maximum (±1 K), calculé / mesuré | 23,06 / 26,89 °C | ne tient pas | 28,76 / 29,47 °C | tient |
| moyenne des maxima journaliers (±1 K) | 18,40 / 21,39 °C | ne tient pas | 21,70 / 22,49 °C | tient |
| heures au-dessus de 26 °C | 0 / 51 (±10) | ne tient pas | 130 / 174 (±35) | ne tient pas |
| degrés-heures au-dessus de 26 °C (±30 %) | 0 / 23 | ne tient pas | 165 / 307 | ne tient pas |
| amplitude journalière, rapport (0,8 à 1,2) | 1,56 / 1,39 K, 1,13 | tient | 1,72 / 1,44 K, 1,19 | tient |

**Le rez-de-chaussée ne tient pas (1 critère sur 7) ; l'étage tient 5 critères sur 7**, pas les heures ni les
degrés-heures au-dessus de 26 °C. Les 2 critères d'amplitude tiennent à 0,17 et 0,28 K de l'amplitude mesurée,
l'ordre de l'incertitude des sondes (±0,3 °C) : ils ne disent presque rien (décision 4). La température de l'air,
sans verdict, suit l'opérative à 0,02 K près en écart moyen.

**Les variantes, sans verdict** (écart moyen, écart quadratique, heures et degrés-heures au-dessus de 26 °C ; mesuré :
51 h et 23 °C.h au rez-de-chaussée, 174 h et 307 °C.h à l'étage) [D] :

| Variante | Rez-de-chaussée | Étage |
|---|---|---|
| base | -3,07 ; 3,14 ; 0 ; 0 | -0,91 ; 1,04 ; 130 ; 165 |
| soir comblé (cause 1, la météo) | -2,93 ; 3,00 ; 0 ; 0 | -0,67 ; 0,90 ; 143 ; 227 |
| infiltration 0,77 /h (cause 2) | -3,19 ; 3,26 ; 0 ; 0 | -1,36 ; 1,47 ; 110 ; 116 |
| infiltration 1,07 /h (cause 2) | -3,24 ; 3,32 ; 0 ; 0 | -1,56 ; 1,66 ; 97 ; 98 |
| comble calculé (cause 3) | -3,08 ; 3,15 ; 0 ; 0 | -0,94 ; 1,09 ; 129 ; 164 |
| vide sanitaire, ISO 13370 (cause 3, diagnostic) | +0,08 ; 0,80 ; 111 ; 128 | +0,34 ; 0,70 ; 233 ; 508 |
| mitoyen sans échange | -3,47 ; 3,55 ; 0 ; 0 | -1,28 ; 1,41 ; 101 ; 109 |
| sans masques (cause 5) | -2,68 ; 2,78 ; 0 ; 0 | -0,57 ; 0,83 ; 156 ; 244 |

**Le diagnostic, dans l'ordre des causes écrit d'avance** [D] :

1. *La météo.* Le soir comblé réchauffe de 0,14 K en bas et 0,24 K en haut : le soir coupé pèse, il n'explique pas
   les 3 K du rez-de-chaussée.
2. *L'infiltration.* Les règles de 0,77 et 1,07 /h refroidissent encore : le débit du traceur est le plus favorable
   des 3, l'écart n'en vient pas.
3. *Le comble et le vide sanitaire.* Le comble calculé (toit de tuiles, pente 27°) donne à 0,03 K près le comble
   mesuré : la condition posée n'est pas en cause. **Le vide sanitaire l'est** : dans la base, le plancher bas en bois
   (moquette et planches, 0,24 m².K/W) est posé directement sur la température du sol de `air_amorti` (de 12,6 à
   13,4 °C de juin à septembre), soit un U de l'ordre de 2,4 W/m².K vers 13 °C sur 53 m² [D]. La variante de
   diagnostic, ajoutée après le 1er calcul, lui donne le U d'un plancher sur vide sanitaire ventilé de NF EN ISO 13370
   (0,65 W/m².K, 1,14 m².K/W ajoutés sous le plancher ; formules et valeurs du sol, des briques d'aération et du vent
   citées de mémoire [H]) : l'écart moyen du rez-de-chaussée passe de -3,07 à +0,08 K et son écart quadratique de
   3,14 à 0,80 K, mais les heures chaudes passent de 0 à 111 (51 mesurées) et l'étage devient trop chaud (+0,34 K,
   233 h contre 174). La vraie résistance est entre les 2 : le vide sanitaire non mesuré est la cause principale de
   l'écart du rez-de-chaussée, et le verdict ne se rend pas sans lui.
4. *Le découpage en 2 zones* n'est pas joué en variante (le modèle ne sait pas faire une zone par pièce sans changer
   d'étude).
5. *Les masques.* Sans eux, +0,39 K en bas et +0,34 K en haut : les masques du plan de site, posés en boîtes
   opaques (les arbres aussi, toute l'année), retiennent peut-être trop de soleil ; ils n'expliquent pas l'écart du
   rez-de-chaussée.

Le mur mitoyen compte : sans l'échange avec la maison East mesurée, -0,40 K en bas et -0,37 K en haut.

**Ce que le cas dit, et ne dit pas.** À l'étage, où la description est la plus sûre (plafond sur comble mesuré),
Rayflect tient l'écart moyen, l'écart quadratique et les maxima, et sous-estime les heures chaudes de 25 % et les
degrés-heures de 46 % pour un écart moyen de -0,9 K : le même effet de seuil qu'à Holzkirchen. Au rez-de-chaussée,
l'écart vient d'une donnée d'entrée (le plancher bas sur vide sanitaire, ni mesuré ni décrit par une clé de
Rayflect) et pas d'un défaut démontré du moteur. Aucun défaut de `src/` n'est mis en évidence par ce calcul.

**La maison East, sans verdict** (apports mesurés heure par heure par niveau, fenêtres ouvertes à l'horaire du guide
par `ZoneVentilation:WindandStackOpenArea`, Cw et Cd calculés par EnergyPlus, plancher de la base) [D] :
rez-de-chaussée -2,60 K d'écart moyen, 0 heure au-dessus de 26 °C contre 89 ; étage -1,90 K, 107 h contre 209,
amplitude 3,53 K contre 1,95. Le débit calculé des fenêtres des 3 chambres face au traceur (guide 2022, tableau 8) :

| Mesure au traceur (heure d'été) | Calculé | Traceur | Rapport |
|---|---|---|---|
| 21/07, 0 h 12 à 1 h 12 | 89,2 l/s | 34,6 l/s (3 chambres) | 2,57 |
| 21/07, 22 h 23 à 22 h 59 | 89,9 l/s | 49,4 l/s (3 chambres) | 1,82 |
| 22/07, 22 h 48 à 23 h 48 | 92,3 l/s | 26,9 l/s (grande et arrière, la petite non mesurée) | 3,43 |

La formule vent et tirage d'EnergyPlus, appliquée à une ouverture d'un seul côté, donne 2 à 3 fois le débit mesuré
rideaux fermés : c'est cohérent avec l'amplitude trop forte de l'étage de l'East, et cela touche la règle d'ouverture
des fenêtres de Rayflect si elle use du même objet (non vérifié ici).

**Doutes** : (1) le vide sanitaire, non mesuré, décide du rez-de-chaussée ; (2) le forfait de ponts thermiques de
Rayflect pour un bâti d'avant 1948 (ΔU 0,69) est refusé sur ce mur creux et a été coupé ; (3) le soir comblé recule
de 11 min le centre des jours clairs du fichier (calage de 12,8 à 23,8 min) ; (4) les masques en boîtes opaques ;
(5) les fenêtres bouchées font 2,73 m² sur le pignon, plus le vitrage bouché de la porte de la cuisine compté dans la
porte, contre 3,24 m² écrits par le guide.

## 8. Ce que le cas dit de Rayflect (18/12/2026, après le verdict)

Diagnostic demandé après la partie 7, sans rien changer à `src/` ni au verdict. Script :
`verification/etes_mesures_plancher.py <météo de Bordeaux> <dossier court>` (avec `PYTHONPATH=src`, environ 10 min ;
la météo est le fichier PVGIS que Rayflect garde dans son cache pour 44,841 N, 0,570 O, donné par son chemin ; réseau
coupé). Les chiffres ci-dessous sont ceux de sa sortie [D], sauf mention.

### 8.1 Comment Rayflect pose le plancher bas (lu dans le code)

- **La face** : le plancher du niveau le plus bas reçoit la condition `Ground` de Honeybee
  (`src/rayflect/io/releve_vers_honeybee.py:270` et `:519`). Dans EnergyPlus, sa face extérieure est tenue à la
  température de `Site:GroundTemperature:BuildingSurface`, sans résistance d'échange de ce côté. Ni `Foundation:Kiva`,
  ni F-factor dans une étude : Kiva n'est joué que par le banc `verification/dalle.py`.
- **Ses couches, sans paroi donnée** : un U de la 3CL, tableau Upb (`src/rayflect/hypotheses.py:382`, cité « tableau
  Upb_tab (§3.2.2.1, p. 17) » à la ligne 373), posé sur les couches génériques : isolant sans masse de résistance
  1/U - 0,17 - 0,091, puis 15 cm de béton (`hypotheses.py:1303`, `R_SURFACES = 0.17` à la ligne 451 ; le plancher est
  construit « lourd », ligne 1490). Avec la résistance d'échange intérieure d'EnergyPlus (de l'ordre de 0,17 m².K/W
  en flux descendant [H]), **la résistance totale jusqu'à la température imposée vaut à peu près 1/U de la 3CL** : le
  sol lui-même n'y est pas.
- **La température imposée, sans `[sol]`** : 18 °C toute l'année (`src/rayflect/exterieur.py:94` et `:150` à `:158`,
  écrite par `etude.py:2136`), la valeur par défaut d'EnergyPlus, que sa documentation donne pour le sol sous un
  bâtiment chauffé (en-tête de `exterieur.py`, lignes 6 à 13, qui dit aussi : « Le calcul juste est celui d'un
  préprocesseur de dalle ou de la norme ISO 13370 ; il n'est pas fait ici »). La feuille de route le garde ouvert
  (`docs/FEUILLE_DE_ROUTE.md:386`).
- **Avec `[sol] loi = "air_amorti"`** : la moyenne annuelle de l'air plus 0,4 fois l'écart du mois précédent
  (`exterieur.py:159` à `:166`, constantes lignes 95 et 96 [H]) ; même plancher, même face. L'en-tête la réserve « à
  un petit bâtiment ou à un plancher mal couplé au local » (`exterieur.py:17` et `:18`).
- **Avec `[local_sous_le_plancher]`** : chaque plancher `Ground` passe sur `OtherSideTemperature`, construction
  gardée (`exterieur.py:234` à `:249`, appelé par `etude.py:1861`) ; la température donnée est imposée à travers
  0,04 m².K/W (`exterieur.py:100` et `:272`). Résistance totale : Rsi + couches + 0,04.

Aucun texte de NF EN ISO 13370 n'est dans le dépôt ; elle n'y est que nommée (`exterieur.py:13`,
`docs/FEUILLE_DE_ROUTE.md:386`). La 3CL elle-même dit, à la page qui suit le tableau Upb, que pour un terre-plein, un
vide sanitaire ou un sous-sol non chauffé « le calcul des déperditions se fait avec un coefficient Ue en remplacement
de Upb », Upb étant le U de la partie du plancher « entre l'ambiance intérieure et le vide sanitaire, le sous-sol ou le
terre-plein », et donne Ue par tableaux selon Upb et 2S/P [S : méthode 3CL-DPE 2021, annexe 1, §3.2.2, p. 16 et 17,
lue dans une copie hors du dépôt]. Rayflect prend Upb et l'impose contre la température du sol : il compte la dalle,
pas le sol.

### 8.2 Le plancher de Rayflect face à NF EN ISO 13370

U de Rayflect : celui de la paroi posée contre la température imposée ; U d'ISO 13370 : formules citées de mémoire
[H] (terre-plein : B' = A / (P/2), dt = w + λ (Rsi + Rf + Rse), λ = 2 W/m.K, w = 0,3 m ; vide sanitaire : partie 7).

| Cas | B' | U de Rayflect | U d'ISO 13370 | Rapport |
|---|---|---|---|---|
| (a) West de Loughborough, plancher bois sur vide sanitaire ventilé | 5,08 m | 2,46 | 0,65 | 3,8 |
| (b) bureaux de `docs/INSTALLATION.md` §4, 1975_1988, 30 × 12 m, terre-plein | 8,57 m | 0,86 | 0,32 | 2,7 |
| (c) logement avant_1948, 10 × 8 m [H], terre-plein | 4,44 m | 2,00 | 0,63 | 3,2 |
| (c) logement 1975_1988, 10 × 8 m [H], terre-plein | 4,44 m | 0,86 | 0,44 | 2,0 |

Recoupement avec une valeur publiée (hors dépôt) : le Ue de la 3CL pour un terre-plein d'avant 2001, 2S/P = 4, vaut
0,45 pour Upb 0,85 et, interpolé, 0,58 pour Upb 2 [S : 3CL, p. 17 ; D] ; ISO donne ici 0,44 et 0,63.

**Ce rapport ne dit pas, seul, que le plancher est trop froid** : ISO rapporte son U à l'air du dehors (et, en régime
variable, à son amplitude amortie), Rayflect le sien à 18 °C. Le flux d'été dépend du couple (U, température).

### 8.3 L'effet en été, mesuré sur 2 études

**Les bureaux du guide** (scénario « tel quel », ombres tous les 30 jours, `voisins = false`, météo PVGIS du cache),
plancher de Rayflect (U 0,86) contre U d'ISO 13370 (0,32, par `[scenario.parois] u_plancher`) :

| Sol | Plancher | Degrés-heures du rez-de-chaussée > 26 °C (sans climatisation) | Froid (climatisé) | Chauffage (climatisé) |
|---|---|---|---|---|
| 18 °C (défaut) | Rayflect | 2 839 °C.h | 6 947 kWh | 19 265 kWh |
| 18 °C (défaut) | ISO 13370 | 5 383 °C.h (+90 %) | 9 417 kWh (+36 %) | 18 767 kWh (-3 %) |
| air_amorti | Rayflect | 2 298 °C.h | 6 272 kWh | 24 245 kWh |
| air_amorti | ISO 13370 | 5 067 °C.h | 9 044 kWh | 20 601 kWh |

Le plancher bas pèse lourd en été sur un bâtiment de 2 niveaux : le U seul fait presque doubler les degrés-heures du
rez-de-chaussée. Mais la ligne « ISO 13370 contre 18 °C » n'est pas plus juste que l'autre : elle prend un U rapporté
à l'air du dehors et l'impose contre un sol à 18 °C. Le chauffage le montre : il baisse avec le plancher d'ISO à 18 °C,
alors qu'ISO perd plus que Rayflect l'hiver (0,32 × (20 - 8) contre 0,86 × (20 - 18) W/m² [D, ordre de grandeur]).

**La West de Loughborough, mesurée** (partie 7, le seul `[sol]` retiré : sol à 18 °C, ce que voit l'utilisateur qui
ne dit rien ; sans verdict, la base de la partie 7 ne change pas) :

| Sol sous le plancher de la West | Rez-de-chaussée : écart moyen ; quadratique ; heures > 26 °C | Étage |
|---|---|---|
| air_amorti, plancher de l'étude (la base) | -3,07 K ; 3,14 K ; 0 / 51 | -0,91 K ; 1,04 K ; 130 / 174 |
| 18 °C, plancher de l'étude (le défaut de Rayflect) | -0,35 K ; 0,74 K ; 0 / 51 | +0,17 K ; 0,54 K ; 201 / 174 |
| air_amorti, U d'ISO 13370 (partie 7) | +0,08 K ; 0,80 K ; 111 / 51 | +0,34 K ; 0,70 K ; 233 / 174 |

Avec ce que Rayflect pose par défaut, la West tient l'écart moyen et l'écart quadratique aux 2 niveaux : le plancher
trop conducteur (la dalle sans le sol) et le sol pris à 18 °C, plus chaud que les 12,6 à 13,4 °C de `air_amorti`
de juin à septembre (partie 7), se compensent ici. L'écart de la partie 7 vient du couple choisi par le plan (plancher
sans le sol, contre `air_amorti`), que l'en-tête de `exterieur.py` déconseille pour ce cas.

**Ce que cela dit** : le plancher de Rayflect n'est pas prouvé trop froid en été dans les études ordinaires ; la seule
mesure (une maison, un été) le trouve juste par compensation. Ce qui est prouvé : (1) le U posé est celui de la dalle
seule, la 3CL elle-même prescrivant Ue pour le sol ; (2) le résultat d'été d'un rez-de-chaussée dépend fortement du
couple (U, température du sol), +90 % de degrés-heures entre 2 couples défendables sur les bureaux du guide ; (3)
aucun banc ne dit aujourd'hui lequel est juste dans une étude : `verification/dalle.py` prouve Kiva sur les cas
d'épreuve, pas le plancher des études.

### 8.4 Le forfait de ponts thermiques refusé sur le mur creux

Le forfait de la 3CL est posé dans le U des murs (`src/rayflect/ponts_thermiques.py:34` et `:690`) par
`degrader` (`src/rayflect/protections_solaires.py:522` à `:545`) : « la couche la plus résistante perd la résistance
qu'il faut. Lève ValueError si elle n'en a pas assez ». Aucune autre raison n'est écrite. Sur le mur creux de la West
(U 1,564 W/m².K, films compris, par Honeybee), ΔU = 0,69 demande d'ôter 0,196 m².K/W ; la couche la plus résistante
(lame d'air) en a 0,180, les 4 couches ensemble 0,476 [D]. **Le cas est légitime et refusé : c'est un défaut de
méthode**, pas une protection voulue. Il touche tout mur sans isolant (aucune couche ne porte l'essentiel de la
résistance) dès que le ΔU est fort : petite maison, beaucoup de liaisons par m² de mur.

### 8.5 Le débit d'une fenêtre ouverte : 3 nuits

Rayflect (`src/rayflect/aeration.py:9` à `:24`, `:150` à `:153`, `:319`, `:346` à `:352`, `:693` à `:708`) écrit le
même objet `ZoneVentilation:WindandStackOpenArea`, avec ses réglages : sur une façade, vent Ce = 0,025 [C, Warren et
Parkins cités de mémoire], tirage Cd = 0,6 / (3 racine(2)) = 0,141 avec la hauteur ENTIÈRE de la baie, aire = baie
× Pocc × Rouvmax (logement 0,7 ; italienne 0,4). La partie 7 avait laissé EnergyPlus calculer Cw et Cd, avec une
hauteur de 0,155 m : ce n'étaient pas ceux de Rayflect. Avec les formules de Rayflect (`aeration.debit_m3_s`), l'air
des chambres et la météo des heures mesurées (vent ramené à 4,1 m en terrain « Suburbs ») [D] :

| Nuit (heure d'été) | Grande chambre | Chambre arrière | Petite chambre |
|---|---|---|---|
| 21/07, 0 h 12 | 151,9 ; 71,0 ; 19,79 | 67,2 ; 16,5 ; 7,30 | 47,7 ; 7,8 ; 7,56 |
| 21/07, 22 h 23 | 147,0 ; 68,6 ; 34,44 | 68,9 ; 17,0 ; 8,84 | 47,3 ; 7,8 ; 6,14 |
| 22/07, 22 h 48 | 155,2 ; 72,5 ; 19,69 | 68,8 ; 16,9 ; 7,21 | 48,4 ; 8,0 ; non mesuré |

(l/s : aire de Rayflect ; aire libre mesurée de l'ouvrant [S : guide 2019, tableaux 1.15, 1.18, 1.20] ; traceur [S :
guide 2022, tableau 8].) Dehors 19,3 à 19,6 °C, dedans 28 à 31 °C, vent de 0,5 à 1,1 m/s à 10 m : le tirage domine.
Avec l'aire de Rayflect, le débit vaut 4 à 8 fois le traceur ; avec l'aire libre mesurée, 2 à 3,7 fois dans les 2
grandes chambres et 1,0 à 1,3 fois dans la petite. Le gros de l'écart tient à la hauteur de tirage : Rayflect prend
la hauteur de la baie (1,18 à 1,33 m), quand un ouvrant à l'italienne ne s'ouvre que sur sa propre hauteur (0,31 m
ici) ; le débit de tirage va comme la racine de cette hauteur.

**Ce que valent 3 mesures** : 8 débits, 3 pièces d'une maison, 3 soirs de canicule sans vent, rideaux fermés (que
le guide dit freiner l'air), portes des chambres fermées. Elles disent que, dans ces conditions, les réglages de
Rayflect surestiment le débit d'une fenêtre à l'italienne ; elles ne disent rien d'une fenêtre à la française, du
vent, ni d'un traversant.

### 8.6 Ce qui est un défaut, ce qui n'en est pas

- **Défaut prouvé** : `degrader` refuse un forfait de ponts légitime (8.4). Correction : prendre la résistance sur
  plusieurs couches quand la plus résistante n'en a pas assez (`protections_solaires.py`, qui sert aussi au balcon).
  Faite seulement dans ce cas, aucun chiffre publié ne bouge : seules les études jusqu'ici refusées passent.
- **Incohérence prouvée, effet non tranché** : le plancher bas porte le U de la dalle seule (Upb) contre un sol à
  température imposée, quand la 3CL prescrit Ue (8.1). Corriger demande de choisir un couple (U, température) et de le
  prouver : un banc qui compare le plancher des études à Kiva (déjà prouvé par `verification/dalle.py`) sur quelques
  formes et climats, puis soit Ue de la 3CL (ou ISO 13370) avec une température cohérente, soit Kiva dans les études.
  Fichiers touchés : `src/rayflect/hypotheses.py` (u_plancher par défaut), `src/rayflect/exterieur.py` (sol par
  défaut), leurs essais ; chiffres qui bougeraient : tous ceux qui ont un plancher bas par défaut, dont le tableau de
  `docs/INSTALLATION.md` §4 (froid tel quel +36 % si l'on passait à ISO contre 18 °C, 8.3), l'étude de démonstration,
  les exemples de `exemples/`, les bancs qui gardent les défauts (`verification/poids_des_hypotheses.py`,
  `verification/vraisemblance.py`, `verification/consommations_mesurees.py`).
- **Suite, 19/12/2026** : le banc `verification/plancher_bas` a tranché pour le Ue de la 3CL contre `air_amorti`, devenu
  le défaut d'une étude sans `[sol]` ni local. Sur la West, sa table `[sol]` retirée, ce défaut (dalle de bois au
  tableau du terre-plein, Ue 0,54) rend au rez-de-chaussée +0,35 K d'écart moyen et 0,92 K quadratique, à l'étage
  +0,45 K et 0,77 K [M : `plancher_bas.py --loughborough`] ; la base de la partie 7, qui donne son `[sol]`, ne bouge
  pas.
- **Pas un défaut prouvé** : le débit des fenêtres (8.5), 3 mesures d'un seul type d'ouvrant ; la piste (hauteur de
  tirage d'un ouvrant à l'italienne) vaut un banc à part.
- **Pas un défaut de Rayflect** : l'écart du rez-de-chaussée de la partie 7, qui vient du couple choisi par le plan ;
  avec le défaut de Rayflect, la West tient l'écart moyen aux 2 niveaux (8.3).
