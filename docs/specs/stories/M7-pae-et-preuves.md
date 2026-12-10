# M7 — PAÉ et preuves (tranche MVP)

Stories couvertes : D1, D2, D3 et D4 de la spécification (`01-specification.md`), en version MVP.
Modèles : plan technique § 3.7 (`Portfolio`, `Proof`).

## Ce qui est livré

- **Un PAÉ par compétence ouverte** (`Portfolio`, unique par étudiant et compétence).
  - Une compétence est ouverte quand elle a un niveau inférieur ou égal au niveau de l'année en cours. Ce niveau vaut `ceil(semestre / 2)`, d'après l'inscription active la plus récente.
  - Seules les compétences du référentiel du semestre comptent : les compétences communes, plus celles du parcours de l'étudiant.
  - Les PAÉ sont créés à la première consultation de la liste, par l'étudiant ou par un membre de l'équipe qui le suit. Ils ne sont jamais supprimés.
- **Preuve = usage d'une trace dans un PAÉ** (`Proof`) :
  - elle référence la trace sans la copier (PROTECT) ;
  - elle porte un ou plusieurs AC de la compétence, de niveau inférieur ou égal au niveau ouvert, et éventuellement des CE cités ;
  - elle porte l'analyse « prouver » en trois champs simples, sans moteur de guides :
    - `why` : pourquoi ce que j'ai fait est de qualité (critère, mesure, CE respectée) ;
    - `how` : comment je m'y suis pris (choix, options écartées) ;
    - `mine` : ce qui montre que c'est moi qui sais le faire.
  - Une même trace peut donner plusieurs preuves, dans le même PAÉ ou dans plusieurs, chacune avec sa propre analyse.
  - **Statut calculé** :
    - `complete` si la trace est contextualisée, que les trois réponses sont rédigées et qu'au moins un AC est rattaché ;
    - sinon `incomplete`.

    Le statut `to_revise`, posé par un encadrant, viendra avec les commentaires (D7).
- **Bibliothèque** :
  - chaque trace indique, à son propriétaire, les PAÉ où elle sert de preuve ;
  - le filtre `used=true|false` sépare les traces déjà utilisées des autres.
- **Une trace qui sert de preuve ne peut pas être supprimée** (400). L'étudiant retire d'abord la preuve. Voir la décision APMP `2026-12-10-trace-utilisee-comme-preuve`.

## Droits

| Qui | Voit les PAÉ et preuves | Écrit |
|---|---|---|
| Étudiant | les siens | ses preuves : ajout, modification, retrait. Seulement avec ses propres traces non supprimées, dans ses PAÉ |
| Directeur | ceux des étudiants inscrits dans son département | — |
| `pae_referent` | ceux des étudiants qu'il suit (département, semestre ou groupe) | — |
| `competence_lead` | les PAÉ de **sa** compétence, pour les étudiants de son département | — |
| `situation_lead` | les preuves dont la trace vient de **sa** situation (pas le PAÉ entier) | — |

Les fichiers d'une trace sont lisibles par qui voit une preuve qui l'utilise (`proof_file_referent`).

## API

- `GET /api/v1/portfolios/?student=<uuid>` : liste, avec les compteurs (preuves, preuves complètes, AC ouverts, AC prouvés). La liste crée les PAÉ manquants de l'étudiant.
- `GET /api/v1/portfolios/<uuid>/` : PAÉ avec les AC ouverts (et le nombre de preuves par AC) et les CE de la compétence.
- `GET|POST /api/v1/proofs/` (filtres `portfolio`, `trace`, `situation`), puis `GET|PATCH|DELETE /api/v1/proofs/<uuid>/`. `PATCH` modifie les AC, les CE, l'analyse et l'ordre. La trace et le PAÉ d'une preuve ne changent pas.

## Front

- **« Mon PAÉ »** (`/pae`) : une carte par compétence ouverte, avec le niveau, les preuves (complètes / total) et les AC prouvés.
- **Page d'un PAÉ** (`/pae/:uuid`) :
  - les AC ouverts, chacun avec son nombre de preuves ;
  - les preuves (trace, AC, statut) ;
  - pour l'étudiant, « Ajouter une preuve » : choix d'une trace de sa bibliothèque, qui indique où chaque trace sert déjà.
- **Page d'une preuve** (`/preuves/:uuid`) :
  - la trace et sa contextualisation ;
  - les AC et les CE à cocher ;
  - l'analyse « prouver » ;
  - le retrait en deux temps.
- **Page d'une trace** : « Utilisée dans » et « Utiliser comme preuve » (choix du PAÉ).
- **Fiche étudiant** : section « PAÉ » qui renvoie aux pages des PAÉ, en lecture seule.

## Hors tranche

- Positionnement de l'étudiant (D5) et évaluation des AC (D6) : M8.
- Commentaires et demande de reprise (D7).
- Guides de réflexion paramétrables (R1).
- PAÉ final (E1 et suivantes).
