# Un capteur solaire à air en façade, face à la double flux

Une tôle perforée sombre au soleil : l'air du dehors la traverse, s'y réchauffe et entre dans le bâtiment comme air
neuf. Cette étude la compare, dans le même tableau, à la mesure déjà dans Rayflect qui vise le même besoin : la
ventilation double flux, qui réchauffe l'air neuf par l'air extrait.

## Ce que le calcul suppose, et ce qu'il laisse de côté

- **La comparaison porte sur le seul chauffage de l'air neuf.** La double flux ne produit rien l'été ni pour un autre
  usage ; dans ce calcul, le capteur non plus.
- **La chaleur utile est bornée heure par heure par le besoin de chauffage de cette heure**, sans stockage dans la
  masse : ce qu'une heure ensoleillée apporte au-delà du besoin est perdu, même si l'heure suivante en aurait eu besoin.
  C'est prudent : un capteur réel fait probablement mieux.
- **Le capteur tourne aux heures de ventilation**, celles de l'air neuf des bureaux ou de l'atelier, si l'air en sort au
  moins 2 K plus chaud que dehors.
- **La perte de la face avant de la tôle perforée, 2,6 W/m².K, est calée sur une seule campagne de mesures** (Mesquita
  et al., EuroSun 2024, Canada).
- **Sous 5 m/s de vent, le rendement de la tôle perforée ne voit pas le vent**, comme dans EnergyPlus : optimiste par
  vent fort.
- **La tôle pleine n'est pas dans cet exemple** : dans Rayflect, elle est à l'essai. Son efficacité d'échange est une
  hypothèse, aucune mesure indépendante n'a été lue ; pour un capteur réel, elle se donne (`efficacite_d_echange`)
  d'après un essai.
- **Pas comptés** : le ventilateur du capteur (aucune puissance n'est supposée) ni ceux de la double flux ; l'effet du
  capteur sur le mur qu'il recouvre (il l'ombre l'été et le réchauffe l'hiver) ; la surchauffe d'été de la lame d'air ;
  le rafraîchissement de nuit ; le préchauffage d'une pompe à chaleur ; les pertes des gaines ; le carbone de la tôle.
  La puissance de chauffage à installer ne baisse pas : le jour de base se joue sans soleil.

## Le bâtiment

Celui du guide d'installation ([docs/INSTALLATION.md](../../docs/INSTALLATION.md), §4) : des bureaux de 2 niveaux à
Bordeaux, 30 × 12 m, construits entre 1975 et 1988, l'année type de PVGIS, chauffés au gaz. Façade avant au sud, pignons
de 12 m à l'est et à l'ouest. Air neuf des bureaux : 2,61 m³/h par m² aux heures d'occupation, 1 879 m³/h.

6 scénarios : tel quel ; double flux (échangeur à 73 %) ; capteur perforé au sud, à l'est, à l'ouest ; le capteur
perforé au sud derrière la double flux. Chaque capteur est dimensionné sur l'air neuf : 1 m² pour 73,2 m³/h (la règle
de la fiche FEMP du laboratoire NREL), soit 25,7 m², tôle peinte sombre (absorption et émissivité 0,9).

## La rejouer

```bash
rayflect etude exemples/capteur_solaire_a_air/etude.toml
```

6 simulations d'une année, les ombres recalculées chaque jour : 6 à 9 minutes sur le poste d'essai. Les variantes du
tableau se rejouent en changeant 1 ou 2 lignes : `usage = "activite"` (un atelier : 4,03 m³/h d'air neuf par m², le
code du travail pour un travail physique léger), et `latitude = 50.633`, `longitude = 3.067` pour Lille.

## Ce qu'elle rend

Les chiffres de cet exemple datent d'avant le 10/12/2026, quand Rayflect ne comptait pas les ponts thermiques ; ils ne
sont pas rejoués, ni depuis le plancher bas du 19/12/2026. Pour les retrouver, écrire `ponts_thermiques = false` en
tête de l'étude et ajouter `[sol]` avec `loi = "constante"` (le plancher bas d'avant le 19/12/2026, Upb contre 18 °C) ;
sans ces lignes, les ponts sont comptés (rayflect.ponts_thermiques), le plancher bas sur terre-plein prend le Ue de la
3CL contre la loi `air_amorti` (rayflect.exterieur), et les besoins changent.

Calculé le 07/12/2026, EnergyPlus 25.2, ombres chaque jour. Chauffage évité en kWh de besoin par an, et sa part du
besoin du bâtiment tel quel ; euros : gaz à rendement 0,9 [H], prix Eurostat 2026-S1 hors TVA.

