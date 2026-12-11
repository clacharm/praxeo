# J2-19 — Une preuve faite de plusieurs traces, de plusieurs SAÉ

## Besoin

- « L'étudiant transforme une trace, ou un regroupement de traces, en une preuve. »
- « Ses preuves sont fabriquées à partir de traces qui peuvent venir de plusieurs SAÉ. »
- Décisions : `2026-12-11-preuve-soumise-validee-par-un-enseignant`, `2026-12-11-preuve-multi-sae-vue-par-tous-les-responsables`, `2026-12-11-preuve-validee-par-un-enseignant-d-une-sae-de-ses-traces`.

## Ce qui change

- **Une preuve a un titre et une ou plusieurs traces**, dans un ordre choisi par l'étudiant. Les traces ne sont pas copiées. Une même trace peut servir dans plusieurs preuves.
- **Composer une preuve dans le PAÉ** :
  - l'étudiant coche des traces sous les AC du PAÉ vivant (J2-18) ;
  - une barre en bas de l'écran compte les traces choisies et mène au formulaire « Nouvelle preuve » ;
  - dans ce formulaire, il ajoute des traces de sa bibliothèque (même sans AC), les ordonne, et donne un titre. Par défaut, le titre est celui de la première trace ;
  - les AC et CE des traces qui relèvent du PAÉ sont repris ; il les ajuste ensuite sur la page de la preuve.
- **La page d'une preuve** montre :
  - les SAÉ dont elle est issue, déduites de ses traces ;
  - chaque trace avec sa contextualisation, repliée quand elle est faite ;
  - un éditeur du titre et des traces : ajouter, retirer (il en reste toujours une), monter, descendre.
- **Complète** : toutes ses traces sont contextualisées, au moins un AC, et les trois réponses « prouver ».
- **Listes** : titre de la preuve, nombre de traces et SAÉ d'origine (PAÉ, dépôts de l'équipe, évaluation).
- **Export** HTML, Markdown et PDF : chaque preuve liste ses traces, avec leurs fichiers, images et contextualisation.
- **Démo** : la preuve « Vérifier » de Nathan réunit le plan de tests (SAÉ 3.01) et la mise en service (SAÉ 3.02).

## Droits

- Seul l'étudiant compose et modifie ses preuves, avec ses propres traces, non supprimées.
- Une preuve est visible de qui voit le PAÉ, et de l'équipe (responsable et enseignants) de **chacune** des SAÉ dont viennent ses traces.
- Une trace supprimée disparaît de la preuve ; une preuve dont toutes les traces sont supprimées n'est plus montrée.

## Modèle et migration

- `Proof.title`, et `Proof.traces` par la table `ProofTrace (proof, trace, order)`, unique par preuve et trace ; la trace est protégée.
- Migration `pae.0004_proof_traces`, réversible : chaque preuve existante garde sa trace en première position et prend son titre.

## API

- `POST /api/v1/proofs/` : `portfolio`, `traces` (uuid, au moins une, sans doublon), `title` facultatif, `outcomes`, `components`, `analysis`.
- `PATCH /api/v1/proofs/{uuid}/` : en plus, `title` et `traces` (la liste remplace l'ancienne, dans son ordre).
- Lecture : `title`, `traces` (traces complètes), `situations` (uuid, titre, type), `student`. Le champ `trace` disparaît.
- Filtres `trace` et `situation` : une des traces de la preuve.

## Suite

J2-20 : le circuit brouillon → soumise → validée ou à retravailler, avec son historique, la validation par un enseignant d'une SAÉ des traces, et l'écran « Preuves à examiner ».
