# Comment c'est fait

Ce document explique la chaîne de calcul de bout en bout, en schémas. Il se lit sans ouvrir le code ; chaque
case porte le nom du module qui la réalise, dans `src/rayflect/`.

## 1. La chaîne, d'un coup d'œil

Un fichier d'étude entre, un tableau de comparaison sort. Entre les 2, le bâtiment passe par 4 états : un
relevé, un modèle, un fichier de calcul, des résultats.

```mermaid
flowchart TD
    E[Fichier d'étude TOML<br/>etude.lire] --> B{D'où vient<br/>le bâtiment ?}
    B -->|maquette IFC| I[io/lecture_ifc]
    B -->|plans DXF| D[io/lecture_dxf]
    B -->|quelques chiffres| C[io/releve_par_chiffres]
    B -->|bâtiment commun JSON| J[io/lecture_batiment_commun]
    A[Une adresse<br/>io/depuis_adresse : IGN, RNB, BD TOPO, BDNB] -->|rayflect releve --adresse| JS[bâtiment commun JSON]
    G[Une emprise GeoJSON<br/>io/depuis_geojson, sans réseau] -->|rayflect releve emprise.geojson| JS
    JS --> J
    J --> R
    I --> R[LE RELEVÉ<br/>io/releve<br/>niveaux, baies, ce qui manque]
    D --> R
    C --> R
    R --> M[LE MODÈLE<br/>io/releve_vers_honeybee<br/>un volume par niveau, les baies sur leurs murs]
    L[Lieu<br/>lieu : adresse ou coordonnées] --> W[Météo<br/>io/meteo : année type PVGIS, en heure normale, contrôlée]
    M --> S[UN SCÉNARIO<br/>voir le schéma 2]
    W --> S
    S --> F[LE FICHIER DE CALCUL<br/>in.idf, un par scénario]
    F --> X[EnergyPlus<br/>une année, plus le jour de base]
    X --> O[LES RÉSULTATS<br/>etude.calculer puis etude.presenter]
```

Le relevé est le pivot. Tout ce qui est en amont ne sert qu'à le produire, et tout ce qui est en aval ne
connaît que lui : ajouter une nouvelle source de bâtiment, c'est écrire un module qui rend un `Releve`.

## 2. Ce qui se passe dans un scénario

Chaque scénario repart du même relevé et refait le modèle. L'ordre des poses compte : ce qui règle les baies
vient avant ce qui s'appuie sur elles.

```mermaid
flowchart TD
    A[Modèle neuf depuis le relevé] --> V[1. Variantes de conception<br/>variantes : baies agrandies, part vitrée]
    V --> H[2. Parois, usage, chauffage, climatisation<br/>hypotheses.appliquer<br/>avec ce que le scénario change aux parois]
    H --> N[3. Ventilation mécanique et fenêtres<br/>ventilation.poser, aeration.poser<br/>celles de l'étude, ou celles du scénario]
    N --> P[4. Protections et plantes, dans l'ordre du fichier<br/>protections_solaires, vegetation]
    P --> T[5. Éléments d'un autre paquet<br/>extensions : voir le schéma 3]
    T --> U[6. Capteurs de lumière<br/>lumiere.poser_les_capteurs]
    U --> K[7. Voisins, si demandés<br/>environnement.entourer]
    K --> Z[8. Réglages du calcul et jour de base<br/>etude._reglages, puissance]
    Z --> Y[Écriture du fichier, retouches des éléments étendus<br/>puis l'émetteur rayonnant, en dernier : emetteur.retoucher]
    Y --> W[Calcul, lecture]
```

L'émetteur rayonnant (`emetteur`) est la dernière retouche du fichier : quand sa part n'est pas nulle, le système
idéal de chaque pièce chauffée, écrit par Honeybee en objet modèle, est réécrit en objets développés, avec un radiateur
devant lui. Tout ce qui lit le chauffage lit les 2 sorties ensemble (`etude.CHAUFFAGES`, `bilan.RADIATEUR`,
`sondes.CHAUFFAGES`).

