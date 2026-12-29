# Le plancher bas des études face au sol calculé (Kiva)

Banc du 18/12/2026, `verification/plancher_bas.py`. Rien n'est changé dans `src/` : le script enveloppe
`rayflect.moteur.lancer` et retouche le fichier d'EnergyPlus que l'étude a écrit, juste avant le calcul. Suite de la
partie 8 de `verification/etes_mesures/LISEZMOI.md`, qui laissait ouverte la question : le couple (U, température du sol)
que Rayflect pose sous le plancher bas est-il juste ?

Repères : [S] source lue ; [H] hypothèse ; [D] déduit ; [M] mesuré ou calculé ici.

**Depuis le 29/12/2026**, les ponts thermiques d'une étude d'après 2012 sont bornés par la norme (rayflect.ponts_thermiques,
PLAFONDS) : les lignes `2013_2020` de cette page datent d'avant, et n'ont pas été rejouées. Le script joue maintenant ces
bâtiments avec moins de ponts ; `plafond_de_la_norme = false` dans `[ponts_thermiques]` rend les conditions de cette page.

## 1. Le but

Mesurer l'erreur du plancher bas des études, été comme hiver, contre un calcul détaillé du sol (Foundation:Kiva
d'EnergyPlus, 2 dimensions, déjà éprouvé dans Rayflect par `verification/dalle.py` sur les cas GC de l'ASHRAE 140),
puis juger des corrections simples contre ce même calcul. Le choix d'une correction se fait après, sur ce rapport.

## 2. Les cas

- **Bâtiments** (décrits par leurs chiffres, `ombres_tous_les_n_jours = 30`, `voisins = false`) : une maison de
  plain-pied 10 × 8 m, 2,5 m sous plafond, 15 m² de baies [H] ; la même emprise sur 2 niveaux, 30 m² de baies [H] ;
  les bureaux de `docs/INSTALLATION.md` §4, 30 × 12 m sur 2 niveaux [S]. Une zone par niveau (ce que Rayflect fait de
  ces bâtiments), plancher bas d'un seul tenant, tout son tour exposé.
- **Périodes** : `avant_1948` (Upb 2,00), `1975_1988` (Upb 0,86), `2013_2020` (Upb 0,23, isolée) [S : 3CL,
  `src/rayflect/hypotheses.py`, U_3CL ; les mêmes en H1 et H2 ici].
- **Climats** : Bordeaux (`pvgis53_44.841_-0.570.epw`) et Strasbourg (`pvgis53_48.573_7.752.epw`), les années types
  PVGIS que Rayflect garde dans son cache (rayflect.cache) ; les 2 y étaient, rien n'a été téléchargé ; réseau coupé.
- **Chaque cas 2 fois** : sans climatisation (températures, degrés-heures, chauffage) et climatisé (froid).
- **Une étude par variante** : chaque variante est sa propre référence (dans une étude à plusieurs scénarios, les
  températures du 1er servent aux occupants des suivants, `etude.calculer`).

18 cas, 9 variantes, 2 calculs : 324 calculs, 20 minutes sur 6 processus [M].

## 3. Les variantes

