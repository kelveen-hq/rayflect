# Feuille de route

> **Où suivre ce qui est prévu.** Ce document est le plan détaillé, branche par branche. Ce qui avance se suit en
> ligne :
>
> - les [tickets](../../../issues) du dépôt, dont ceux marqués « good first issue »
>   pour un premier pas ;
> - le jalon public [« 0.4.0 »](../../../milestone/1) ;
> - le jalon public [« Calculé contre mesuré »](../../../milestone/2) ;
> - les [Discussions](../../../discussions), pour une idée encore floue.
>
> Le journal de ce qui est publié est dans [CHANGELOG.md](../CHANGELOG.md).

Ce document liste les branches de travail qui ne sont pas encore faites. Pour chacune : ce qu'elle doit
apporter, par quel moyen, ce qui a déjà été vérifié, et ce qui reste inconnu. Une branche n'est pas une
promesse : tant qu'elle est ici, elle n'est pas dans le code.

Repères : **mesuré** veut dire essayé pour de bon, avec la date ; **non essayé** veut dire que le moyen est
connu mais que personne ne l'a encore fait tourner ici.

## Ce que d'autres outils ouverts nous apprennent (noté le 10/12/2026, non essayé)

Des outils libres voisins sont parus récemment. Ce qu'on en retient pour Rayflect, et ce qu'on laisse :

- **Un serveur pour assistants** : EnergyPlus-MCP (LBNL) et OpenStudio-MCP (NLR) existent ; les lire avant d'écrire
  le nôtre, qui travaillerait sur le fichier d'étude et le compte rendu. Ticket [12](../../../issues/12).
- **Une note de confiance sur les entrées** d'un relevé par adresse, à la manière de BatExplore, pondérée par le
  poids mesuré de chaque entrée. Ticket [17](../../../issues/17).
- **Lire une emprise en GeoJSON**, le format des données ouvertes de bâtiments et des outils de quartier comme
  Buildings.city. Ticket [18](../../../issues/18). Fait le 10/12/2026 (`io/depuis_geojson`) : un seul bâtiment par
  relevé, le même bâtiment commun que par adresse ; le quartier reste laissé de côté.
- **Dire quel niveau de détail suffit pour quelle question**, comme le fait le guide « How deep should your twin
  go? » pour les jumeaux numériques. Ticket [19](../../../issues/19).
- **Laissé de côté** : la simulation de quartier et les archétypes prédits, la détection de défauts en exploitation
  (Open-FDD), les réseaux d'automates (BACnet Studio), l'apprentissage de lois de commande (Sinergym). Rayflect
  sert à choisir en conception, sur un bâtiment. Ces outils deviendraient utiles le jour où l'on confronte le
  calcul à des mesures d'exploitation.

## Ce qui existe aujourd'hui

- Lecture d'une maquette IFC, conversion en bâtiment calculable, zones de façade et noyau.
- Hypothèses d'usage, d'aération et de parois, chacune avec son origine.
- Ponts thermiques de liaison, comptés par défaut depuis le 10/12/2026 (`ponts_thermiques = false` rend l'ancien
  calcul ; rayflect.ponts_thermiques) : les 5 liaisons de la 3CL-DPE 2021, ψ selon le type d'isolation, longueurs lues
  sur la géométrie, posés dans le U des murs ; refends seulement si le nombre de logements est donné ; après 2012,
  bornés par les limites de la RT2012 et de la RE2020 (29/12/2026).
- Protections : casquette, joues, balcon (avec, sur demande, le pont thermique de sa dalle), lames horizontales
  et verticales, lames à 2 positions, lames pilotées, BSO à 4 pilotages dont les occupants réels, store banne et
  store vertical en toile.
- Fermetures existantes : volet roulant, volet battant, persienne, store vénitien extérieur, store intérieur,
  fermées la nuit ou à la chaleur par les occupants ; résistance ajoutée de la 3CL (rayflect.fermetures).
- Végétation : arbres, pergola, plante grimpante, avec un feuillage décrit par son indice foliaire.
- Croissance : un arbre suit la courbe de son essence (tilleul, robinier, platane), une plante grimpante monte
  le long du mur ; une étude compare la même plantation à plusieurs âges.
- Bâtiment décrit par un autre logiciel au format « bâtiment commun » : la provenance de chaque valeur est
  gardée, un niveau peut ne pas être chauffé, une façade peut être mitoyenne.
- Bâtiment par ses chiffres, sans maquette ni plan ; usage réglable (apports, air neuf, horaires, consignes,
  réduit) ; apport de chaleur horaire lu dans un fichier ; point d'extension pour les types d'un autre paquet.
- Le dehors, réglable : température du sol sous le plancher, loi d'échange des parois avec le vent, teinte des
  murs et du toit, albédo du sol (`[lieu] albedo_du_sol`, 0,2 sans cette clé), fichier météo donné ; air neuf à débit réduit hors occupation, en avance et en maintien.
- Besoin de froid rendu en sensible, la vapeur condensée à côté ; air neuf d'une simple flux entrant tel qu'il
  est dehors.
- Données du lieu : d'un nom de ville ou d'une adresse viennent la commune, le département, l'altitude (IGN),
  la zone climatique, la température de base et un terrain proposé. Une adresse trouvée dans une autre ville
  que celle demandée est signalée.
- Puissance à installer : chauffage au jour de base (température à donner, consigne tenue sur la température
  ressentie), pointes de chauffage et de froid de l'année type, par scénario.
- Systèmes réels, à la demande (`systemes`, exemple `exemples/systemes`) : PAC air-eau et air-air au COP de chaque heure,
  appoint, bivalence ; chaudières, effet Joule, réseau de chaleur et poêles par la 3CL-DPE 2021 ; climatiseur à l'EER de
  chaque heure ; puissance de PAC requise par scénario et son écart à la référence (air-eau : régression sur des
  machines certifiées, et à côté la convention de la Th-BCE, un majorant) ; émetteurs par niveau et par pièce.
- Émetteur de chauffage : part rayonnante de l'émetteur type de l'usage, ou donnée ; le rayonnement réchauffe les
  parois et compte dans le besoin de chauffage.
- Variantes de conception : un scénario change le vitrage d'une façade (baies agrandies, bandeau, tout vitré,
  mur plein) ou les parois, et se compare à la maquette.
- Toiture : toit frais (absorption solaire, émissivité, état neuf, vieilli 3 ans ou entretenu ; froid évité, chauffage
  en plus et net de l'année, `toit_frais`, exemple `exemples/toit_frais` ; manque une mesure de ce que rend un
  nettoyage), toiture végétalisée extensive (`toiture_vegetalisee`, fait le 16/12/2026 : modèle d'EnergyPlus, sans
  eau, sous la pluie donnée ou arrosée ; manquent une mesure ouverte sous climat océanique et la conductivité qui suit
  l'eau), photovoltaïque (nappe à plat, rangées inclinées, est-ouest ; production après l'onduleur
  heure par heure, part consommée sur place et surplus, sans batterie : `autoconsommation`, exemple
  `exemples/photovoltaique`). Manquent : la batterie, l'éclairage et les ventilateurs dans la consommation, un tarif
  de rachat lu dans un texte officiel.
