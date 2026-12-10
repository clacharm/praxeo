# Story M4 : Comptes étudiants, groupes et rôles (tranche MVP)

**Estimation** : M
**Dépendances** : J0-04 (utilisateur), J0-05 (permissions), M3 (référentiel)
**Reprend en partie** : stories 10 (import CSV) et 12 (rôles et affectations) du plan

## Contexte

La connexion CAS ne crée jamais de compte (J0-04). Avant ScoDoc (J1), les
étudiants arrivent par un **fichier CSV** que le directeur des études dépose.
Le fichier crée les comptes, les semestres, les groupes et les inscriptions.
Les rôles des enseignants sont attribués dans l'admin Django, avec un
périmètre choisi dans une liste (semestre, groupe) plutôt qu'un identifiant
à recopier.

## Modèle (`apps/organization`)

| Modèle | Champs | Remarques |
|---|---|---|
| `AcademicYear` | label (`2026-2027`), start, end | Créée par l'import si elle n'existe pas (1er septembre → 31 août) |
| `Semester` | uuid, department, academic_year, number (1-6), programme (FK `referentials.Programme`) | Unicité (department, academic_year, number). Le référentiel est rattaché à la promotion |
| `Group` | uuid, semester, kind (`td`, `tp`, `other`), name | Unicité (semester, name). Type déduit du nom : `TD…`, `TP…`, sinon autre |
| `Enrollment` | uuid, student, semester, track (FK `referentials.Track`, facultatif), groups (M2M), status (`active`, `archived`), source (`csv`, `scodoc`, `manual`), updated_at | Unicité (student, semester). Un étudiant désinscrit est archivé, jamais supprimé |

Le parcours est porté par l'inscription (vide en S1 et S2). Le champ
`track` du semestre prévu au plan attendra ScoDoc (un formsemestre par
parcours).

## Format du CSV

UTF-8 (BOM accepté), séparateur `;` ou `,` détecté, une ligne d'en-tête :

```
nip;nom;prenom;email;semestre;groupes;parcours
99000001;Martin;Alice;alice.martin@example.org;1;TD1,TP1A;
99000002;Durand;Bruno;bruno.durand@example.org;3;TD2,TP2B;ESE
```

- `nip` : chiffres (4 à 20). Jamais exposé par l'API ni affiché au front.
- `email` : facultatif, vérifié s'il est présent.
- `semestre` : 1 à 6.
- `groupes` : facultatif, noms séparés par `,` ou `|`.
- `parcours` : facultatif, code d'un parcours du référentiel (ESE, EGE, ARI).

L'année universitaire (`2026-2027`) n'est pas dans le fichier : elle est
choisie à l'import. Exemple factice : `docs/exemples/etudiants.csv`.

## Import

Service `apps/organization/importer.py` :
`import_students(file, department, academic_year, *, dry_run, archive_missing)`.

- **Tout ou rien** : toutes les lignes sont vérifiées. Une seule ligne
  rejetée et **rien n'est écrit** ; le rapport liste chaque ligne rejetée
  avec ses motifs (n° de ligne, sans NIP).
- **Idempotent** : l'étudiant est retrouvé par son NIP, l'inscription par
  (étudiant, semestre). Un second import identique ne crée rien et ne
  modifie rien.
- **Simulation** (`dry_run`) : mêmes vérifications et mêmes comptes, puis
  annulation.
- **Archivage** (`archive_missing`, désactivé par défaut) : les
  inscriptions actives venues d'un CSV, dans les semestres présents dans
  le fichier, dont l'étudiant est absent, passent à `archived`. Un étudiant
  qui revient est réactivé.
- Un nouveau compte reçoit l'identifiant `p<NIP>` (forme du CAS de Lyon 1) ;
  la première connexion CAS le remplace au besoin (J0-04). Un identifiant
  déjà pris par un autre compte rejette la ligne.
- Le référentiel du semestre est le programme dont le code est celui du
  département ; s'il y en a plusieurs, la version est demandée.
- Limites : 2 Mo, 5 000 lignes.

Rapport : étudiants créés et mis à jour, inscriptions créées, mises à jour,
archivées, groupes et semestres créés, lignes rejetées.

Commande : `uv run python manage.py import_students fichier.csv
--departement GEII --annee 2026-2027 [--referentiel "PN 2027"]
[--archiver-absents] [--simulation]`.

## Permissions

| Objet | Qui le voit |
|---|---|
| `Semester`, `Group` | tout rôle en vigueur dans le département ; l'étudiant, ses semestres et ses groupes |
| `Enrollment` | directeur ; référent PAÉ et enseignant de PPP selon leur périmètre (département, semestre, groupe) ; l'étudiant, ses propres inscriptions |

L'administrateur technique ne voit pas les étudiants sans rôle pédagogique.
L'API est en lecture seule ; l'écriture passe par l'import (directeur) et
l'admin Django.

## API

- `GET /api/v1/semesters/` : semestres visibles, avec leurs groupes.
- `GET /api/v1/enrollments/?semester=<uuid>&status=active` : inscriptions
  visibles (étudiant : uuid, nom, prénom, e-mail ; parcours, groupes,
  statut). **Jamais le NIP.**
- `POST /api/v1/departments/{code}/student-imports` (multipart : `file`,
  `academic_year`, `dry_run`, `archive_missing`, `programme_version`) :
  rapport d'import. Directeur du département seulement : 404 sans rôle
  dans le département, 403 avec un autre rôle. Vue dispensée de
  `ScopedViewSet` (elle ne sert aucun modèle et vérifie le rôle).

## Admin Django

- `AcademicYear`, `Semester` (groupes en ligne), `Enrollment` (filtres par
  semestre, statut, parcours ; recherche par nom et NIP).
- `RoleAssignment` : champs « semestre » et « groupe » en liste de choix,
  qui remplissent `scope_id` ; le semestre ou le groupe doit appartenir au
  département de l'affectation. Le périmètre affiché en clair dans la liste.

## Front

Page `/etudiants`, lien « Étudiants » dans l'en-tête pour qui a un rôle :
- **Import** (directeur) : fichier, année, case « archiver les absents »,
  bouton « Vérifier le fichier » (simulation, rapport), puis « Importer »
  si aucune ligne n'est rejetée.
- **Liste** : choix du semestre, tableau nom, prénom, e-mail, parcours,
  groupes.

## Tests

- Import : création, idempotence (second import sans effet), mise à jour
  d'un nom, ligne invalide (NIP, semestre, parcours, e-mail, doublon) =
  rien d'écrit, simulation sans écriture, archivage et réactivation,
  identifiant `p<NIP>` déjà pris, séparateur `,`, BOM, en-tête manquant.
- Permissions : matrice directeur, référent de groupe, référent de
  semestre, enseignant d'un autre département, étudiant, admin sans rôle
  pédagogique, anonyme ; import refusé (403/404) hors directeur.
- API : jamais de NIP dans les réponses ; filtre par semestre.
- Admin : choix d'un groupe qui remplit `scope_id` ; groupe d'un autre
  département refusé.
- Front : simulation puis import, affichage des lignes rejetées, liste par
  semestre, lien d'en-tête masqué sans rôle.

## Hors périmètre

ScoDoc (J1), rattachement CAS vérifié sur de vrais comptes (story 11),
écran d'attribution des rôles hors admin Django, changement de groupe avec
historique du périmètre, suppression de compte.