| Variante | U du plancher bas | Température sous la dalle |
|---|---|---|
| `r18` (l'ancien défaut) | Upb de la 3CL | 18 °C toute l'année (le défaut jusqu'au 18/12/2026, `[sol] loi = "constante"` depuis) |
| `raa` | Upb | `air_amorti` : moyenne annuelle de l'air + 0,4 × écart du mois précédent [H, `exterieur.py:95`] |
| `kiva` (**référence**) | la même dalle, posée sur le sol | calculée par Kiva |
| `kiva_idd` | idem | Kiva, sol par défaut d'EnergyPlus |
| `kiva_ss` | idem | Kiva, sol du dehors sans soleil (absorption solaire 0) |
| `ue_air` | Ue de la 3CL, terre-plein | moyenne mensuelle de l'air du dehors |
| `ue_aa` | Ue de la 3CL | `air_amorti` |
| `iso` | U de NF EN ISO 13370 | loi mensuelle de sa méthode périodique |
| `ue_iso` | Ue de la 3CL | la même loi, amplitude H_pe / (A Ue) |
| `defaut` (ajoutée le 19/12/2026) | l'étude sans `[sol]`, posée par `src/` seul (Ue de la 3CL) | `air_amorti` |

Depuis le 19/12/2026, toutes les variantes sauf `defaut` partent d'une étude écrite avec `[sol] loi = "constante"` : le
fichier de l'ancien défaut, identique octet pour octet à celui qu'écrivait l'étude sans `[sol]` avant ce jour
(section 11). Les calculs rendus le 18/12/2026 restent donc valables.

**Le Ue de la 3CL** : tableaux « Si le plancher donne sur terre-plein », avant 2001 et à partir de 2001, selon Upb et
2S/P arrondi, interpolés et extrapolés en droites [S : méthode 3CL-DPE 2021, annexe 1, §3.2.2, p. 18 de la copie texte
lue hors du dépôt ; la partie 8.2 de `etes_mesures/LISEZMOI.md` cite p. 17, la page du tableau du vide sanitaire]. Il
remplace Upb « pour les vides sanitaires, les sous-sols non chauffés et terre-plein » [S : id., p. 17]. Ici : 2S/P = 4
pour les maisons, 9 pour les bureaux ; Ue 0,58, 0,45, 0,19 (maisons) et 0,36, 0,31, 0,18 (bureaux) pour les 3 périodes
[D].

**ISO 13370** [H : formules citées de mémoire, aucun texte de la norme n'est dans le dépôt] : B' = A / (P/2),
dt = w + λ (Rsi + Rf + Rse) avec w 0,3 m, λ 2,0 W/m.K, Rsi 0,17, Rse 0,04 ; U = 2 λ / (π B' + dt) ln(π B' / dt + 1) si
dt < B', sinon λ / (0,457 B' + dt). Méthode périodique : δ = racine(3,15e7 λ / (π ρ c)) (3,17 m pour ρc 2,0 MJ/m³.K),
H_pe = 0,37 P λ ln(δ / dt + 1), déphasage β = 1,5 - 0,42 ln(δ / (dt + 1)) mois. Écrite ici comme une température
équivalente derrière le U [D] : T = moyenne annuelle de l'air + (H_pe / A U) × (air du mois, β mois plus tôt, moins la
moyenne) ; le signe du déphasage, celui d'un retard, est un choix physique [H]. Le terme intérieur (H_pi) n'est pas
écrit : la dalle voit le local dans le calcul. Pour la maison avant 1948 : U 0,63, part 0,63, retard 1,4 mois [D].

**Kiva** [S : Energy+.idd 25.2, Foundation:Kiva et Settings ; Engineering Reference 25.2, §3.11] : la dalle de Rayflect
telle quelle (son isolant sans masse devient une couche de même résistance, λ 0,04, ρ 30, c 1 400 [H], car Kiva maille
ses couches) ; sans isolant de rive ; mur de rive de béton de 20 cm (λ 1,65 [S : hypotheses.BETON]) sans hauteur au-dessus
du sol ni profondeur sous la dalle [H] ; périmètre exposé côté par côté (`BySegment`) ; sol λ 2,0, ρ 2 000, c 1 000
[H : sol par défaut d'ISO 13370, de mémoire] ; champ lointain 40 m, sol profond à 40 m sans flux [H : les longueurs par
défaut de l'IDD ; sans ce réglage, EnergyPlus plaçait la nappe à 1,1 m, avertissement de son journal, M]. Kiva
s'initialise seul sur des années de météo par pas longs [S : Engineering Reference §3.11.7]. Le haut du mur de rive est
adiabatique [S : §3.11.4] : les murs au-dessus restent ceux de Rayflect, ponts thermiques compris.

**Contrôle de cohérence** [M] : les bureaux, 1975_1988, Bordeaux, rendent avec `r18` 2 839 °C.h et 6 947 kWh de froid,
avec `raa` 2 298 °C.h, 6 272 kWh et 24 245 kWh de chauffage : les chiffres de la partie 8.3 de
`etes_mesures/LISEZMOI.md`, au kWh près.

## 4. Résultats : le plancher de Rayflect tel quel face à Kiva

Rez-de-chaussée, température ressentie : écart moyen juin-août (été) et décembre-février (hiver), variante moins Kiva ;
degrés-heures > 26 °C sur l'année, chauffage sans climatisation, froid climatisé : écart relatif à Kiva [M].

| Cas | Kiva : été °C ; DH °C.h ; chauffage kWh ; froid kWh | `r18` : été K ; hiver K ; DH ; chauffage ; froid | `raa` : été K ; hiver K ; DH ; chauffage ; froid |
|---|---|---|---|
| plain-pied, avant_1948, Bordeaux | 25,8 ; 2 899 ; 16 325 ; 1 321 | -1,20 ; +0,36 ; -40 % ; -7 % ; -36 % | -1,56 ; -0,19 ; -48 % ; +10 % ; -42 % |
| plain-pied, avant_1948, Strasbourg | 25,1 ; 1 915 ; 26 998 ; 876 | -1,14 ; +0,54 ; -42 % ; -9 % ; -37 % | -1,86 ; -0,25 ; -58 % ; +10 % ; -51 % |
| plain-pied, 1975_1988, Bordeaux | 25,6 ; 1 608 ; 7 010 ; 569 | -0,70 ; +0,31 ; -37 % ; -14 % ; -38 % | -0,96 ; 0,00 ; -44 % ; +4 % ; -45 % |
| plain-pied, 1975_1988, Strasbourg | 25,0 ; 937 ; 12 423 ; 358 | -0,64 ; +0,44 ; -38 % ; -15 % ; -38 % | -1,19 ; 0,00 ; -53 % ; +4 % ; -53 % |
| plain-pied, 2013_2020, Bordeaux | 25,5 ; 1 282 ; 3 751 ; 400 | -0,24 ; +0,34 ; -22 % ; -25 % ; -23 % | -0,31 ; +0,22 ; -25 % ; -16 % ; -26 % |
| plain-pied, 2013_2020, Strasbourg | 25,1 ; 708 ; 7 052 ; 248 | -0,15 ; +0,42 ; -19 % ; -22 % ; -19 % | -0,30 ; +0,26 ; -26 % ; -13 % ; -26 % |
| 2 niveaux, avant_1948, Bordeaux | 25,5 ; 1 906 ; 24 710 ; 2 125 | -1,16 ; +0,35 ; -49 % ; -4 % ; -22 % | -1,53 ; -0,23 ; -58 % ; +8 % ; -27 % |
| 2 niveaux, avant_1948, Strasbourg | 24,8 ; 1 203 ; 41 599 ; 1 437 | -1,11 ; +0,53 ; -51 % ; -6 % ; -22 % | -1,89 ; -0,30 ; -69 % ; +7 % ; -32 % |
| 2 niveaux, 1975_1988, Bordeaux | 25,4 ; 1 333 ; 10 466 ; 1 000 | -0,59 ; +0,31 ; -37 % ; -10 % ; -22 % | -0,80 ; -0,01 ; -44 % ; +2 % ; -27 % |
| 2 niveaux, 1975_1988, Strasbourg | 24,9 ; 753 ; 19 079 ; 649 | -0,50 ; +0,44 ; -36 % ; -10 % ; -21 % | -0,95 ; 0,00 ; -51 % ; +3 % ; -31 % |
| 2 niveaux, 2013_2020, Bordeaux | 25,4 ; 1 131 ; 5 220 ; 710 | -0,17 ; +0,33 ; -16 % ; -18 % ; -12 % | -0,22 ; +0,22 ; -18 % ; -12 % ; -14 % |
| 2 niveaux, 2013_2020, Strasbourg | 25,1 ; 635 ; 10 449 ; 455 | -0,13 ; +0,40 ; -15 % ; -16 % ; -10 % | -0,23 ; +0,25 ; -22 % ; -10 % ; -14 % |
| bureaux, avant_1948, Bordeaux | 26,8 ; 4 368 ; 72 077 ; 13 142 | -2,17 ; +0,22 ; -72 % ; -3 % ; -33 % | -2,77 ; -0,46 ; -81 % ; +15 % ; -39 % |
| bureaux, avant_1948, Strasbourg | 26,1 ; 2 979 ; 125 211 ; 9 455 | -1,96 ; +0,40 ; -71 % ; -5 % ; -32 % | -3,16 ; -0,58 ; -87 % ; +14 % ; -44 % |
| bureaux, 1975_1988, Bordeaux | 27,6 ; 5 877 ; 23 040 ; 10 062 | -1,33 ; +0,21 ; -52 % ; -10 % ; -31 % | -1,76 ; -0,20 ; -61 % ; +13 % ; -38 % |
| bureaux, 1975_1988, Strasbourg | 27,0 ; 3 814 ; 46 854 ; 7 047 | -1,12 ; +0,32 ; -51 % ; -11 % ; -28 % | -1,99 ; -0,21 ; -70 % ; +11 % ; -43 % |
| bureaux, 2013_2020, Bordeaux | 28,6 ; 8 756 ; 6 738 ; 10 986 | -0,31 ; +0,46 ; -10 % ; -30 % ; -9 % | -0,48 ; +0,20 ; -15 % ; -15 % ; -13 % |
| bureaux, 2013_2020, Strasbourg | 28,1 ; 5 839 ; 18 219 ; 7 756 | -0,15 ; +0,38 ; -8 % ; -23 % ; -7 % | -0,46 ; +0,15 ; -18 % ; -11 % ; -14 % |

**Le flux par le plancher, mois par mois** (W/m², perte vers le sol ; maison de plain-pied, Bordeaux) [M] :

| Variante | jan | fév | mar | avr | mai | juin | juil | août | sep | oct | nov | déc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| avant_1948, `r18` | -3,38 | -2,02 | 0,86 | 6,72 | 10,42 | 15,32 | 19,92 | 17,11 | 13,88 | 6,75 | -0,04 | -2,16 |
| avant_1948, `kiva` | 5,62 | 6,55 | 4,70 | 6,11 | 5,44 | 5,01 | 1,56 | -0,48 | -2,12 | 2,09 | 1,87 | 5,00 |
| avant_1948, `kiva_ss` | 8,43 | 12,07 | 12,48 | 15,91 | 16,42 | 17,06 | 14,97 | 12,20 | 11,35 | 11,92 | 9,42 | 10,85 |
| avant_1948, `ue_aa` | 2,83 | 3,80 | 4,65 | 6,10 | 5,66 | 7,28 | 6,84 | 5,72 | 4,57 | 3,12 | 1,29 | 2,53 |
| 1975_1988, `r18` | -0,18 | 0,27 | 1,01 | 3,11 | 4,46 | 6,48 | 7,60 | 7,09 | 5,94 | 3,64 | 0,61 | 0,13 |
| 1975_1988, `kiva` | 5,85 | 6,02 | 4,18 | 4,29 | 2,06 | 1,64 | -0,12 | -0,74 | -1,25 | -0,60 | 1,65 | 4,64 |
| 1975_1988, `kiva_ss` | 8,19 | 10,59 | 10,24 | 11,43 | 11,12 | 11,46 | 10,64 | 9,36 | 8,06 | 8,62 | 8,41 | 9,53 |
| 1975_1988, `ue_aa` | 2,83 | 3,53 | 3,91 | 4,62 | 4,39 | 5,36 | 4,88 | 4,25 | 3,59 | 2,85 | 1,32 | 2,51 |

Ce que disent ces tableaux :

1. **L'hiver, le tel quel est faux, quelle que soit la référence.** Sous 18 °C, un local tenu à 19 °C le jour et 16 °C
   la nuit (logement) perd presque rien par son plancher, et en gagne de décembre à février avant 1948 (-3,4 W/m² en
   janvier) ; Kiva y perd 3,1 à 10,5 W/m² selon le cas et le mois. Le chauffage est sous-estimé de 13 % en moyenne (3 à 30 %), de 23 % contre
   `kiva_ss` [M]. Le défaut pèse le plus sur les planchers isolés (-16 à -30 % pour 2013_2020), où le plancher est une
   part plus grande des pertes.
2. **L'été, le tel quel rafraîchit trop le rez-de-chaussée face à Kiva** : -0,82 K en moyenne (jusqu'à -2,17 K sur les
   bureaux d'avant 1948), -37 % de degrés-heures, -24 % de froid. Le plancher de Rayflect perd 17 à 20 W/m² en juillet
   avant 1948 (plain-pied), Kiva 1,4 à 1,6. La partie 8.3 trouvait le tel quel juste sur la West de Loughborough « par compensation » :
   face à Kiva, sur une dalle, il ne l'est pas.
3. **`air_amorti` est pire l'été** (-1,25 K en moyenne), juste l'hiver (chauffage +1 %).

## 5. La référence elle-même : le soleil sur le sol du dehors

Kiva n'est pas une vérité unique l'été. Sa face de sol extérieure absorbe le soleil (0,9 par défaut [S : IDD]) sans
ombre du bâtiment, sans végétation ni évaporation [H : rien de tel dans les champs de Foundation:Kiva:Settings]. Sans
ce soleil (`kiva_ss`), le rez-de-chaussée est plus frais de 1,14 K en moyenne l'été (1,62 au plus) et le froid baisse
de 33 % [M] ; le sol garde alors son échange infrarouge avec le ciel et se refroidit sous l'air. **Un gazon réel se
tient entre les 2** [H] : `kiva` est la borne chaude, `kiva_ss` la borne froide. Le sol de l'IDD (`kiva_idd`, plus
léger, λ 1,73) ne déplace que de 0,17 K : le sol lui-même pèse peu, la face du dehors beaucoup.

## 6. Les corrections candidates

Biais signés (moyenne des 18 cas) et, entre parenthèses, moyenne des valeurs absolues [M] :

| Variante | Été, contre `kiva` | Été, contre `kiva_ss` | Hiver, contre `kiva` | Chauffage, `kiva` / `kiva_ss` | Froid, `kiva` / `kiva_ss` | DH, `kiva` / `kiva_ss` | Flux, écart quadratique mensuel contre `kiva` |
|---|---|---|---|---|---|---|---|
| `r18` (tel quel) | -0,82 K (0,82) | +0,32 K (0,55) | +0,38 K | -13 % / -23 % | -24 % / +17 % | -37 % / +24 % | 5,77 W/m² |
| `raa` | -1,25 K (1,25) | -0,11 K (0,63) | -0,06 K | +1 % / -10 % | -32 % / +5 % | -47 % / +4 % | 6,98 W/m² |
| `ue_air` | -0,07 K (0,14) | +1,06 K (1,06) | +0,08 K | -4 % / -15 % | -6 % / +45 % | -6 % / +85 % | 1,59 W/m² |
| `ue_aa` | -0,31 K (0,31) | +0,83 K (0,83) | +0,18 K | -7 % / -18 % | -13 % / +34 % | -16 % / +64 % | 2,61 W/m² |
| `iso` | -0,34 K (0,34) | +0,80 K (0,80) | +0,19 K | -8 % / -18 % | -13 % / +34 % | -17 % / +63 % | 2,63 W/m² |
| `ue_iso` | -0,33 K (0,33) | +0,81 K (0,81) | +0,19 K | -8 % / -18 % | -13 % / +33 % | -16 % / +64 % | 2,57 W/m² |
| `kiva_idd` | +0,17 K | +1,31 K | -0,03 K | +1 % / -10 % | +7 % / +67 % | +9 % / +116 % | 0,86 W/m² |

- **`ue_air`** colle à Kiva au soleil (0,14 K, 4 % de chauffage, 7 % de froid) : la borne chaude.
- **`iso`, `ue_iso` et `ue_aa` se valent à 0,03 K près** : le Ue de la 3CL et le U d'ISO sont proches (0,58 contre
  0,63 ; 0,45 contre 0,44 ; 0,19 contre 0,18 pour les maisons), et la loi d'ISO ressemble à `air_amorti` (part 0,34 à
  0,63, retard 1,4 à 2,0 mois). Ils tombent au milieu des 2 bornes l'été, et sous-estiment le chauffage de 7 à 8 % face
  à Kiva.
