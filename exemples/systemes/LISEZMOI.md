# Une pompe à chaleur et une climatisation réelles

Le calcul thermique rend des besoins. Cette étude dit ce qu'une vraie machine achète pour les couvrir, heure par heure,
et de combien baisse la puissance de la pompe à chaleur quand on isole les murs.

## Le bâtiment

Celui du guide d'installation ([docs/INSTALLATION.md](../../docs/INSTALLATION.md), §4) : des bureaux de 2 niveaux à
Bordeaux, 30 × 12 m, construits entre 1975 et 1988, l'année type de PVGIS, climatisés à 26 °C.

L'installation (`[energie]` et `[energie.installation]`) : une pompe à chaleur air-eau posée en 2018 sur des radiateurs,
un climatiseur split posé en 2018. 3 scénarios : tel quel ; murs isolés par 12 cm à l'extérieur ; BSO au sud pilotés
sur la chaleur.

## La rejouer

```bash
rayflect etude exemples/systemes/etude.toml
```

## Ce qu'elle rend (calcul du 19/12/2026, EnergyPlus 25.2)

Les ponts thermiques sont comptés (par défaut depuis le 10/12/2026) : 166 W/K, 14 % des pertes par l'enveloppe, ψ de
la 3CL empruntés aux logements [H]. Entre parenthèses, les chiffres sans eux (`ponts_thermiques = false`). Le plancher
bas sur terre-plein prend, depuis le 19/12/2026, le Ue de la 3CL contre la loi `air_amorti` (rayflect.exterieur) ; le
calcul du 16/12/2026, Upb contre 18 °C, donnait 19 120 kWh de chauffage tel quel, 7 258 kWh de froid, 48,59 kW au jour
de base et 90,38 kW de PAC requise (`[sol]` avec `loi = "constante"` le rend). Les chiffres publiés ici jusqu'à la
version 0.6.1 dataient d'avant la 0.6.0, où le plancher entre 2 niveaux chauffés s'est mis à conduire la chaleur ;
`planchers_adiabatiques = true` les rend.

| | tel quel | murs isolés 12 cm | BSO au sud |
|---|---:|---:|---:|
| besoin de chauffage, kWh | 20 357 (17 153) | 13 669 (11 432) | 20 381 (17 177) |
| besoin de froid avec la vapeur, kWh | 9 505 (9 386) | 9 373 (9 437) | 6 443 (6 161) |
| chauffage acheté (électricité), kWh | 8 480 (7 145) | 5 760 (4 823) | 8 489 (7 154) |
| rendement saisonnier de l'installation | 2,40 | 2,37 | 2,40 |
| COP saisonnier de la PAC (appoint compris) | 2,80 | 2,77 | 2,80 |
| pointe électrique du chauffage, kW | 12,32 (11,18) | 10,07 (9,27) | 12,32 (11,18) |
| chauffage au jour de base, kW | 49,46 (45,58) | 41,52 (39,01) | 49,46 (45,58) |
| puissance de PAC requise, à 7 °C dehors et 35 °C de départ, kW | 92,00 (84,78) | 77,23 (72,56) | 92,00 (84,78) |
| la même par la convention réglementaire, faute d'essai (un majorant) | 141,28 (130,20) | 118,60 (111,43) | 141,28 (130,20) |
| climatisation, électricité, kWh | 1 493 (1 475) | 1 470 (1 480) | 1 022 (979) |
| EER saisonnier | 6,37 | 6,38 | 6,30 |
| dépense d'énergie (chauffage et froid), € par an | 2 520 (2 178) | 1 827 (1 593) | 2 403 (2 055) |