- Ventilation mécanique : simple flux, double flux, surventilation de nuit ; réglable scénario par scénario.
- Capteur solaire à air en façade, non vitré, tôle perforée ou pleine (à l'essai) : l'air neuf préchauffé, calculé
  heure par heure après le calcul du bâtiment, chauffage évité borné par le besoin de chaque heure
  (`capteur_solaire_a_air`, exemple `exemples/capteur_solaire_a_air`, face à la double flux). Manquent : une mesure indépendante de la tôle
  pleine, l'effet du capteur sur le mur qu'il recouvre, la chaleur stockée d'une heure sur l'autre, la surchauffe
  d'été de la lame, le rafraîchissement de nuit, le préchauffage d'une pompe à chaleur.
- Ventilation naturelle : un scénario dit quelles fenêtres s'ouvrent, à quelles heures, et si la pièce est
  traversante. Le débit vient du vent et du tirage, ouvrant par ouvrant.
- Mur Trombe à lame fermée, en allège, avec tablette ou ouverture d'été ; rejoué contre une cellule mesurée.
- Serre accolée non chauffée (`serre`) : façade couverte, ouverture au-dessus d'un seuil, store d'été, air de la serre en borne haute ;
  rejouée sur le cas 960 de la norme ANSI/ASHRAE 140.
- Sondes géothermiques : un champ posé sur les besoins d'un scénario, la température de l'eau suivie sur
  plusieurs années.
- Environnement : bâtiments voisins de la BD TOPO de l'IGN, calage de la maquette sur la carte.
- Bâtiment depuis une adresse (`rayflect releve --adresse`) : contour, hauteur, étages, usage, date et murs
  mitoyens lus dans la BD TOPO, le RNB et la BDNB, écrits en bâtiment commun ; voir la branche 5 quinquies.
- Lumière du jour au centre de chaque zone et à 1 m de sa façade la plus vitrée ; trop de lumière et éblouissement.
- Vérification : 13 cas de la norme ANSI/ASHRAE 140 (masques, ventilation de nuit, serre), 16 cas de dalle,
  le débit des ouvrants et la réponse thermique d'une sonde contre leurs formules.
- Calculé contre mesuré : 30 bâtiments réels de Gironde (15 immeubles en chaufferie gaz, 15 bureaux au gaz) décrits
  par leurs chiffres publics de la BDNB et calculés sur l'année réelle de leur relevé ; le banc ne tient pas son
  critère (voir la branche 6).

## Branche 0 : une météo qui dise vrai sur l'été

**Constat, mesuré le 15/11/2026.** La météo vient aujourd'hui de l'année type de PVGIS. Trois limites :

- Elle assemble 12 mois pris dans des années différentes, choisis pour le soleil. À Lille, le mois de juillet
  retenu est celui de 2011 : 15,8 °C de moyenne, plus froid que le mois de juin retenu (19,3 °C).
- Près de la mer, les maximums d'été sont écrêtés : 25,8 °C de maximum moyen en juillet sur le port de
  Marseille, contre 30,1 °C à Aix-en-Provence.
- Un fichier sur 7 était défectueux : rayonnement du ciel de 13 W/m² au lieu d'environ 320. Le contrôle et la
  réparation sont faits (`io/meteo`).
- Son horloge n'était pas celle qu'EnergyPlus lit (mesuré le 29/11/2026) : le rayonnement est un relevé du satellite
  à HH:10 en temps universel, placé 0,65 h après le milieu de l'heure qu'EnergyPlus lui prête à Bordeaux ; les autres
  grandeurs suivent un décalage d'heures entières propre au point, juste à Bordeaux et à Lisbonne, en retard d'1 heure à
  Athènes. Depuis le 01/12/2026, l'année type est demandée au format JSON, en temps universel, et écrite en heure
  normale du lieu par Rayflect (`io/meteo.annee_type`) : l'horloge est connue par construction, plus devinée sur la
  course du soleil. Le rayonnement tombe à moins de 0,1 h du soleil d'EnergyPlus, comme celui des années réelles
  d'ERA5. À Bordeaux et à Athènes, l'année écrite coïncide avec l'ancienne réécriture aux arrondis près, la rosée des
  changements de mois mise à part ; l'étude du guide bouge d'1 heure au-dessus de 26 °C au plus (le vent du JSON a 1
  décimale de plus ; mesuré avec PVGIS 5.2 le 01/12/2026). Le fuseau vient encore de la ligne LOCATION du fichier EPW
  de PVGIS. Depuis le 01/12/2026, l'année type vient de PVGIS 5.3 (SARAH3, 2005 à 2023) : voir la limite suivante.
- **Une année type est un tirage de 12 mois (mesuré le 01/12/2026).** Passer de PVGIS 5.2 (SARAH2, 2005 à 2020) à
  PVGIS 5.3 (SARAH3, 2005 à 2023) a déplacé le chauffage de l'étude du guide (bureaux à Bordeaux, « tel quel ») de
  20 941 à 17 436 kWh, soit −17 %, et les degrés-heures du niveau 1 de 941 à 780 °C.h, sans changer le classement
  des scénarios. L'écart vient du tirage des 12 mois, pas d'une tendance : décembre 2005 à 4,0 °C est remplacé par
  décembre 2022 à 8,2 °C, et à Strasbourg les degrés-jours montent de 5,4 %. Les chiffres absolus sous l'année type
  se lisent donc comme un ordre de grandeur ; ce sont les scénarios, comparés entre eux, qui portent l'information.
  Jouer des années réelles (`climat = 2022`, `"ete_le_plus_chaud"`) donne la dispersion. Le cache de météo sépare les
  versions de PVGIS (noms « tmy53 » et « pvgis53 », marque d'en-tête « v3 ») : les fichiers de la 5.2 restent dans
  le cache sans jamais être lus.

**Ce que la branche doit faire.** Calculer sur des années réelles, dont un été chaud, et dire sur quelle
année porte chaque résultat. Une année type reste bonne pour comparer des protections entre elles.

**Fait (23/11/2026, `io/climats`).** Une année réelle d'ERA5 (Copernicus) par Open-Meteo, l'été le plus chaud depuis
2000, et le climat 2040-2049 : l'année type déformée par la méthode de Belcher avec les écarts de 7 modèles CMIP6.
Une étude se rejoue sous plusieurs climats et les compare (`[lieu] climat = [...]`). À Bordeaux, l'été le plus chaud
depuis 2000 est celui de 2003 (23,7 °C de moyenne de juin à août, contre 21,9 °C dans l'année type) ; celui de
2040-2049 gagne +1,6 °C en moyenne des modèles, de +1,1 à +2,9 °C selon le modèle.

L'humidité relative, le soleil et le vent sont déformés comme la température. « futur_chaud » décale l'été réel le
plus chaud depuis 2000 vers 2040-2049 : une canicule réelle dans le climat qui vient.

**Ce qui reste.** L'API climatique s'arrête au 1er janvier 2050 : rien pour 2070 ou 2100. L'îlot de chaleur urbain
n'est pas compté : une réanalyse de 11 km voit la campagne autour de la ville autant que la ville. Ajouter à l'année
type l'écart moyen mesuré centre moins aéroport a été essayé le 16/12/2026 et n'est pas retenu : l'année type n'est pas
l'aéroport (plus chaude la nuit dans 4 villes sur 6, plus fraîche l'après-midi dans 5), la correction compte 2 fois la
nuit dans 3 villes sur 5 et n'améliore l'écart au centre que dans 11 cas sur 19 ([M] :
`verification/ilot_de_chaleur/LISEZMOI.md`, partie 8). Piste ouverte : recaler l'année type sur la station proche par
l'écart station moins ERA5 de la même source, heure par heure (non essayé). Depuis le 17/12/2026, en option,
`climat = "type_mesuree"` fait une année type de 12 mois mesurés par Météo-France de 2010 à 2024 (EN ISO 15927-4, d'après
ses résumés), température de la station proche : écart moyen à la moyenne des années de 16 % contre 42 % pour PVGIS
sur 6 villes ([M] : `verification/annee_type_mesuree.py`) ; elle sous-estime encore les degrés-heures dans 4 villes sur
6. Reste : le texte de la norme à lire ; les départements sans station complète de 10 ans. Les données
d'Open-Meteo sont gratuites pour un usage non commercial seulement, et limitées en volume par heure.

**L'heure des occupants (fait le 29/11/2026, `horloge`).** La météo et le soleil sont à l'heure normale ; les
occupants vivent à l'heure légale, heure d'été comprise, et ferment les 11 jours fériés du code du travail (bureau,
enseignement). Ce qui reste : l'heure d'été d'EnergyPlus passe à minuit, pas à 2 h ; elle ne se déduit seule qu'en
France métropolitaine (ailleurs, `[lieu] fuseau`) ; les jours fériés ne sont connus que pour la France, sans ceux de
l'outre-mer ; les vacances scolaires ferment l'école depuis le 10/12/2026 (zones A, B et C, de 2017-2018 à
2026-2027), mais ni en Corse ni en outre-mer, qui ont leur propre calendrier.

**L'année du calendrier (fait le 29/11/2026, `horloge`).** Les week-ends, les jours fériés et l'heure d'été suivent
l'année de la météo quand elle en a une seule (année réelle, été le plus chaud, ce même été vers 2040-2049), sinon la
convention de Honeybee, 2017 ; `[lieu] annee_du_calendrier` la donne. EnergyPlus joue cette année (une année
ordinaire au 1er mars au même jour pour une année bissextile, janvier et février rattrapés dans les plannings). Ce
qui reste : une année bissextile garde 365 jours, le 29 février retiré comme de la météo ; l'année type reste à 2017,
faute de calendrier réel ; un fichier `meteo` donné n'a son année que si toutes ses heures et son en-tête la disent ;
la constante `horloge.CALENDRIER_DE_LA_METEO` revient à « toujours 2017 ».

**Ce que pèse le choix de l'année sous l'année type (mesuré le 29/11/2026 avec PVGIS 5.2, remesuré le 01/12/2026
avec PVGIS 5.3).** À météo identique, le seul calendrier déplace les degrés-heures : l'étude du guide (bureaux à
Bordeaux) donnait 941 °C.h dans la pièce la plus chaude avec le calendrier de 2017, 1 030 avec celui de 2019 (PVGIS
5.2), soit près de 10 % ; avec PVGIS 5.3 elle donne 780 °C.h avec 2017, 820 avec 2019, soit +5 %, selon que les jours
les plus chauds tombent en semaine ou le week-end ; le chauffage, lui, bouge de moins de 1 % sous la 5.2 et de +1,0 %
sous la 5.3 (17 436 puis 17 611 kWh). Ce n'est pas une erreur mais une incertitude du
calcul, propre à toute année type, que le compte rendu ne dit pas encore. Moyen envisagé : jouer l'année type sous
2 ou 3 calendriers et rendre l'écart, ou au moins le signaler dans le compte rendu à côté des degrés-heures.

### Deux sources à éprouver (noté le 10/12/2026)

- **Les années réelles sans restriction d'usage** (ticket [15](../../../issues/15), essayé le 12/12/2026). ERA5 à la
  source ne se lit pas sans compte : le Climate Data Store (`cdsapi`) demande un compte, un jeton et l'accord aux
  conditions du jeu [S : cds.climate.copernicus.eu/how-to-api] ; l'Earth Data Hub de Destination Earth a toutes les
  variables d'un fichier météo, infrarouge compris, mais demande une clé personnelle, avec des quotas, et xarray, zarr,
  dask et aiohttp [S : earthdatahub.destine.eu/getting-started]. Le miroir ARCO-ERA5 de Google se lit sans compte,
  mais il est découpé heure par heure sur le globe entier : 1,7 à 2,3 Mo par heure et par grandeur [M], de l'ordre de
  140 Go pour 1 point, 1 an et 7 grandeurs [H]. **Fait** : `[lieu] source_de_l_annee_reelle = "station"`
  (`io/annee_mesuree`) prend une année réelle à la station Météo-France la plus proche (Licence Ouverte 2.0),
  complétée par NASA POWER (CC BY 4.0, usage commercial non écrit en toutes lettres) pour le partage direct / diffus
  et le rayonnement du ciel ; Open-Meteo reste le défaut. Mesuré en 2022 contre Open-Meteo (`verification/annee_mesuree.py`) :
  le global annuel tient à 1 % près dans les 3 villes, la température moyenne à 0,8 °C près ; les degrés-heures
  au-dessus de 26 °C non : 3 537 contre 3 448 à Bordeaux, 2 250 contre 1 102 à Strasbourg, 5 073 contre 3 094 à
  Marseille [M]. Seul, POWER surestime la chaleur de Bordeaux 2022 de 27 % contre la station (4 485 °C.h) [M] : il
  ne sert que pour le partage du soleil. **Ce qui reste** : une station voit son terrain (Marignane est à 20 km de
  Marseille, Marseille-Observatoire, sans rayonnement, mesure 3 746 °C.h) ; seul le département du lieu est cherché ;
  ni l'altitude ni l'îlot de chaleur ne sont corrigés ; l'été le plus chaud et le climat de 2040 restent sur
  Open-Meteo.
- **Un climat futur simulé heure par heure** : les années du jumeau numérique du climat de Destination Earth (5 à
  10 km), au lieu d'une année réelle décalée dont les vagues de chaleur gardent la forme. Inconnu : pas de temps,
  scénario, horizon, licence, biais sur le passé. À comparer d'abord à la méthode actuelle sur un même bâtiment.
  Ticket [16](../../../issues/16).

## Le mur végétalisé (fait le 23/11/2026, `vegetation.MurVegetal`)

Des modules plantés à 5 cm des murs pleins : leur ombre opaque, la résistance mesurée en caisson chaud (0,155 m².K/W
lame ventilée, 0,35 fermée), et le mur qui voit le dos des modules plutôt que le ciel [S : Weinläder et al., EuroSun
2024]. À Bordeaux, mur sud d'absorption 0,6, peu isolé : degrés-heures de 260 à 210, chauffage +4 % ; un enduit
clair fait mieux l'été (130) et perd plus l'hiver.

**L'évaporation (fait le 23/11/2026, `evaporation`).** L'eau évaporée heure par heure, par la méthode de Hoffmann et al.
(HESS 2023, Penman-Monteith verticalisé, validé sur lysimètre), donne la température des modules que voit le mur. À
Bordeaux, mur sud : 2,8 L par m² et par jour l'été, dans les 2,5 à 5 L mesurés sur des murs arrosés ; degrés-heures de
232 sans arrosage à 215 arrosé.

**La confrontation au banc de Würzburg (24/11/2026, `verification/mur_vegetal_wurzburg.py`).** Les mêmes murs, la
météo réelle d'ERA5, les mêmes périodes, comparées en écarts absolus de gains (le rapport de gains a été abandonné : le
−35 % de l'enduit clair est un rapport du printemps appliqué à l'été, et un rapport est dominé par le flux qui ne vient
pas du soleil). L'hiver tient (U effectif +8 % pour −4 à +16 % mesurés). L'été, enduit moyen moins mur végétalisé :
1,25 MJ/m² calculés contre 1,65 à 2,37 mesurés, donc en dessous, du côté prudent. Le printemps, la seule période où
l'enduit clair a été mesuré : 0,41 calculés contre 0,93 et 1,10 mesurés, 2,3 fois trop peu. Le mur végétalisé n'est pas
validé l'été : il est non invalidé, et testable seulement en écart absolu. Le soleil reçu par la façade est surestimé de
15 à 24 % face au pyranomètre du banc, cause non tranchée.

