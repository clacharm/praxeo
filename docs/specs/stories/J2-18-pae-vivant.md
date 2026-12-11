# J2-18 — PAÉ vivant : les traces sous chaque AC, et la frise

## Besoin

- « La partie apprentissage est vivante : composée de traces issues de différentes SAÉ, classées par AC. »
- « On en garde l'historique sur des timelines, pour la partie réflexivité. »
- Décision : `2026-12-11-pae-en-trois-temps-et-validation-par-le-responsable-sae`.

## Ce qui change

- **Sous chaque AC du PAÉ**, la liste des traces que l'étudiant y a reliées en les déposant, quelle que soit la SAÉ d'origine. Les plus récentes viennent en premier, avec :
  - la date et la SAÉ ;
  - le badge « dans une preuve » si la trace sert déjà de preuve dans ce PAÉ ;
  - le badge « à contextualiser » si elle n'est pas encore contextualisée.
- **Une frise du PAÉ** : un AC par ligne, un mois par colonne. Elle montre :
  - les traces : un rond, plein si la trace est utilisée dans une preuve ;
  - les évaluations publiées : un carré, à la couleur du niveau ;
  - le positionnement de l'étudiant : un losange.

  Chaque jalon a une légende lisible au lecteur d'écran, et une trace mène à sa page.

## Droits

- Les traces affichées sont **limitées à ce que le lecteur peut voir** : on applique le périmètre des traces.
- Le responsable d'une SAÉ voit donc, dans le PAÉ d'un étudiant de son public, les traces de sa SAÉ seulement. Le directeur voit tout.

## API

`GET /api/v1/portfolios/{uuid}/` : chaque AC de `outcomes` gagne `traces`, qui contient pour chaque trace `uuid`, `title`, `captured_at`, `situation`, `situation_uuid`, `context_status` et `in_proof`.

## Suite

Les preuves à plusieurs traces, issues d'une ou plusieurs SAÉ : soumises, puis validées ou à retravailler. L'étudiant choisira ses traces dans ces listes, AC par AC.
