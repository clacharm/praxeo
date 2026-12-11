# J2-16b — Enseignants d'une SAÉ, liens vers les SAÉ et PAÉ des étudiants

## Besoin

- L'architecte d'une SAÉ ajoute lui-même les enseignants qui la font vivre.
- Ces enseignants évaluent et suivent, sans pouvoir modifier la SAÉ.
- « Il faut aussi que le prof ait un lien vers les SAÉ et PAÉ de ses étudiants, pour voir les avancées et pour évaluer. »

## Droits

- **Nouveau rôle** `situation_teacher`, « Enseignant de la situation », de périmètre situation.
- **Équipe d'une situation** (`SITUATION_STAFF`) : son architecte (`situation_lead`) et ses enseignants (`situation_teacher`). L'équipe :
  - liste les étudiants, voit les dépôts et le suivi ;
  - évalue (`can_assess`) ;
  - voit les traces de la situation et les évaluations publiées ;
  - **voit les PAÉ, les inscriptions et les positionnements des étudiants du public** de ses situations (`taught_students`).
- **Nouveauté** : ces lectures n'étaient pas ouvertes au responsable de SAÉ jusqu'ici. Elles sont limitées au public de ses SAÉ, dans son département.
- Seul l'architecte (qui peut modifier la situation) compose l'équipe. Un enseignant ne modifie ni la situation, ni l'équipe.

## API

- `GET /api/v1/situations/{uuid}/teachers/` renvoie `teachers`, et `candidates` (les collègues qui ont un rôle dans le département) pour l'architecte seulement.
- `PUT` sur la même adresse remplace la liste. Un collègue sans rôle dans le département est refusé (400). Une situation personnelle n'a pas d'équipe (403).
- `GET /api/v1/situations/?audience_of=<étudiant>` liste les situations suivies par un étudiant.

## Écrans

- **Présentation** : « Équipe enseignante » pour le personnel.
- **Configuration** : ajouter ou retirer un collègue.
- **Suivi** : sur chaque ligne, « Évaluer » et « Fiche et PAÉ ». **Évaluation** : « Fiche et PAÉ ».
- **Fiche étudiant** : section « SAÉ et situations suivies ». Chaque situation mène à son suivi dans la SAÉ, filtré sur l'étudiant, et à son évaluation.

## Démo

`demo.tp301`, Inès Bertrand : enseignante de TP de la SAÉ 3.01.