**Ce qui reste.** Comprendre l'écart de printemps du mur nu et le soleil sur la façade (les données horaires du banc, auprès du projet U-green du CAE de
Würzburg, trancheraient) ; l'épaisseur du substrat derrière le feuillage ; le rayonnement de grande longueur d'onde du
couvert ; le vent de la rue ; la pluie ; les ponts thermiques des fixations ; le carbone des modules (carbone_kg).

## Branche 1 : la végétation existante autour du bâtiment, en France

**Ce qu'elle doit faire.** Trouver d'elle-même les arbres et les haies qui ombrent le bâtiment, au lieu de
les faire saisir un par un.

**Par quel moyen.**

| Donnée | Source | État |
|---|---|---|
| Emprise des bois et des haies, feuillus ou conifères | BD TOPO de l'IGN, couche `zone_de_vegetation` | Mesuré le 15/11/2026 : 13 objets dans 200 m autour d'un parc de Bordeaux (9 haies, 2 bois, 2 forêts dont 1 de feuillus). La nature distingue feuillus, conifères et mixte, ce qui donne caduc ou persistant. **Aucune hauteur.** |
| Hauteur de la végétation | Modèle numérique de hauteur tiré du LiDAR HD de l'IGN | Non essayé. C'est une image, pas une liste d'objets : il faut la lire sous chaque emprise. |
| Arbres de rue, un par un | Inventaires publiés par les villes sur data.gouv.fr | Non essayé. Un jeu par ville, chacun avec ses champs : hauteur, essence et diamètre n'y sont pas toujours. |

**Ce qui reste inconnu.** L'indice foliaire par essence : le catalogue actuel porte des ordres de grandeur
non sourcés. La densité réelle d'une haie ou d'un bois vu de côté.

## Branche 2 : l'Europe

**Ce qu'elle doit faire.** Rendre le même service hors de France : météo, voisins, hypothèses du pays.

**Est-ce faisable ?** Oui, mais de façon inégale, et pays par pays pour la qualité.

| Sujet | Moyen | État |
|---|---|---|
| Météo | PVGIS couvre déjà toute l'Europe | Fait : la chaîne prend la météo à la position de la maquette, où qu'elle soit. |
| Lecture des maquettes | L'IFC est un format international | Fait : les maquettes d'essai sont allemandes et américaines. |
| Bâtiments voisins, en direct | OpenStreetMap par le service Overpass, gratuit, sans clé, licence ODbL | Mesuré le 23/08/2026 sur un carré de 180 m au centre de 6 villes : 55 bâtiments à Bordeaux dont 10 avec hauteur, 114 à Bruxelles dont 13, 17 à Madrid dont 6, 35 à Lisbonne dont 2, mais 2 à Berlin et 3 à Milan. Réponse en 1,4 à 9,3 secondes. La hauteur manque le plus souvent. |
| Bâtiments voisins, en base | EUBUCCO : 322 millions de bâtiments de l'Union, de la Norvège, de la Suisse et du Royaume-Uni, avec type, hauteur, étages et année ; licence ODbL pour l'essentiel | Non branché. C'est un téléchargement, pas un service : il faut un serveur, ou n'extraire que les pays visés. |
| Bâtiments voisins, par pays | Registres nationaux ouverts, que la directive européenne sur les données ouvertes oblige à publier | Non essayé hors de France. Le chemin le plus solide, mais une intégration par pays. |
| Hypothèses du pays | Typologies nationales de bâtiments du projet européen TABULA / EPISCOPE pour les parois par période ; réglementations nationales pour les consignes et les débits d'air | Non fait. Les valeurs actuelles sont françaises, et celles des parois ne sont pas sourcées. |
| Règles de calcul | Profondeur de la zone éclairée par le jour : même formule en France, en Allemagne, au Luxembourg et dans la norme européenne ; 6 m au Royaume-Uni et en Irlande ; 5 m en Espagne | Fait pour la formule européenne. Les autres sont relevées dans le code, pas encore sélectionnables par pays. |

**La règle à tenir.** Un voisin sans hauteur connue n'est pas repris comme masque, et il est compté dans ce
qui manque. Deux bâtiments trouvés au centre d'une grande ville ne sont pas un résultat mais une absence de
données, et l'outil doit le dire.

**Ordre proposé.** 1. Une interface commune « source de voisins », avec la BD TOPO en France et Overpass
ailleurs en repli. 2. EUBUCCO pour un premier pays, extrait une fois. 3. Les hypothèses nationales, pays
par pays.

## Branche 3 : la lecture des maquettes réelles

- Les murs-rideaux, qui ne sont pas des fenêtres dans l'IFC : relever leur vitrage.
- Les fenêtres de toit et les toits en pente d'une maquette, aujourd'hui ignorés ou aplatis. Un bâtiment décrit par
  ses chiffres les a depuis le ticket 20 (`[batiment.toit]`, toit à 2 pans sans débord, et `paroi = "toit"`).
- Les cours intérieures.
- Un essai sur des maquettes d'architectes français. Cherché le 15/11/2026 : aucun portail public français ne
  publie de maquette IFC de bâtiment en téléchargement direct. Essayées à la place : des bureaux à
  Aix-la-Chapelle et à Tallinn, des logements à Tallinn, sous licence ouverte. Elles ont révélé 4 défauts,
  corrigés : le zéro du bâtiment décalé de l'altitude du terrain, les niveaux sans locaux, les murs qui ne
  ferment pas, le niveau de toiture pris pour un étage.
- Les fenêtres dont la géométrie ne se lit pas, et celles qu'aucun mur du volume simplifié ne porte : 9 baies
  sur 66 sur les bureaux de Tallinn.
- Une extension pour SketchUp.

### Les plans DXF

