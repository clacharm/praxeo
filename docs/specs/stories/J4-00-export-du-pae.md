# Story J4-00 : Export du PAÉ tel qu'il est, en HTML et en Markdown

**Estimation** : S
**Dépendances** : M7 (PAÉ et preuves), M8 (évaluations), J2-14a
**Décision** : `.apmp/decisions/2026-12-11-export-du-pae.md`

## Contexte

Premier pas de l'étape 3 des besoins du 2026-12-11 : aucun export du PAÉ n'existait. Avant la
composition libre et les trames (J4), l'étudiant peut télécharger son PAÉ tel qu'il est.

## Contenu du document

- En-tête : compétence, intitulé, étudiant, niveau ouvert, date d'export.
- AC ouverts : évaluation publiée la plus récente (niveau, date, situation), validations, axes de
  progrès en cours, positionnement de l'étudiant, preuves qui le citent. Jamais un brouillon d'évaluation.
- Composantes essentielles de la compétence.
- Preuves, dans l'ordre du PAÉ : titre, situation, date, état (complète, incomplète), AC, CE cités, texte,
  lien, noms des fichiers, contextualisation (qui, quand, quoi, où) et analyse « prouver ». Les preuves
  dont la trace est supprimée sont omises.

Le contenu est assemblé une fois (`apps/pae/export.py::portfolio_document`), puis mis en forme par un
gabarit (`templates/pae/export.html`, `export.md`) : les trames de J4 réutiliseront ce document.

## API

`GET /api/v1/portfolios/<uuid>/export/?as=html|markdown` (défaut `html`) : fichier à télécharger
(`Content-Disposition: attachment`). Même visibilité que le PAÉ (étudiant, directeur, référent qui le
suit, responsable de la compétence) ; 404 sinon ; 400 pour un format inconnu.

## Sécurité

- HTML : échappement automatique des gabarits Django ; liens `rel="noopener noreferrer"` (seuls
  `http(s)` et `ftp(s)` sont acceptés à la saisie).
- Markdown : le texte saisi est rendu inerte (`&`, `<`, `>` en entités ; `` \ ` * _ [ ] | ~ `` échappés ;
  titres, puces et listes numérotées neutralisés en début de ligne).

## Front

Page d'un PAÉ : « Exporter ce PAÉ : page web (HTML) · texte (Markdown) ».

## Suite

- J4-01 : export PDF (à partir du HTML), avec les images des traces.
- Composition libre, puis trames (questions/réponses, frise, carte mentale).
