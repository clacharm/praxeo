# Story M5 : Situations (tranche MVP)

**Estimation** : M
**Dépendances** : M1 (permissions), M3 (référentiel), M4 (semestres et inscriptions)
**Reprend en partie** : story 13 du plan (situations institutionnelles et personnelles)

## Contexte

Toute trace appartient à une situation (décision « modèle situations et PAÉ
final »). La tranche MVP livre les deux portes d'entrée de la démo :

- la **situation institutionnelle** (SAÉ, projet, jeu sérieux), créée par
  l'équipe pour un semestre, avec les AC visés (C1) ;
- la **situation personnelle**, créée par l'étudiant : titre, période,
  contexte, AC qu'il pense mobiliser (C3).

Stages et alternances (`WorkPlacement`), sessions, équipes, stations,
livrables et guides associés viennent ensuite (J2, J3).

## Modèle (`apps/situations`)

`Situation` : uuid, department, kind, origin, owner, semester, title,
description, starts_on, ends_on, targeted_outcomes (M2M `LearningOutcome`),
created_by, created_at, updated_at.

| Champ | Règle |
|---|---|
| kind | `sae`, `project`, `serious_game`, `internship`, `apprenticeship`, `session`, `practice_analysis`, `personal`. L'API n'accepte pour l'instant que `sae`, `project`, `serious_game` et `personal` |
| origin | `personal` si et seulement si kind = `personal`, sinon `institutional` (CHECK) |
| owner | l'étudiant pour une situation personnelle, vide sinon (CHECK) |
| semester | obligatoire pour une situation institutionnelle (CHECK) ; vide pour une situation personnelle |
| department | celui du semestre ; pour une situation personnelle, celui de l'inscription en cours de l'étudiant |
| dates | facultatives ; la fin ne précède pas le début (CHECK) |
| targeted_outcomes | AC du référentiel du semestre (ou de l'inscription en cours de l'étudiant) |

L'inscription en cours d'un étudiant est son inscription active la plus
récente (année, puis numéro de semestre). Un étudiant sans inscription
active ne peut pas créer de situation personnelle.

## Permissions

| Qui | Voit | Peut |
|---|---|---|
| Étudiant | les situations institutionnelles de ses semestres (inscription active), dans leur public s'il est choisi (story J2-13a) ; ses situations personnelles | créer, modifier et supprimer ses situations personnelles |
| Directeur des études | tout le département, y compris les situations personnelles | créer, modifier et supprimer les situations institutionnelles |
| Responsable de situation (`situation_lead`) | les situations institutionnelles du département | modifier **sa** situation |
| Référent PAÉ | les situations institutionnelles du département ; les situations personnelles de **ses** étudiants (son périmètre d'inscriptions) | rien de plus |
| Autre rôle du département | les situations institutionnelles du département | rien de plus |

Une modification est contrôlée **avant et après** : un directeur ne peut pas
déplacer une SAÉ vers le semestre d'un département qu'il ne dirige pas.
`ScopedViewSet` revérifie désormais la règle `change_…` sur l'objet modifié,
comme il le faisait déjà pour la création.

L'admin Django propose aussi la situation dans une liste pour les rôles
limités à une situation (responsable, tuteur, animateur).

## API

- `GET /api/v1/situations/?kind=&origin=&semester=` : liste visible.
- `POST /api/v1/situations/` : `kind=personal` crée une situation personnelle
  de l'utilisateur (étudiant inscrit) ; un autre kind exige `semester`.
- `GET/PATCH/DELETE /api/v1/situations/{uuid}/`. Le kind ne change pas
  d'origine (personnelle ↔ institutionnelle).
- Réponse : uuid, kind, origin, department (code), semester (uuid),
  semester_label, owner (uuid, nom, prénom), title, description, dates,
  targeted_outcomes (uuid), outcomes (code et texte), can_edit.
- `GET /api/v1/semesters/` expose désormais `programme` (uuid), pour
  proposer les AC du bon référentiel.

## Front

- `/situations` : situations institutionnelles de mes semestres, mes
  situations personnelles (étudiant), situations personnelles de mes
  étudiants (référent, directeur). Bouton « Nouvelle situation personnelle »
  (étudiant) ou « Nouvelle situation » (directeur).
- Formulaire : semestre (institutionnelle), type, titre, description, dates,
  AC visés en cases à cocher, groupés par compétence, du niveau de l'année
  du semestre.
- `/situations/{uuid}` : détail, modification et suppression (confirmation
  en deux temps, sans boîte de dialogue du navigateur) si `can_edit`.
- Lien « Situations » dans l'en-tête pour tout utilisateur connecté.

## Tests

- Modèle : contraintes CHECK (origine, propriétaire, semestre, dates).
- Périmètres : matrice étudiant inscrit, étudiant d'un autre semestre,
  étudiant archivé, directeur, responsable de situation, référent de groupe,
  rôle d'un autre département, inconnu.
- API : création personnelle (propriétaire et département déduits),
  personnel sans inscription refusé, création institutionnelle par le
  directeur et refus (403) par un autre rôle, AC d'un autre référentiel
  refusés, kind non pris en charge refusé, changement d'origine refusé,
  déplacement vers un autre département refusé, suppression, filtres.
- Front : liste, création d'une situation personnelle, détail, modification
  et suppression.

## Hors périmètre

Stages et alternances, sessions, équipes, stations, livrables, guides,
duplication d'une année sur l'autre, situation « Divers » par défaut (avec
les traces, M6), verrou de suppression quand une trace sert dans un PAÉ
final (J4).
