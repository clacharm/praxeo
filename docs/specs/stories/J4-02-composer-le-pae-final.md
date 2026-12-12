# J4-02 — Composer le PAÉ final : blocs, trames guidée et libre

## Besoin

- Spécification, section G : le contenu est séparé de la mise en forme ; document guidé (modèle par défaut) et document libre par blocs (MUST) ; changer de modèle sans rien perdre (G5).
- Décision `2026-12-12-pae-final-blocs-et-trames`.

## Ce qui change

- **Blocs** : chaque partie (une compétence) est une suite de blocs :
  - titre, texte, citation ;
  - image envoyée par l'étudiant ;
  - trace de sa bibliothèque ;
  - preuve **validée** de la compétence (les autres apparaissent dans le sélecteur avec leur état, sans pouvoir être choisies) ;
  - réponse à l'un des **5 critères** du PN : résultat, démarche, justification, retour critique, capacité d'adaptation.
- **Trame guidée** : pour chaque compétence, les AC du niveau ouvert avec leur dernier état publié, les preuves, puis la synthèse : une zone par critère, avec sa question. Les autres blocs viennent en « compléments ».
- **Trame libre** : les mêmes blocs, que l'étudiant ordonne (Monter, Descendre), modifie et retire. Il peut y ajouter n'importe quel type de bloc, y compris une réponse à un critère pas encore traité.
- **Choix de la trame** : la demande la fixe : guidée imposée (par défaut), libre imposée, ou au choix de l'étudiant. Dans ce dernier cas, l'étudiant passe de l'une à l'autre sans rien perdre.
- **Lecture** : l'équipe (directeur, référent) lit le document dans sa trame. Elle voit aussi les images et les fichiers des traces et des preuves insérées : une nouvelle règle de lecture des fichiers couvre les PAÉ finaux.
- **Remise** : l'instantané garde la trame et les blocs, preuves et traces développées.
- Le texte libre de J4-01 devient un bloc texte (migration `finals.0002`).

## API

- `POST finals/{uuid}/` suivi de l'action :
  - `add-block/` : titre, texte, citation, preuve ou trace ;
  - `set-criterion/` : réponse à un critère, retirée si elle est vide ;
  - `add-image/` (multipart) ;
  - `update-block/`, `remove-block/`, `move-block/` ;
  - `set-template/`.
- Chaque action renvoie le PAÉ final.
- `FinalRequest.templates` (`guided`, `free`, `choice`), `FinalPortfolio.template`.
- Pour chaque partie : `outcomes`, `blocks`, `available_proofs` (seulement pour l'étudiant, document ouvert).