Le premier scénario sans aucun changement est la référence : c'est à lui que les autres se comparent, et ses
températures servent aux protections manœuvrées par les occupants.

## 3. Ouvrir l'outil à un autre logiciel

Il y a 2 façons de brancher quelque chose que ce dépôt ne connaît pas. Aucune ne demande de modifier le dépôt.

```mermaid
flowchart LR
    subgraph AUTRE[Un autre logiciel]
        Q[Son propre calcul]
        G[Son propre paquet Python]
    end
    subgraph ICI[Ce dépôt]
        AH[apports<br/>type apport_horaire]
        EX[extensions<br/>registre des types]
        ET[etude.calculer]
    end
    Q -->|un fichier CSV<br/>8 760 heures, en watts| AH
    G -->|déclare un type<br/>et sa fonction poser| EX
    AH --> EX
    EX --> ET
```

**Par un fichier.** L'autre logiciel fait son calcul de son côté et écrit, heure par heure, la chaleur qu'il
apporte ou retire aux locaux. Le type `apport_horaire` la lit et la donne à EnergyPlus. Les 2 programmes ne
se connaissent pas : ils n'ont en commun qu'un format de fichier, décrit dans `apports.py`.

**Par un paquet.** Un paquet Python déclare un type d'élément : un nom, une classe pour ses paramètres, une
fonction qui modifie le modèle ou ajoute du texte au fichier de calcul. Le fichier d'étude s'en sert alors
comme d'un type du dépôt. La marche à suivre est en tête de `extensions.py`.

Le bâtiment lui-même peut venir d'un autre logiciel sans maquette, par la table `[batiment]` : une emprise,
des niveaux, une aire de vitrage par orientation.

## 4. Ce qui entre

