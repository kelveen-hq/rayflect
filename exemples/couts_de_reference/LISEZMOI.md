# Des coûts de référence, à la demande

Rayflect ne suppose aucun coût : sans `[scenario.cout]`, aucun retour en euros ne sort. Depuis le 12/12/2026, une
étude peut DEMANDER des coûts de référence publiés, mesure par mesure, avec la quantité qu'elle donne
(`rayflect.couts_de_reference`) :

```toml
[scenario.cout]
prix_de_reference = { isolation_murs_par_l_exterieur_m2 = 174, isolation_combles_perdus_m2 = 80 }
investissement_eur = 3000      # facultatif : ce que la référence ne couvre pas s'y ajoute
```

Le retour sort alors en fourchette (quartile bas, médiane, quartile haut des prix ; une valeur seule ne s'élargit pas), et le compte rendu dit, pour
chaque prix, la source, son tableau et sa page, l'année des prix, les taxes et le périmètre. Les prix ne sont pas
actualisés. Les mesures connues, leurs valeurs et leurs sources sont dans [docs/DONNEES.md](../../docs/DONNEES.md) ;
une mesure sans source publique (casquette, brise-soleil orientable, store, volet roulant, serre ou véranda, triple
vitrage) est refusée et son coût demandé (recherche refaite le 16/12/2026). La végétation (mur, toiture extensive, arbre)
et le toit clair ont depuis un prix à une seule valeur, avec l'année et les taxes dites « non dit par la source » quand
elles ne le sont pas ; le toit clair est un prix de fournisseur repris par un rapport public.

## Le bâtiment

Une maison de 2 niveaux à Bordeaux, 10 × 8 m, construite entre 1975 et 1988, chauffée au gaz, l'année type de PVGIS.
3 scénarios : tel quel, les murs isolés par 14 cm à l'extérieur, et les mêmes murs avec 30 cm dans les combles.

## La rejouer

```bash
rayflect etude exemples/couts_de_reference/etude.toml
```

## Ce qu'elle rend (calcul du 19/12/2026, EnergyPlus 25.2, gaz à 0,1347 € par kWh, Eurostat 2026-S1, TTC)

| | tel quel | murs isolés | murs et combles |
|---|---:|---:|---:|
| chauffage (besoin), kWh | 10 898 | 7 493 | 5 947 |
| dépense, € par an | 1 810 | 1 245 | 988 |
| investissement en plus, € (médian) | | 25 752 | 28 952 |
| fourchette, bas à haut, € | | 19 314 à 31 494 | 21 394 à 36 054 |
| retour simple, ans (médian) | | 45,6 | 35,2 |
| fourchette, bas à haut, ans | | 34,2 à 55,7 | 26,0 à 43,9 |

Rejoué le 19/12/2026 avec le plancher bas par défaut de ce jour (Ue de la 3CL contre la loi `air_amorti`,
rayflect.exterieur) et le plancher entre les 2 niveaux qui conduit la chaleur (depuis le 13/12/2026). Le calcul du
12/12/2026 donnait 11 448, 7 747 et 6 012 kWh, 1 712, 1 158 et 899 € par an, des retours de 46,5 et 35,6 ans.

Les combles se remboursent vite et tirent le retour du 3e scénario : à eux seuls, 80 m² à 26, 40 ou 57 € pour
257 € par an évités.

## Ce qui est supposé

- Les quantités : 174 m² d'isolant sur les murs (2 niveaux de 2,7 m sur 36 m de pourtour, moins 20 m² de baies) et
  80 m² de combles, tirées du modèle à la main [D] ; à remplacer par le métré du projet. Rayflect ne lit pas la
  quantité dans le modèle : l'aire d'isolant posé n'est pas l'aire des murs (tableaux, retours, débords).
- La durée de vie de 30 ans est celle de l'exemple [H], pas une valeur de Rayflect.
- Les prix sont de 2018, HT, relevés sur des maisons ; le gaz est au prix de 2026, toutes taxes comprises. Rien ne
  les rapproche : aucune des études citées ne donne de coefficient d'actualisation, et Rayflect n'en suppose pas.
