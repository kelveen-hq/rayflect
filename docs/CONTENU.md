# Ce que contient ce dépôt

Le détail de ce que Rayflect fait, comment il s'en sert, ses modules, ses vérifications, et à quoi servent les fichiers de la racine. Le résumé est dans le [README](../README.md).

## Ce que fait Rayflect, en détail

**Ce qu'il fait.** Rayflect compare des choix de conception sobres sur un bâtiment, heure par heure : protections
solaires, arbres et murs végétalisés, fenêtres qu'on ouvre, ventilation de nuit, parois, mur Trombe, sondes
géothermiques. Il prépare le bâtiment et les hypothèses d'usage, puis confie le calcul à des moteurs vérifiés
(EnergyPlus, par Honeybee et Ladybug). Il rend les heures chaudes et les degrés-heures, les besoins de chauffage et
de froid, d'où vient la chaleur et où elle part, la lumière du jour, son excès et l'éblouissement, le carbone des
matériaux ajoutés, et une plantation âge par âge. La même étude se rejoue sous une année réelle, une année type de 12
mois mesurés (`io/annee_type_mesuree`, EN ISO 15927-4), l'été le plus chaud
ou le climat des années 2040 ; `rayflect proposer` part des objectifs et cherche les mesures qui les tiennent.

**Ce qu'il apporte.** Une physique de référence, ouverte et vérifiable, pour les architectes et les bureaux d'études
en esquisse et en avant-projet : chaque chiffre porte la preuve qui le tient, et une hypothèse lourde prise par
défaut dit son poids. Un outil pour choisir, pas pour attester : il ne remplace pas le calcul réglementaire.

**Où il s'arrête.** Il calcule le bâtiment, pas un produit : un dispositif particulier y entre seulement par son effet
heure par heure. Il ne chiffre aucun dispositif ; avec un retour visé (`[energie] retour_vise_ans`), il dit jusqu'à
quel prix chaque scénario se rembourse par l'énergie qu'il évite seule, sans supposer aucun coût.

**Avec qui il parle.** Il lit un fichier d'étude TOML, une maquette IFC, des plans DXF, quelques chiffres, ou un
bâtiment au format du bâtiment commun, version 1 (`io/lecture_batiment_commun.py`, provenance gardée champ par
champ). Un programme extérieur peut lui donner l'effet d'un produit, heure par heure, en watts (élément
`apport_horaire`, un CSV). Les mesures horaires d'une station de site deviennent un fichier EPW entier, complété hors
des dates mesurées par l'année réelle d'ERA5, le calage de l'heure contrôlé par le midi solaire
(`io/meteo_mesuree.py`, `ecrire`) ; une étude le cite par `[lieu] meteo = "fichier.epw"`, comme tout fichier météo
donné. Il rend `resultats.json`, décrit par `resultats.schema.json`, et un CSV des températures horaires par scénario. Il demande ses données à des
services publics (PVGIS, IGN et BD TOPO, Eurostat, Open-Meteo, Météo-France, NASA POWER) et les garde dans un cache hors du dépôt ; ses
facteurs de carbone, lus dans la Base Empreinte de l'ADEME et dans ICE, sont écrits dans le code avec leur source.

