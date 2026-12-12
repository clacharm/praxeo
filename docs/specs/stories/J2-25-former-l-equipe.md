# J2-25 — Former l'équipe projet

## Besoin

- Demande de l'utilisateur du 2026-12-12 : une SAÉ se fait souvent en groupe, et les étudiants doivent faire apparaître les autres membres de leur groupe, surtout dans le Kanban.
- « La SAÉ est en groupe, mais le PAÉ est individuel. »
- Décisions : `2026-12-12-equipe-projet-reponses`, `2026-12-12-equipes-projet-decoupage-valide`. Le tableau d'équipe partagé vient ensuite (J2-26).

## Ce qui change

- **L'étudiant forme son équipe** (onglet « Mon équipe » de la SAÉ) :
  - il lui donne un nom et coche des camarades du public de la SAÉ, sans invitation à accepter ; il en fait partie d'office ;
  - chaque membre peut ensuite ajouter un camarade sans équipe, renommer l'équipe ou la quitter ;
  - une équipe dont le dernier membre part disparaît.
- **Une seule équipe par étudiant et par SAÉ**, avec des membres pris dans le public de la SAÉ. Le nom d'une équipe est unique dans sa SAÉ.
- **Sous le titre de la SAÉ**, l'étudiant lit « Équipe « … » avec … ».
- **Ce que voient les autres** : les camarades voient les équipes et les étudiants sans équipe, sans pouvoir les modifier.
- **Le responsable et les enseignants de la SAÉ** (onglet « Équipes ») :
  - ils voient toutes les équipes et les étudiants sans équipe ;
  - ils créent une équipe, ajoutent ou retirent un étudiant, renomment ou suppriment une équipe.
- **Ce qui reste individuel** : le PAÉ, les traces, les preuves, les évaluations et le film de la progression.
- **Situations personnelles** : elles n'ont pas d'équipe.

## API et modèle

- App `apps/teams` :
  - `Team` (situation, nom) ;
  - `TeamMember` (équipe, situation recopiée, étudiant, ajouté par) avec la contrainte `teams_one_team_per_situation`.
- Lecture : les équipes d'une situation se voient de qui voit la situation.
- `/api/v1/teams/` :
  - `GET ?situation=` : les équipes d'une situation ;
  - `POST` `{situation, name, new_members}` : créer une équipe ;
  - `PATCH` `{name}` : renommer ;
  - `DELETE` : supprimer, réservé au responsable et aux enseignants de la SAÉ ;
  - `POST {uuid}/add-members/` `{students}` : ajouter des membres ;
  - `POST {uuid}/remove-member/` `{student}` : un étudiant ne retire que lui-même ; 204 quand l'équipe disparaît ;
  - `GET overview/?situation=` : les équipes, les étudiants sans équipe, et `can_manage`, `can_create`, `my_team`.