`io/lecture_dxf` lit un plan par niveau et en tire le même relevé qu'une maquette. Éprouvé le 15/11/2026 sur 13
plans publics pris au hasard : maisons nord-américaines, bâtiments universitaires brésiliens dont un sur 3
niveaux, logements coréens, une villa à terrasses, des plans produits par des générateurs.

| Sans aucun réglage | Plans |
|---|---|
| Lus juste | 3 |
| Lus avec un écart, signalé | 4 (murs en partie sur un calque non reconnu, murets pris dans le contour, planche à plusieurs dessins) |
| Refusés avec la marche à suivre | 6 (calques au nom inconnu, unité écrite fausse) |

« Juste » veut dire : contour et baies conformes au dessin, jugés à l'œil sur une planche de contrôle.
Une fois les calques ou l'unité nommés comme le message le demande, 12 sur 13 sont lus juste. Le 13e est une
planche qui porte plusieurs dessins : le lecteur en garde un seul et le dit. Aucun des 3 bâtiments
universitaires n'a de calque de baies : leurs fenêtres ne peuvent pas être lues.

Ce que ces plans ont appris, et qui est traité : une unité écrite fausse dans le fichier, des calques qui
mêlent portes et fenêtres, des abréviations de calque (A-WIN), un bloc à l'échelle nulle qui faisait tomber la
lecture, un trait perdu qui laissait une épine au contour, des murs interrompus sur plus de 3 m, et le cas le
plus traître : un contour incomplet que seules des baies restées dehors trahissent. Reste à faire :

- Un essai sur des plans d'architectes français, avec leurs noms de calques.
- Les cours intérieures et les bâtiments en plusieurs corps : seul le plus grand contour est gardé.
- Les planches qui portent plusieurs dessins : choisir le bon, ou les séparer.
- Les plans dont tout est sur un seul calque : leurs fenêtres ne se distinguent pas des murs.
- Les baies sans calque à elles, à reconnaître aux interruptions des murs.
- Les portes vitrées, les murs-rideaux dessinés d'un seul trait.
- Le calage entre les plans de 2 niveaux qui ne partagent pas le même repère.
- Les hauteurs lues dans une coupe ou une façade, aujourd'hui données à la main.
- Le DWG, qui demande un convertisseur ; le PDF vectoriel, qui n'a pas de calques sûrs.

## Branche 4 : la bibliothèque de composants

Ce qui manque, avec le moyen connu :

| Composant | Moyen dans le moteur de calcul |
|---|---|
| Toiles mesurées | Les stores en toile prennent des valeurs génériques du jeu de données d'EnergyPlus : aucune mesure de toile (EN 410, EN 14500) n'a été lue |
| Classes 1 à 3 de NF EN 13125 | La norme n'a pas été lue : seules les classes 4 et 5 se calculent (forme des règles Th-bât) ; sinon `delta_r` |
| Lumière du jour derrière une toile ou une persienne | Juste depuis le ticket [5](../../../issues/5) (10/12/2026) : calculée baie ouverte, corrigée heure par heure de ce que la fermeture arrête. Reste : la transmission lumineuse d'un tablier ajouré ou d'une toile est prise égale à sa transmission solaire, la même à toute incidence ; une mesure (EN 410) la remplacerait |
| Coffre de volet roulant | Son pont thermique et ses fuites d'air ne sont pas comptés |
| Balcon sur un mur isolé par l'extérieur | Aucun ψ lu pour une dalle qui traverse l'isolant : il se donne |
| Vitrage à contrôle solaire, film, vitrage électrochrome | Changement de vitrage, fixe ou piloté |
| Résille, tôle perforée, moucharabieh | Masque à transparence constante, ou store à lames fines |
| Double peau | Zone tampon vitrée devant la façade |
| Toiture végétalisée | Fait le 16/12/2026 (`toiture_vegetalisee`), Material:RoofVegetation d'EnergyPlus |
| Ombrière de parking, auvent détaché | Masque détaché, avec ou sans photovoltaïque |

## Branche 5 : ce que la physique ne couvre pas encore

- La fraîcheur que donne la végétation par évaporation : bornée le 17/12/2026, non comptée (`vegetation`, « La
  fraîcheur des plantes »). Feuilles : mesurées plus chaudes que l'air au soleil ; l'évaporation d'une grimpante, même
  3 à 4 fois trop forte, gagne 8 °C.h sur 273. Air : 1,1 K plus frais le jour autour de tout le bâtiment ferait
  511 → 378 °C.h ; un effet de rue, hors du calcul du bâtiment.
  Reste : une mesure ouverte de la vigne vierge l'hiver (le mur derrière les branches nues).
- Le soleil diffus d'hiver derrière une plante nue (grimpante, pergola, arbre caduc) : caché comme en été par le calcul
  des ombres par défaut d'EnergyPlus. Mesuré le 17/12/2026, non corrigé : le besoin de chauffage est surestimé de 2 à
  4 % (365 à 940 kWh sur un bureau à Bordeaux), le confort d'été n'est pas touché ; dit au compte rendu. Le calcul
  détaillé (DetailedSkyDiffuseModeling) ne corrige pas seul : il rend le ciel entier en infrarouge à toutes les
  surfaces dès qu'un masque varie (voisins, toit et mur sous l'arbre, baies). Voie propre : le calcul détaillé, et
  chaque surface remise à son facteur de vue du ciel par SurfaceProperty:LocalEnvironment, ce que rayflect devrait
  alors calculer lui-même.
- Le ventilateur de plafond (fait le 16/12/2026, `ventilateur_de_plafond`) : relèvement de NF EN 16798-1, lue par sa
  transcription ouverte. Restent : la relation vitesse-relèvement de la Th-BCE 2020 (§8.32), dont le texte officiel
  n'a pas pu être ouvert ; sa marche à hystérésis et à 60 % du débit ; une marche par les occupants, faute d'une part
  mesurée de ceux qui l'allument ; la vitesse au poste tirée du débit de l'appareil ; une place dans la palette des
  propositions, qui demande d'y lire les degrés-heures avec l'air en mouvement.
- L'indice foliaire selon l'âge : il garde sa valeur d'adulte. La seule mesure trouvée dit qu'il double chez
  le tilleul entre moins de 20 ans et 60 à 80 ans, et ne bouge pas chez le platane ; un jeune tilleul fait donc
  une ombre moins dense que celle calculée.
- La croissance d'une pergola, et celle des essences sans courbe lue : érable, févier, pin. La base de
  McPherson et al. 2016 (USDA, PSW-GTR-253) les donnerait ; elle n'a pas pu être lue.
- Des courbes de croissance mesurées en France : celles du catalogue viennent de Bavière et de Copenhague.
- Les cadres et les ponts thermiques propres à un mur-rideau : une façade passée en tout vitré garde le
  vitrage de l'étude.
- La lumière point par point et l'éblouissement de la norme (DGP), qui demandent Radiance. L'indice DGI
  d'EnergyPlus baisse devant une très grande baie : il ne compare pas des parts de vitrage.
- Le thermostat réel, qui sent un peu l'air et un peu les parois selon l'émetteur : l'étude choisit entre
  les 2 bornes, `consigne = "air"` ou `"ressentie"`.
