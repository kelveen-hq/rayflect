# Les ponts thermiques d'un immeuble de logements

Sans la clé `ponts_thermiques`, Rayflect ne compte que les parois (U × A). Avec elle, il compte aussi les ponts
thermiques de liaison de la méthode 3CL-DPE 2021 (§3.4) : plancher bas, plancher intermédiaire, plancher haut, refend
et menuiserie / mur, avec les ψ de la 3CL selon le type d'isolation et les longueurs lues sur la géométrie du modèle
(`rayflect.ponts_thermiques`).

## Le bâtiment

16 logements sur 4 niveaux à Bordeaux, 30 × 12 m, construits entre 1989 et 2000, l'année type de PVGIS. Les murs,
dont l'isolation n'est pas dite, sont isolés par l'intérieur, comme la 3CL le prend à partir de 1975 ; le plancher sur
le sol n'est pas isolé (avant 2001) ; le toit est isolé par l'extérieur. 2 scénarios : tel quel, et les murs isolés
par 12 cm à l'extérieur.

## La rejouer

```bash
rayflect etude exemples/ponts_thermiques/etude.toml
```

Pour la même étude sans ponts, retirer la table `[ponts_thermiques]` (2 lignes).

## Ce qu'elle rend (calcul du 10/12/2026, EnergyPlus 25.2)

| | tel quel | murs isolés par l'extérieur |
|---|---:|---:|
| ponts thermiques, W/K | 374 | 131 |
| part des ponts dans les pertes par l'enveloppe | 25 % | 12 % |
| besoin de chauffage sans ponts, kWh | 29 925 | 25 166 |
| besoin de chauffage avec ponts, kWh | 39 372 | 28 707 |
| gain de l'isolation par l'extérieur, sans ponts | | 4 759 kWh (16 %) |
| gain de l'isolation par l'extérieur, avec ponts | | 10 665 kWh (27 %) |

Tel quel, le plancher intermédiaire d'un mur isolé par l'intérieur fait l'essentiel des ponts : 0,92 W/m.K sur 252 m,
232 W/K. Isolé par l'extérieur, ce pont tombe à 0,13 W/m.K, celui des refends aussi : compter les ponts double le gain
de l'isolation par l'extérieur dans cet immeuble. C'est la principale raison de les compter dans une étude qui compare
des isolations.

## Ce qui est supposé

- La place des fenêtres, que la 3CL ne donne pas par défaut [H] : au nu intérieur d'un mur isolé par l'intérieur (ψ
  nul), au nu extérieur d'un mur isolé par l'extérieur (ψ nul), en tunnel dans un mur sans isolant ; dormant de 5 cm,
  sans retour d'isolant. Des fenêtres restées au nu intérieur après une isolation par l'extérieur se donnent :
  `menuiseries = "nu_interieur"` (0,9 W/m.K).
- La longueur des refends est celle, forfaitaire, de la 3CL : 2 × hauteur × (logements − niveaux), avec la hauteur des
  pièces du modèle, plancher compris.
- Le pont est posé dans le U des murs extérieurs de chaque pièce : la chaleur part bien vers le dehors, mais ni le froid
  local de la liaison, ni sa masse ne sont représentés.
