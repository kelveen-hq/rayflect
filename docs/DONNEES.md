# D'où viennent les données

Ce que Rayflect demande à des services publics, ce qu'il en fait, et les choix de calendrier, de climat et d'usage
qui en découlent. Chaque valeur d'une étude porte sa marque : `[S]` lue dans une source citée, `[D]` déduite d'une
valeur lue, `[H]` hypothèse à remplacer. Le résumé est dans le [README](../README.md#doù-viennent-les-valeurs).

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
toit frais, le froid évité par un toit blanc est divisé par 2 ([exemples/toit_frais](../exemples/toit_frais/LISEZMOI.md)).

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
