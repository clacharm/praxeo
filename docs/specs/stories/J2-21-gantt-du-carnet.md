# J2-21 — Gantt du carnet de suivi

## Besoin

- « Un diagramme de Gantt saisi au départ puis rempli au fil de l'eau (dates réelles validées, traces ajoutées sur les blocs du Gantt). »
- Décisions :
  - `2026-12-11-besoins-import-excel-ergonomie-gantt` ;
  - `2026-12-12-gantt-du-carnet-choix-de-l-agent`, avec les choix de détail de l'agent, à valider.

Le Gantt montre les mêmes tâches que le Kanban (J2-17) : c'est une troisième vue du carnet.

## Ce qui change

- **Carnet** : une vue « Gantt » à côté de « Tableau » et « Liste ». L'étudiant l'a dans l'onglet « Mon carnet » ; l'équipe la consulte en lecture seule sur la page du carnet de l'étudiant.
- **Lecture du Gantt** :
  - une ligne par tâche, rangées par date de début ;
  - une barre claire pour le prévu et une barre pleine pour le réel (ouverte jusqu'à aujourd'hui si la tâche est en cours) ;
  - une piste abandonnée est hachurée ;
  - l'écart à la fin prévue est affiché (« +3 j ») ;
  - un trait marque aujourd'hui ;
  - les traces rattachées sont posées sur la barre à leur date de dépôt, et mènent à la trace.
- **Échelle** : la période de la SAÉ, élargie aux dates des tâches, du lundi au dimanche. Elle remplit la largeur disponible, et défile sur un écran étroit.
- **Saisie du planning** :
  - l'étudiant glisse la barre prévue, ou l'étire par un bord, au jour près ;
  - au clavier, il passe par la fenêtre de la tâche ;
  - les tâches sans dates sont listées sous le Gantt, avec « Planifier ».
- **Dates réelles** :
  - début réel (`started_on`, nouveau) et fin réelle (`done_on`) ;
  - elles sont posées au changement de colonne : « en cours » pose le début, « fait » ou « piste abandonnée » pose la fin, et « à faire » les efface ;
  - l'étudiant les corrige dans la fenêtre de la tâche (« Commencée le », « Faite le » ou « Abandonnée le ») ;
  - une date réelle ne peut pas être dans le futur, et la fin ne peut pas précéder le début ;
  - une tâche en cours ou faite a un début réel, et une tâche faite ou abandonnée a une fin réelle.
- **Kanban et liste** : « commencée le », puis « faite le » ou « abandonnée le ».

## API et modèle

- `Task.started_on` ; contrainte `logbook_task_real_ordered` ; migration `logbook.0002_task_real_dates`, qui donne un début réel plausible aux tâches déjà commencées.
- `started_on` et `done_on` sont modifiables dans `PATCH /api/v1/tasks/{uuid}/`.
- `trace_details` comprend désormais `captured_at`.

## Démo

Le carnet de Nathan (SAÉ 3.01) a ses dates réelles :
- le plan de tests est commencé le 12 octobre et fini le 23, avec 3 jours de retard ;
- la piste LoRa est abandonnée le 9 octobre ;
- la mesure sur 24 h est en cours depuis le 1er décembre.

## Questions ouvertes

- « Dates réelles validées » : par l'étudiant (choix actuel) ou par l'enseignant ?
- Faut-il figer un planning initial, pour mesurer les glissements par rapport à lui ?
