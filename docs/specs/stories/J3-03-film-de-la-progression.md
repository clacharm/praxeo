# J3-03 — Film de la progression

## Besoin

- Troisième des stories des grilles versionnées : l'étudiant rejoue l'histoire de ses validations selon les grilles (besoin du 2026-12-11).
- Décision : `2026-12-12-film-de-la-progression-conception`.

## Ce qui change

- **Une image par évaluation publiée**, dans l'ordre de publication. Chaque image montre :
  - la SAÉ, la date et les évaluateurs ;
  - la grille utilisée ce jour-là (titre, version), avec un repère quand elle diffère de celle de l'image précédente ;
  - pour chaque AC évalué : le niveau d'avant, le nouveau niveau et le mouvement (première évaluation, progrès, recul, niveau confirmé, régression annulée), avec les observables et le commentaire ;
  - les critères de la grille, libellés selon sa version, et le commentaire général.
- **État des AC** à la date de chaque image, par compétence, selon la règle du PAÉ : une régression annulée laisse le niveau d'avant.
- **Critères au fil des évaluations** : chaque critère est suivi par sa clé stable, avec son dernier libellé ; « – » quand il n'était pas noté ou absent de la grille.
- **Lecture** : précédente et suivante, curseur, dates cliquables, lecture continue (une image toutes les 2,5 s, masquée si l'utilisateur réduit les animations).
- **Qui le voit** :
  - l'étudiant, par « Ma progression » (`/progression`) ;
  - l'équipe, depuis la fiche de l'étudiant (`/etudiants/:uuid/progression`), avec les seules évaluations publiées qu'elle peut déjà lire.

## API

- `GET /api/v1/assessments/film/?student=` (par défaut, soi-même) : `{outcomes, frames}`, calculé par `apps/pae/film.py`.
- Les positionnements et les preuves n'y entrent pas : ils sont sur la frise du PAÉ.
