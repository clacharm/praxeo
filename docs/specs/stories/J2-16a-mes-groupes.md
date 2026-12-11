# J2-16a — Mes groupes : l'enseignant coche les groupes qu'il suit

## Besoin

- « Les étudiants qu'on suit, c'est un groupe TD ou TP (TD1A par exemple). »
- « L'enseignant les coche lui-même. »
- La liste est filtrée par défaut sur ces étudiants.

## Ce qui change

- **Page « Mes groupes »** (`/mes-groupes`) :
  - réservée au personnel qui a un rôle ;
  - accessible par un lien à côté du nom dans l'en-tête et par un raccourci de l'accueil ;
  - un cadre par semestre de ses départements, avec les groupes de TD puis de TP ;
  - le bouton « Enregistrer mes groupes » n'est actif qu'après un changement.
- **API** `GET/PUT /api/v1/me/groups` :
  - le PUT remplace la liste ;
  - seuls les groupes des départements où l'enseignant a un rôle sont acceptés (sinon 400) ;
  - étudiants et personnel sans rôle : 403.
- **Modèle** `organization.FollowedGroup` (enseignant, groupe). Il ne donne aucun droit : il sert de filtre par défaut.
- **Onglets de l'équipe d'une situation** :
  - le filtre « Groupe » s'ouvre sur « Mes groupes (TP3A) » quand l'enseignant suit des groupes du semestre de la situation qui comptent des étudiants dans la liste ;
  - « Tous » reste un choix, gardé dans l'adresse (`groupe=tous`) ;
  - un lien « Choisir mes groupes » ou « Changer mes groupes » mène à la page.

## Suite

- Le rôle « enseignant de la situation ».
- L'écran « Preuves à examiner », filtré de la même façon.