- L'émetteur de chauffage (fait le 29/11/2026, `emetteur`) : sa part rayonnante est une entrée, avec l'émetteur type
  de l'usage par défaut. Restent : les parts de la norme EN 15316-2 ou de l'ISO 52016-1, non lues (celles du dépôt
  sont de niveau guide) ; une répartition du parc par usage, qui manque (l'émetteur type est un jugement) ; la
  place de l'émetteur dans la pièce (le rayonnement est réparti au prorata des aires, sous la baie il chaufferait
  surtout l'allège et la vitre) ; l'inertie propre d'un radiateur à eau ou d'un plancher chauffant, et sa
  régulation (le radiateur du modèle répond à la demande sans retard, le système idéal reprenant ce que le
  rayonnement n'a pas encore rendu à l'air). Les usages santé et activité sont câblés (30/11/2026) : radiateurs à
  eau pour la santé, aérothermes ou roof-top (soufflage) pour le local d'activité ; ses tubes radiants restent une
  variante à donner (`emetteur = "tubes_radiants"`).
- Les usages santé et local d'activité (30/11/2026, scénarios RE2020 des usages 19 et 24). Restent : la santé de
  jour ou d'hôpital (usages 20 et 21, plus denses : 0,18 et 0,28 occupant/m² à 105 W) et l'industrie en 3 × 8 h
  (usage 23), qui ne sont pas des usages de Rayflect ; la consigne réduite hors occupation de la RE2020 (18 °C en
  santé, 7 °C en industrie : Th-BCE 2020 p. 25, rangées dans `hypotheses.CONSIGNES_DE_LA_RE2020`), que Rayflect ne
  pose que si l'étude la donne, comme pour les autres usages ; l'eau chaude sanitaire, absente de tous les usages ; la
  dernière semaine de l'année à demi-occupation en industrie.
- La puissance de froid un jour de canicule : la pointe rendue est celle d'un été ordinaire. Un jour de base
  d'été demande que les plannings des protections et des feuillages y soient réglés un par un.
- La température du sol sous la dalle par le calcul (préprocesseur de dalle d'EnergyPlus, ou ISO 13370) : elle
  est donnée, ou, depuis le 19/12/2026, prise par la loi `air_amorti` derrière le Ue de la 3CL du terre-plein, le
  couple le plus proche de Kiva sur le banc `verification/plancher_bas` (chauffage -7 %, froid -13 % en moyenne) ;
  Kiva dans les études reste ouvert (+26 % de temps de calcul mesuré).
- La vapeur d'eau condensée par la climatisation : elle sort d'un air soufflé à 13 °C, réglage par défaut du
  système idéal, et pèse la moitié du froid sensible sur un immeuble de bureaux à Bordeaux. À relier à une
  machine réelle.
- La température extérieure de base lue dans la norme NF P52-612/CN : celle du dépôt vient de recopies qui
  concordent, et porte la mention « à confirmer ». La correction côtière de la norme n'est pas reprise.
- Le terrain autour du bâtiment : il est proposé d'après la population de la commune, faute de mieux. La
  densité bâtie de la BD TOPO, déjà téléchargée pour les voisins, en dirait plus.
- Les données du lieu hors de France : commune, altitude, zone et température de base viennent de sources
  françaises.
- La consommation des ventilateurs et des pompes.
- Une protection à géométrie mobile au-delà d'une lame d'un mètre.

### Climatisation, parois et énergie

Faits le 15/11/2026 : le bâtiment climatisé (besoin de froid en kWh), les parois décrites par l'utilisateur
(place et épaisseur de l'isolant, type de vitrage, inertie), et la conversion des besoins en énergie achetée,
en CO2 et en euros. Les facteurs d'émission sont lus dans l'arrêté du 31 mars 2021 relatif au DPE. Les prix de
l'électricité et du gaz viennent d'Eurostat. Reste à faire :

- Fait le 22/11/2026 : les valeurs par défaut des parois, du vitrage, de l'étanchéité, des matériaux, des
  usages et de l'ouverture des fenêtres sont lues dans des textes publics : méthode 3CL-DPE 2021 (annexe 1 de
  l'arrêté du 31 mars 2021), règles Th-bât 2017 et Th-U Ex 2008, méthode Th-BCE 2020 de la RE2020 (annexe III de
  l'arrêté du 4 août 2021, consolidée en mars 2026). Les études jouées avant cette date sont à rejouer : sur des
  bureaux de 1975 à 1988 à Bordeaux, les heures au-dessus de 26 °C baissent de 13 % et le chauffage monte de
  2 % ; sur ceux de 2006 à 2012, le chauffage est multiplié par 3,4, l'étanchéité par défaut de la 3CL étant bien
  moins bonne que l'ancienne hypothèse.
- Fait le 09/12/2026 : dans une étude climatisée, les fenêtres restent fermées tant qu'il fait plus chaud dehors que
  la consigne de froid de l'heure (rayflect.aeration) ; avant, la règle de la RE2020 les ouvrait jusqu'à 3 °C de plus
  dehors que dedans, climatisation en marche. Sur l'étude du guide à toute heure, le froid du tel quel passe de 7 335
  à 6 886 kWh, celui de la nuit ouverte de 5 338 à 3 540 kWh et sa pointe de 71,4 à 24,2 kW (docs/INSTALLATION.md
  §4). `fenetres_ouvertes_sous_climatisation = true` rend l'ancienne règle. Les études sans climatisation ne changent
  pas d'un octet. La température du dehors d'une pointe est celle qu'EnergyPlus a jouée sur l'heure (rayflect.puissance),
  plus celle du début de l'heure : 28,5 °C au lieu de 27,7 °C sur l'ancienne pointe de la nuit ouverte.
  Rejouées le 13/12/2026 : les contre-études de exemples/toit_frais (2 lectures, climat, isolation, émissivité,
  panneaux photovoltaïques, CSTB).
- Ce qui reste supposé, et pourquoi :
  - la 3CL est écrite pour le logement : rien de publié ne donne de valeurs par défaut pour le tertiaire existant ;
  - la colonne des chauffages « autres » que l'effet Joule, la colonne « immeuble » de la perméabilité, une
    fenêtre battante en PVC, un vitrage d'origine par période : des choix, signalés comme tels ;
  - la zone H2 quand le lieu n'est pas en France métropolitaine ;
  - l'école fermée l'été, quand la RE2020 compte 50 % de présence en juillet et août ;
  - l'air neuf d'un logement (0,5 volume par heure) : la RE2020 prend le débit du système du projet ;
  - la surface d'un logement (60 m²) pour le nombre d'occupants ;
  - le facteur solaire d'un vitrage à contrôle solaire, l'épaisseur des parois lourdes, la teinte des murs et
    du toit ;
  - le rendement des systèmes de chauffage et de climatisation des anciennes clés (`gaz`, `pac`...), à remplacer par
    une installation décrite (`systemes`), et les valeurs des modules de sondes, du mur Trombe, de la végétation et de
    la lecture des plans.
- La consigne réduite longue de la RE2020 pour le chauffage, au-delà de 48 h d'inoccupation (7 °C le week-end d'un
  bureau, Th-BCE 2020 p. 24) : un seul réduit se pose (`chauffage_reduit_c`, 16 °C dans la RE2020 pour une inoccupation
  plus courte). Fait le 07/12/2026 : la climatisation en occupation seule (`froid_reduit_c`, 30 °C hors occupation
  comme la RE2020 avec `"re2020"`). Reste aussi une mise en marche du froid avant l'arrivée des occupants : la relance
  du matin se fait d'un coup, et compte dans la pointe de froid.
- Fait le 09/12/2026 (`systemes`) : les systèmes réels, à la demande, sans rien changer aux études qui gardent les
  anciennes clés (`gaz`, `pac`... au rendement fixe [H]).
  - PAC air-eau : forme du COP de chaque heure par la régression de Ruhnau et al. (Scientific Data, 2019), selon
    l'écart entre le départ d'eau (loi d'eau de radiateurs ou de plancher, ou droite donnée par le départ au jour de
    base) et l'air. PAC air-air : forme de la courbe d'une PAC à détente directe des fichiers d'exemple d'EnergyPlus.
    Pour l'une et l'autre, niveau réglé sur le SCOP donné, sinon sur celui de la 3CL. Puissance qui baisse par grand
    froid (courbe d'EnergyPlus), appoint à effet Joule, température de bivalence, pointe électrique.
  - Fait le 10/12/2026 (ticket 10) : la puissance d'une PAC air-eau selon le dehors ET le départ d'eau suit la
    régression de hplib sur des mesures de certification (modèle générique à vitesse fixe), rapportée à 7 °C dehors et
    35 °C de départ, à chaque heure comme au jour de base ; elle remplace la courbe d'une PAC air-air d'EnergyPlus,
    empruntée [H] (`puissance_par_la_courbe_air_air = true` la rend). À côté, la puissance requise par la matrice par
    défaut de la méthode Th-BCE (2020, §8.23.3.3.1, les mêmes coefficients que la 2012) : la convention réglementaire,
    pénalisante par construction faute d'essai, un majorant (`puissance_par_la_convention = true` la prend pour le
    calcul). Sur l'exemple, voir exemples/systemes.
  - Chaudières gaz et fioul : rendement de génération de la 3CL (§13.2), valeurs par défaut par type et année, profil de
    charge conventionnel pondéré par la surpuissance ; effet Joule, chaudière électrique, réseau de chaleur, poêles ;
    émission, distribution et régulation des tableaux de la 3CL (§12).
  - Climatiseur split, VRV ou groupe d'eau glacée : EER de chaque heure selon le dehors (courbes d'EnergyPlus), niveau
    réglé sur 0,95 × SEER (3CL §10.3).
  - Dimensionnement : la machine est celle de la référence ; chaque scénario rend la puissance de PAC qu'il lui faudrait
    et son écart au premier, et la puissance des émetteurs par niveau et par pièce au jour de base.
  - Le module `services/analysis/pac_model` (COP nominal × 0,57 à -7 °C, 0,37 à -15 °C) n'est pas branché : ses
    facteurs n'ont pas de source lue. Il reste dans le dépôt, sans appelant.
- Fait le 09/12/2026 (`rentabilite`) : le retour sur investissement sur les coûts que l'étude donne
  (`[scenario.cout]`), face au premier scénario : dépense d'énergie évitée (chauffage, climatisation, photovoltaïque,
  capteur solaire à air), gain net, délai simple, valeur actuelle nette si `[energie]` donne le taux d'actualisation et la
  dérive du prix de l'énergie ; à côté, le retour carbone et l'écart de puissance de générateur requise en kW. Aucun
  coût, taux ni dérive supposé. Restent : la valeur résiduelle, les remplacements en cours de vie, la dérive de
  l'entretien, les aides, un prix de machine plus petite (l'écart en kW n'est jamais converti en euros), le retour
  actualisé en années.
