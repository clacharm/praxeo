# J3-01 — Grilles d'évaluation et leurs versions

## Besoin

- Une grille d'évaluation commune à toutes les SAÉ, que l'on peut adapter pour une SAÉ, et qui évolue d'une année sur l'autre sans réécrire les évaluations passées.
- « Les enseignants peuvent gérer les grilles aussi, et en dérivé pour les SAÉ » ; « on doit voir l'historique des versions de grille si besoin ».
- Décisions : `2026-12-12-grilles-gerees-aussi-par-les-enseignants`, `2026-12-12-grilles-historique-des-versions-visible`.
- Première des trois stories des grilles. Suivent : évaluer avec une grille (l'évaluation garde la version utilisée), puis le film de la progression.

## Ce qui change

- **Grille par défaut** : chaque département reçoit, à la première consultation des grilles, la « Grille multi-SAÉ » en version 1 publiée :
  - 5 critères transversaux (Résultat, Démarche, Justification, Retour critique, Capacité d'adaptation), avec leurs descripteurs sur 4 niveaux et l'« acquis » attendu aux niveaux de compétence 1, 2 et 3 ;
  - 4 dimensions pour lire chaque AC (Production, Autonomie, Explication, Preuve).
  - Les clés des critères reprennent celles des critères transversaux de l'évaluation actuelle.
- **Versions** :
  - une grille naît en brouillon de version 1 ; son auteur la modifie, puis la publie ;
  - une version publiée ne change plus jamais ;
  - « Nouvelle version » recopie la dernière version dans un brouillon ; un seul brouillon à la fois ; il s'abandonne, et la version précédente reste en vigueur.
- **Historique** : la page d'une grille liste toutes ses versions (numéro, brouillon ou date et auteur de publication, note « ce qui change »). Chacune s'ouvre en lecture, avec le résumé de ce qui change depuis la précédente, critère par critère (ajout, retrait, renommage, notation, descripteurs, attendus, ordre, observables).
- **Contenu d'une version**, validé à chaque enregistrement :
  - critères transversaux et critères propres à la SAÉ (3 au plus) ;
  - pour chaque critère, une notation : les 4 niveaux, observé ou non, ou un curseur (bornes et libellés des extrémités) ;
  - dimensions de lecture des AC ;
  - critères observables AC par AC (l'AC doit exister dans le référentiel du département) ;
  - chaque élément garde une clé stable d'une version à l'autre.
- **Copier, dériver** :
  - « Copier » crée une grille du département à partir de la version publiée ;
  - « Dériver pour une SAÉ » crée une grille propre à une SAÉ ;
  - la grille garde la version d'origine (« d'après « Grille multi-SAÉ », version 1 »).
- **Droits** :
  - tout enseignant du département lit les grilles et en crée (directeur, administrateur, responsables et enseignants de SAÉ, responsables de compétence, référents PAÉ, enseignants PPP) ;
  - chacun modifie, publie et fait évoluer ses grilles ; le directeur et l'administrateur, toutes celles du département, dont la grille par défaut ;
  - on dérive pour une SAÉ dont on est l'équipe ; le directeur, pour toutes ;
  - une grille jamais publiée se supprime ; une grille publiée reste, pour l'historique ;
  - les étudiants ne voient pas encore les grilles (story suivante).

## API et modèle

- Application `apps.grids` :
  - `Grid` : département, SAÉ facultative, titre, description, auteur, grille par défaut, `derived_from` ;
  - `GridVersion` : numéro, contenu JSON, note, auteur, date et auteur de publication.
- `GET/POST /api/v1/grids/` :
  - filtres `department`, `situation`, `kind=department|situation` ;
  - à la création : `department` ou `situation`, et `from_version` facultatif.
- `GET/PATCH/DELETE /api/v1/grids/{uuid}/` ; `POST /api/v1/grids/{uuid}/new-version/`.
- `GET/PATCH/DELETE /api/v1/grid-versions/{uuid}/` (écriture : brouillon seulement) ; `POST /api/v1/grid-versions/{uuid}/publish/`.

## Interface

- Menu « Grilles » pour les enseignants.
- `/grilles` : grilles du département et grilles de SAÉ, création d'une grille (vide ou d'après une version publiée).
- `/grilles/:uuid` : historique des versions à gauche ; à droite, la version choisie, en lecture (un tableau par bloc, une colonne par niveau) ou son brouillon à modifier ; publication et abandon après confirmation.
