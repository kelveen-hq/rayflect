# Journal des versions

Les versions de Rayflect, de la plus récente à la plus ancienne. Le texte complet de chacune est sur la page de sa
version GitHub, liée en titre. Pour retrouver les chiffres d'une étude faite avec une version précédente, citer et
installer cette version.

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
