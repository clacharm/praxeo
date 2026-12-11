# Story J1-08b : Référentiel saisi dans le site par l'administrateur

**Estimation** : M
**Dépendances** : M3 (consultation du référentiel), M5 (situations)
**Décisions** : `.apmp/decisions/2026-12-11-referentiel-modifie-par-administrateur.md`,
`.apmp/decisions/2026-12-11-referentiel-saisi-dans-le-site.md`

## Contexte

Le référentiel (compétences, niveaux, AC, CE) est en base depuis M3, chargé d'un fichier.
L'utilisateur veut le compléter dans le site, et en faire des objets reliables aux traces, aux PAÉ
et aux SAÉ, y compris les **situations professionnelles**. Seul un administrateur le modifie, dans
le site (pas dans l'admin Django). Ce qui est ajouté localement reste distinct du référentiel national.

## Modèle

| Changement | Détail |
|---|---|
| `Source.LOCAL` | nouvelle provenance « ajout local » |
| `Track.source`, `Competence.source` | provenance, comme les AC, CE et niveaux |
| `ProfessionalSituation` | uuid, competence, code, text, order, source ; unicité (compétence, code) |
| `Situation.professional_situations` | M2M vers `ProfessionalSituation` |

## Règles

- **Administrateur** : super-utilisateur, ou rôle `admin` en vigueur dans le département dont le code
  est celui du référentiel (GEII → référentiel GEII).
- **Ajout** : toujours « ajout local ». Le parent (référentiel, compétence, niveau) est fixé à la création.
  Un AC ou une situation professionnelle ajouté se place après les autres.
- **Correction** : textes de tout élément. Les repères d'un élément national (code, numéro, parcours) ne
  changent pas, car l'import le retrouve par eux. La correction d'un texte national sera remplacée par le
  prochain import national (la page le dit).
- **Suppression** : un ajout local seulement, et seulement s'il n'est relié à rien hors du référentiel, lui
  ou ce qu'il contient (SAÉ, preuves, évaluations, positionnements, PAÉ, inscriptions). Sinon 409 avec la
  liste des liens.
- **Import national** (fichier YAML, Orébut demain) : ne modifie jamais un ajout local. Un élément du fichier
  qui retombe sur un ajout local (même code, même numéro) arrête l'import, sans rien modifier. Le fichier
  peut décrire des `professional_situations` par compétence.

## API

- `GET /api/v1/programmes/<uuid>/` : ajoute `can_edit`, la provenance des parcours et compétences,
  l'`id` des CE et les `professional_situations` de chaque compétence.
- `POST`, `PATCH`, `DELETE` sur `/api/v1/referential/{tracks,competences,levels,outcomes,components,professional-situations}/`.
- `situations` : champ `professional_situations` (situations professionnelles du référentiel du semestre).

## Front

- Page Référentiel : badge « ajout local » ; section « Situations professionnelles » de chaque compétence.
- Pour l'administrateur : section « Administration du référentiel » (avertissement, parcours, nouvelle
  compétence) ; « Modifier », « Supprimer » (confirmation dans la page) et « Ajouter … » sur chaque élément.
- Formulaire de SAÉ : choix des situations professionnelles.

## Hors de cette story

- Relier une trace aux AC, CE et situations professionnelles dès le dépôt (étape suivante).
- Niveaux différents selon le parcours pour une compétence commune (à voir avec l'export Orébut).