Isoler les murs baisse la puissance au jour de base de 7,94 kW, et la puissance de PAC requise de 14,77 kW (22,68 kW
par la convention) : la PAC perd de la puissance par grand froid et quand l'eau est chaude, il faut donc la choisir plus
grosse que le besoin du jour de base. Par -5 °C dehors et 45 °C de départ (la loi d'eau des radiateurs), la régression
de hplib sur des mesures de certification (modèle générique à vitesse fixe) lui laisse 0,63 de sa puissance à 7 °C et
35 °C : c'est la valeur de calcul, à chaque heure comme au jour de base. La matrice par défaut de la méthode Th-BCE ne
lui en laisse que 0,41 (colonne des machines de plus de 100 kW ; 0,36 en dessous) : c'est la convention du calcul
réglementaire pour une machine sans essai, pénalisante par construction, donc un majorant, pas une estimation
(`puissance_par_la_convention = true` la prend pour le calcul). La fiche d'essai de la machine retenue tranche. Avant
le 10/12/2026, la courbe d'une PAC air-air d'EnergyPlus, empruntée [H] (0,65 par -5 °C, quel que soit le départ),
servait de valeur de calcul ; `puissance_par_la_courbe_air_air = true` la rend : 87,26 kW (80,35 sans ponts thermiques)
dans le bâtiment tel quel et 73,14 kW (68,51) murs isolés (calcul du 16/12/2026, pas rejoué depuis le plancher bas
du 19/12/2026). Le chauffage acheté ne change pas : la machine, dimensionnée sur le jour
de base, couvre toutes les heures sans appoint dans les 2 calculs, et le niveau de son COP reste réglé sur le SCOP. Les
BSO ne changent pas la puissance de chauffage (le jour de base se joue sans soleil) mais baissent l'électricité de la
climatisation de 32 %. Sans ponts thermiques, avec l'ancienne clé `pac` (rendement fixe 3 [H]) et le rendement de
climatisation fixe 3 [H], le même bâtiment tel quel achèterait 5 334 kWh de chauffage et 2 345 kWh de froid [D] (calcul du 16/12/2026, pas
rejoué depuis le plancher bas du 19/12/2026).

Le COP saisonnier vaut 2,80 dans le bâtiment tel quel parce que le niveau de la courbe y est réglé sur le SCOP par défaut
de la 3CL-DPE 2021 pour cette PAC (2,8) : la loi de Ruhnau et al. ne donne que la forme selon l'heure et le départ d'eau.
Les autres scénarios gardent la même machine, leur COP en découle. `scop = ...` règle la courbe sur la machine réelle.

## Le retour sur investissement

Les coûts de cet exemple sont **saisis à titre d'exemple [H]** dans `etude.toml` : 60 000 € pour isoler les murs
(30 ans, sans entretien), 20 000 € pour les BSO (25 ans, 200 € d'entretien par an), un taux d'actualisation de 4 % et une
dérive du prix de l'énergie de 2 % par an. Ce ne sont ni des devis ni des valeurs de Rayflect, qui n'en suppose aucune :
sans `[scenario.cout]`, rien ne sort ; sans taux ni dérive, seul le délai simple sort.

| face à « tel quel » | murs isolés 12 cm | BSO au sud |
|---|---:|---:|
| dépense d'énergie évitée, € par an | 693 (585) | 117 (123) |
| gain net (entretien déduit), € par an | 693 (585) | -83 (-77) |
| retour simple, ans | 86,6 (102,6), au-delà des 30 ans | aucun : pas d'économie nette |
| valeur actuelle nette, € | -44 701 (-47 085) | -20 875 (-20 759) |
| retour carbone, ans | 6,8 (8,0) | 53,7 (50,3) |
| écart de puissance de PAC requise, kW | -14,77 (-12,22) | 0 |

Le retour carbone des murs isolés suit la laine minérale comptée par m² et par m².K/W depuis le 10/12/2026 (1,63 kg
CO2e).

L'écart de puissance de PAC n'est jamais converti en euros : une machine plus petite, si le projet la retient, se compte
dans son propre `investissement_eur`.

La machine est la même dans les 3 scénarios : celle du bâtiment tel quel, dimensionnée sur son jour de base. Une PAC
plus petite (`puissance_generateur_kw`) appellerait l'appoint électrique ; le compte rendu dit alors combien, et sous
quelle température (la bivalence).

## Ce que les chiffres supposent

Chaque valeur est écrite dans le compte rendu avec son origine. Les points faibles :

- la forme du COP de chaque heure vient d'une régression publiée (Ruhnau et al., Scientific Data, 2019) tirée de
  données de catalogues de PAC à vitesse fixe ; son niveau, du SCOP par défaut de la 3CL (2,8), écrite pour le
  logement ;
- la puissance selon le dehors et le départ d'eau est une régression générique sur 40 machines certifiées à vitesse
  fixe (hplib), lue de 35 à 55 °C de départ et de -15 à 20 °C dehors ; au-dessus de 55 °C ou sous -15 °C, la
  convention de la méthode Th-BCE la remplace (ici, 45 °C par -5 °C : dans le domaine) ; partout, cette convention la
  majore ; la fiche d'essai de la machine retenue n'est pas encore une clé de l'étude ;
- le niveau du climatiseur est le SEER par défaut de la 3CL (6,7, × 0,95), écrite pour le logement : élevé pour un
  appareil ancien ou un bureau. `seer = ...` le remplace ;
- ni dégivrage (ni la matrice ni la régression ne le séparent), ni charge partielle, ni auxiliaires (pompes,
  ventilateurs) ;
- la puissance des émetteurs est celle que demande chaque niveau au jour de base, pas la taille d'un radiateur à sa
  température d'eau.
