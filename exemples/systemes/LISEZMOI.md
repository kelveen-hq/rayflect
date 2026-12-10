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

## Ce qu'elle rend (calcul du 09/12/2026, EnergyPlus 25.2)

| | tel quel | murs isolés 12 cm | BSO au sud |
|---|---:|---:|---:|
| besoin de chauffage, kWh | 16 338 | 11 248 | 16 356 |
| besoin de froid avec la vapeur, kWh | 7 684 | 7 629 | 5 378 |
| chauffage acheté (électricité), kWh | 6 806 | 4 728 | 6 812 |
| rendement saisonnier de l'installation | 2,40 | 2,38 | 2,40 |
| COP saisonnier de la PAC (appoint compris) | 2,80 | 2,77 | 2,80 |
| pointe électrique du chauffage, kW | 10,70 | 9,05 | 10,70 |
| chauffage au jour de base, kW | 44,71 | 38,22 | 44,71 |
| puissance de PAC requise, à +7 °C dehors, kW | 80,29 | 68,64 | 80,29 |
| climatisation, électricité, kWh | 1 207 | 1 196 | 851 |
| EER saisonnier | 6,37 | 6,38 | 6,32 |
| dépense d'énergie (chauffage et froid), € par an | 2 025 | 1 497 | 1 937 |

Isoler les murs baisse la puissance au jour de base de 6,49 kW, et la puissance de PAC requise de 11,65 kW à +7 °C
dehors : la PAC perd de la puissance par grand froid (courbe d'une PAC air-air d'EnergyPlus, empruntée pour l'air-eau [H] : 0,65 de sa puissance à +7 °C par -5 °C), il
faut donc la choisir plus grosse que le besoin du jour de base. Les BSO ne changent pas la puissance de chauffage (le jour
de base se joue sans soleil) mais baissent l'électricité de la climatisation de 29 %. Avec l'ancienne clé `pac` (rendement fixe 3 [H]) et le
rendement de climatisation fixe 3 [H], le même bâtiment tel quel achèterait 5 446 kWh de chauffage et 2 561 kWh de froid.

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
| dépense d'énergie évitée, € par an | 528 | 88 |
| gain net (entretien déduit), € par an | 528 | -112 |
| retour simple, ans | 113,6 (au-delà des 30 ans) | aucun : pas d'économie nette |
| valeur actuelle nette, € | -48 344 | -21 432 |
| retour carbone, ans | 8,3 | 70,8 |
| écart de puissance de PAC requise, kW | -11,65 | 0 |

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
- la puissance selon le dehors est celle d'une PAC air-air des fichiers d'exemple d'EnergyPlus, prise aussi pour
  l'air-eau [H] ;
- le niveau du climatiseur est le SEER par défaut de la 3CL (6,7, × 0,95), écrite pour le logement : élevé pour un
  appareil ancien ou un bureau. `seer = ...` le remplace ;
- ni dégivrage, ni charge partielle, ni auxiliaires (pompes, ventilateurs) ;
- la puissance des émetteurs est celle que demande chaque niveau au jour de base, pas la taille d'un radiateur à sa
  température d'eau.