| Table du fichier d'étude | Ce qu'elle dit | Module |
|---|---|---|
| `maquette`, `[plan]` | Le bâtiment, depuis une maquette IFC, des plans DXF ou un bâtiment commun (JSON) | `io/lecture_ifc`, `io/lecture_dxf`, `io/lecture_batiment_commun` |
| `[batiment]` | Le bâtiment par ses chiffres, sans maquette ; `niveaux_non_chauffes`, `mitoyennes` ; `[[batiment.baie]]` : des baies une par une (orientation, niveau, largeur et hauteur ou aire, allège, position, nombre, vitrage propre), qui remplacent `vitrage_m2` sur leur orientation ; les protections et fermetures les visent par `niveaux` et `baies` ; `hauteurs_d_etage_m` (une par niveau) ; `[batiment.toit]` : un toit à 2 pans sur des combles chauffés (pente, faîtage, hauteur d'égout), et des châssis de toit (`paroi = "toit"`) | `io/releve_par_chiffres`, `protections_solaires.visees` |
| `[lieu]` | Une adresse, un nom de ville ou des coordonnées ; en découlent commune, altitude, zone climatique et température de base ; une clé inconnue est refusée | `lieu`, `climat` |
| `usage`, `periode`, `fenetres`, `climatisation`, `consigne` | Qui occupe, depuis quand c'est construit, ce que tient le thermostat | `hypotheses`, `puissance` |
| `fenetres_ouvertes_sous_climatisation` | Sous climatisation, les fenêtres restent fermées tant qu'il fait plus chaud dehors que la consigne de froid ; `true` rend l'ancienne règle (les seuils de la RE2020 seuls) | `aeration` |
| `[usage_regle]` | Ce qu'on sait de l'usage au-delà de ses valeurs par défaut ; `chauffage_c` peut nommer une température mesurée du catalogue ; `froid_reduit_c` climatise en occupation seule (`"re2020"` : 30 °C hors occupation) | `hypotheses.usage_regle`, `hypotheses.froid_reduit_retenu`, `comportements` |
| `type_d_ouvrant` | L'aire que libère l'ouvrant des fenêtres (Th-BCE, tableau 44) : française par défaut | `hypotheses.OUVRANTS`, `aeration` |
| `[parois]` | Isolant, vitrage, inertie ; `absorption_interieure` des faces intérieures ; `[[parois.paroi]]` : un mur, un toit, un plancher ou un `plancher_intermediaire` (entre 2 niveaux, couches du haut vers le bas, `niveau` celui du dessus) donné par ses couches (de l'intérieur vers le dehors) ou par son U, pour toutes ses faces ou par orientation (murs) et par niveau, la plus précise l'emporte ; U recalculé avec Rsi et Rse de NF EN ISO 6946, dit à côté de `u_source` ; un scénario qui changerait la paroi commune sans toucher les parois données est refusé (il donne alors sa propre liste) | `hypotheses.Parois`, `hypotheses.ParoiDonnee` |
| `[ponts_thermiques]`, ou `ponts_thermiques = false` | Comptés par défaut : les ponts thermiques de liaison de la 3CL-DPE 2021 (§3.4) : plancher bas, intermédiaire et haut, refend et menuiserie / mur, ψ selon le type d'isolation (donné, sinon celui de la période), longueurs lues sur la géométrie, posés dans le U des murs extérieurs ; `murs`, `plancher_bas`, `plancher_haut`, `menuiseries`, `dormant_cm`, `retour_d_isolant`, `logements` (sans lui, refends non comptés et demandés ; hauteur sous plafond = pièce du modèle moins 20 cm de plancher [H]) ; hors logement, ψ empruntés [H], refends non comptés ; un balcon qui porte son ψ l'emporte sur la liaison sous sa dalle ; après 2012, ponts bornés par la RT2012 ou la RE2020 (0,6 W/m.K au plancher intermédiaire, 0,28 ou 0,33 W/K par m² sur l'ensemble), sauf `plafond_de_la_norme = false` ; 1 ligne dans les hypothèses du compte rendu, le détail dans `ponts_thermiques` du bilan ; `false` : l'ancien calcul, fichiers d'entrée identiques. Ou une liste qui remplace les forfaits : `dimensions` (interieures ou exterieures, à dire), `[[ponts_thermiques.liaison]]` (`nom`, `psi_w_m_k`, `longueur_m` ou `regle`, `vers` : dehors, sol, local ; `niveau`, `orientations`) et `[[ponts_thermiques.ponctuel]]` (`nom`, `chi_w_k`, `nombre`, `vers`), posés dans le U des murs extérieurs, des planchers sur le sol ou sur le local ; une somme négative ne retire pas plus de la moitié d'un U [H] | `ponts_thermiques` |
| `[ventilation]` | Double flux et sa récupération (`recuperation`), surventilation de nuit ; une autre clé est refusée | `ventilation`, `etude.Etude.la_vmc` |
| `[energie]` | L'énergie achetée, pour le CO2 et les euros | `energie` |
| `[energie] chauffage` parmi `systemes.GENERATEURS`, `[energie.installation]` | Une installation décrite : générateur, émetteur, réseau, années, puissance, SCOP, départ d'eau, climatiseur et SEER ; une clé inconnue est refusée ; sans ces clés, rien ne change | `systemes` |
| `[dimensionnement]` | La température extérieure de base | `puissance` |
| `[objectifs]`, `[propositions]` | Les objectifs que `rayflect proposer` cherche à tenir, la palette et ses combinaisons | `propositions` |
| `[carbone]`, `[scenario.carbone]`, `carbone_kg` | Les facteurs, masses et matériaux du carbone construit ; le total d'une FDES | `carbone` |
| `[scenario.cout]` ; `[energie] taux_d_actualisation`, `derive_du_prix_de_l_energie`, `retour_vise_ans` | Le coût d'un scénario (investissement, entretien, durée de vie, ou `prix_de_reference` : des coûts de référence cités, demandés mesure par mesure avec leur quantité), le taux et la dérive pour la valeur actuelle nette, le retour visé pour le prix maximal ; aucun n'est supposé ; une clé inconnue est refusée | `rentabilite`, `couts_de_reference` |
| `[lieu] heure_des_horaires`, `jours_feries`, `fuseau`, `annee_du_calendrier` | L'heure des occupants (légale par défaut, ou normale), leurs jours fériés et l'année de leur calendrier (celle de la météo, sinon 2017) ; la météo reste à l'heure normale | `horloge` |
| `[lieu] climat` | L'année type, une année réelle, l'été le plus chaud depuis 2000, le climat 2040-2049 ; une liste les compare ; le compte rendu dit les jours de canicule de la météo jouée | `io.climats`, `etude.calculer_par_climat`, `canicule` |
| `planchers_adiabatiques` | `true` : le plancher entre 2 niveaux chauffés ne conduit pas la chaleur (l'ancien calcul, avant le ticket 30) ; par défaut il la conduit, dalle de béton armé de 20 cm (λ et Cp de Th-bât [S], épaisseur [H]) ou `plancher_intermediaire` donné | `io/releve_vers_honeybee`, `hypotheses` |
| `[[air_entre_niveaux]]` | L'air entre 2 niveaux voisins : un débit donné, ou une trémie (largeur et longueur, ou aire) dont le débit suit l'écart de température, en ZoneCrossMixing par paliers | `air_entre_niveaux` |
| `[sol]`, `[local_sous_le_plancher]`, `convection_exterieure`, `[lieu] meteo`, `[lieu] albedo_du_sol_horaire` | Le sol sous le plancher (par défaut, depuis le 19/12/2026 : Ue de la 3CL du terre-plein contre la loi `air_amorti`), ou un local à température donnée (cave, vide sanitaire, parking), le vent sur les parois, un fichier météo donné, l'albédo du sol heure par heure (un fichier ou la météo) | `exterieur` |
| `ombres_tous_les_n_jours` | L'espacement du calcul des ombres : 1 jour par défaut, à espacer si le calcul est trop long | `moteur` |
| `calculs_en_meme_temps` | Combien de scénarios calculer en même temps : la moitié des processeurs du poste par défaut, 1 pour les jouer l'un après l'autre | `moteur` |
| `[[scenario]]` | Ce qu'on compare : éléments, parois changées, âges d'une plantation, consigne de chauffage (`chauffage_c`) | `etude`, et les modules du schéma 2 |
| élément `ouvrants` | Les fenêtres qu'un scénario ouvre : façades, heures, seuils, traversant ou non, part des jours où l'on ouvre (`assiduite`), en plus de l'occupation (`aussi_en_occupation`), part des fenêtres ouvertes mesurée (`part_des_occupants`), loi selon la température du dehors à l'essai (`loi`) | `aeration`, `comportements` |
| élément `fermeture` | Une fermeture que le bâtiment a déjà (volet roulant, volet battant, persienne, store vénitien extérieur, store intérieur) : sa résistance ajoutée (3CL, ou `delta_r`, ou classe 4 ou 5), sa couleur, fermée la nuit, le jour à la chaleur ou certains mois, part des jours (`assiduite`) et des baies (`part_des_occupants`) ; une baie à 2 états, ouverte ou fermée ; sa lumière du jour calculée ouverte (un programme EMS au recalcul des ombres, une sortie par baie), puis corrigée heure par heure par `lumiere.lire` | `fermetures`, `comportements` |
| élément `store_toile` | Un store banne (ombre au-dessus de la baie, transparente à la toile) ou vertical (2e état de la baie), déployé au soleil, en saison ou toujours ; avec une banne, l'étude entière se calcule sans les reflets du soleil, sauf si elle porte aussi des plantes | `fermetures` |
| `fourchette_des_occupants`, ou `rayflect etude --fourchette` | Chaque scénario joué 3 fois : personne ne manœuvre, comme mesuré, à chaque occasion ; fenêtres, ouvrants et BSO manuels | `fourchette`, `comportements` |
| `fourchette_bureaux_loi_de_rijal` | En option, un bureau non climatisé joue au point « mesuré » de la fourchette la loi de Rijal et al. 2008 aux heures d'occupation (la part des fenêtres ouvertes selon la température de la pièce et du dehors, dans EnergyPlus), à la place des 60 % des jours ouverts ; le chauffage en sort en borne haute ; refusée sans fourchette, hors bureau ou sous climatisation | `fourchette`, `aeration` |
| élément `appareil` | Un appareil à heures fixes : puissance, heures, jours, mois, niveau ; plusieurs par scénario | `appareils` |
| élément `ventilation` | La ventilation mécanique d'un scénario : double flux, surventilation | `ventilation` |
| élément `capteur_solaire_a_air` | Un capteur solaire à air en façade, tôle perforée, ou pleine à l'essai : orientations, surface ou part de la façade, absorption, émissivité, débit par m², efficacité d'échange, heures de marche, ventilateur ; calculé après le calcul du bâtiment, sur le soleil que reçoivent ses murs | `capteur_solaire_a_air` |
| élément `mur_trombe` | L'allège des façades visées devient un mur lourd et sombre derrière une vitre | `trombe` |
| élément `sondes` | Un champ de sondes géothermiques posé sur les besoins du scénario | `sondes` |

Tout ce qui n'est pas donné prend une valeur par défaut, et le compte rendu dit laquelle et d'où elle vient.

## 5. Ce qui sort

`resultats.json` suit un format écrit à part, pour qu'un autre logiciel le lise sans lire ce code :
`src/rayflect/resultats.schema.json` (JSON Schema 2020-12), version 1. Chaque fichier le dit en tête :
`"format": {"nom": "rayflect-resultats", "version": 1, "empreinte": "…"}`. L'empreinte change dès que le schéma
change ; un lecteur garde celle qu'il sait lire. Un bilan qui ne suit pas son format n'est pas écrit.
`python -m rayflect.resultats resultats.json` contrôle un fichier.

Par scénario, dans `resultats.json` et dans le compte rendu :

| Sortie | Unité | D'où elle vient |
|---|---|---|
| Heures au-dessus de 26 °C, par niveau et par côté | heures d'occupation | Température ressentie d'EnergyPlus |
| Lumière du jour suffisante | part des heures d'occupation à 300 lux | `lumiere` |
| Trop de lumière et éblouissement, à 1 m de la baie | part des heures au-dessus de 2 000 et 3 000 lux, et d'un indice DGI de 22 | `lumiere` |
| Besoin de chauffage, besoin de froid sensible, froid avec la vapeur condensée | kWh par an | Charges idéales d'EnergyPlus, et radiateur rayonnant pour le chauffage (`emetteur`) |
| Énergie achetée, CO2, dépense | kWh, kg, euros | `energie` |
| Chauffage au jour de base, pointes de chauffage et de froid | kW | `puissance` |
| Avec une installation décrite (clé `systemes`) : énergie achetée par le système, rendement et COP saisonniers, appoint, pointe électrique, EER saisonnier, puissance de la machine et puissance qu'il faudrait à chaque scénario, température de bivalence, écart à la référence, puissance des émetteurs par niveau et par pièce au jour de base | kWh, kW, °C | `systemes`, `energie` |
| Une plantation dans le temps (`annees`) : taille, ombre végétale mois par mois, degrés-heures, chauffage, lumière, âge par âge | m, part du soleil des baies, °C.h, kWh | `trajectoire` |
| Carbone des matériaux ajoutés (A1 à A3), élément par élément ; CO2 évité par an et retour | kg CO2e, ans | `carbone` |
| Avec un coût donné (clé `rentabilite`) : dépense d'énergie évitée, gain net, délai de retour simple, valeur actuelle nette (taux et dérive donnés), écart de puissance requise, retour carbone ; avec un retour visé (clé `prix_maximal`) : le prix maximal, simple et actualisé | €, ans, kW | `rentabilite` |
| Degrés-heures d'inconfort à la façon de la RE2020, heures au seuil + 1 et + 2 °C, part de la nuit en logement | °C.h et heures par an | `confort` |
| D'où vient la chaleur et où elle part : murs et baies par façade, toiture, plancher, air, apports, chauffage, froid | kWh par mois et par an | `bilan` |
| Le toit sur l'année, pour un scénario qui change le toit (clé `toit_frais`) : froid évité ou degrés-heures évités, chauffage en plus, net, euros et CO2 évités avec `[energie]`, chaleur du toit l'hiver et l'été, « à savoir » quand le net est négatif ou proche de 0 | kWh, °C.h, euros, kg | `toit_frais` |
| Température d'air et température ressentie de chaque pièce chauffée ou occupée, heure par heure (clé `temperatures_horaires`, un fichier CSV par scénario, `temperatures_horaires_<scénario>.csv`, à côté de `resultats.json`) | °C, 8 760 lignes, en heure normale du lieu | `temperatures_horaires` |
| Capteur solaire à air, heure par heure (clé `capteur_solaire_a_air`, un fichier CSV par scénario, `capteur_solaire_a_air_horaire_<scénario>.csv`) : besoin de chauffage, chauffage évité (borné par le besoin de chaque heure), part du besoin, chaleur produite et non utilisée, électricité du ventilateur si elle est donnée, par mois et par an ; euros et CO2 avec `[energie]` ; ce qui n'est pas compté | kWh, parts, euros, kg | `capteur_solaire_a_air`, `energie` |
| Production photovoltaïque en courant continu (clé `production_pv_kwh`) | kWh par an | `protections_solaires` |
| Photovoltaïque heure par heure, sans batterie (clé `photovoltaique`, un fichier CSV par scénario, `photovoltaique_horaire_<scénario>.csv`) : production après l'onduleur, consommation électrique comptée poste par poste, consommé sur place, surplus, acheté ; autoconsommation et autoproduction, par mois et par an ; achat évité et surplus en euros avec une table `[energie]` | kWh, parts, euros | `autoconsommation`, `energie` |
| La fourchette des occupants (clé `fourchette_des_occupants`) : par scénario, chauffage, froid, degrés-heures et heures au-dessus de 26 °C mesurés, et leur étendue [jamais ; toujours] ; si le classement des scénarios tient ou s'inverse ; « jamais » et « toujours » joués dans `occupants_jamais` et `occupants_toujours` | kWh, °C.h, heures | `fourchette` |
| Ce que le scénario change | texte | Chaque module le dit lui-même |
| Ce qui reste à demander | texte | Relevé, lieu, météo, énergie, dimensionnement |
| Ce qui a produit le résultat (clé `moteur`) : versions d'EnergyPlus, de Python et des paquets, réglages du calcul, nombre d'avertissements par scénario, nombre de calculs lancés ensemble | texte | `moteur` |
| Ce qu'un élément d'un autre paquet a lu de ses résultats (clé `extensions`, par scénario) | ce qu'il rend | `extensions` |
| Sondes géothermiques : température de l'eau qui revient du sol la première et la dernière année, dérive, part du froid servie en géocooling (sous `extensions`) | °C, K | `sondes` |

Les températures horaires sont dans un fichier par scénario et non dans `resultats.json` : 8 760 valeurs par pièce
et par scénario le rendraient énorme. Le CSV suit celui d'un `apport_horaire` (UTF-8, virgule, point décimal, une ligne
d'en-tête). Colonne 1 `date_heure_normale` : le début de l'heure, en heure normale du lieu, celle des sorties
d'EnergyPlus toute l'année, heure d'été comprise (voir `horloge` : seuls les plannings des occupants suivent l'heure
légale ; EnergyPlus étiquette la même heure par sa fin). Puis `air_c [clé de la pièce]` pour chaque pièce, puis
`ressentie_c [clé de la pièce]`, 2 décimales ; la clé est celle de `pieces` dans `resultats.json`.

## 6. Les règles que le code suit

- **Chaque valeur porte son origine.** `[S]` lue dans une source citée, `[C]` citée par une autre source, `[D]`
  déduite par un calcul écrit dans le code, `[H]` hypothèse sans source, à remplacer ou à demander.
- **Ce qui manque se demande.** Un relevé incomplet ne s'invente pas : il liste ses manques, et le compte
  rendu les met en tête. Ce que la source dit et que le calcul ne prend pas encore est listé aussi
  (`Releve.non_lus`), jamais perdu en silence.
- **Les niveaux échangent par leur plancher.** 2 niveaux voisins, chauffés ou non, partagent une paroi par où la
  chaleur passe (depuis le ticket 30 ; `planchers_adiabatiques = true` rend l'ancien calcul, où 2 niveaux chauffés
  étaient séparés par 2 demi-planchers sans échange), même quand une maquette laisse l'épaisseur de la dalle entre
  leurs volumes, et seulement si le modèle reste valide (sinon le plancher reste adiabatique et l'aire non reliée est dite) ; un mur mitoyen n'échange pas avec le dehors (`io/releve_vers_honeybee`).
- **Une limite s'écrit là où elle agit.** Ce qu'un module ne modélise pas est dit dans son en-tête et dans la
  feuille de route, pas seulement dans une note à part.
- **Un essai vérifie un sens physique, pas une valeur.** Plus de vitrage au sud demande plus de froid ; un
  arbre fait plus d'ombre en grandissant. Les valeurs, elles, se vérifient contre la norme ANSI/ASHRAE 140
  (`verification/`).
- **Un calcul fautif ne rend pas de chiffres.** EnergyPlus écrit ce qu'il remarque dans son journal
  (`eplusout.err`). Une erreur grave ou fatale arrête l'étude, et son message est rendu en clair (`moteur`).
- **Un scénario se joue en 4 temps, chacun dans sa fonction** (`etude.py`) : construire le bâtiment, écrire le
  fichier d'EnergyPlus, le lancer, lire ses résultats. Le fichier ne se retouche qu'à l'écriture, et l'année
  ne se lit que par `puissance.Annee`, qui écarte les 24 heures du jour de base et refuse une série qui
  n'est ni l'une ni l'autre.
- **Un calcul dit où il en est.** `etude.calculer` rend à qui le suit la liste des étapes, celle en cours, la
  part faite et le temps restant estimé (`etude.Avancement`). La part vient d'EnergyPlus lui-même, qui écrit
  la date de l'année qu'il calcule (`moteur.Suivi`) ; la commande `rayflect` l'affiche (`cli.Affichage`).
- **Lancer les scénarios ensemble ne change aucun chiffre.** Le bâtiment tel qu'il est se calcule d'abord,
  seul : ses températures servent aux occupants des scénarios suivants. Les autres sont lancés ensemble.
- **Un défaut lourd dit son poids.** Une hypothèse prise par défaut qui pèse 15 % ou plus sur le chauffage ou les
  degrés-heures (étanchéité, apports, inertie, U des murs et du toit) est citée dans « à demander », avec son poids
  mesuré par `verification/poids_des_hypotheses.py` (`hypotheses.POIDS_DES_HYPOTHESES`). Un poids se remesure quand un
  défaut change.
- **Un résultat suit son format.** Ajouter une clé facultative à `resultats.json` change l'empreinte du schéma ;
  retirer, renommer ou rendre obligatoire une clé change sa version (`resultats.py`).
- **Une seule heure pour tout ce qui lit l'heure.** La météo, le soleil et les sorties d'EnergyPlus sont à l'heure
  normale ; les plannings des occupants, à l'heure légale. EnergyPlus décale tous les plannings à l'heure d'été,
  fichiers horaires compris (mesuré) sauf si leur champ « Adjust Schedule for Daylight Savings » vaut No : ceux qui
  suivent la météo (convection, mur végétal, apport horaire) sont écrits tels quels avec No, et nommés sans leur
  chemin ; les BSO manœuvrés, écrits par Honeybee, passent par `horloge.pour_energyplus`. Ce qui relit les sorties
  (heures occupées, nuit du logement) les relit par `horloge.occupees` et `heures_legales`, qu'un essai tient égales
  à ce que le calcul joue.
- **Rien de téléchargé n'entre dans le dépôt.** La météo et les cartes vont dans un cache hors dépôt (`cache`).

## 7. Où regarder pour...

| Je veux... | J'ouvre... |
|---|---|
| Lire un nouveau format de bâtiment | `io/releve.py`, puis un des 4 modules de lecture comme exemple |
| Lire un bâtiment décrit par un autre logiciel, avec la provenance de chaque valeur | `io/lecture_batiment_commun.py` |
| Partir d'une adresse, sans maquette : ce qui est lu dans les bases publiques, ce qui est supposé | `io/depuis_adresse.py` |
| Partir d'une emprise GeoJSON : les noms d'attributs lus, la provenance, les cas refusés | `io/depuis_geojson.py` |
| La note de confiance d'un relevé par adresse ou par emprise, et ses poids | `io/confiance.py` |
| Ajouter une protection solaire | `protections_solaires.py`, et `etude.TYPES` |
| Changer la façon dont les fenêtres s'ouvrent, ou le débit qui en sort | `aeration.py` |
| Relancer un second calcul sur les résultats d'un scénario | `sondes.py`, qui le fait pour la boucle de sol |
| Brancher un calcul fait ailleurs | `apports.py` |
| Rejouer une consigne de chauffage mesurée heure par heure | `consignes_horaires.py` |
| Décrire un appareil à heures fixes, sans fichier | `appareils.py` |
| Déclarer un type depuis un autre paquet, retoucher le fichier d'EnergyPlus, lire une sortie de plus | `extensions.py` |
| Compter les ponts thermiques, changer un ψ ou une longueur | `ponts_thermiques.py`, ou `[ponts_thermiques]` dans l'étude |
| Changer une hypothèse d'usage | `hypotheses.py`, ou `[usage_regle]` dans l'étude |
| Changer l'émetteur de chauffage, sa part rayonnante, ou revenir au seul soufflage par défaut | `emetteur.py` (`EMETTEUR_TYPE`, `EMETTEUR_TYPE_PAR_DEFAUT`), ou `emetteur` et `part_rayonnante` dans l'étude |
| Changer l'heure, les jours fériés ou l'année du calendrier des occupants | `horloge.py` (`HEURE_PAR_DEFAUT`, `FERIES_PAR_DEFAUT`, `CALENDRIER_DE_LA_METEO`), ou `[lieu]` dans l'étude |
| Comprendre pourquoi une étude est refusée | `moteur.py`, et le journal `eplusout.err` du scénario |
| Comprendre un chiffre du compte rendu | `etude.calculer`, qui assemble tout |
| Lire `resultats.json` depuis un autre logiciel, ou y ajouter une clé | `resultats.schema.json`, puis `resultats.py` |
| Chercher les mesures qui tiennent des objectifs, ou changer la palette essayée | `propositions`, `etude.proposer` |
| Comprendre pourquoi un scénario chauffe moins ou surchauffe plus | `bilan`, le bilan par poste et par façade |
| Le confort d'été de la RE2020, et en quoi Rayflect s'en écarte | `confort` |
| Savoir ce qui n'est pas fait | `docs/FEUILLE_DE_ROUTE.md` |
