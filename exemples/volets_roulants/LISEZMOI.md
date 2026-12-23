# Les volets roulants d'un logement

Un bâtiment existant a ses volets. Fermés la nuit, ils isolent les baies l'hiver ; fermés le jour, ils ôtent du soleil
l'été. Sans eux, l'état initial d'une étude perd trop de chaleur par ses fenêtres, et une rénovation des baies paraît
plus rentable qu'elle ne l'est. Cette étude joue le même bâtiment volets ouverts, puis fermés la nuit, puis fermés aussi
le jour quand il fait chaud.

## Le bâtiment

Un petit collectif fictif de 2 niveaux à Bordeaux, 20 × 10 m, construit entre 1975 et 1988, l'année type de PVGIS.
62 m² de baies (30 au sud, 20 au nord, 6 à l'est, 6 à l'ouest), double vitrage de la période : Uw 2,6 W/m².K,
facteur solaire 0,48. Chauffé au gaz à 19 °C, sans climatisation : l'été se lit en heures au-dessus de 26 °C.

Les volets sont roulants, en PVC, tablier de 12 mm au plus, de teinte moyenne :

| Valeur | Chiffre | Origine |
|---|---:|---|
| Résistance ajoutée ΔR | 0,19 m².K/W | [S] méthode 3CL-DPE 2021, annexe 1 de l'arrêté du 31 mars 2021, §3.3.3, p. 29 |
| U de la baie fermée | 1,74 W/m².K | [S] Uws = 1 / (1/Uw + ΔR), règles Th-bât 2026, Parois vitrées, p. 88, formule 10 |
| Absorption du tablier, teinte moyenne | 0,6 | [S] règles Th-bât 2026, Parois opaques, p. 258, tableau 66 |
| Facteur solaire de la baie fermée | 0,042 | [D] α × Uws × Rse, Rse = 0,04 [S : Th-bât 2026, p. 257, formule 259, p. 258, tableau 67] |
| Fermés la nuit | de 21 h à 7 h | [H] à l'heure des occupants, heure d'été comprise |
| Fermés le jour à la chaleur | de 9 h à 19 h, plus de 25 °C dehors | [H] le seuil est le domaine de la mesure RENOPTIM (rayflect.comportements) |

## La rejouer

```bash
rayflect etude exemples/volets_roulants/etude.toml
```

3 simulations d'une année, les ombres recalculées tous les 30 jours : 2 minutes environ sur le poste d'essai.

## Ce qu'elle rend

Les chiffres de cet exemple datent d'avant le 10/12/2026, quand Rayflect ne comptait pas les ponts thermiques ; ils ne
sont pas rejoués, ni depuis le plancher bas du 19/12/2026. Pour les retrouver, écrire `ponts_thermiques = false` en
tête de l'étude et ajouter `[sol]` avec `loi = "constante"` (le plancher bas d'avant le 19/12/2026, Upb contre 18 °C) ;
sans ces lignes, les ponts sont comptés (rayflect.ponts_thermiques), le plancher bas sur terre-plein prend le Ue de la
3CL contre la loi `air_amorti` (rayflect.exterieur), et les besoins changent.

Calculé le 09/12/2026, EnergyPlus 25.2, ombres tous les 30 jours.

| | Volets ouverts | Fermés la nuit | Fermés la nuit et à la chaleur |
|---|---:|---:|---:|
| Besoin de chauffage, kWh par an | 17 811 | 17 127 (−684, −3,8 %) | 17 132 |
| Gaz acheté, kWh par an | 19 790 | 19 030 | 19 036 |
| Dépense, euros par an | 2 959 | 2 845 | 2 846 |
| Pertes des baies par conduction, kWh par an | −5 364 | −3 924 | −4 317 |
| Soleil entré par les baies, kWh par an | 16 672 | 16 598 | 14 800 |
| Heures au-dessus de 26 °C, niveau 0 / niveau 1 | 374 / 821 | 384 / 845 | 253 / 716 |
| Degrés-heures d'inconfort (RE2020), °C.h, niveau 0 / niveau 1 | 52 / 585 | 55 / 599 | 10 / 353 |
| Puissance de chauffage au jour de base, kW | 22,27 | 22,24 | 22,24 |

À LA MAIN, les volets fermés la nuit devraient éviter au plus 62 m² × (2,6 − 1,74) W/m².K × 26 706 K.h (les
degrés-heures sous 19 °C des heures fermées, à la météo de l'étude) = 1 423 kWh. Le calcul en trouve 684, soit 48 % :
la nuit n'est pas toujours chauffée (la chaleur du jour stockée dans les murs la couvre souvent), et le U qu'EnergyPlus
donne à une baie « simple système » ouverte, vent et rayonnement de nuit compris, est plus bas que sa valeur nominale.
L'essai tests/test_fermetures_energyplus.py mesure le même rapport à Denver : 0,51.

L'ÉTÉ, des volets fermés seulement la nuit réchauffent un peu le logement (+10 et +24 heures au-dessus de 26 °C) : ils
gardent dedans la chaleur que les vitres auraient rendue au ciel de la nuit. Fermés aussi le jour quand il fait chaud,
ils ôtent 11 % du soleil de l'année et 32 % des heures au-dessus de 26 °C au rez-de-chaussée, 13 % à l'étage. Toutes les
baies sont manœuvrées : c'est une borne haute. Des occupants réels en ferment moins ; `part_des_occupants =
"renoptim_protections_canicule"` n'en manœuvre que 35 %.

## Ce que les chiffres ne disent pas

- La lumière du jour suit l'état des volets depuis le 10/12/2026 (ticket 5) : part des heures d'occupation à 300 lux,
  à chaque niveau, 36 % volets ouverts, 36 % fermés la nuit, 31 % fermés aussi à la chaleur (avant : 0 % dans les 2
  scénarios à volets, EnergyPlus gardant l'état d'une nuit). Le détour qui la rend juste ajoute 4 à 5 kWh au
  chauffage de l'année (0,02 %) : `src/rayflect/fermetures.py`. La transmission lumineuse d'un tablier ajouré est
  prise égale à sa transmission solaire.
- Le coffre du volet roulant (son pont thermique, ses fuites d'air) n'est pas compté, ni l'air que le volet fermé
  arrête.
- ΔR est celui de la 3CL pour des conditions normalisées, le même par vent fort et par nuit calme.
- Le détail, les autres fermetures et leurs limites : `src/rayflect/fermetures.py`.
