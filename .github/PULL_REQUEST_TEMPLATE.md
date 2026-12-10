<!-- Français d'abord, English below. -->

## Ce que change cette demande

<!-- En 2 ou 3 lignes : quoi, et pourquoi. Le ticket concerné, s'il y en a un : #numéro. -->

## L'essai qui le prouve

<!-- Le fichier d'essai et son nom (un essai par comportement, nommé par ce qu'il prouve), ou la mesure rejouée. -->

## D'où viennent les valeurs ajoutées

<!-- Chaque valeur dit son origine : [S] lue dans une source citée, [D] déduite d'une valeur lue, [H] hypothèse à remplacer, [C] citée de seconde main. Sans valeur ajoutée : « aucune ». -->

## Contrôles

- [ ] `python -m ruff check .`
- [ ] `python -m pytest` (et `python -m pytest -m lent` si le calcul, le découpage en zones ou les formes sont touchés)
- [ ] `python outils/controle_avant_commit.py --tout`
- [ ] Aucune donnée redistribuée : ni maquette, ni fichier météo, ni sortie de calcul

---

## What this pull request changes

<!-- 2 or 3 lines: what, and why. The related issue, if any: #number. -->

## The test that proves it

<!-- The test file and its name (one test per behaviour, named after what it proves), or the replayed measurement. -->

## Where the added values come from

<!-- Every value says where it comes from: [S] read in a cited source, [D] derived from a value read, [H] assumption to be replaced, [C] cited second-hand. With no added value: "none". -->

## Checks

- [ ] `python -m ruff check .`
- [ ] `python -m pytest` (and `python -m pytest -m lent` if the calculation, zoning or shapes are touched)
- [ ] `python outils/controle_avant_commit.py --tout`
- [ ] No data redistributed: no model, weather file or calculation output