- **Aucune loi mensuelle derrière Ue ne rend Kiva mois par mois** : la meilleure, calée sur les 18 cas (diagnostic
  `caler`), prend 1,63 fois l'écart de l'air avec 0,5 mois de retard et laisse 4,65 K d'écart quadratique [M]. Le soleil
  sur le sol du dehors donne à Kiva une amplitude plus forte que celle de l'air ; une loi de plus ne la rendrait pas
  plus juste hors de ces cas.
- **Kiva dans les études** : 22,3 s de calcul d'EnergyPlus contre 17,7 s pour le tel quel, soit +26 % (sans
  climatisation ; 18,7 contre 14,9 s climatisé, +25 %) [M, calculs en parallèle sur 6 processus, durée de
  `resultats.json`]. L'écrire demanderait : un module de retouche (les planchers `Ground` passés en `Foundation`,
  `Foundation:Kiva`, `Foundation:Kiva:Settings`, un `SurfaceProperty:ExposedFoundationPerimeter` par plancher côté par
  côté, l'isolant sans masse converti, un mur de rive), sa place dans `etude._ecrire` après `modele.to.idf`, un réglage
  `[sol] loi = "calcule"` dans `exterieur.py`, ses refus avec `[local_sous_le_plancher]`, ses essais (le banc
  `verification/dalle.py` existe), environ 150 lignes [D, celles de `avec_kiva` ici]. Mais Kiva ne lève pas
  l'incertitude d'été de la partie 5 : il la déplace dans le choix de l'absorption du sol, qu'aucune donnée du dépôt ne
  fixe.

