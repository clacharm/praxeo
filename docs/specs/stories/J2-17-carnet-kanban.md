# J2-17 — Carnet de suivi d'une SAÉ, en Kanban

## Besoin

- « La vue SAÉ des étudiants devrait pouvoir se faire en mode Kanban. »
- Colonnes choisies par l'utilisateur : **à faire, en cours, fait**, et **piste abandonnée**.
- Décision : `2026-12-11-besoin-vue-kanban-de-la-sae-cote-etudiant`.

Les cartes sont les **tâches** que l'étudiant se donne dans la SAÉ, et non ses traces. Le même modèle servira au Gantt du carnet de suivi, grâce aux dates prévues et à la date de fin réelle.

## Modèle

`logbook.Task` : situation, étudiant, titre, notes, statut (`todo`, `doing`, `done`, `abandoned`), ordre dans la colonne, début et fin prévus, date de fin réelle, traces rattachées.

- La date de fin réelle est posée quand la tâche passe à « fait », et retirée si elle en sort.
- La fin prévue ne peut pas précéder le début prévu (validation et contrainte en base).
- Seules les traces de l'étudiant dans cette situation peuvent être rattachées.
- Une tâche ne change pas de situation.

## Droits

- **Écriture** : l'étudiant, pour ses tâches, dans une situation où il peut déposer.
- **Lecture** :
  - l'étudiant ;
  - le directeur du département ;
  - l'équipe de la situation (architecte et enseignants) ;
  - le référent PAÉ qui suit l'étudiant.

## API

`/api/v1/tasks/` : GET, POST, PATCH, DELETE, sans pagination. Filtres `situation` et `student`.

## Écrans

- **Étudiant** : onglet « Mon carnet » de la situation.
  - Quatre colonnes, avec une bascule Tableau / Liste.
  - Ajout rapide dans « À faire ».
  - Déplacement par glisser-déposer, ou au clavier avec des boutons (« En cours → », « Abandonner », « Reprendre »…).
  - Une fenêtre pour modifier la tâche : titre, notes, dates, traces ; suppression confirmée.
- **Équipe** : page `situations/{uuid}/carnets/{étudiant}`, en lecture seule. On y accède par le lien « Carnet » du Suivi et de la fiche étudiant.

## Démo

Nathan Lambert, SAÉ 3.01 : 7 tâches, dont une piste abandonnée (liaison LoRa).
