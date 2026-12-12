# J2-26 — Tableau d'équipe partagé

## Besoin

- Deuxième story des équipes projet, validée par l'utilisateur : « surtout dans le Kanban », les étudiants doivent faire apparaître les autres membres de leur groupe.
- « La SAÉ est en groupe, mais le PAÉ est individuel. »
- Décisions : `2026-12-12-equipe-projet-reponses`, `2026-12-12-equipes-projet-decoupage-valide`.

## Ce qui change

- **Un tableau commun** : pour les membres d'une équipe, le carnet de la SAÉ (Kanban, liste, Gantt) devient celui de l'équipe. Chaque membre ajoute, modifie, déplace et supprime les cartes. Un étudiant sans équipe garde son carnet personnel.
- **Qui s'en charge** :
  - chaque carte porte les pastilles d'initiales des membres qui s'en chargent (sur le tableau et dans le Gantt) ;
  - on les choisit dans l'éditeur de la tâche ;
  - une nouvelle carte est confiée à son auteur ;
  - seuls les membres de l'équipe peuvent s'en charger.
- **Rejoindre une équipe** : les cartes personnelles de l'étudiant passent dans le tableau commun, en bas de leur colonne, à son nom.
- **Quitter une équipe** : les cartes restent à l'équipe et l'étudiant ne s'en charge plus. Son carnet personnel repart vide. Il garde la lecture des cartes dont il est l'auteur, sans pouvoir les modifier.
- **Équipe dissoute** (dernier membre parti, ou suppression par l'équipe de la SAÉ) : chaque carte revient à son auteur, dans son équipe actuelle s'il en a une, sinon dans son carnet.
- **Traces individuelles** :
  - chacun ne rattache que ses propres traces ;
  - les traces des coéquipiers déjà rattachées restent, affichées avec leur auteur.
- **Planning initial** : il se fige une fois pour toute l'équipe (« Le planning initial de l'équipe est déjà figé »).
- **Équipe de la SAÉ** : depuis le carnet d'un étudiant, elle lit le tableau de son équipe. Le référent PAÉ qui suit un membre le lit aussi.

## API et modèle

- `Task.team` (équipe, `SET_NULL`) et `Task.assignees`.
- Migration `logbook.0004_task_team` :
  - chaque tâche existante a pour responsable son auteur ;
  - les tâches des membres d'une équipe passent au tableau commun.
- `GET tasks/?situation=[&student=]` renvoie le tableau de l'étudiant : celui de son équipe, sinon son carnet.
- Champs de la tâche :
  - `team` `{uuid, name}` ;
  - `assignees` (uuid), `assignee_details` ;
  - `trace_details[].owner`.
- Module `apps/logbook/boards.py` : `board_q`, `same_board`, `join`, `leave`, `release`. Les équipes l'appellent à l'ajout et au retrait d'un membre, et quand elles disparaissent (`teams.services.dissolve`).
