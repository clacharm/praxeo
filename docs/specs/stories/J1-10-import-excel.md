# Story J1-10 : Import des étudiants par fichier Excel, avec modèle

**Estimation** : S
**Dépendances** : M3 (import CSV), J1-09 (ScoDoc)
**Décision** : `.apmp/decisions/2026-12-11-besoins-import-excel-ergonomie-gantt.md`

## Comportement

- Page « Étudiants », carte d'import : le directeur des études dépose un **classeur Excel (.xlsx)**
  ou un CSV. Même parcours qu'avant : vérification (simulation), lignes rejetées avec leur numéro,
  puis import, tout ou rien et idempotent.
- Lien « Télécharger le modèle Excel » :
  - feuille « Étudiants » : en-tête, deux lignes d'exemple factices (valides telles quelles) ;
  - feuille « Aide » : contenu de chaque colonne et liste des parcours du référentiel du département.
- La commande `import_students` accepte aussi un .xlsx.

## Lecture d'un classeur

- Reconnu à son contenu (archive ZIP), pas à son extension. Première feuille seulement.
- Les cellules vides à droite sont ignorées ; une ligne qui déborde de l'en-tête est rejetée.
- Un NIP saisi comme nombre est lu sans décimale ; une date est lue en `jj/mm/aaaa`.
- Limites : 2 Mo, 5000 lignes, 30 colonnes. Classeur illisible : message clair, rien n'est écrit.
- Sécurité : le XML est lu avec `defusedxml` (ni entités externes ni expansion) ; un test le vérifie.

## API

- `POST /api/v1/departments/<code>/student-imports` : inchangé, accepte un .xlsx.
- `GET /api/v1/departments/<code>/student-imports/template` : le modèle. Directeur des études
  seulement (404 hors du département, 403 sans le rôle).

## Dépendances

`openpyxl` (MIT), `et-xmlfile` (MIT), `defusedxml` (PSF).