## 7. Le cas mesuré de Loughborough

La West (plancher bois sur vide sanitaire ventilé, un été mesuré), rez-de-chaussée, température opérative, écart moyen
calculé moins mesuré [S : partie 8.3 de `etes_mesures/LISEZMOI.md` pour les 3 premières lignes ; M pour les 2 autres,
`plancher_bas.py --loughborough`, mesures copiées dans `verification/meteo/loughborough`, dossier ignoré par Git] :

| Plancher de la West | Rez-de-chaussée : écart moyen ; quadratique ; heures > 26 °C calc. / mes. | Étage : écart moyen |
|---|---|---|
| dalle de bois seule (U 2,46) contre `air_amorti` (la base) | -3,07 K ; 3,14 K ; 0 / 51 | -0,91 K |
| dalle de bois seule contre 18 °C (le défaut) | -0,35 K ; 0,74 K ; 0 / 51 | +0,17 K |
| U d'ISO 13370, vide sanitaire (0,65), contre `air_amorti` | +0,08 K ; 0,80 K ; 111 / 51 | +0,34 K |
| Ue de la 3CL, vide sanitaire (0,37), contre l'air du mois | +1,35 K ; 1,68 K ; 215 / 51 | +0,86 K |
| Ue de la 3CL, vide sanitaire (0,37), contre `air_amorti` | +0,83 K ; 1,26 K ; 172 / 51 | +0,64 K |

