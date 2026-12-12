# J2-23 — Planning initial figé dans le carnet

## Besoin

- « Faut-il figer un planning initial, pour mesurer les glissements ? » — « Oui, bien sûr ! »
- Décision : `2026-12-12-reponses-preuves-et-gantt`.

## Ce qui change

- **Figer** :
  - dans la vue Gantt, l'étudiant fige son planning initial quand il le juge prêt, une fois par SAÉ, après confirmation ;
  - le prévu de chaque tâche est recopié dans son planning initial, qui ne bouge plus ensuite ;
  - il faut au moins une tâche planifiée ; une seconde tentative est refusée (« déjà figé, depuis le … »).
- **Replanifier** reste possible : le prévu change, pas le planning initial.
- **Tâches ajoutées ensuite** : elles n'ont pas de planning initial (« ajoutée après le planning initial ») ; on voit ce qui est venu en cours de route.
- **Gantt** :
  - un trait sombre au-dessus de chaque tâche montre le planning initial ;
  - la légende et un rappel (« Planning initial figé le … ») apparaissent ;
  - l'écart « +N j » se mesure par rapport à la fin du planning initial quand elle existe, sinon par rapport à la fin prévue ;
  - l'équipe voit la même chose, en lecture seule.

## API et modèle

- `Task.baseline_start`, `baseline_end`, `baseline_frozen_at` (lecture seule) ; migration `logbook.0003_task_baseline`.
- `POST /api/v1/tasks/freeze/` (`situation`) : l'étudiant, dans une situation où il peut déposer. Renvoie ses tâches de la situation.

## Démo

Nathan a figé son planning de la SAÉ 3.01 le 22 septembre :
- le plan de tests, prévu d'abord du 13 au 16 octobre, puis replanifié, finit avec 7 jours de retard sur le planning initial ;
- la mesure sur 24 h a glissé d'une semaine ;
- la mesure d'autonomie est ajoutée après coup.
