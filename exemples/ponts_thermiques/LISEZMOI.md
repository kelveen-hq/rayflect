# Les ponts thermiques d'un immeuble de logements

Depuis le 10/12/2026, Rayflect compte dans toute étude, en plus des parois (U × A), les ponts thermiques de liaison de
la méthode 3CL-DPE 2021 (§3.4) : plancher bas, plancher intermédiaire, plancher haut, refend et menuiserie / mur, avec
les ψ de la 3CL selon le type d'isolation et les longueurs lues sur la géométrie du modèle
(`rayflect.ponts_thermiques`). `ponts_thermiques = false` en tête d'une étude rend l'ancien calcul, parois seules.

## Le bâtiment

16 logements sur 4 niveaux à Bordeaux, 30 × 12 m, construits entre 1989 et 2000, l'année type de PVGIS. Les murs,
dont l'isolation n'est pas dite, sont isolés par l'intérieur, comme la 3CL le prend à partir de 1975 ; le plancher sur
le sol n'est pas isolé (avant 2001) ; le toit est isolé par l'extérieur. 2 scénarios : tel quel, et les murs isolés
par 12 cm à l'extérieur.

## La rejouer

```bash
rayflect etude exemples/ponts_thermiques/etude.toml
```

Pour la même étude sans ponts, retirer la table `[ponts_thermiques]` (2 lignes) et écrire `ponts_thermiques = false`
en tête du fichier. Le compte rendu dit les ponts en 1 ligne ; le détail, liaison par liaison, est dans
`ponts_thermiques` de `resultats.json`.

## Ce qu'elle rend (calcul du 19/12/2026, EnergyPlus 25.2)

| | tel quel | murs isolés par l'extérieur |
|---|---:|---:|
| ponts thermiques, W/K | 370 | 130 |
| part des ponts dans les pertes par l'enveloppe | 27 % | 14 % |
| besoin de chauffage sans ponts, kWh | 31 019 | 26 103 |
| besoin de chauffage avec ponts, kWh | 40 553 | 29 723 |
| gain de l'isolation par l'extérieur, sans ponts | | 4 916 kWh (16 %) |
| gain de l'isolation par l'extérieur, avec ponts | | 10 830 kWh (27 %) |

Rejoué le 19/12/2026 avec le plancher bas par défaut de ce jour : le plancher sur terre-plein prend le Ue de la 3CL
contre la loi `air_amorti` (rayflect.exterieur), au lieu de Upb contre 18 °C. Le chauffage monte de 3 à 4 % ; la part
des ponts monte de 25 à 27 % tel quel (12 à 14 % isolé), car les pertes des parois se lisent sur un plancher au Ue,
plus bas que Upb. Le calcul du 10/12/2026 donnait 29 925 et 25 166 kWh sans ponts, 39 279 et 28 691 avec ;
`[sol]` avec `loi = "constante"` le rend.

La hauteur sous plafond du refend est, depuis le 10/12/2026, celle de la pièce du modèle moins 20 cm de plancher [H] :
2,50 m au lieu de 2,70. Avant cette correction, les ponts faisaient 374 et 131 W/K, le chauffage avec ponts 39 372 et
28 707 kWh.

Tel quel, le plancher intermédiaire d'un mur isolé par l'intérieur fait l'essentiel des ponts : 0,92 W/m.K sur 252 m,
232 W/K. Isolé par l'extérieur, ce pont tombe à 0,13 W/m.K, celui des refends aussi : compter les ponts double le gain
de l'isolation par l'extérieur dans cet immeuble. C'est la principale raison de les compter dans une étude qui compare
des isolations.

## Ce qui est supposé

- La place des fenêtres, que la 3CL ne donne pas par défaut [H] : au nu intérieur d'un mur isolé par l'intérieur (ψ
  nul), au nu extérieur d'un mur isolé par l'extérieur (ψ nul), en tunnel dans un mur sans isolant ; dormant de 5 cm,
  sans retour d'isolant. Des fenêtres restées au nu intérieur après une isolation par l'extérieur se donnent :
  `menuiseries = "nu_interieur"` (0,9 W/m.K).
- La longueur des refends est celle, forfaitaire, de la 3CL : 2 × hauteur sous plafond × (logements − niveaux) ; la
  hauteur sous plafond est celle des pièces du modèle moins l'épaisseur de son plancher, 20 cm [H] (la 3CL n'en donne
  pas par défaut). Sans le nombre de logements, les refends ne sont pas comptés et le compte rendu le demande.
- Le pont est posé dans le U des murs extérieurs de chaque pièce : la chaleur part bien vers le dehors, mais ni le froid
  local de la liaison, ni sa masse ne sont représentés.