Ue 0,37 : tableau du vide sanitaire, ligne 2S/P = 5, Upb 2,46 interpolé entre 3,33 et 1,43 [S : 3CL §3.2.2, p. 17 ;
D]. Sur ce cas, le Ue de la 3CL rend la West trop chaude ; le U d'ISO (0,65) la tient. Un vide sanitaire ventilé n'est
pas une dalle : ce cas ne juge pas les variantes de terre-plein, il dit que le tableau du vide sanitaire de la 3CL
isole plus que ce que mesure cette maison.

## 8. Recommandation

**Remplacer le défaut (Upb contre 18 °C) par le Ue de la 3CL contre `air_amorti` (`ue_aa`) pour un plancher sur
terre-plein dont rien n'est donné.** Pourquoi celle-ci :

- elle corrige le défaut prouvé, celui de l'hiver : le plancher perd en hiver (2,5 à 4 W/m² au lieu de 0 ou d'un
  gain), le chauffage passe de -13 % à -7 % face à Kiva ;
- l'été, elle tombe entre les 2 bornes de Kiva (-0,31 K de la borne chaude, +0,83 K de la froide), sans prétendre
  trancher ce que Kiva ne tranche pas ; `ue_air`, collée à la borne chaude, rendrait 1,06 K de trop si le sol réel est
  plus frais que Kiva au soleil, et le seul cas mesuré (section 7) va dans ce sens ;
