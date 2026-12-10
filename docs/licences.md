# Politique de licences

Praxeo est distribué sous licence **MIT**. Les dépendances livrées avec
l'application (hors outils de développement) doivent avoir une licence
compatible. La CI le vérifie avec `scripts/check-licenses.sh`.

## Licences autorisées

MIT, BSD (2 et 3 clauses, 0BSD), Apache-2.0, ISC, PSF, MPL-2.0, CC0-1.0,
BlueOak-1.0.0.

## Exceptions documentées

La LGPL est tolérée pour une bibliothèque utilisée **sans modification et en
liaison dynamique**. Chaque exception est listée ici et dans le script.

| Dépendance | Licence | Usage | Justification |
|---|---|---|---|
| `psycopg`, `psycopg-binary` | LGPL-3.0 | Pilote PostgreSQL | Importé comme bibliothèque, non modifié |
| `libheif` (via `pillow-heif`, story J0-06) | LGPL-3.0 | Lecture des photos HEIC | Bibliothèque partagée, non modifiée |

## Ajouter une dépendance

1. Vérifier sa licence et celle de ses dépendances.
2. Si elle n'est pas dans la liste autorisée, ouvrir une discussion avant de
   l'ajouter. Une exception doit être justifiée ici.
