# J3-02 — Évaluer avec une grille

## Besoin

- Deuxième des trois stories des grilles versionnées, validées par l'utilisateur. Les grilles évoluent sans réécrire l'historique : une évaluation garde la grille avec laquelle elle a été faite.
- Décisions : `2026-12-12-evaluer-avec-une-grille-conception`, `2026-12-11-criteres-observables-des-ac`, `2026-12-11-grilles-qui-modifie-notation-et-ordre`.

## Ce qui change

- **Grille en vigueur** d'une SAÉ : la dernière version publiée d'une grille dérivée pour la SAÉ, sinon la version courante de la grille par défaut du département.
- **Version gardée** : une évaluation commence avec la grille en vigueur et la garde. Une nouvelle version de la grille ne change ni les évaluations publiées ni les brouillons en cours.
- **Critères de la grille** :
  - le formulaire montre les critères de la version, transversaux puis propres à la SAÉ ;
  - chacun se note selon son mode : les 4 niveaux (avec le descripteur du niveau choisi), observé ou non, ou un curseur borné ;
  - seuls les critères de la version sont acceptés, notés dans leur mode.
- **Critères observables** :
  - sur la ligne de chaque AC qui en a dans la grille ;
  - ils éclairent le niveau, sans jamais le calculer : l'évaluateur choisit le niveau de l'AC ;
  - ils sont enregistrés avec la ligne de l'AC, donc seulement quand l'AC a un niveau.
- **Lecture** : une évaluation affiche « Grille « … », version N » ; ses critères et observables sont libellés selon cette version.
- **Étudiant** :
  - sur la page de sa SAÉ, « Grille d'évaluation de la SAÉ » montre la grille en vigueur ;
  - il lit aussi la version de chacune de ses évaluations publiées ;
  - il ne voit ni les brouillons de grille ni la liste des grilles.
- **Évaluations existantes** : rattachées à la version 1 de la grille par défaut de leur département. Les clés des cinq critères n'ont pas changé.

## API et modèle

- `Assessment.grid_version` (version publiée, PROTECT) : choisie à la création (`grid_version`, sinon la grille en vigueur), en lecture seule ensuite.
- `CriterionAssessment` :
  - `criterion` est la clé du critère dans la grille ;
  - `level`, `observed` ou `value` selon le mode.
- `OutcomeAssessment.observations` : `[{key, level, observed, value}]`.
- Migration `pae.0007_assessment_grid_version`, avec le rattachement des évaluations existantes.
- `GET /api/v1/grid-versions/in-effect/?situation=` : la grille en vigueur d'une SAÉ, pour l'équipe et pour les étudiants de la SAÉ.