- ses 2 pièces existent : le Ue est une valeur de tableau sourcée (texte lu), la loi `air_amorti` est déjà dans
  `exterieur.py` ; ISO 13370 n'est cité que de mémoire et ne fait pas mieux (`iso` à 0,03 K de `ue_aa`).

Question ouverte : faut-il préférer `ue_air` (plus proche de Kiva tel quel) ? Recommandation : non tant qu'un sol
extérieur réaliste (ombre du bâtiment, végétation) n'est pas mesuré ou calculé ; c'est le prochain banc utile, plus que
Kiva dans les études.

Ce que la correction ne couvre pas : un plancher donné par l'utilisateur (`u_plancher`, `[[parois.paroi]]`) reste ce
qu'il dit, contre le sol qu'il choisit ; il faudra dire dans la documentation si `u_plancher` est un Upb ou un Ue.
Le vide sanitaire et le sous-sol non chauffé ont leur propre tableau de Ue (section 7 : à ne pas appliquer sans
vérification) ; `[local_sous_le_plancher]` n'est pas touché.

### Ce qui bougerait, sur les cas joués (`r18` → `ue_aa`) [M]

| Cas | Chauffage (sans clim.) | Froid (climatisé) | Degrés-heures > 26 °C | Été, rez-de-chaussée |
|---|---|---|---|---|
| plain-pied, avant_1948, Bordeaux | 15 250 → 15 956 (+5 %) | 848 → 1 181 (+39 %) | 1 729 → 2 573 (+49 %) | +0,86 K |
| plain-pied, avant_1948, Strasbourg | 24 666 → 26 403 (+7 %) | 556 → 779 (+40 %) | 1 116 → 1 675 (+50 %) | +0,71 K |
| plain-pied, 1975_1988, Bordeaux | 6 021 → 6 612 (+10 %) | 353 → 418 (+18 %) | 1 016 → 1 217 (+20 %) | +0,23 K |
| plain-pied, 1975_1988, Strasbourg | 10 565 → 11 792 (+12 %) | 223 → 255 (+14 %) | 585 → 670 (+14 %) | +0,10 K |
| plain-pied, 2013_2020, Bordeaux | 2 817 → 3 084 (+9 %) | 309 → 309 (0 %) | 1 002 → 998 (0 %) | -0,02 K |
| plain-pied, 2013_2020, Strasbourg | 5 479 → 5 997 (+9 %) | 201 → 192 (-4 %) | 572 → 547 (-4 %) | -0,08 K |
| 2 niveaux, avant_1948, Bordeaux | 23 677 → 24 177 (+2 %) | 1 651 → 1 957 (+19 %) | 976 → 1 596 (+64 %) | +0,79 K |
| 2 niveaux, avant_1948, Strasbourg | 39 291 → 40 731 (+4 %) | 1 123 → 1 322 (+18 %) | 584 → 986 (+69 %) | +0,66 K |
| 2 niveaux, 1975_1988, Bordeaux | 9 453 → 9 988 (+6 %) | 775 → 843 (+9 %) | 840 → 1 004 (+19 %) | +0,20 K |
| 2 niveaux, 1975_1988, Strasbourg | 17 132 → 18 281 (+7 %) | 512 → 542 (+6 %) | 483 → 547 (+13 %) | +0,08 K |
| 2 niveaux, 2013_2020, Bordeaux | 4 283 → 4 535 (+6 %) | 625 → 624 (0 %) | 953 → 950 (0 %) | -0,01 K |
| 2 niveaux, 2013_2020, Strasbourg | 8 820 → 9 324 (+6 %) | 410 → 400 (-2 %) | 539 → 519 (-4 %) | -0,05 K |
| bureaux, avant_1948, Bordeaux | 69 730 → 70 439 (+1 %) | 8 775 → 12 632 (+44 %) | 1 204 → 4 153 (+245 %) | +2,03 K |
| bureaux, avant_1948, Strasbourg | 118 640 → 122 224 (+3 %) | 6 449 → 9 217 (+43 %) | 875 → 2 895 (+231 %) | +1,79 K |
| bureaux, 1975_1988, Bordeaux (le guide) | 20 718 → 21 827 (+5 %) | 6 947 → 9 119 (+31 %) | 2 839 → 5 149 (+81 %) | +1,03 K |
| bureaux, 1975_1988, Strasbourg | 41 596 → 44 580 (+7 %) | 5 052 → 6 393 (+27 %) | 1 878 → 3 282 (+75 %) | +0,83 K |
| bureaux, 2013_2020, Bordeaux | 4 737 → 5 412 (+14 %) | 9 954 → 10 048 (+1 %) | 7 854 → 8 042 (+2 %) | +0,05 K |
| bureaux, 2013_2020, Strasbourg | 13 968 → 15 634 (+12 %) | 7 218 → 7 052 (-2 %) | 5 394 → 5 279 (-2 %) | -0,08 K |

