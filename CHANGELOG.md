# Journal des versions

Les versions de Rayflect, de la plus récente à la plus ancienne. Le texte complet de chacune est sur la page de sa
version GitHub, liée en titre. Pour retrouver les chiffres d'une étude faite avec une version précédente, citer et
installer cette version.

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
