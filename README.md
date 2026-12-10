# Rayflect

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24728036.svg)](https://doi.org/10.5281/zenodo.24728036)

*[English version](README.en.md)*

## En bref

**Ce qu'il fait.** Rayflect compare des choix de conception sobres sur un bâtiment, heure par heure : protections
solaires, arbres et murs végétalisés, fenêtres qu'on ouvre, ventilation de nuit, parois, mur Trombe, sondes
géothermiques. Il prépare le bâtiment et les hypothèses d'usage, puis confie le calcul à des moteurs vérifiés
(EnergyPlus, par Honeybee et Ladybug). Il rend les heures chaudes et les degrés-heures, les besoins de chauffage et
de froid, d'où vient la chaleur et où elle part, la lumière du jour, son excès et l'éblouissement, le carbone des
matériaux ajoutés, et une plantation âge par âge. La même étude se rejoue sous une année réelle, l'été le plus chaud
ou le climat des années 2040 ; `rayflect proposer` part des objectifs et cherche les mesures qui les tiennent.

**Ce qu'il apporte.** Une physique de référence, ouverte et vérifiable, pour les architectes et les bureaux d'études
en esquisse et en avant-projet : chaque chiffre porte la preuve qui le tient, et une hypothèse lourde prise par
défaut dit son poids. Un outil pour choisir, pas pour attester : il ne remplace pas le calcul réglementaire.

**Où il s'arrête.** Il calcule le bâtiment, pas un produit : un dispositif particulier y entre seulement par son effet
heure par heure. Il ne chiffre aucun dispositif.

**Avec qui il parle.** Il lit un fichier d'étude TOML, une maquette IFC, des plans DXF, quelques chiffres, ou un
bâtiment au format du bâtiment commun, version 1 (`io/lecture_batiment_commun.py`, provenance gardée champ par
champ). Un programme extérieur peut lui donner l'effet d'un produit, heure par heure, en watts (élément
`apport_horaire`, un CSV). Il rend `resultats.json`, décrit par `resultats.schema.json`, et un CSV des températures horaires par scénario. Il demande ses données à des
services publics (PVGIS, IGN et BD TOPO, Eurostat, Open-Meteo) et les garde dans un cache hors du dépôt ; ses
facteurs de carbone, lus dans la Base Empreinte de l'ADEME et dans ICE, sont écrits dans le code avec leur source.

## En une figure

![Le même bâtiment, 3 scénarios, 3 climats : degrés-heures d'inconfort](exemples/demonstration/demonstration.svg)

Des bureaux réels posés à Bordeaux, joués tels quels, avec des brise-soleil orientables, puis avec les fenêtres
ouvertes jour et nuit ; sous l'année type, sous l'été 2022, puis sous ce même été décalé vers le climat des années
2040. Ouvrir les fenêtres fait mieux que les brise-soleil sous les 3 climats, et rien ne suffit seul sous la canicule
qui vient. L'étude se rejoue en 3 commandes : [exemples/demonstration](exemples/demonstration/LISEZMOI.md).

## Le détail

**Le carbone de ce qu'on construit compte aussi.** Chaque scénario dit le carbone des matériaux qu'il ajoute
(une casquette en aluminium, en bois ou en béton, un isolant, des panneaux) et en combien d'années le CO2 qu'il
évite le rembourse. Les facteurs viennent de sources publiques et se changent dans le fichier d'étude, pour un
matériau bas carbone, de réemploi ou biosourcé (table `[carbone]`, ou `carbone_kg` tiré d'une FDES).

**Le retour en euros, sur ses propres coûts.** Un scénario qui porte son coût (`[scenario.cout]` : investissement,
entretien, durée de vie) rend, face au premier, la dépense d'énergie évitée par an et le délai de retour simple, à côté
du retour carbone ; la valeur actuelle nette s'y ajoute quand l'étude donne son taux d'actualisation et la dérive du
prix de l'énergie. Rayflect ne suppose aucun coût, aucun taux, aucune dérive : sans coût saisi, rien ne sort.

**Partir du besoin.** Au lieu d'écrire les scénarios, on peut donner ses objectifs (pas plus de 350 degrés-heures,
assez de lumière, pas plus de 5 % de chauffage en plus, un plafond de carbone) : `rayflect proposer` essaie les
mesures passives d'une palette, seules puis combinées, et rend celles qui les tiennent, avec ce que chacune coûte
sur les autres critères.

**Un outil pour choisir, pas pour attester.** Rayflect donne l'ordre de grandeur des indicateurs de la RE2020 (les
degrés-heures d'inconfort, par exemple), sur la météo et les hypothèses de l'étude. Il sert à comparer des choix en
esquisse et en avant-projet. Il ne remplace jamais le calcul réglementaire, qui seul fait foi pour une attestation.

**État : public, en construction.** Tout se lance en ligne de commande ; il n'y a pas encore d'interface.

Pour l'installer et jouer une première étude en 20 minutes : [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Le principe

Rayflect ne recalcule pas la physique du bâtiment. Il prépare le bâtiment, pose les protections solaires et
les hypothèses d'usage, puis confie le calcul à des moteurs existants et vérifiés :

- [EnergyPlus](https://energyplus.net) pour la chaleur, l'air, le sol et la lumière du jour ;
- [Honeybee](https://www.ladybug.tools/honeybee.html) pour décrire le bâtiment ;
- [Ladybug](https://www.ladybug.tools) pour lire la météo et suivre la course du soleil ;
- [IfcOpenShell](https://ifcopenshell.org) pour lire les maquettes ;
- [ezdxf](https://ezdxf.mozman.at) pour lire les plans DXF.

## D'où viennent les données

Rayflect ne redistribue aucune donnée. Il les demande à des services publics, les contrôle, et les garde dans
un cache hors du dépôt (`rayflect cache` dit où).

| Donnée | Service | Module |
|---|---|---|
| Météo d'une année type, heure par heure, partout en Europe, lue en temps universel et écrite en heure normale du lieu | [PVGIS](https://re.jrc.ec.europa.eu/pvg_tools/fr/) 5.3 de la Commission européenne, par son interface de programmation | `io/meteo` |
| Position d'une adresse, commune, altitude | Géocodeur et altimétrie de l'[IGN](https://geoservices.ign.fr), France | `lieu` |
| Bâtiments voisins et leur hauteur | BD TOPO de l'IGN, France | `environnement` |
| Le bâtiment d'une adresse : contour, hauteur, étages, usage, date, murs mitoyens | Géocodeur de l'IGN (BAN), [RNB](https://rnb.beta.gouv.fr), BD TOPO de l'IGN, [BDNB](https://bdnb.io) du CSTB par son API ouverte, France | `io/depuis_adresse` |
| Prix de l'électricité et du gaz | [Eurostat](https://ec.europa.eu/eurostat) | `energie` |
| Carbone des matériaux | [Base Empreinte](https://base-empreinte.ademe.fr) de l'ADEME, et ICE V3 cité par l'IStructE ; à remplacer par une FDES de la base [INIES](https://www.base-inies.fr) | `carbone` |
| Une année réelle heure par heure, depuis 1950 | Réanalyses ERA5-Land et ERA5 de [Copernicus](https://climate.copernicus.eu), par l'API d'archives d'[Open-Meteo](https://open-meteo.com) | `io/climats` |
| Le climat de 2040 à 2049 | 7 modèles CMIP6 HighResMIP, par l'API climatique d'[Open-Meteo](https://open-meteo.com) | `io/climats` |

Le géocodeur et la BD TOPO de l'IGN, le RNB et la BDNB du CSTB sont publiés sous la Licence Ouverte 2.0 (Etalab) :
un bâtiment écrit depuis eux les cite, avec la date de la demande ; le compte rendu de `rayflect releve --adresse`
donne la source, la licence et la page lue de chacun.

L'année type de PVGIS est demandée au format JSON, horodatée en temps universel, et Rayflect écrit lui-même le
fichier EPW en heure normale du lieu, comme EnergyPlus le lit : la température de la ligne h à l'instant h, le
rayonnement au milieu de l'heure. Le fichier EPW de PVGIS se déclare à l'heure locale sans l'être : à Bordeaux son
rayonnement tombait 40 minutes après l'heure où EnergyPlus le place, à Athènes sa température était celle de l'heure
d'avant (mesuré les 29/11 et 01/12/2026, voir l'en-tête de `io/meteo`). Il n'en sert plus que la ligne LOCATION, pour
le fuseau du lieu. Le fichier écrit porte une marque dans son en-tête. Un fichier météo donné (`meteo = "fichier.epw"`) remplace celui de PVGIS : une station proche, un fichier de
bureau d'études. Il est cru tel qu'il se déclare, sans réécriture. Les limites d'une année type sont écrites dans la
feuille de route, branche 0.

Une année type est un tirage de 12 mois : passer de PVGIS 5.2 à 5.3 (SARAH3, 2005 à 2023) a déplacé le chauffage de
l'étude du guide de 17 % à Bordeaux (20 941 à 17 436 kWh, mesuré le 01/12/2026) sans changer le classement des
scénarios ; il faut lire les chiffres absolus sous l'année type comme un ordre de grandeur et comparer des scénarios
entre eux, et jouer des années réelles (`climat = 2022`) donne la dispersion.

Les usages (`usage`) sont ceux des scénarios conventionnels de la RE2020 : bureau, enseignement, logement, santé
(`sante`, un établissement avec hébergement, occupé jour et nuit) et local d'activité (`activite`, un atelier ou un
entrepôt chauffé occupé de 8 h à 18 h en semaine, chauffé à 15 °C comme le veut la RE2020, sans apport de procédé :
ses machines se donnent par `[usage_regle] apports_w_m2`, un élément `appareil` à heures fixes ou un élément `apport_horaire`).

Le chauffage d'une étude n'est pas seulement de l'air soufflé : un radiateur cède une part de sa chaleur en
rayonnement, qui arrive sur les parois et les fait perdre davantage. L'émetteur type de l'usage est pris par défaut
(radiateurs à eau à 0,3 de part rayonnante dans des bureaux non climatisés, une école, un logement, un établissement
de santé ; soufflage dans des bureaux climatisés et dans un local d'activité, par aérothermes ou roof-top), et se
change par `emetteur = "plancher_chauffant"` ou `part_rayonnante = 0.5` (`emetteur`). À
consigne d'air égale, une part de 0,3 ajoute environ 7 % au chauffage d'un soufflage.

Les occupants, eux, vivent à l'heure légale : un bureau ouvert de 8 h à 18 h l'est à 8 h légales, soit 7 h en heure
normale l'été, et ferme les 11 jours fériés du code du travail (art. L3133-1). Le fuseau se déduit du lieu en France
(base IANA), se donne ailleurs par `[lieu] fuseau`. Les week-ends, les jours fériés et l'heure d'été sont ceux de
l'année de la météo quand elle en a une seule (une année réelle, l'été le plus chaud, ce même été vers 2040-2049), et
ceux de 2017, la convention de Honeybee, sous l'année type, qui mêle 12 années ; `[lieu] annee_du_calendrier = 2019`
les donne. `[lieu] heure_des_horaires = "normale"` et `jours_feries = false` redonnent l'ancien calcul (`horloge`).

Climatisé (`climatisation = true`), le bâtiment tient 26 °C à toute heure, nuit et week-end compris : c'est le défaut,
et le compte rendu le dit. Le calcul réglementaire ne climatise qu'en occupation, à 30 °C le reste du temps (méthode
Th-BCE 2020, p. 24 et 25) : `[usage_regle] froid_reduit_c = "re2020"` le joue, aux heures des occupants, ou
`froid_reduit_c = 28.0` une autre consigne. Sur l'étude du guide, le froid de l'année baisse de 33 % ; sur l'exemple du
toit frais, le froid évité par un toit blanc est divisé par 2 ([exemples/toit_frais](exemples/toit_frais/LISEZMOI.md)).

Le climat se choisit aussi, sous la table `[lieu]` : `climat = 2022` (une année réelle), `"ete_le_plus_chaud"`
(l'été le plus chaud depuis 2000), `"futur"` (l'année type déformée vers 2040-2049 par la méthode de Belcher, 2005 :
température, humidité, soleil et vent) ou `"futur_chaud"` (l'été le plus chaud depuis 2000, décalé vers 2040-2049 :
une canicule réelle, dans le climat qui vient). Une liste, `climat = ["type", "futur", "futur_chaud"]`, joue la même
étude sous chacun et les compare :
c'est sous un été chaud et sous le climat qui vient que la ventilation de nuit, l'inertie et les protections se
départagent. Les données d'Open-Meteo sont sous licence CC BY 4.0, **gratuites pour un usage non commercial** ; un
usage commercial demande un abonnement à Open-Meteo. L'API gratuite limite aussi le volume par heure : un climat futur
demande les données quotidiennes de 7 modèles sur 25 ans, ce qui en consomme une grande part. Chaque réponse est
gardée en cache ; si l'API refuse, attendre une heure.

## S'en servir

```bash
rayflect modele mon_etude.toml     # écrit un fichier d'étude à remplir : maquette, adresse, usage, scénarios
rayflect etude mon_etude.toml      # joue l'étude et compare les scénarios
rayflect etude mon_etude.toml --climats type,ete_le_plus_chaud,futur    # la même sous 3 climats
rayflect proposer mon_etude.toml   # cherche les mesures qui tiennent les objectifs de l'étude ([objectifs])
rayflect releve batiment.ifc       # dit ce qui a été lu dans la maquette, et ce qui manque
rayflect releve rdc.dxf --dessin controle.svg    # de même depuis un plan, avec un dessin à contrôler à l'œil
rayflect releve --adresse "1 place X, Ville" --sortie batiment.json   # reconstruit le bâtiment d'une adresse
```

Sans maquette, une adresse française suffit pour partir : `rayflect releve --adresse` demande au géocodeur de l'IGN,
au RNB, à la BD TOPO et à la BDNB ce qu'ils savent du bâtiment, et écrit un bâtiment commun, que l'étude joue par
`maquette = "batiment.json"`, au lieu du bâtiment lui-même (sa position passe avant le point de l'adresse, souvent
sur la voie). Le compte rendu sépare ce qui est lu, déduit et supposé. Le contour, la hauteur, les
niveaux, la période et les murs mitoyens sont lus ou déduits ; la part vitrée n'est dans aucune base : elle se donne
(`--part-vitree`), sinon 0,2 est supposé et demandé. Quand l'adresse désigne plusieurs bâtiments, le plus grand est
pris et les autres sont listés (`--batiment` pour en choisir un). Voir l'en-tête de `io/depuis_adresse.py`.

Une étude tient dans un fichier TOML, qu'on peut rejouer et partager. Son format est décrit en tête de
`src/rayflect/etude.py`. Chaque scénario du fichier change le bâtiment et se compare au bâtiment tel qu'il est :

| Un scénario peut... | Type d'élément |
|---|---|
| poser une protection solaire | `casquette`, `joues`, `lames_horizontales`, `lames_verticales`, `lames_saisonnieres`, `lames_pilotees`, `bso`, `balcon` (et, sur demande, le pont thermique de sa dalle : `psi_w_m_k` ou `isolation_du_mur`), `store_toile` (store banne ou vertical en toile) |
| tenir compte des fermetures que le bâtiment a déjà, et de la façon dont les occupants les manœuvrent : volet roulant, volet battant, persienne, store vénitien extérieur, store intérieur ; fermées la nuit (résistance ajoutée de la 3CL), le jour à la chaleur, une part des jours ou des baies ([exemples/volets_roulants](exemples/volets_roulants/LISEZMOI.md)) | `fermeture` |
| planter | `arbre`, `pergola`, `grimpante`, `mur_vegetal` (des modules plantés devant les murs pleins) |
| changer la toiture | `toit` (toit frais : absorption solaire, émissivité, état neuf, vieilli ou entretenu ; le froid évité, le chauffage en plus et le net de l'année, [exemples/toit_frais](exemples/toit_frais/LISEZMOI.md)), `photovoltaique` (à plat, en rangées inclinées ou est-ouest ; production heure par heure, part consommée sur place et surplus) |
| changer le vitrage d'une façade ou les parois | `facade`, et la table `[scenario.parois]` |
| ouvrir les fenêtres autrement, chaque jour ou 1 nuit sur 2 (`assiduite`), comme les occupants mesurés (`part_des_occupants`), avec leur type d'ouvrant (`type_d_ouvrant`) ; `loi`, à l'essai : la part trouvée ouverte selon la température du dehors, traduite en aire ouverte, surestime l'air d'hiver (chauffage de +18 à +79 % sur l'étude du guide selon l'ouvrant) | `ouvrants` |
| changer la ventilation mécanique | `ventilation` |
| préchauffer l'air neuf par un capteur solaire à air en façade, tôle perforée, ou pleine à l'essai (son efficacité d'échange est supposée, aucune mesure indépendante lue : la donner d'après un essai) (calculé heure par heure après le calcul du bâtiment : chauffage évité, part du besoin, chaleur non utilisée, ventilateur, comparé à la double flux dans [exemples/capteur_solaire_a_air](exemples/capteur_solaire_a_air/LISEZMOI.md)) | `capteur_solaire_a_air` |
| transformer une allège en mur Trombe | `mur_trombe` |
| poser un champ de sondes géothermiques sur ses besoins | `sondes` |
| recevoir la chaleur d'un calcul fait ailleurs | `apport_horaire` |
| allumer un appareil à heures fixes : un four le soir, des machines en journée | `appareil` |

## Ce que contient ce dépôt

| Module | Rôle |
|---|---|
| `io/lecture_ifc` | Relevé d'une maquette IFC : site, nord, niveaux, baies orientées, et ce qui manque |
| `io/lecture_dxf` | Le même relevé depuis des plans DXF, un par niveau ; hauteurs et nord à donner |
| `io/releve_vers_honeybee` | Du relevé à un bâtiment calculable : un volume par niveau, les baies reposées sur leurs murs |
| `hypotheses` | Usage, aération, chauffage, climatisation et parois (isolant, vitrage, inertie), chaque valeur avec son origine |
| `horloge` | L'heure des occupants : heure légale (heure d'été comprise) et jours fériés français, la météo et le soleil restant à l'heure normale |
| `energie` | Des besoins à l'énergie achetée, au CO2 et aux euros ; prix moyens d'Eurostat, ou ceux qu'on donne |
| `protections_solaires` | Casquette, joues, lames horizontales et verticales, lames à 2 positions, lames pilotées, BSO, balcon et le pont thermique de sa dalle |
| `ponts_thermiques` | Sur demande (`ponts_thermiques = true`), les ponts thermiques de liaison de la 3CL-DPE 2021 : ψ selon l'isolation, longueurs lues sur la géométrie ([exemples/ponts_thermiques](exemples/ponts_thermiques/LISEZMOI.md)) |
| `fermetures` | Les fermetures existantes (volets, persiennes, stores) et les stores en toile : une baie à 2 états, ouverte ou fermée, heure par heure, selon les occupants |
| `bso_occupants` | Des BSO manœuvrés par une population d'occupants tirée de la littérature |
| `lumiere` | Lumière du jour au centre et à 1 m de la baie : autonomie à 300 lux, excès au-dessus de 2 000 et 3 000 lux, éblouissement (indice DGI au-dessus de 22) |
| `etude`, `cli` | Le fichier d'étude et la commande `rayflect` |
| `cache` | Où se rangent la météo et les cartes téléchargées, hors du dépôt ; un fichier s'y écrit d'un coup, et seulement s'il change |
| `lieu` | Le lieu de l'étude depuis une adresse (géocodeur de l'IGN), avant des coordonnées, avant la position de la maquette |
| `io/meteo` | L'année type de PVGIS pour ce lieu, contrôlée et réparée avant tout calcul |
| `environnement` | Les bâtiments voisins de la BD TOPO de l'IGN, transformés en masques |
| `vegetation` | Arbres, pergola, plante grimpante : un feuillage décrit par son indice foliaire, et une taille qui suit l'âge depuis la plantation |
| `io/releve_par_chiffres` | Le même relevé sans maquette ni plan : un pavé, ses niveaux, son vitrage par orientation |
| `io/depuis_adresse` | Le bâtiment d'une adresse, reconstruit depuis des données publiques et écrit en bâtiment commun |
| `io/lecture_batiment_commun` | Le même relevé depuis un bâtiment décrit par un autre logiciel (format JSON « bâtiment commun », version 1), avec la provenance de chaque valeur, le niveau non chauffé et le mur mitoyen |
| `climat` | Zone climatique et température extérieure de base d'un lieu, par son département et son altitude |
| `exterieur` | Le sol sous le plancher, mois par mois, le vent sur les parois (loi d'EnergyPlus ou NF EN ISO 6946) et l'albédo du sol (0,2 d'EnergyPlus tant que `[lieu] albedo_du_sol` n'est pas donné ; un sol végétal l'été renvoie plutôt 0,15 à 0,18) |
| `apports` | Un apport de chaleur donné heure par heure dans un fichier : un procédé, ou l'effet d'un dispositif calculé ailleurs |
| `canicule` | Les jours de canicule d'une météo, par les indicateurs biométéorologiques du département (seuils de 2005, InVS) |
| `comportements` | Le catalogue des comportements d'occupants mesurés, chacun avec sa source : la part des fenêtres ouvertes la nuit, selon la canicule ou non ; la température d'hiver mesurée en logement ; une loi selon la température du dehors, à l'essai |
| `appareils` | Un appareil qui chauffe les locaux à heures fixes, décrit par sa puissance, ses heures, ses jours et ses mois |
| `extensions` | Le point d'extension : un autre paquet déclare son propre type d'élément de scénario |
| `puissance` | La puissance à installer : chauffage au jour de base, pointes de chauffage et de froid de l'année |
| `systemes` | Les systèmes réels, à la demande (`[energie] chauffage = "pac_air_eau"`... et `[energie.installation]`) : PAC air-eau et air-air au COP de chaque heure, appoint et bivalence, chaudières gaz et fioul, effet Joule, réseau de chaleur et poêles par la méthode 3CL-DPE 2021, climatiseur split, VRV ou groupe d'eau glacée à l'EER de chaque heure ; la puissance de PAC qu'il faudrait à chaque scénario et son écart à la référence, la puissance des émetteurs par niveau et par pièce ([exemples/systemes](exemples/systemes/LISEZMOI.md)) |
| `emetteur` | L'émetteur de chauffage et sa part rayonnante : radiateurs, plancher chauffant ou soufflage, l'émetteur type de chaque usage |
| `bilan` | D'où vient la chaleur et où elle part, poste par poste et façade par façade, par mois ; ce que chaque scénario change |
| `evaporation` | L'eau qu'un mur végétalisé évapore heure par heure (Penman-Monteith verticalisé, Hoffmann et al. 2023) et la température de ses modules |
| `trajectoire` | Une plantation dans le temps : sa taille, l'ombre qu'elle fait mois par mois, ce qu'elle change, âge par âge |
| `confort` | Les degrés-heures d'inconfort à la façon de la RE2020 : confort adaptatif de 26 à 28 °C, 26 °C la nuit en logement et en santé |
| `propositions` | Partir du besoin : des objectifs (degrés-heures, lumière, chauffage, carbone), une palette de mesures essayées seules puis combinées, rangées par objectifs tenus |
| `carbone` | Le carbone des matériaux que chaque scénario ajoute, mesuré dans le modèle ; facteurs sourcés et modifiables ; le retour en CO2 évité |
| `rentabilite` | Le retour sur investissement sur les coûts que l'étude donne (`[scenario.cout]`) : dépense évitée, délai simple, valeur actuelle nette si taux et dérive sont donnés, à côté du retour carbone et de l'écart de puissance requise ; rien n'est supposé |
| `temperatures_horaires` | Le CSV des températures d'air et ressentie, heure par heure, de chaque pièce d'un scénario |
| `capteur_solaire_a_air` | Le capteur solaire à air en façade, non vitré : le bilan de la tôle heure par heure (soleil reçu masques compris, pertes au vent et au ciel, échange avec l'air), l'air neuf préchauffé, le chauffage évité borné par le besoin de chaque heure, son CSV horaire |
| `autoconsommation` | Le photovoltaïque heure par heure : production après l'onduleur, consommation électrique que le calcul connaît, consommé sur place, surplus, par mois et par an, et son CSV horaire |
| `resultats` | Le format de `resultats.json`, version 1 : son schéma (`resultats.schema.json`), son empreinte, son contrôle |
| `variantes` | Les choix de conception : agrandir les baies d'une façade, la passer en bandeau ou en tout vitré, la fermer |
| `ventilation` | Ventilation mécanique : simple flux, double flux, surventilation de nuit |
| `aeration` | Les fenêtres qu'on ouvre : façades, heures, seuils, assiduité, une façade ou traversant ; le débit du vent et du tirage |
| `trombe` | Le mur Trombe à lame fermée, en allège, avec tablette ou ouverture d'été |
| `sondes` | Un champ de sondes géothermiques : la température de l'eau qui revient du sol, suivie sur plusieurs années |
| `moteur` | EnergyPlus : sa version, ses réglages, et son journal d'erreurs, qui arrête une étude fautive |
| `geometrie` | La découpe d'un masque en morceaux convexes, les seuls qu'EnergyPlus ombre juste |
| `services`, `config` | Les occupants devant leurs BSO, la casquette, le vitrage, le soleil sur une façade, constantes sourcées ; le confort d'été est dans `confort` |

Comment tout cela s'enchaîne, en schémas, est dans [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
Ce qui n'est pas encore fait, et par quel moyen le faire, est dans [docs/FEUILLE_DE_ROUTE.md](docs/FEUILLE_DE_ROUTE.md).

`verification/` rejoue à travers cette chaîne des cas dont le résultat est connu par ailleurs :

| Fichier | Ce qu'il rejoue | Référence | Écart mesuré |
|---|---|---|---|
| `bestest.py` | 8 cas de la norme ANSI/ASHRAE 140, dont 4 avec casquette ou joues | EnergyPlus sur les modèles du laboratoire NREL | 0,05 % au plus |
| `bestest_nuit.py` | Les 4 cas de ventilation de nuit (650, 950, 650FF, 950FF) | de même | 0,03 % au plus |
| `bestest_serre.py` | Le cas 960, la serre accolée, 2 pièces | de même | 0,05 % au plus |
| `dalle.py` | Les 16 cas de dalle sur terre-plein, avec le sol calculé d'EnergyPlus | 3 solutions numériques vérifiées | de -2,3 % à +3,5 % selon le cas |
| `ouvrants.py` | Le débit d'air des fenêtres ouvertes, sur une façade puis en traversant | Les formules de `rayflect.aeration`, recalculées à la main à chaque pas de temps | 0,2 % au plus sur l'année |
| `reponse_thermique.py` | Un essai de réponse thermique sur une sonde géothermique seule, 3 sols | La conductivité du sol donnée, à retrouver sur la pente | de +2,6 % à +3,9 % |
| `trombe_los_alamos.py` | Un mur Trombe à lame fermée, cellule d'essai de Los Alamos, février 1982 | Les températures mesurées des 2 faces du mur ; les mesures ne sont pas dans le dépôt | 1 °C en moyenne, flux à travers le mur +14 % |

Les lignes `ouvrants.py` et `reponse_thermique.py` contrôlent un montage contre sa formule : elles ne remplacent pas une mesure. Les 8 premiers cas se jouent avec la série courante ; les autres par `pytest -m lent`. `prototype/` contient les scripts d'essai de bout en bout.

Le fichier météo de la norme n'est pas redistribué ici : `verification/reference.py` le prend chez son
éditeur au premier lancement et contrôle son empreinte.

## Ce qui n'y est pas encore

- Les murs-rideaux, les fenêtres de toit et la forme des toits dans la lecture des maquettes.
- Une interface : tout se lance par la commande `rayflect`.
- Une recherche au-delà de la palette : `rayflect proposer` essaie 9 mesures passives courantes et leurs
  combinaisons, pas toutes les profondeurs de casquette ni tous les isolants.
- Le tirage d'air entre niveaux, la lame ventilée d'un mur Trombe, le sol calculé sous le bâtiment dans une
  étude (il est prouvé à part, dans `verification/dalle.py`).
- Des sources pour plusieurs hypothèses, marquées `[H]` dans le code.
- Un calcul de lumière point par point, et l'éblouissement de la norme NF EN 17037 (probabilité DGP) : ils
  demandent Radiance. L'indice d'EnergyPlus compare des protections, pas des parts de vitrage.

## Installer et essayer

Le guide pas à pas, d'un poste vierge à un premier tableau de résultats, est dans
[docs/INSTALLATION.md](docs/INSTALLATION.md). En bref, avec Python 3.11 ou plus récent et EnergyPlus 25.2 :

```bash
pip install -e ".[essais,energyplus,maquette]"
```

```bash
rayflect modele mon_etude.toml
```

```bash
rayflect etude mon_etude.toml
```

Les versions exactes du poste d'essai sont dans `verrouillage.txt`. La mise en place d'un poste de
développement est dans [CONTRIBUER.md](CONTRIBUER.md).

## Participer

- **Une question, une idée, une étude à partager** : les [Discussions](https://github.com/kelveen-hq/rayflect/discussions).
- **Une erreur dans un résultat, un plantage** : un [ticket](https://github.com/kelveen-hq/rayflect/issues/new/choose),
  avec le fichier d'étude qui la reproduit.
- **Une contribution** : lire [CONTRIBUER.md](CONTRIBUER.md), puis proposer une demande de fusion.
- **Citer Rayflect** dans un rapport ou un article : [CITATION.cff](CITATION.cff), ou le DOI
  [10.5281/zenodo.24728036](https://doi.org/10.5281/zenodo.24728036), qui renvoie à toutes les versions archivées.
- Chacun suit les [règles de conduite](CODE_OF_CONDUCT.md).

Ce dont il a le plus besoin : des architectes et des bureaux d'études qui l'éprouvent sur de vrais projets.

## Qui le porte

Ce logiciel est porté par Kelveen, à Bordeaux : [kelveen.com](https://kelveen.com).

## Licence

Copyright (C) 2025-2026 Paul Trément.

Rayflect est un logiciel libre, distribué sous la licence publique générale GNU Affero, version 3 ou
ultérieure (AGPL-3.0-or-later). Le texte est dans le fichier `LICENSE`. Il est fourni sans aucune garantie.

Ce choix découle de Honeybee, sur lequel Rayflect s'appuie et qui est lui-même sous AGPL-3.0. En pratique :
chacun peut utiliser, étudier, modifier et redistribuer Rayflect, à condition de redistribuer ses
modifications sous la même licence, y compris quand il le propose comme service en ligne.

Les autres briques : IfcOpenShell est sous LGPL-3.0, ezdxf sous MIT, Shapely, pvlib et EnergyPlus sous
licences de type BSD.