**Le carbone de ce qu'on construit compte aussi.** Chaque scénario dit le carbone des matériaux qu'il ajoute
(une casquette en aluminium, en bois ou en béton, un isolant, des panneaux) et en combien d'années le CO2 qu'il
évite le rembourse. Les facteurs viennent de sources publiques et se changent dans le fichier d'étude, pour un
matériau bas carbone, de réemploi ou biosourcé (table `[carbone]`, ou `carbone_kg` tiré d'une FDES).

**Le retour en euros, sur ses propres coûts.** Un scénario qui porte son coût (`[scenario.cout]` : investissement,
entretien, durée de vie) rend, face au premier, la dépense d'énergie évitée par an et le délai de retour simple, à côté
du retour carbone ; la valeur actuelle nette s'y ajoute quand l'étude donne son taux d'actualisation et la dérive du
prix de l'énergie. Rayflect ne suppose aucun coût, aucun taux, aucune dérive : sans coût saisi, rien ne sort. Des
coûts de référence publiés (ADEME, CSTB, Plante & Cité) se demandent mesure par mesure (`prix_de_reference`, avec la quantité que
l'étude donne) : le retour sort alors en fourchette, avec la source, l'année des prix (2018 ou 2022, non actualisés ; « non dit par la source » pour la végétation et le toit clair, à une
seule valeur), les taxes et le périmètre de chacun ; hors logement, la référence est dite empruntée [H] ; une protection solaire,
une serre ou le triple vitrage n'en ont pas, faute de source publique, et leur coût se demande
([exemples/couts_de_reference](../exemples/couts_de_reference/LISEZMOI.md)).

**Partir du besoin.** Au lieu d'écrire les scénarios, on peut donner ses objectifs (pas plus de 350 degrés-heures,
assez de lumière, pas plus de 5 % de chauffage en plus, un plafond de carbone) : `rayflect proposer` essaie les
mesures passives d'une palette, seules puis combinées, et rend celles qui les tiennent, avec ce que chacune coûte
sur les autres critères.

**Un outil pour choisir, pas pour attester.** Rayflect donne l'ordre de grandeur des indicateurs de la RE2020 (les
degrés-heures d'inconfort, par exemple), sur la météo et les hypothèses de l'étude. Il sert à comparer des choix en
esquisse et en avant-projet. Il ne remplace jamais le calcul réglementaire, qui seul fait foi pour une attestation.

**État : public, en construction.** Tout se lance en ligne de commande ; il n'y a pas encore d'interface.

## Le principe

Rayflect ne recalcule pas la physique du bâtiment. Il prépare le bâtiment, pose les protections solaires et
les hypothèses d'usage, puis confie le calcul à des moteurs existants et vérifiés :

- [EnergyPlus](https://energyplus.net) pour la chaleur, l'air, le sol et la lumière du jour ;
- [Honeybee](https://www.ladybug.tools/honeybee.html) pour décrire le bâtiment ;
- [Ladybug](https://www.ladybug.tools) pour lire la météo et suivre la course du soleil ;
- [IfcOpenShell](https://ifcopenshell.org) pour lire les maquettes ;
- [ezdxf](https://ezdxf.mozman.at) pour lire les plans DXF.

Les autres briques : IfcOpenShell est sous LGPL-3.0, ezdxf sous MIT, Shapely, pvlib et EnergyPlus sous licences de type BSD.

## S'en servir

```bash
rayflect modele mon_etude.toml     # écrit un fichier d'étude à remplir : maquette, adresse, usage, scénarios
rayflect etude mon_etude.toml      # joue l'étude et compare les scénarios
rayflect etude mon_etude.toml --climats type,ete_le_plus_chaud,futur    # la même sous 3 climats
rayflect proposer mon_etude.toml   # cherche les mesures qui tiennent les objectifs de l'étude ([objectifs])
rayflect releve batiment.ifc       # dit ce qui a été lu dans la maquette, et ce qui manque
rayflect releve rdc.dxf --dessin controle.svg    # de même depuis un plan, avec un dessin à contrôler à l'œil
rayflect releve --adresse "1 place X, Ville" --sortie batiment.json   # reconstruit le bâtiment d'une adresse
rayflect releve emprise.geojson --sortie batiment.json   # de même depuis un polygone et ses attributs, hors ligne
rayflect mcp mon_dossier           # sert un assistant par MCP sur ce seul dossier (INSTALLATION.md, point 9)
```

Sans maquette, une adresse française suffit pour partir : `rayflect releve --adresse` demande au géocodeur de l'IGN,
au RNB, à la BD TOPO et à la BDNB ce qu'ils savent du bâtiment, et écrit un bâtiment commun, que l'étude joue par
`maquette = "batiment.json"`, au lieu du bâtiment lui-même (sa position passe avant le point de l'adresse, souvent
sur la voie). Le compte rendu sépare ce qui est lu, déduit et supposé, et commence par une note de confiance sur 100
(`io/confiance.py`) : chaque valeur clé compte selon son poids sur le chauffage ou la surchauffe, mesuré par
`verification/poids_des_hypotheses.py` ; une valeur que 2 sources contredisent ne compte pas. L'étude qui joue ce bâtiment
écrit la note dans `resultats.json` (`confiance_du_releve`). L'année de construction est recoupée par le DPE du
groupe de la BDNB : un désaccord de période est à demander. Le contour, la hauteur, les
niveaux, la période et les murs mitoyens sont lus ou déduits. La part vitrée (baies / aire brute de chaque façade
libre) se donne (`--part-vitree`) ; sinon elle est lue dans le DPE du groupe de la BDNB quand il la porte
(`pourcentage_surface_baie_vitree_exterieur`, baies / (murs opaques + baies + portes) : le même dénominateur, recalculé
sur 32 DPE), comptée lue et dite à confirmer, car c'est celle d'un logement ou de l'immeuble du groupe ; sinon elle
est supposée et demandée : pour une maison ou un logement collectif, les baies valent 1/6 de la surface habitable [S :
arrêté du 26 octobre 2010 (RT2012), article 20, un minimum du neuf pris par défaut], estimée à emprise × niveaux × un
coefficient mesuré par type et par nombre de niveaux [S : tirage de la BDNB du 20/12/2026 ; maison 0,80 à 1 niveau,
0,55 à 2, 0,50 à 3 et plus ; logement collectif 0,55 de 1 à 4 niveaux, 0,60 au-delà], réparties sur les façades libres au prorata de leur aire et plafonnées à 1/3 de la façade (une maison mitoyenne
garde ainsi les baies de sa surface habitable ; repère, `verification/part_vitree_bdnb.py`) ; 0,2 [H] de chaque façade
pour le tertiaire ou un type inconnu. Quand l'adresse désigne plusieurs bâtiments, le plus grand est
pris et les autres sont listés (`--batiment` pour en choisir un). Voir l'en-tête de `io/depuis_adresse.py`.

Une emprise GeoJSON (un polygone en WGS 84, longitude puis latitude, comme les données ouvertes de bâtiments en
diffusent) donne le même bâtiment commun, par le même chemin et sans réseau : `rayflect releve emprise.geojson`. Sont
lus la hauteur (`hauteur` de la BD TOPO, `height` d'OpenStreetMap), les niveaux (`nombre_d_etages`, `building:levels`,
`nb_niveau` de la BDNB), l'année (`date_d_apparition`, `start_date`, `annee_construction`), l'usage (`usage_1`,
`building`, `usage_niveau_1_txt`), le nombre de logements (`nombre_de_logements`, `building:flats`, qui avec `building`
dit le type de logement, d'où la part vitrée supposée) et l'altitude du sol (`altitude_minimale_sol`) ; ce qui manque est à demander, avec
les noms à ajouter au fichier. Ces valeurs ont la provenance « autre_source » (le détail nomme le fichier et
l'attribut) et comptent comme données dans la note de confiance. Un fichier de plusieurs bâtiments est refusé tant que
`--batiment` n'en désigne pas un ; les autres disent alors ses murs mitoyens. Des coordonnées qui ne sont pas des degrés
(un ancien membre `crs`, des mètres) sont refusées. Voir l'en-tête de `io/depuis_geojson.py`.

Une étude tient dans un fichier TOML, qu'on peut rejouer et partager. Son format est décrit en tête de
`src/rayflect/etude.py`. Chaque scénario du fichier change le bâtiment et se compare au bâtiment tel qu'il est :

| Un scénario peut... | Type d'élément |
|---|---|
| poser une protection solaire | `casquette` (profondeur jouée telle quelle, ou `"regle"` : l'ombre à midi au solstice d'été, baies au sud ; au-delà de la règle de plus de 25 %, le compte rendu le dit ; `au_dessus_m`), `joues`, `lames_horizontales`, `lames_verticales`, `lames_saisonnieres`, `lames_pilotees`, `bso`, `balcon` (et, sur demande, le pont thermique de sa dalle : `psi_w_m_k` ou `isolation_du_mur`), `store_toile` (store banne ou vertical en toile) |
| tenir compte des fermetures que le bâtiment a déjà, et de la façon dont les occupants les manœuvrent : volet roulant, volet battant, persienne, store vénitien extérieur, store intérieur ; fermées la nuit (résistance ajoutée de la 3CL), le jour à la chaleur, une part des jours ou des baies, ou à toute heure (`en_permanence`) ; par orientation, par niveau ou par baie donnée ([exemples/volets_roulants](../exemples/volets_roulants/LISEZMOI.md)) | `fermeture` |
| planter | `arbre`, `pergola`, `grimpante`, `mur_vegetal` (des modules plantés devant les murs pleins) |
| changer la toiture | `toit` (toit frais : absorption solaire, émissivité, état neuf, vieilli ou entretenu ; le froid évité, le chauffage en plus et le net de l'année, [exemples/toit_frais](../exemples/toit_frais/LISEZMOI.md)), `photovoltaique` (à plat, en rangées inclinées ou est-ouest ; production heure par heure, part consommée sur place et surplus), `toiture_vegetalisee` (substrat de sédums posé sur le toit, modèle d'EnergyPlus ; sans eau, sous la pluie donnée ou arrosée ; charge saturée dite en alerte) |
| changer le vitrage d'une façade ou les parois | `facade`, et la table `[scenario.parois]` ; les baies se donnent aussi une par une dans l'étude (`[[batiment.baie]]` : niveau, taille, allège, position, vitrage propre), et les protections se posent par niveau ou par baie ; un bâtiment décrit par ses chiffres prend une hauteur par niveau, un toit à 2 pans sur des combles chauffés (`[batiment.toit]`) et des châssis de toit |
| ouvrir les fenêtres autrement, chaque jour ou 1 nuit sur 2 (`assiduite`), comme les occupants mesurés (`part_des_occupants`), avec leur type d'ouvrant (`type_d_ouvrant`) ; `loi`, à l'essai : la part trouvée ouverte selon la température du dehors (`haldi_robinson_2009`), traduite en aire ouverte, surestime l'air d'hiver (chauffage de +18 à +79 % sur l'étude du guide selon l'ouvrant), ou selon la température de la pièce et du dehors (`rijal_2008`, bureaux, jouée dans EnergyPlus à chaque pas de temps) | `ouvrants` |
| changer la ventilation mécanique | `ventilation` |
| préchauffer l'air neuf par un capteur solaire à air en façade, tôle perforée, ou pleine à l'essai (son efficacité d'échange est supposée, aucune mesure indépendante lue : la donner d'après un essai) (calculé heure par heure après le calcul du bâtiment : chauffage évité, part du besoin, chaleur non utilisée, ventilateur, comparé à la double flux dans [exemples/capteur_solaire_a_air](../exemples/capteur_solaire_a_air/LISEZMOI.md)) | `capteur_solaire_a_air` |
| transformer une allège en mur Trombe | `mur_trombe` |
| accoler une serre non chauffée devant une façade : chauffage évité, température de la serre, ouverture au-dessus d'un seuil (toute l'année ou des mois donnés), store d'été ; l'air de la serre en borne haute (`echange = "prechauffage"`) | `serre` |
| poser un champ de sondes géothermiques sur ses besoins | `sondes` |
| recevoir la chaleur d'un calcul fait ailleurs, ou la puissance de chauffage mesurée (`niveau`, `part_radiative`) | `apport_horaire` |
| rejouer une température mesurée : la consigne de chauffage heure par heure, lue dans un fichier, par niveau si besoin | `consigne_horaire` |
| allumer un appareil à heures fixes : un four le soir, des machines en journée | `appareil` |
| poser des ventilateurs de plafond : ils ne refroidissent pas l'air ; leur chaleur entre dans le calcul, leur électricité dans la dépense, et les degrés-heures « avec l'air en mouvement » relèvent le seuil d'inconfort de leurs heures de marche (NF EN 16798-1 : 1,2 K dès 0,6 m/s), à côté de ceux sans eux | `ventilateur_de_plafond` |

## Les modules

| Module | Rôle |
|---|---|
| `io/lecture_ifc` | Relevé d'une maquette IFC : site, nord, niveaux, baies orientées, et ce qui manque |
| `io/lecture_dxf` | Le même relevé depuis des plans DXF, un par niveau ; hauteurs et nord à donner |
| `io/releve_vers_honeybee` | Du relevé à un bâtiment calculable : un volume par niveau, les baies reposées sur leurs murs |
| `hypotheses` | Usage, aération, chauffage, climatisation et parois (isolant, vitrage, inertie), chaque valeur avec son origine ; ou des parois décrites couche par couche (`[[parois.paroi]]`, de l'intérieur vers le dehors), pour tout le bâtiment ou par orientation et par niveau, leur U recalculé dit à côté de celui de la source, et l'absorption solaire des faces intérieures |
| `horloge` | L'heure des occupants : heure légale (heure d'été comprise) et jours fériés français, la météo et le soleil restant à l'heure normale |
| `energie` | Des besoins à l'énergie achetée, au CO2 et aux euros ; prix moyens d'Eurostat, ou ceux qu'on donne |
| `protections_solaires` | Casquette, joues, lames horizontales et verticales, lames à 2 positions, lames pilotées, BSO, balcon et le pont thermique de sa dalle |
| `ponts_thermiques` | Comptés par défaut depuis le 10/12/2026 (`ponts_thermiques = false` rend l'ancien calcul), les ponts thermiques de liaison de la 3CL-DPE 2021 : ψ selon l'isolation, longueurs lues sur la géométrie, refends seulement si le nombre de logements est donné, ψ empruntés [H] hors logement, bornés après 2012 par les limites de la RT2012 ou de la RE2020 (`plafond_de_la_norme = false` rend la 3CL seule) ([exemples/ponts_thermiques](../exemples/ponts_thermiques/LISEZMOI.md)) ; ou, d'après une étude de ponts, une liste de liaisons (ψ × longueur donnée ou mesurée par une règle : planchers, angles, tour des baies...) et de ponts ponctuels (χ), vers le dehors, le sol ou le local sous le plancher, dans une convention de dimensions dite ; elle remplace les forfaits |
| `fermetures` | Les fermetures existantes (volets, persiennes, stores) et les stores en toile : une baie à 2 états, ouverte ou fermée, heure par heure, selon les occupants ; la lumière du jour suit l'état de chaque heure |
| `bso_occupants` | Des BSO manœuvrés par une population d'occupants tirée de la littérature |
| `lumiere` | Lumière du jour au centre et à 1 m de la baie : autonomie à 300 lux, excès au-dessus de 2 000 et 3 000 lux, éblouissement (indice DGI au-dessus de 22) |
| `etude`, `cli` | Le fichier d'étude et la commande `rayflect` |
| `serveur_mcp` | Le serveur MCP de `rayflect mcp` : 4 outils (relevé, écrire une étude, la jouer, son état ou ses résultats) sur un seul dossier de travail, par stdio |
| `cache` | Où se rangent la météo et les cartes téléchargées, hors du dépôt ; un fichier s'y écrit d'un coup, et seulement s'il change |
| `lieu` | Le lieu de l'étude depuis une adresse (géocodeur de l'IGN), avant des coordonnées, avant la position de la maquette |
| `io/meteo` | L'année type de PVGIS pour ce lieu, contrôlée et réparée avant tout calcul |
| `io/annee_type_mesuree` | En option (`climat = "type_mesuree"`) : une année type de 12 mois réels de 2010-2024 à la station Météo-France la plus proche, choisis par la statistique de Finkelstein-Schafer (EN ISO 15927-4), la température à la station la plus proche par défaut |
| `io/meteo_mesuree` | Un fichier météo écrit depuis les mesures horaires d'une station de site (horodatage en début ou en fin d'heure, direct tiré du global et du diffus, ciel mesuré ou recalculé), complété par l'année réelle d'ERA5 hors des mesures ; le contrôle du calage de l'heure par le midi solaire |
| `environnement` | Les bâtiments voisins de la BD TOPO de l'IGN, transformés en masques |
| `vegetation` | Arbres, pergola, plante grimpante : un feuillage décrit par son indice foliaire, et une taille qui suit l'âge depuis la plantation ; derrière une grimpante, le mur voit les feuilles au lieu du ciel ; la fraîcheur par évaporation n'est pas comptée, sa borne est dite ; le soleil diffus d'hiver derrière une plante nue, caché comme en été, est mesuré et dit (chauffage surestimé de 2 à 4 %) |
| `io/releve_par_chiffres` | Le même relevé sans maquette ni plan : un pavé, ses niveaux, son vitrage par orientation |
| `io/depuis_adresse` | Le bâtiment d'une adresse, reconstruit depuis des données publiques et écrit en bâtiment commun |
| `io/depuis_geojson` | Le même bâtiment commun depuis une emprise GeoJSON et ses attributs, sans réseau |
| `io/confiance` | La complétude et la note de confiance d'un bâtiment relevé par adresse ou par emprise, pondérée par le poids de chaque valeur |
| `io/lecture_batiment_commun` | Le même relevé depuis un bâtiment décrit par un autre logiciel (format JSON « bâtiment commun », version 1), avec la provenance de chaque valeur, le niveau non chauffé et le mur mitoyen |
| `climat` | Zone climatique et température extérieure de base d'un lieu, par son département et son altitude |
| `exterieur` | Le sol sous le plancher, mois par mois, ou un local à température donnée (`[local_sous_le_plancher]` : cave, vide sanitaire, parking ; constante, 12 mois ou 8 760 heures lues dans un fichier), le vent sur les parois (loi d'EnergyPlus ou NF EN ISO 6946) et l'albédo du sol (0,2 d'EnergyPlus tant que `[lieu] albedo_du_sol` n'est pas donné ; un sol végétal l'été renvoie plutôt 0,15 à 0,18), ou heure par heure (`[lieu] albedo_du_sol_horaire`, un fichier ou la colonne d'albédo de la météo ; sur les parois seulement) |
| `apports` | Un apport de chaleur donné heure par heure dans un fichier : un procédé, ou l'effet d'un dispositif calculé ailleurs ; le format commun des séries horaires (en-tête, 8 760 lignes, heure normale, la ligne k finit à k h) |
| `consignes_horaires` | Une consigne de chauffage donnée heure par heure dans un fichier, pour rejouer une température mesurée |
| `canicule` | Les jours de canicule d'une météo, par les indicateurs biométéorologiques du département (seuils de 2005, InVS) |
| `comportements` | Le catalogue des comportements d'occupants mesurés, chacun avec sa source : la part des fenêtres ouvertes la nuit, selon la canicule ou non ; la température d'hiver mesurée en logement ; une loi selon la température du dehors, et une loi des bureaux selon la température de la pièce et du dehors (Rijal et al. 2008, en option au point « mesuré » de la fourchette des bureaux non climatisés), à l'essai |
| `appareils` | Un appareil qui chauffe les locaux à heures fixes, décrit par sa puissance, ses heures, ses jours et ses mois |
| `ventilateur_de_plafond` | Le brasseur d'air : sa marche automatique sur la température opérative (EMS), sa chaleur et son électricité, et les degrés-heures avec l'air en mouvement, le seuil relevé selon la vitesse d'air au poste |
| `extensions` | Le point d'extension : un autre paquet déclare son propre type d'élément de scénario |
| `puissance` | La puissance à installer : chauffage au jour de base, pointes de chauffage et de froid de l'année |
| `systemes` | Les systèmes réels, à la demande (`[energie] chauffage = "pac_air_eau"`... et `[energie.installation]`) : PAC air-eau et air-air au COP de chaque heure, appoint et bivalence, chaudières gaz et fioul, effet Joule, réseau de chaleur et poêles par la méthode 3CL-DPE 2021, climatiseur split, VRV ou groupe d'eau glacée à l'EER de chaque heure ; la puissance de PAC qu'il faudrait à chaque scénario et son écart à la référence (air-eau : régression sur des machines certifiées, hplib, et à côté la matrice par défaut de la méthode Th-BCE, un majorant), la puissance des émetteurs par niveau et par pièce ([exemples/systemes](../exemples/systemes/LISEZMOI.md)) |
| `emetteur` | L'émetteur de chauffage et sa part rayonnante : radiateurs, plancher chauffant ou soufflage, l'émetteur type de chaque usage |
| `bilan` | D'où vient la chaleur et où elle part, poste par poste et façade par façade, par mois ; ce que chaque scénario change |
| `toiture_vegetalisee` | La toiture végétalisée extensive : Material:RoofVegetation d'EnergyPlus (Sailor 2008), réglages de sédums sourcés, pluie et arrosage écrits pour le moteur |
| `evaporation` | L'eau qu'un mur végétalisé évapore heure par heure (Penman-Monteith verticalisé, Hoffmann et al. 2023) et la température de ses modules |
| `trajectoire` | Une plantation dans le temps : sa taille, l'ombre qu'elle fait mois par mois, ce qu'elle change, âge par âge |
| `confort` | Les degrés-heures d'inconfort à la façon de la RE2020 : confort adaptatif de 26 à 28 °C, 26 °C la nuit en logement et en santé |
| `propositions` | Partir du besoin : des objectifs (degrés-heures, lumière, chauffage, carbone), une palette de mesures essayées seules puis combinées, rangées par objectifs tenus |
| `carbone` | Le carbone des matériaux que chaque scénario ajoute, mesuré dans le modèle ; facteurs sourcés et modifiables ; le retour en CO2 évité |
| `rentabilite` | Le retour sur investissement sur les coûts que l'étude donne (`[scenario.cout]`) : dépense évitée, délai simple, valeur actuelle nette si taux et dérive sont donnés, à côté du retour carbone et de l'écart de puissance requise ; rien n'est supposé ; en fourchette avec des coûts de référence demandés ; avec `[energie] retour_vise_ans`, le prix maximal de chaque scénario pour se rembourser en N ans par l'énergie seule, sans aucun coût |
| `couts_de_reference` | Quelques prix publiés (ADEME, CSTB, Plante & Cité : isolation, fenêtres, ventilation, pompes à chaleur, photovoltaïque, végétation, toit clair), cités avec leur page, leur nature (quartiles ou valeur seule), l'année des prix et leur périmètre ; appliqués seulement si l'étude les demande |
| `temperatures_horaires` | Le CSV des températures d'air et ressentie, heure par heure, de chaque pièce d'un scénario |
| `capteur_solaire_a_air` | Le capteur solaire à air en façade, non vitré : le bilan de la tôle heure par heure (soleil reçu masques compris, pertes au vent et au ciel, échange avec l'air), l'air neuf préchauffé, le chauffage évité borné par le besoin de chaque heure, son CSV horaire |
| `autoconsommation` | Le photovoltaïque heure par heure : production après l'onduleur, consommation électrique que le calcul connaît, consommé sur place, surplus, par mois et par an, et son CSV horaire |
| `resultats` | Le format de `resultats.json`, version 1 : son schéma (`resultats.schema.json`), son empreinte, son contrôle |
| `variantes` | Les choix de conception : agrandir les baies d'une façade, la passer en bandeau ou en tout vitré, la fermer |
| `ventilation` | Ventilation mécanique : simple flux, double flux, surventilation de nuit |
| `air_entre_niveaux` | L'air qui passe d'un niveau à l'autre (`[[air_entre_niveaux]]`) : un débit donné, ou une trémie dont le débit suit l'écart de température (Cooper 1989), en mélanges croisés d'EnergyPlus |
| `aeration` | Les fenêtres qu'on ouvre : façades, heures, seuils, assiduité, une façade ou traversant ; le débit du vent et du tirage |
| `trombe` | Le mur Trombe à lame fermée, en allège, avec tablette ou ouverture d'été |
| `serre` | La serre accolée non chauffée : une zone de plus devant la façade, hors des m² chauffés, son bilan d'énergie |
| `sondes` | Un champ de sondes géothermiques : la température de l'eau qui revient du sol, suivie sur plusieurs années |
| `moteur` | EnergyPlus : sa version, ses réglages, et son journal d'erreurs, qui arrête une étude fautive |
| `geometrie` | La découpe d'un masque en morceaux convexes, les seuls qu'EnergyPlus ombre juste : par bandes, depuis la face percée de ses baies, sans trou ni recouvrement |
| `services`, `config` | Les occupants devant leurs BSO, la casquette, le vitrage, le soleil sur une façade, constantes sourcées ; le confort d'été est dans `confort` |

Comment tout cela s'enchaîne, en schémas, est dans [docs/ARCHITECTURE.md](ARCHITECTURE.md).
Ce qui n'est pas encore fait, et par quel moyen le faire, est dans [docs/FEUILLE_DE_ROUTE.md](FEUILLE_DE_ROUTE.md).

## Ce qui est vérifié

`verification/` rejoue à travers cette chaîne des cas dont le résultat est connu par ailleurs :

| Fichier | Ce qu'il rejoue | Référence | Écart mesuré |
|---|---|---|---|
| `bestest.py` | 8 cas de la norme ANSI/ASHRAE 140, dont 4 avec casquette ou joues | EnergyPlus sur les modèles du laboratoire NREL | 0,05 % au plus |
| `bestest_nuit.py` | Les 4 cas de ventilation de nuit (650, 950, 650FF, 950FF) | de même | 0,03 % au plus |
| `bestest_serre.py` | Le cas 960, la serre accolée, 2 pièces ; écrit à la main, puis par l'élément `serre` réglé comme le cas | de même | 0,05 % au plus ; l'élément rend le même calcul (0,00 %) |
| `dalle.py` | Les 16 cas de dalle sur terre-plein, avec le sol calculé d'EnergyPlus | 3 solutions numériques vérifiées | de -2,3 % à +3,5 % selon le cas |
| `ouvrants.py` | Le débit d'air des fenêtres ouvertes, sur une façade puis en traversant | Les formules de `rayflect.aeration`, recalculées à la main à chaque pas de temps | 0,2 % au plus sur l'année |
| `reponse_thermique.py` | Un essai de réponse thermique sur une sonde géothermique seule, 3 sols | La conductivité du sol donnée, à retrouver sur la pente | de +2,6 % à +3,9 % |
| `maisons_jumelles.py`, `maisons_jumelles_phases.py` | La maison N2 de Holzkirchen (annexe 71 de l'AIE), 2018-2019 : 3 contrôles sans EnergyPlus, puis la chauffe constante et la phase « occupants 1 » en 2 zones ; les mesures ne sont pas dans le dépôt | Le chauffage et les températures mesurés, critères fixés d'avance dans `verification/maisons_jumelles/LISEZMOI.md` | chauffe constante : énergie 0,925, tient, coefficient de déperdition 0,875, ne tient pas ; occupants 1 : énergie 0,925, tient, températures et écart type horaire ne tiennent pas |
| `etes_mesures.py`, `etes_mesures_calcul.py` | Une maison d'essai inoccupée de Loughborough, du 01/06 au 30/09/2021, sans chauffage ni fenêtre ouverte ; les mesures ne sont pas dans le dépôt | Les températures mesurées de chaque niveau, 7 critères fixés d'avance dans `verification/etes_mesures/LISEZMOI.md` | étage : 5 critères sur 7, 165 °C.h au-dessus de 26 °C contre 307 mesurés ; rez-de-chaussée : 1 sur 7, ne tient pas |
| `trombe_los_alamos.py` | Un mur Trombe à lame fermée, cellule d'essai de Los Alamos, février 1982 | Les températures mesurées des 2 faces du mur ; les mesures ne sont pas dans le dépôt | 1 °C en moyenne, flux à travers le mur +14 % |

Les lignes `ouvrants.py` et `reponse_thermique.py` contrôlent un montage contre sa formule : elles ne remplacent pas une mesure. Les 8 premiers cas se jouent avec la série courante ; les autres par `pytest -m lent`. `prototype/` contient les scripts d'essai de bout en bout.

Le fichier météo de la norme n'est pas redistribué ici : `verification/reference.py` le prend chez son
éditeur au premier lancement et contrôle son empreinte.

## Ce qui n'y est pas encore

- Les murs-rideaux, les fenêtres de toit et la forme des toits dans la lecture des maquettes.
- Une interface : tout se lance par la commande `rayflect`.
- Une recherche au-delà de la palette : `rayflect proposer` essaie 9 mesures passives courantes et leurs
  combinaisons, pas toutes les profondeurs de casquette ni tous les isolants.
- Le tirage d'air entre niveaux par le réseau de flux d'air (une trémie ou un débit donné entre 2 niveaux voisins
  se décrit, `[[air_entre_niveaux]]`, sans écart de pression ni vent), la lame ventilée d'un mur Trombe, le sol calculé sous le bâtiment dans une
  étude (il est prouvé à part, dans `verification/dalle.py`).
- Des sources pour plusieurs hypothèses, marquées `[H]` dans le code.
- Un calcul de lumière point par point, et l'éblouissement de la norme NF EN 17037 (probabilité DGP) : ils
  demandent Radiance. L'indice d'EnergyPlus compare des protections, pas des parts de vitrage.

## Les fichiers de la racine

| Fichier ou dossier | Ce que c'est |
|---|---|
| `src/rayflect/` | Le code du paquet `rayflect` et la commande du même nom. |
| `tests/` | Les essais du dépôt, un par comportement ; ceux qui demandent EnergyPlus sont sautés s'il manque. |
| `exemples/` | Des études complètes à rejouer, chacune avec son `LISEZMOI.md` et ses chiffres. |
| `docs/` | Le guide d'installation, l'architecture, la feuille de route, et ces pages. |
| `verification/` | Les cas dont le résultat est connu par ailleurs (normes, mesures, données ouvertes), rejoués à travers Rayflect ; voir plus haut. |
| `outils/` | `controle_avant_commit.py`, qui refuse les fichiers de données, ceux de plus de 300 ko et les mots interdits du poste ; `exporter_pour_publication.py`, qui prépare une copie du dépôt sans son historique, prête à être publiée. |
| `verrouillage.txt` | Les versions exactes des paquets avec lesquelles les essais et les vérifications ont été joués (`pip install -r verrouillage.txt`). |
| `prototype/` | Anciens scripts d'essai de bout en bout, gardés ; ses sous-dossiers de données ne sont pas versionnés. Voir [prototype/LISEZMOI.md](../prototype/LISEZMOI.md). |
| `CONTRIBUER.md`, `CONTRIBUTING.md` | Le même guide pour contribuer, en français (le plus complet) et en anglais. |
| `CITATION.cff`, `LICENSE`, `CODE_OF_CONDUCT.md`, `SECURITY.md` | Comment citer, la licence, les règles de conduite, comment signaler une faille. |
| `pyproject.toml`, `.githooks/`, `.github/` | La configuration du paquet et du style ; le contrôle avant commit ; les modèles de tickets, de demandes de fusion et les essais automatiques. |