- Ce qui reste des systèmes :
  - la régression de Ruhnau vient de données de catalogue de PAC à vitesse fixe (l'article l'écrit) : pas une mesure ;
    elle ne sert plus qu'à la forme ; une PAC à vitesse variable fait mieux à charge partielle. Une campagne de mesure publique (facteurs de performance
    annuels en bâtiment existant) la tiendrait ;
  - le dégivrage de la PAC air-air (modèle séparé d'EnergyPlus, non repris : COP trop haut sous 5 °C environ) ;
  - la charge partielle et les cycles d'une PAC ou d'un climatiseur ; les auxiliaires (pompes, ventilateurs) ;
  - la puissance d'une PAC air-eau : une régression générique (hplib, 40 machines tout-ou-rien) l'estime, une
    convention (Th-BCE) la majore ; la fiche d'essai de la machine retenue (sa matrice de puissance) n'est pas encore
    une clé de l'étude ; la régression n'est lue que de 35 à 55 °C de départ et de -15 à 20 °C dehors (au-delà, la
    valeur du bord du côté prudent, la convention du côté optimiste, avec un saut au bord de 55 °C) ; une PAC à
    vitesse variable n'est pas distinguée ;
  - le dégivrage de la PAC air-eau, que ni la matrice ni la régression ne séparent ;
  - le VRV prend la courbe du split [H] ; la 3CL, écrite pour le logement, règle le niveau de tous les climatiseurs ;
  - les chaudières bois (tableau de la 3CL non repris), les PAC eau-eau et géothermiques (la boucle de `sondes` garde
    un rendement constant), les générateurs d'air chaud et les radiateurs gaz, les cascades de 2 générateurs ;
  - les valeurs de Th-BCE 2020 et de la norme EN 15316 pour le tertiaire, non lues : la 3CL sert à tous les usages ;
  - la taille d'un radiateur à eau à sa température de départ, et l'aire de chaque pièce pour des W/m² ;
  - le photovoltaïque et le capteur solaire à air lisent le rendement saisonnier de la référence, pas celui de chaque
    heure.
- Le prix des autres énergies (fioul, bois, propane, réseau de chaleur) : aucun n'est supposé, il se donne.
- Les facteurs d'émission hors de France, et celui de chaque réseau de chaleur.
- L'électricité produite par des panneaux en toiture, à déduire de l'électricité achetée.
- Les autres usages (éclairage, ventilateurs, eau chaude), pour approcher la facture entière et choisir la
  bonne tranche de prix.

## La fourchette des occupants (fait le 09/12/2026, `fourchette`)

`fourchette_des_occupants = true`, ou `rayflect etude --fourchette` : chaque scénario est joué 3 fois, « jamais »
(personne ne manœuvre), « mesure » (le catalogue `comportements`, la même valeur pour tous les usages), « toujours »
(à chaque occasion). Sont manœuvrés les fenêtres de l'étude, les ouvrants des scénarios et les BSO manuels, rien
d'autre. Le compte rendu et `resultats.json` donnent la valeur mesurée et l'étendue [jamais ; toujours] du chauffage,
du froid, des degrés-heures et des heures au-dessus de 26 °C, et disent si le classement des scénarios tient
(exemples/comportements/fourchette.toml). Ce qui reste :

- **Le jour, la mesure est celle du logement l'été.** Les fenêtres ouvertes 60 % des jours (RENOPTIM, journées
  d'occupation, 4 mois d'été) valent par défaut pour tout usage et toute l'année [H].
- **Le jour des bureaux, en option (ticket [11](../../../issues/11), fait le 10/12/2026, `comportements`,
  `aeration`).** Avec `fourchette_bureaux_loi_de_rijal = true`, un bureau non climatisé joue au point mesuré la loi
  de Rijal et al. 2008 (bureaux d'Oxford et d'Aberdeen, toutes saisons, 35 764 réponses de 219 personnes) : la part
  des fenêtres ouvertes selon la température opérative de la pièce et celle du dehors, évaluée par un programme EMS
  d'EnergyPlus à chaque pas de temps, sans tirage au hasard. Résultat de l'option sur les bureaux du guide à
  Bordeaux : elle ouvre en moyenne 14 % de l'aire ouvrable aux heures d'occupation l'hiver, 47 % en mi-saison, 80 %
  l'été ; le chauffage passe de 20 837 à 31 449 kWh (+51 %), au-dessus du point « toujours », les degrés-heures de
  l'étage de 1204 à 733 °C.h. Ce qui manque pour en faire le défaut, et ses limites :
  - **Une part d'aire ouverte en hiver, sourcée.** La source relève un état ouvert ou fermé, pas un angle : une
    fenêtre « ouverte » l'hiver est souvent un châssis entrebâillé, Rayflect l'ouvre sur toute l'aire ouvrable [H].
    Le chauffage d'hiver en sort en borne haute ; il faudrait une mesure de l'angle ou de l'aire d'ouverture selon la
    saison, en bureaux (le même manque que pour Haldi et Robinson, voir `comportements`).
  - **La bande morte** de l'algorithme complet (±2 K autour de la température de confort adaptatif, où chaque
    fenêtre garde son état) n'est pas jouée : une part d'état n'a pas de mémoire. La jouer demanderait de suivre
    l'état des fenêtres dans le programme EMS, et de choisir comment la traduire en part sans tirage.
  - **Les autres usages** gardent la part du logement l'été (60 % des jours) : aucune mesure lue pour l'enseignement,
    la santé ou le commerce. Un bureau climatisé aussi : la source exclut ses bâtiments climatisés.
  - **Le climat** : la loi est mesurée au Royaume-Uni et jouée sous le climat de l'étude [H].
- **Une distinction par type de bâtiment** : par défaut, seule la population des BSO manuels (logement ou non) en
  fait une ; le jour des bureaux non climatisés en fait une en option (ci-dessus).
- **Un voisin à température donnée** : un mur mitoyen n'échange pas avec le voisin (`io/releve_vers_honeybee`, il
  est adiabatique). Honeybee sait poser une température de l'autre côté (`OtherSideTemperature`), mais constante
  toute l'année ; une température qui suit la saison demande de retoucher l'objet `SurfaceProperty:OtherSideCoefficients`
  d'EnergyPlus (son planning de température). Et la valeur manque : le catalogue a la température mesurée d'une
  chambre l'hiver (CNL2), aucune l'été, aucune pour un voisin de bureaux. Non fait.
