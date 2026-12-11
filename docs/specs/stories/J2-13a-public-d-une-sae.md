# Story J2-13a : Public d'une SAÉ

**Estimation** : S
**Dépendances** : M5 (situations), M4 (groupes)
**Décision** : `.apmp/decisions/2026-12-11-public-d-une-sae.md`

## Contexte

Une situation institutionnelle (SAÉ, projet, jeu sérieux) était visible de tous les étudiants
de son semestre. L'enseignant veut choisir qui la voit, **par groupes et par étudiants**,
les deux pouvant se cumuler.

## Règles

- `Situation.audience_groups` (groupes du semestre) et `Situation.audience_students` (étudiants
  inscrits au semestre).
- Rien de choisi : tout le semestre (comportement d'avant, les SAÉ existantes ne changent pas).
- Sinon, un étudiant inscrit (actif) au semestre voit la SAÉ, et peut y déposer une trace, s'il est
  dans un groupe choisi ou dans la liste.
- L'équipe pédagogique la voit comme avant. Le public n'est jamais servi à un étudiant (`audience: null`).
- Un groupe d'un autre semestre, un étudiant non inscrit au semestre : 400. Changer de semestre une
  SAÉ qui a un public exige de le revoir (400).
- Une situation personnelle n'a pas de public (400).
- Un étudiant retiré du public garde ses traces, mais ne voit plus la SAÉ.

## API

`situations` : `audience_groups` (uuid des groupes) et `audience_students` (uuid des étudiants) en
écriture, `audience` `{groups, students}` en lecture (null pour un étudiant ou une situation personnelle).

## Front

- Formulaire de situation institutionnelle : section « Public » (groupes du semestre, étudiants inscrits
  avec un filtre par nom ; une phrase dit qui verra la situation).
- Page d'une situation : section « Public ».
