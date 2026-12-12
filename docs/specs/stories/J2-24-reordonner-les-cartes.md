# J2-24 — Réordonner les cartes du Kanban

## Besoin

- Demande de l'utilisateur du 2026-12-12 : réordonner les cartes, y compris en les déplaçant d'une colonne à l'autre. Avant, une carte déplacée allait toujours en bas de sa colonne.
- Décisions : `2026-12-12-kanban-equipe-projet-puis-pae-final`, `2026-12-12-equipe-projet-reponses`.

## Ce qui change

- **Glisser-déposer au bon endroit** :
  - la carte se pose au-dessus ou en dessous de la carte survolée, selon la moitié survolée ;
  - une ligne d'insertion montre où elle va ;
  - lâchée dans le vide d'une colonne, elle va en bas.
- **Au clavier** : « ↑ Monter » et « ↓ Descendre » sur chaque carte (absents en haut et en bas de la colonne). Les boutons de colonne (« En cours → », « Abandonner »…) posent la carte en bas de la colonne d'arrivée.
- **Une carte reposée à sa place** n'envoie rien.
- **Changer de colonne** suit les règles habituelles des dates réelles. Si une règle refuse le déplacement, rien ne bouge.

## API

- `POST /api/v1/tasks/{uuid}/move/` `{status, position}` :
  - pose la carte au rang `position` (borné) de la colonne `status` ;
  - renumérote cette colonne et la renvoie dans l'ordre ;
  - est réservé à l'étudiant propriétaire de la tâche (l'équipe de la situation lit le carnet, sans le modifier).
- Service `apps/logbook/services.place`, repris tel quel par le futur tableau d'équipe.