- **Un niveau au comportement propre** : un élément `ouvrants` vaut pour tout le bâtiment (un seul par scénario,
  un seul planning `ouvrants_assidus`, toutes les pièces reposées par `aeration.poser`), un BSO manuel de même. Il
  faudrait une clé `niveau` sur ces 2 éléments (comme celle d'un `appareil`), un planning par élément, plusieurs
  `ouvrants` par scénario sur des niveaux disjoints, et un point de la fourchette par élément. Non fait.
- **Une fourchette sous plusieurs climats** se joue (chaque climat a la sienne), mais la comparaison des climats ne
  montre que le point mesuré.
- **Les propositions** (`rayflect proposer`) ne jouent pas la fourchette : la clé y est refusée.

## Branche 5 bis : l'air et le sol, ce qui reste après les lots E et F

État au 19/11/2026. Les lots E (ventilation naturelle) et F (sondes) sont dans le code ; voici ce qu'ils ne
font pas.

**Ventilation naturelle.**

- Le tirage d'un niveau à l'autre (cage d'escalier, atrium, cheminée) et les portes intérieures : ils demandent
  le réseau de flux d'air d'EnergyPlus (`AirflowNetwork`), que Honeybee n'écrit pas dans le fichier. Non essayé.
  Depuis le ticket 26, l'échange par flottabilité à travers une trémie entre 2 niveaux voisins se décrit
  (`[[air_entre_niveaux]]`, Cooper 1989, en mélanges croisés) : sans écart de pression, sans vent, sans l'effet de la
  profondeur de l'ouverture. Le plancher entre 2 niveaux chauffés conduit la chaleur depuis le ticket 30.
- Le débit réel d'une fenêtre : `verification/ouvrants.py` contrôle les formules, pas la réalité. Aucun cas
  normalisé n'existe ; les 15 bâtiments suivis de l'annexe 62 de l'AIE ne sont pas ouverts.
- Jusqu'au 19/11/2026, l'étude sans élément `ouvrants` ouvrait ses fenêtres avec les réglages de Honeybee :
  toute la hauteur de la baie comptée comme hauteur de tirage, coefficient 0,45, aucun vent, soit 3,2 fois le
  débit de tirage des formules [D]. Elle passe maintenant par `rayflect.aeration`. Sur des bureaux de 2 niveaux
  à Bordeaux, fenêtres ouvertes en occupation, les heures au-dessus de 26 °C passent de 409 et 786 par niveau
  à 530 et 875 : les études sans climatisation jouées avant cette date sont à rejouer.
- La pluie, le bruit, la sécurité, et le geste des occupants, remplacés par une règle de température.

**Sondes géothermiques.**

- Une mesure réelle : l'essai en bac à sable de Beier et al. (2011), sonde de 18 m, 1 142 W pendant 52 heures.
  Ses relevés sont publics ; ils ne sont pas dans le dépôt.
- Le rendement de la pompe à chaleur selon la température de l'eau : il est constant.
- Le bâtiment qui sent la boucle : un géocooling dont l'eau revient trop chaude ne rafraîchit plus, et le calcul
  du bâtiment ne le sait pas. Le bilan dit seulement quelle part du froid tombe quand l'eau est assez froide.
- La consommation de la pompe de circulation ; l'eau chaude sanitaire ; une nappe qui s'écoule ; un champ qui
  n'est pas une grille ; les capteurs horizontaux.

## Branche 5 ter : le lot G

**Fait le 19/11/2026 : le mur Trombe à lame fermée** (`rayflect.trombe`). Ce qu'il ne fait pas :

- La lame ventilée vers la pièce : EnergyPlus n'a pas de convection validée pour elle, et le seul jeu de
  mesures ouvert trouvé (cellules d'essai au Chili) ne donne ni débit ni température de surface.
- Le mur ailleurs qu'en allège d'un mur droit : un trumeau entre 2 baies, un mur en biais.
- Un store ou un isolant de nuit devant la vitre ; les ponts thermiques du cadre.
- La preuve dans le dépôt : les mesures de Los Alamos viennent d'une thèse, et le banc ne se joue que si on
  lui donne son texte. Le banc prouve le montage, il distingue mal l'algorithme `TrombeWall` d'une convection
  ordinaire.
- Le soleil suivi à l'intérieur change aussi le bâtiment de référence : une étude qui porte un mur Trombe ne
  rend pas les mêmes chiffres pour « sans » qu'une étude qui n'en porte pas.

**Reste à faire.** Pour chacun : le moyen dans EnergyPlus, la preuve possible, ce que ça coûte.

| Sujet | Moyen | Preuve possible | Ce que ça demande |
|---|---|---|---|
| Matériaux à changement de phase | Une couche de plus côté intérieur, calcul des parois en différences finies, 20 pas par heure | Aucun cas normalisé ; des validations publiées du modèle d'EnergyPlus, non lues | Tous les scénarios d'une étude passent en différences finies, pour rester comparables : un calcul de l'ordre de 15 fois plus long [H, non mesuré]. |
| Cheminée solaire | `ZoneThermalChimney`, une zone vitrée de plus | Aucune trouvée | Sans stratification dans le modèle, le résultat est un ordre de grandeur. |
| Fraîcheur des arbres | Aucun modèle dans EnergyPlus : il faudrait corriger la météo autour du bâtiment | Aucune à l'échelle d'un bâtiment | Un sujet de recherche. Les outils de quartier existants sont sous licence GPL ou MPL. |

Ordre proposé : le changement de phase ensuite. La cheminée solaire et la fraîcheur des arbres n'ont pas de
preuve en vue : à ne pas coder tant qu'il n'y en a pas.

## Branche 5 quater : le bâtiment commun, ce qui n'est pas encore lu

Fait le 20/11/2026 : `io/lecture_batiment_commun` lit la version 1 du format. Ce qu'il dit sans le calculer :

- L'usage de chaque niveau : un niveau chauffé prend l'usage de l'étude. Un atelier chauffé sous des bureaux
  est calculé comme des bureaux.
- Une partie chauffée d'un niveau (`part_chauffee`, `surface_chauffee_m2`) : seul un niveau entier se dit non
  chauffé.
- La teinte des murs et le toit tels qu'ils sont ; les protections déjà posées ; les obstacles dessinés ; le
  masque et le voisin de chaque façade.
- Le détail de chaque baie (type, vitrage, occultation) : le vitrage de l'étude vaut pour toutes.
- Les cours et les corps séparés (`trous_m`, `autres_emprises_m`).
- Ce qui décrit l'étude plutôt que le bâtiment (usage, période, vitrage, inertie, énergie) : le compte rendu
  donne la ligne à écrire dans le fichier d'étude, rien n'est repris d'office.
- Le contrôle complet du schéma : seuls la provenance de chaque valeur et les azimuts sont contrôlés ici.

Hypothèses à sourcer : le plancher entre un niveau non chauffé et ses voisins a 20 cm d'épaisseur sans isolant (le béton
armé est sourcé depuis le 13/12/2026, Th-bât ; l'épaisseur reste [H]) ; le voisin mitoyen est chauffé comme le bâtiment ; un niveau non chauffé n'a aucun apport interne.

Mesuré le 20/11/2026, bureaux sur atelier à Bordeaux, 2 niveaux de 288 m² : dire l'atelier non chauffé baisse
le chauffage du bâtiment de 10 % avec le sol à 18 °C (16 434 à 14 759 kWh), de 16 % avec un sol qui suit l'air
(21 246 à 17 815 kWh). Le chauffage des bureaux seuls monte de 16 % et de 40 % : leur plancher donne sur un
atelier froid. Avant ce lecteur, l'atelier était calculé comme chauffé.

## Branche 5 quinquies : le bâtiment depuis une adresse, ce qui manque

Fait le 09/12/2026 : `io/depuis_adresse` reconstruit le bâtiment d'une adresse française depuis le géocodeur de
l'IGN, le RNB, la BD TOPO et l'API ouverte de la BDNB (Licence Ouverte 2.0, conditions lues le 09/12/2026), sans
clé. Mesuré le même jour sur le numéro de l'hôtel de ville de Mérignac : le RNB y rattache 8 bâtiments, le plus
grand (1 390 m², 11,9 m de haut d'après la BD TOPO) est pris ; la BD TOPO ne dit pas ses étages, la BDNB en dit 3
pour son groupe de bâtiments ; une étude le joue.

Pas fait, ou limites :

- La part vitrée, ticket [9](../../../issues/9). Fait le 10/12/2026 : `pourcentage_surface_baie_vitree_exterieur` du
  DPE représentatif du groupe de la BDNB est repris (lu, à confirmer) ; recalculé sur 32 DPE, c'est baies / (murs
  opaques + baies + portes), le dénominateur de Rayflect. Sans lui, depuis le 20/12/2026 : pour un logement, des baies
  de 1/6 de la surface habitable [S : RT2012, article 20] estimée à emprise × niveaux × un coefficient par type et
  par nombre de niveaux [S : tirage de la BDNB du 20/12/2026, de 0,50 à 0,80], réparties sur les façades libres et
  plafonnées à 1/3 (avant : 0,14 pour une maison, 0,19 pour un logement collectif, de chaque façade) ; 0,2 [H] sinon.
  Reste, pour ce coefficient : ses niveaux sont ceux des fichiers fonciers, pas ceux de la BD TOPO que Rayflect lit
  d'abord (définition non relue, champ non comparé) ; le supplément des maisons de 3 niveaux est tiré dans l'ordre des
  identifiants. Reste : c'est la part
  d'un logement ou de l'immeuble du groupe, la même sur chaque façade libre, et ses baies horizontales y sont
  comptées ; le tertiaire n'a pas de source française (repère américain seulement, voir `docs/DONNEES.md`) ; la
  période pèse peu dans le tirage, elle n'est pas prise.
- Les baies réelles (nombre, place, allège) : le vitrage de chaque façade est réparti en baies régulières.
- Le choix du bâtiment : sans point de l'adresse dans un des bâtiments que le RNB rattache, le plus grand est pris
  [H]. Le point de l'adresse est souvent sur la voie : à Mérignac, à 100 m du bâtiment retenu.
- La BDNB décrit un groupe de bâtiments (une adresse, une parcelle), pas le bâtiment : ses niveaux, son année et
  son vitrage ne servent qu'à défaut de la BD TOPO, et le disent. Son année (2017 à Mérignac) et son vitrage
  (« simple vitrage », d'un DPE) sont à confirmer.
- La définition des champs `hauteur` et `nombre_d_etages` de la BD TOPO n'a pas été relue dans son descriptif de
  contenu (la page de l'IGN redirige ailleurs, le 09/12/2026) : la hauteur est prise comme celle des murs.
- Le paramètre `cle_interop_ban` de l'API du RNB répond mais n'est pas décrit dans sa documentation, lue le
  09/12/2026.
- Réglé le 09/12/2026 : `io/lecture_batiment_commun` orientait un trait de façade en s'éloignant du centre de
  l'emprise, ce qui retournait les façades de l'angle rentrant d'un L ou d'un U (baies vers l'intérieur). Le dehors
  se lit maintenant sur l'emprise orientée ; sur un contour convexe, la normale est la même au bit près, et les
  bâtiments communs des essais relus donnent le même relevé (`tests/test_facades_rentrantes.py`).
- Réglé le 09/12/2026 : un bâtiment commun dont la position est lue ou déduite donne le lieu de l'étude avant le
  point de l'adresse (qui sert encore à la commune) ; des coordonnées données passent toujours avant. Quand le calage
  des voisins échoue malgré tout, le voisin qui a la forme du bâtiment est écarté des masques
  (`environnement.sans_son_double`, `tests/test_lieu_du_batiment_commun.py`).
- Le compte rendu dit la complétude : sur 8 valeurs clés écrites dans `VALEURS_CLES`, combien sont lues dans une
  base, données, déduites, supposées ou absentes, sans pondération. Hôtel de ville de Mérignac : 4 lues, 2 déduites,
  2 supposées ou absentes (usage, vitrage).
- Fait le 10/12/2026 : une note de confiance sur 100 en tête du compte rendu et dans `resultats.json`
  (`io/confiance.py`), pondérée par le poids de chaque valeur clé sur le chauffage ou la surchauffe, et la période
  recoupée par le DPE du groupe de la BDNB. Hôtel de ville de Mérignac : 2017 pour la BDNB, 1948-1974 pour son DPE ; la note passe de 74
  à 49. Les 8 poids sont mesurés par `verification/poids_des_hypotheses.py` (10/12/2026) : sur le chauffage, la
  hauteur d'étage pèse jusqu'à 94 %, l'emprise et les niveaux 62 %, le mur mitoyen 15 %, la part vitrée 11 %
  seulement (les apports du soleil compensent ses pertes en hiver ; elle pèse 19 % sur les degrés-heures), la
  position déplacée de 111 m moins de 1 %. Le poids d'une valeur est le plus grand de ses 2 écarts, chauffage ou
  degrés-heures (décision du 10/12/2026) : l'usage passe ainsi de 0,48 à 1,02 (apports doublés : +102 % de
  surchauffe), la part vitrée de 0,11 à 0,19. Sur des bureaux à Bordeaux : à remesurer sur un logement.
- Le chauffage de la preuve (environ 7 700 kWh par an pour 4 169 m² chauffés, 1,8 kWh/m²) n'est pas un défaut de
  calcul : plateau profond de 1 390 m² par niveau, murs de 2013 à 2020 (U 0,23), et 20,1 W/m² d'apports en
  occupation (RE2020) qui couvrent l'hiver. Mesuré le 09/12/2026, sans voisins ni autre réglage changé : apports
  divisés par 2, 27 637 kWh ; période 1975 à 1988, 65 911 kWh. Les apports ne sont lus nulle part, et l'année
  (2017) vient de la BDNB, qui décrit un groupe de bâtiments : ce sont les 2 valeurs à confirmer d'abord.
- Un bâtiment en plusieurs morceaux : seul le plus grand est repris. Un mur longé en partie par un voisin reste
  libre, avec tout son vitrage, et c'est dit.
- Le toit (genre, pente, teinte), la teinte des murs, l'usage tertiaire précis, le générateur de chauffage : aucune
  de ces bases ne les dit ; ils se demandent.
- Les essais rejouent des réponses enregistrées ; le dépôt n'a pas de marque pour un essai qui sort sur le réseau,
  aucun ne le fait.

## Branche 6 : la vérification

**Fait le 09/12/2026 : un premier banc calculé contre mesuré** (`verification/consommations_mesurees.py`, méthode et
critère écrits avant le calcul dans `verification/consommations_mesurees/LISEZMOI.md`). 30 bâtiments de Gironde tirés
de la BDNB par une règle (empreinte de l'identifiant) : 15 immeubles en chaufferie gaz (gaz relevé des données
locales de l'énergie du SDES), 15 bureaux au gaz (DPE tertiaire sur factures). Chacun décrit à Rayflect par ses seuls
chiffres publics (emprise et contour, niveaux, hauteur, année, usage, générateur, part vitrée du DPE), le reste aux
valeurs par défaut, calculé sur l'année réelle du relevé (ERA5). **Mesuré : le critère ne tient pas.** Médiane du
rapport calculé / mesuré 0,44 (0,34 en logement, 0,61 en bureau, pour 0,80 à 1,25 visés) ; 20 % des bâtiments à ×1,5
(50 % visés) ; quartiles 0,17 et 1,21. L'écart suit la période : avant 1975, médiane 0,64 en logement et 1,48 en
bureau ; en 1975 et après, 0,08 et 0,33. Rayflect calcule 3 à 10 kWh de besoin par m² pour des immeubles de 2008 à
2017 dont le compteur dit 76 à 209 kWh de chauffage par m² habitable.

Causes probables, non mesurées une à une : les valeurs par défaut par période (U et étanchéité de la 3CL), qui écartent
trop les périodes entre elles ; les apports du logement (4,9 W/m² jour et nuit) posés sur tout le plancher brut ; la
consigne de 19 °C ; les pertes d'une chaufferie et de sa boucle, que Rayflect ne connaît pas ; l'eau chaude retirée par
une fourchette [H] ; des relevés de 2020, année de confinement.

**Fait le 10/12/2026 : les causes, une à une** (`verification/consommations_mesurees_variantes.py`, plan écrit avant
le calcul en partie 7 du LISEZMOI). 10 bâtiments du banc (5 logements, 5 bureaux, avant et après 1975, les plus petits
planchers), 6 variantes par les clés d'étude existantes et une à la main (pertes de chaufferie de la 3CL), rien de
changé dans Rayflect. Mesuré : chaque cause seule double au plus le rapport des logements récents (0,07 à 0,15 au
mieux) ; toutes ensemble, ils passent à 0,47, les bureaux récents à 1,09, et 5 bâtiments sur 10 entrent dans le
critère au lieu de 0, avec une consigne de 21 °C et des apports divisés par 2 qui sont des majorants. La rénovation
supposée du bâti ancien éloigne les logements (0,54 à 0,26). Le bilan de 2 immeubles récents montre que toutes leurs
pertes d'hiver, sans aucun apport, font 40 et 56 kWh/m² habitable pour 115 et 71 de chaleur utile au compteur : les
apports (du même ordre que la 3CL) ne suffisent pas à expliquer l'écart. Reste inexpliqué : un facteur 2 sur les
logements récents, et un bureau de 1850 à ×5.

**Ce qui reste du banc.**

- **Fait le 10/12/2026 : les ponts thermiques**, à la demande (`ponts_thermiques`, ψ de la 3CL-DPE 2021 §3.4 lus dans
  la version officielle d'octobre 2021), rejoués sur le sous-banc (partie 8 du LISEZMOI). Mesuré : dans le bâti de
  1975 et après, 27 à 43 % des pertes par l'enveloppe, un besoin de chauffage multiplié par 1,5 à 2,2 ; les logements
  récents passent de 0,07 à 0,12 seuls, de 0,47 à 0,60 avec toutes les autres causes ; 3 bâtiments sur 10 dans le
  critère au lieu de 5 avec « tout ». Devenus le comportement par défaut le 10/12/2026 (décision du propriétaire), la
  hauteur sous plafond du refend corrigée (pièce du modèle moins 20 cm de plancher [H]) ; la base du banc garde
  `ponts_thermiques = false`. Reste à rejouer le banc entier avec les ponts, et les exemples dont les chiffres datent
  d'avant (leur LISEZMOI le dit).
- **Mesuré le 10/12/2026, ticket 7 : 3 pistes côté compteur** pour les logements de 1975 et après
  (`verification/consommations_mesurees_compteur.py`, plan écrit avant en partie 9 du LISEZMOI). Point de départ
  sur main : 0,08 sans ponts (la base du banc), 0,16 avec les ponts par défaut, 0,59 en « tout + g ». L'eau chaude
  conventionnelle de la 3CL-DPE 2021 (§11, §14.1.2, boucle isolée) au lieu de la fourchette [H] relève le rapport des
  récents de 0,59 à 0,67 en « tout + g » (16 à 25 % de l'écart), mais relève autant le bâti ancien ; sa borne haute
  (boucle non isolée, usage dépensier) dépasse le compteur de 8 immeubles sur 13. Le rattachement du point de
  livraison, classé « sûr / douteux » par une règle à défaut (adresses, parcelle), ne départage rien. L'année 2020
  contre 2018 à 2025 n'a pas été jouée : le téléchargement des fichiers du SDES a été refusé sur le poste ; le script
  est prêt. Reste à faire : la piste 3, et R1 sur l'adresse du point de livraison.
- **Mesuré le 10/12/2026, ticket 7 suite : le banc entier en Loire-Atlantique** (`banc_44.json`, mêmes règles, plan
  écrit avant en partie 10 du LISEZMOI). Logements de 1975 et après : 0,46 contre 0,08 en Gironde (anciens 0,86
  contre 0,64 ; bureaux 1,27 contre 0,61 ; ensemble 0,72 contre 0,44). L'écart des récents est en partie propre à la
  Gironde (relevé plus haut et besoin calculé 3 fois plus bas par m² pour les immeubles tirés), en partie commun :
  dans les 2 départements, les récents restent à environ la moitié des anciens. Avec les ponts et l'eau chaude 3CL
  centrale, les récents de Loire-Atlantique passent à 0,99.
- **Rejoué le 24/12/2026, les 60 bâtiments avec les réglages de la 0.7.0** (partie 11 du LISEZMOI). Avec les ponts par
  défaut : médiane 0,53 et 27 % dans le critère en Gironde, 0,90 et 30 % en Loire-Atlantique. Le critère n'est tenu
  dans aucun des 2 ; l'écart suit toujours la période de construction.
- Le périmètre du compteur : vérifier qu'un point de livraison de chaufferie ne sert que le bâtiment du groupe BDNB
  (règle à défaut jouée le 10/12/2026, ticket 7 ; reste la règle déclarée, avec le fichier du SDES de 2020).
- L'année de construction : 3 immeubles sur 15 ont une année du cadastre que leur DPE contredit ; dire laquelle
  prendre, avant de rejouer. Depuis le 10/12/2026, l'extraction écrit pour chaque bâtiment ce que dit son DPE
  (`periode_du_dpe`, avec `desaccord`) ; `banc.json` n'est pas encore réextrait.
- **Corrigé le 10/12/2026** : `rayflect.io.climats.preparer` réécrivait le fichier météo partagé à chaque calcul (3
  échecs sur 60). Toutes les écritures du cache passent par `rayflect.cache.deposer` : seulement si le fichier manque
  ou diffère, par un fichier provisoire renommé d'un coup ; 20 calculs du 10/12, 2 à la fois, sans échec.
- Le besoin d'eau chaude de la 3CL-DPE 2021 (§11) à la place de la fourchette [H] du retrait : mesuré le 10/12/2026
  (ticket 7, piste 1), non adopté comme retrait du banc.
- D'autres années que 2020 pour les logements (ticket 7, piste 3 : script prêt, non joué) : dans la Gironde, 50
  relevés de chaufferie gaz (1 à 3 points de livraison, DPE en chauffage collectif au gaz) sont de 2020, 10 seulement
  d'une autre année (de 2018 à 2024) ; d'autres départements, d'autres climats.
- La surface habitable plutôt que le plancher brut dans le modèle ; les voisins qui font de l'ombre ; les bâtiments qui
  ne sont pas des pavés.
- Le froid, les protections solaires : aucun relevé public de bâtiment entier n'a été trouvé pour eux. Le confort
  d'été a un premier cas, une maison d'essai inoccupée : `verification/etes_mesures`.

**Reste aussi :**

- Des cas d'épreuve pour les protections mobiles et la lumière : la série ANSI/ASHRAE 140 n'en a pas.
- Les critères d'acceptation de la norme, qui portent sur les écarts entre cas.
- Des sources pour chaque hypothèse marquée `[H]` dans le code.
- Une relecture par des pairs.