| | Bordeaux, bureaux | Bordeaux, atelier | Lille, bureaux | Lille, atelier |
|---|---:|---:|---:|---:|
| besoin de chauffage, tel quel | 17 409 | 9 877 | 31 738 | 20 361 |
| surface du capteur, m² | 25,7 | 39,6 | 25,7 | 39,6 |
| **double flux** | **3 273 (19 %)** | **2 977 (30 %)** | **6 184 (19 %)** | **5 968 (29 %)** |
| capteur perforé, sud | 1 801 (10 %) | 1 871 (19 %) | 2 006 (6 %) | 2 426 (12 %) |
| capteur perforé, est | 1 072 (6 %) | 1 220 (12 %) | 1 016 (3 %) | 1 190 (6 %) |
| capteur perforé, ouest | 551 (3 %) | 605 (6 %) | 603 (2 %) | 767 (4 %) |
| capteur perforé, sud, en plus de la double flux | +304 | +406 | +411 | +588 |
| euros évités par an : double flux / sud / est / ouest | 385 / 212 / 126 / 65 | 350 / 220 / 144 / 71 | 728 / 236 / 120 / 71 | 703 / 286 / 140 / 90 |

Le capteur quand il tourne : rendement de 56 à 58 %. Soleil reçu par an, masques compris : 1 129 kWh/m² au sud, 846 à
l'est, 850 à l'ouest à Bordeaux ; 957, 722 et 731 à Lille. Au sud de Bordeaux, bureaux, le capteur produit 10 729 kWh,
dont 1 801 utiles : 8 927 arrivent quand le bâtiment n'a plus besoin de chauffage, d'avril à octobre surtout.

## Ce qu'on en lit

- **La double flux fait plus**, partout : elle rend 73 % de la chaleur de l'air extrait à toute heure de ventilation,
  soleil ou non ; le capteur ne la rend qu'aux heures de soleil d'hiver. Derrière une double flux, le capteur ne gagne
  presque plus rien (+304 kWh à Bordeaux) : l'échangeur ne laisse que 27 % de l'écart à préchauffer.
- **Le soleil et le besoin ne tombent pas aux mêmes heures** : la mi-saison et les après-midi d'hiver ensoleillés n'ont
  plus de besoin. Le calcul ne garde rien d'une heure sur l'autre : sur ce point, il sous-estime le capteur.
- **Plus d'air neuf, plus d'intérêt** : l'atelier, à 4 m³/h par m², couvre 12 à 19 % de son besoin par le capteur au
  sud, les bureaux 6 à 10 %.
- **Le sud d'abord** : à l'est, 50 à 65 % du gain du sud ; à l'ouest, 30 % environ : le soleil d'ouest arrive
  l'après-midi, quand les locaux sont déjà chauds.

## Le modèle face aux mesures indépendantes

Le bilan de la tôle (rayflect.capteur_solaire_a_air) est celui qu'EnergyPlus écrit pour son capteur perforé. Rejoué aux
conditions de 2 mesures publiques sur des capteurs perforés :

| Mesure | Conditions | Mesuré | Rayflect |
|---|---|---|---|
| NREL, Golden (fiche FEMP) : tôle noire perforée | 73,2 m³/h par m², 400 à 800 W/m², 1 à 2 m/s | 63 % moyen, « 60 à 65 % » par an, jusqu'à 22 K, environ 400 W/m² en plein soleil | 58 à 61 %, 9 à 19 K, 230 à 480 W/m² |
| Mesquita et al., EuroSun 2024, Canada : tôle perforée sélective, 97,9 m² | 81 m³/h par m², 487 W/m², 0,9 m/s | 82 % sur la journée (70 à 85 % sur 5 jours clairs) | 81 % : la perte avant de 2,6 W/m².K en est tirée |

Le bilan d'EnergyPlus seul (aucune perte avant sous 5 m/s de vent) donnait 93 % au cas canadien : la perte avant de
2,6 W/m².K est tirée de cette mesure, et le cas du NREL, indépendant d'elle, la confirme à 2 à 5 points près, du côté
prudent.

Sensibilité de la tôle perforée, 700 W/m² sur la façade, 0 °C dehors, ciel à −15 °C ; rendement et écart de
température de l'air :

| m³/h par m² | efficacité d'échange | vent jusqu'à 5 m/s | vent de 6 m/s |
|---:|---:|---:|---:|
| 20 | 0,91 | 38 %, 40 K | 26 %, 27 K |
| 40 | 0,81 | 52 %, 27 K | 38 %, 20 K |
| 73,2 | 0,69 | 61 %, 17 K | 48 %, 13 K |
| 100 | 0,63 | 65 %, 13 K | 52 %, 11 K |
| 150 | 0,54 | 69 %, 10 K | 58 %, 8 K |

Plus de débit : un air moins chaud, mais plus de chaleur. Le vent ne pèse qu'au-delà de 5 m/s, comme dans EnergyPlus ;
les mesures canadiennes disent qu'il pèse aussi en dessous.
