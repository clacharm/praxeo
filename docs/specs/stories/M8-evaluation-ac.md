# M8 — Évaluation des AC, critères et positionnement (tranche MVP)

Stories couvertes : D5, D6, D8 et D9 de la spécification (`01-specification.md`), en version MVP.

Décisions :
- `.apmp/decisions/2026-12-10-regles-evaluation-ac.md` ;
- `.apmp/decisions/2026-12-10-grille-multi-sae-arbitrages.md` (Q1 à Q6).

Grille de référence : la proposition « grille multi-SAÉ » (brouillon non versionné).

## Ce qui est livré

- **Évaluation** (`Assessment`) :
  - porte sur un étudiant, avec une situation facultative (en général une SAÉ, évaluée à l'oral) ;
  - réunit un ou plusieurs **co-évaluateurs** et un commentaire général ;
  - reste en **brouillon** tant qu'elle n'est pas publiée. La publication est unique et atomique, et rend l'évaluation définitive (ajout seul) ;
  - une évaluation à plusieurs est **commune** ; deux évaluations par deux évaluateurs restent **distinctes**.
- **Lignes d'AC** (`OutcomeAssessment`) :
  - niveau NACQ / en cours / acquis / dépassé, commentaire, preuves facultatives (celles de l'étudiant) ;
  - « dépassé » exige un commentaire ;
  - **régression** : quand un AC acquis ou dépassé redescend, la publication exige une confirmation explicite et un commentaire sur la ligne. La ligne est alors marquée `regression`, pour que le responsable de la compétence tranche (la notification viendra avec `notifications`).
- **Axes d'amélioration** (`ImprovementAxis`) : un texte, rattaché à un ou plusieurs AC de l'évaluation (Q2).
  - À la publication, chaque AC doit avoir le nombre d'axes de son niveau : NACQ 2 à 3, en cours 2, acquis 1, dépassé 0.
  - La règle est réglable par département : `Department.settings["axes_by_level"]`.
- **Critères transversaux** (`CriterionAssessment`), en **formatif** et sans axes obligatoires (Q1) : résultat, démarche, justification, retour critique, capacité d'adaptation.
- **Positionnement** (`Positioning`) de l'étudiant sur un AC ouvert :
  - échelle non abordé / en cours / acquis ;
  - **en ajout seul** : la valeur courante est la dernière ;
  - **par situation**, quand l'AC fait partie des AC visés d'une situation où l'étudiant peut déposer, ou **global**, sans situation.
- **Progression** dans le détail d'un PAÉ, pour chaque AC ouvert :
  - le dernier état publié (niveau, date, situation, régression) ;
  - les **validations** : chaque évaluation publiée à acquis ou dépassé, avec son lieu et sa date (Q5) ;
  - le dernier positionnement de l'étudiant ;
  - les axes de la dernière évaluation publiée.
- Pas de note ni de barème (Q4).

## Droits

- **Évaluer**, c'est-à-dire créer, modifier ou publier :
  - le `situation_lead` de la situation de l'évaluation, sur les AC visés par cette situation ;
  - le `competence_lead`, sur les AC de sa compétence, pour les étudiants de son département.

  Les AC doivent être ouverts pour l'étudiant.
- **Co-évaluateurs** : des personnes qui ont un rôle actif dans le département de l'étudiant. Ils modifient le brouillon. Seul un évaluateur habilité (ci-dessus) publie, et il doit l'être pour chaque AC de l'évaluation.
- **Lire une évaluation publiée** : l'étudiant, et tous ceux qui voient ses PAÉ (directeur, référent PAÉ, responsable de compétence), plus le responsable de la situation évaluée.
- **Lire un brouillon** : ses co-évaluateurs seulement.
- **Positionnement** : l'étudiant l'écrit ; tous ceux qui voient ses PAÉ le lisent.

## API

- `GET|POST /api/v1/assessments/` (filtres `student`, `situation`, `published`), puis `GET|PATCH|DELETE /api/v1/assessments/<uuid>/`. `PATCH` et `DELETE` ne valent que pour un brouillon. Les listes `outcomes`, `criteria` et `axes` sont remplacées entièrement quand elles sont fournies.
- `POST /api/v1/assessments/<uuid>/publish` avec `{"confirm_regression": bool}`. En cas de régression non confirmée, la réponse est 400 avec `code: "regression"` et les AC concernés.
- `GET /api/v1/situations/<uuid>/students` : les étudiants inscrits (actifs) au semestre de la situation, pour qui peut évaluer ou modifier la situation.
- `GET|POST /api/v1/positionings/` (filtres `student`, `situation`, `outcome`), en ajout seul.

## Front

- **Page d'une SAÉ, côté équipe** : section « Évaluations », avec les étudiants du semestre et l'état de leur évaluation (aucune, brouillon, publiée). Le lien mène à la page d'évaluation.
- **Page d'évaluation** (`/situations/:uuid/evaluations/:student`) :
  - les AC visés, avec le niveau, le commentaire et les preuves de l'étudiant issues de cette SAÉ ;
  - les axes (texte, AC concernés) ;
  - les 5 critères, avec leurs descripteurs en aide ;
  - le commentaire général ;
  - « Enregistrer le brouillon » et « Publier », avec la confirmation en cas de régression ;
  - l'évaluation publiée s'affiche en lecture seule.
- **Page d'une SAÉ, côté étudiant** : « Mon positionnement » sur les AC visés, et les évaluations publiées de cette SAÉ.
- **Page d'un PAÉ** : pour chaque AC, le positionnement (modifiable par l'étudiant, global), l'évaluation courante, l'écart, les validations (lieux et dates) et les axes ouverts.

## Hors tranche

- Grille versionnée par département, critères propres à une SAÉ, banque d'axes (D11), grille de lot étudiants × AC.
- Axes « traités » avec une preuve (D10).
- Notification de régression par courriel (avec `notifications`, J5).

## Suite (livrée après la PR #22)

Décision `2026-12-10-regression-tranchee-et-coevaluateurs` :

- **Co-évaluateurs** : le formulaire propose les personnels du département de l'étudiant ;
  celui qui enregistre reste co-évaluateur.
- **Régression tranchée** : page « Régressions », avec un compteur dans la navigation, pour le
  responsable de compétence (qui décide) et le directeur (qui voit). Maintenue : le nouveau
  niveau fait foi. Annulée (motif obligatoire) : le niveau validé est rétabli.
  L'étudiant voit l'état de la régression dans son PAÉ.
- Feuille d'oral en PDF.