Pour les bureaux du guide, climatisés (ombres tous les 30 jours), le chauffage passe de 19 265 à 20 518 kWh (+7 %) et
le froid de 6 947 à 9 119 kWh (+31 %) [M] ; le tableau de `docs/INSTALLATION.md` §4 (ombres chaque jour, 6 463 kWh de
froid tel quel) monterait d'un ordre voisin, à recalculer. Le froid monte beaucoup sur les bâtiments peu isolés : le
plancher de 2,00 W/m².K contre 18 °C y était un rafraîchisseur que Kiva ne trouve pas.

### Ce qu'il faudrait changer et rejouer

- **Fichiers** : `src/rayflect/hypotheses.py` (le tableau Ue terre-plein de la 3CL, avant et après 2001, et son
  interpolation ; le U par défaut du plancher bas devient Ue, ce qui demande l'aire et le périmètre exposé du plancher
  bas, connus du modèle) ; `src/rayflect/exterieur.py` (le sol par défaut devient `air_amorti` quand le plancher est
  celui par défaut ; l'en-tête qui réserve `air_amorti` « à un petit bâtiment » est à réécrire) ; `src/rayflect/etude.py`
  (où le défaut est choisi, et le compte rendu des hypothèses) ; à vérifier `src/rayflect/ponts_thermiques.py`, qui lit
  `u_plancher`. Essais : `tests/test_exterieur.py`, `tests/test_hypotheses.py`, `tests/test_ponts_thermiques.py`,
  `tests/test_ponts_par_liaison.py`, les essais du plancher entre niveaux (`tests/test_plancher_entre_niveaux*.py`).
- **À rejouer** : le tableau de `docs/INSTALLATION.md` §4 ; les exemples de `exemples/` sans plancher donné (aucun ne
  donne `u_plancher` ni `[sol]` : tous passent par le défaut) ; `verification/poids_des_hypotheses.py` (sa variante `u_plancher_x0.5/x2`
  part du défaut), `verification/vraisemblance.py`, `verification/consommations_mesurees.py` et ses variantes ; la
  partie 8 de `verification/etes_mesures/LISEZMOI.md`. Pas besoin : `verification/maisons_jumelles*.py` (Holzkirchen)
  donne `u_plancher` et `[sol]` ou la cave mesurée par `[local_sous_le_plancher]`, qui ne passent pas par le défaut ;
  la West de Loughborough donne son plancher et son `[sol]`.

## 9. Ce que le banc ne dit pas

- **L'été n'est pas tranché** : la référence dépend du soleil sur le sol du dehors (1,14 K entre les 2 bornes). Ni
  l'ombre du bâtiment sur le sol, ni l'évaporation, ni un sol réel ne sont calculés.
- **Des dalles seulement** : ni vide sanitaire, ni sous-sol, ni plancher bois ; aucun isolant de rive ; le mur de rive
  et l'absence de hauteur au-dessus du sol sont [H]. Les ponts thermiques du pied de mur que Rayflect met dans les murs
  et le bord de dalle de Kiva se recouvrent en partie.
- **Des formes simples** : rectangles, une zone par niveau, 2S/P de 4 et 9. Ni grand bâtiment (2S/P de 20 et plus), ni
  forme en L, ni zone de cœur.
- **2 années types**, pas d'année mesurée ni de canicule ; ombres tous les 30 jours.
- **ISO 13370 est citée de mémoire** ; sa loi mensuelle, le signe de son déphasage et l'oubli de H_pi sont [H].
- **Kiva est éprouvé ici sur les cas GC (dalle.py), pas sur des mesures d'un bâtiment.**
- **Les durées** sont lues sous charge (6 calculs à la fois) : l'écart relatif vaut mieux que les secondes.

## 10. Rejouer

```bash
PYTHONPATH=src python verification/plancher_bas.py <dossier court>            # 324 calculs, environ 20 min
PYTHONPATH=src python verification/plancher_bas.py <dossier court> --sans-calcul
PYTHONPATH=src python verification/plancher_bas.py <dossier court> --loughborough
```

Le dossier de sortie doit être court (EnergyPlus refuse les chemins de plus de 260 caractères). Les calculs déjà rendus
sont repris (`--refaire` les refait) ; `--cas` et `--variantes` restreignent. La sortie écrit `plancher_bas.json`.

## 11. Le nouveau défaut, rejoué (19/12/2026)

Le défaut recommandé en section 8 est dans `src/` depuis le 19/12/2026 (`rayflect.hypotheses.ue_terre_plein`,
`rayflect.exterieur.poser_le_terre_plein`) : une étude sans `[sol]` ni `[local_sous_le_plancher]` pose son plancher
bas sur terre-plein au Ue de la 3CL contre `air_amorti`. La variante `defaut` est cette étude, sans retouche du banc ;
`r18` la même avec `[sol] loi = "constante"`. Rejoué sur les 18 cas [M] :

| Variante | Été K (pire) | Biais été | Hiver K (pire) | DH °C.h (pire) | Chauffage (pire) | Froid (pire) | Flux W/m² |
|---|---|---|---|---|---|---|---|
| `r18`, l'ancien défaut | 0,82 (2,17) | -0,82 | 0,38 (0,54) | 972 (3 163) | 13 % (30 %) | 24 % (38 %) | 5,77 |
| `ue_aa`, retouche du banc | 0,31 (0,54) | -0,31 | 0,18 (0,29) | 326 (728) | 7 % (20 %) | 13 % (29 %) | 2,61 |
| `defaut`, posé par `src/` | 0,31 (0,54) | -0,31 | 0,18 (0,29) | 326 (728) | 7 % (20 %) | 13 % (29 %) | 2,61 |

Cas par cas, `defaut` et `ue_aa` diffèrent au plus de 0,25 % (froid), 0,06 % (degrés-heures), 0,03 % (chauffage) et
0,003 K [M] : le même Ue, posé par une couche sans masse côté sol au lieu d'une résistance d'isolant changée, même
résistance totale. Le tableau « Ce qui bouge » de la section 8 vaut donc pour le nouveau défaut.

**La West de Loughborough sous le nouveau défaut** (`plancher_bas.py --loughborough`, 3e ligne ; l'étude de la
partie 7 de `etes_mesures`, sa seule table `[sol]` retirée) [M] : la dalle de bois donnée (Upb 2,46) passe par le
tableau du terre-plein, 53 m² et 21 m exposés (le mur mitoyen hors du périmètre), 2S/P 5 : Ue 0,54 contre
`air_amorti`. Rez-de-chaussée : +0,35 K d'écart moyen, 0,92 K quadratique, 132 heures au-dessus de 26 °C pour 51
mesurées ; étage : +0,45 K, 0,77 K. C'est entre l'ancien défaut (-0,35 K ; 0,74 K) et le Ue du vide sanitaire contre
`air_amorti` (+0,83 K ; 1,26 K) de la section 7. La West est sur vide sanitaire, que le défaut traite en terre-plein :
une limite écrite (le vide sanitaire se donne par `[local_sous_le_plancher]` ; aucun tableau de vide sanitaire n'est
pris par défaut).

Ce qui a été vérifié en plus [M, D] :

- une étude qui donne `[sol]` (constante, `air_amorti`, 12 valeurs) ou `[local_sous_le_plancher]` écrit le même fichier
  d'EnergyPlus avant et après le changement : écrit par le code de 6514ed5 et par celui-ci, à graine de hachage égale
  (`PYTHONHASHSEED=0`, l'ordre des plannings de Honeybee en dépend), les fichiers sont identiques octet pour octet ;
  l'étude sans `[sol]` d'avant est identique à celle qui donne `[sol] loi = "constante"` aujourd'hui. Essai :
  `tests/test_plancher_terre_plein.py` ;
- Holzkirchen (`verification/maisons_jumelles*.py`) écrit son fichier par Honeybee et `exterieur.texte_du_local`, sans
  passer par l'étude ; son étude de contrôle donne `[sol]` : rien n'y bouge [D, lecture du code] ;
- les ponts thermiques : la 3CL compte, pour un plancher sur terre-plein, Ue × S dans les parois (§3.2.2) et, à part,
  la liaison plancher bas / mur kpb × l dans les ponts (§3.4.1, p. 33 et suivantes de la copie texte lue, valeurs de 0,08 à 0,8 W/m.K selon
  les isolations) [S]. Le texte lu ne dit pas si les tableaux de Ue comptent le bord de dalle ; il les donne et ajoute
  kpb sans réserve, comme 2 termes distincts. Rayflect fait de même : Ue sur le plancher, le forfait kpb dans le U des
  murs extérieurs (`ponts_thermiques.poser`), comme avant. Rien n'est compté 2 fois de façon nouvelle par rapport à la
  3CL ; seule change la part des ponts dans les pertes, lue sur un plancher au Ue (le total des parois baisse).
