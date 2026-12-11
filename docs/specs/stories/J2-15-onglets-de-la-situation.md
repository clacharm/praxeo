# J2-15 — Onglets de la situation, filtre des étudiants, trois vues

## Besoin

- Organiser la page d'une situation en onglets : présentation, configuration, inscription des étudiants, évaluation, derniers dépôts (preuves, et traces si on coche une case) et suivi de remplissage.
- Permettre à un enseignant de limiter sa vue à certains étudiants par un filtre.
- Distinguer trois vues : celle de l'architecte qui gère la situation, celle des enseignants qui la font vivre, et celle de l'étudiant, qui va directement à son PAÉ.

## Vues

| Onglet | Architecte (peut modifier) | Enseignant (voit la liste) | Étudiant |
|---|---|---|---|
| Présentation | oui | oui | oui |
| Étudiants (inscription, public) | oui | — | — |
| Évaluation | oui | oui | « Mon évaluation » |
| Derniers dépôts | oui | oui | — |
| Suivi | oui | oui | — |
| Mes traces | — | — | oui, avec un lien vers le PAÉ |
| Configuration | oui | — | si c'est sa situation personnelle |

- L'onglet et le filtre (groupe, nom) sont dans l'adresse : `?onglet=suivi&groupe=TP3A&nom=…`.
- Le filtre vaut pour tous les onglets de l'équipe.
- Les onglets suivent le motif ARIA : flèches, Début, Fin.

## Serveur

- `GET assessments/roster/?situation=` suit désormais le **public** de la SAÉ (groupes ou étudiants choisis). Avant, la liste prenait tout le semestre.
- Chaque ligne donne :
  - `groups` ;
  - `trace_count`, `contextualized_count`, `proof_count` ;
  - `positioned_count`, les AC sur lesquels l'étudiant s'est positionné dans la situation ;
  - `last_deposit`.
- Le calcul du public d'une situation est dans `apps/situations/audience.py`.

## Hors de cette story

- Un rôle « enseignant de la situation », qui évalue et suit sans modifier : aujourd'hui, la vue enseignant sert au directeur et aux responsables de compétence.
- Le PAÉ vivant qui liste les traces sous chaque AC.
