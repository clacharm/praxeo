# J2-20 — Circuit de la preuve : soumise, validée ou à retravailler

## Besoin

- « L'étudiant soumet sa preuve, puis un enseignant la valide ou l'invalide. Une preuve invalidée doit être retravaillée, puis soumise à nouveau. Historique complet et conservé. »
- « Tous les responsables voient toutes les preuves. La liste est filtrée par défaut sur les étudiants que l'on suit. »
- Décisions :
  - `2026-12-11-preuve-soumise-validee-par-un-enseignant` ;
  - `2026-12-11-preuve-multi-sae-vue-par-tous-les-responsables` ;
  - `2026-12-11-preuve-validee-par-un-enseignant-d-une-sae-de-ses-traces` ;
  - `2026-12-11-circuit-de-la-preuve-choix-de-detail`.

## Ce qui change

- **États** : brouillon → soumise → validée, ou à retravailler → soumise à nouveau.
- **L'étudiant** :
  - soumet une preuve complète (traces contextualisées, au moins un AC, trois réponses) ;
  - pendant l'examen, la preuve est figée, mais il peut retirer sa soumission ;
  - une preuve à retravailler redevient modifiable, et le motif du renvoi est affiché.
- **L'enseignant** : un responsable ou un enseignant d'une SAÉ dont viennent les traces. Il :
  - valide la preuve, avec un commentaire facultatif ;
  - ou la renvoie, avec un motif obligatoire.

  Le formulaire est en bas de la page de la preuve : il décide après l'avoir lue.
- **Historique** :
  - chaque soumission, retrait et décision est daté, avec son auteur et son commentaire ;
  - chaque soumission fige un instantané (« Voir la version soumise ») ;
  - une preuve soumise une fois ne peut plus être retirée du PAÉ.
- **« Preuves à examiner »** (lien « Preuves » pour les personnels, avec le nombre de preuves qu'on peut valider) :
  - par défaut, les preuves soumises des étudiants des groupes cochés dans « Mes groupes » ;
  - un filtre d'état, et deux cases : « Seulement les étudiants de mes groupes », « Seulement celles que je peux valider » ;
  - un rappel vers « Mes groupes » si l'on n'en suit aucun.
- **Listes de preuves** : une pastille d'état ; « complète / incomplète » seulement tant que l'étudiant y travaille.
- **PAÉ** : nouveau compteur `validated_count`.

## Droits

- Une preuve soumise, validée ou à retravailler est visible de tout personnel ayant un rôle actif dans un département où l'étudiant est inscrit.
- Un brouillon reste visible seulement de ceux qui suivaient déjà l'étudiant (PAÉ, équipe d'une SAÉ de ses traces).
- Seul l'étudiant soumet et retire ; il ne valide jamais sa propre preuve.

## API

- `POST /api/v1/proofs/{uuid}/submit/`, `…/withdraw/`, `…/review/` (`decision` : `validated` ou `rework`, `comment`).
- `GET /api/v1/proofs/{uuid}/history/` : les étapes, avec l'instantané de chaque soumission.
- Preuve : `state`, `state_changed_at`, `events`, `can_submit`, `can_withdraw`, `can_review`, `can_delete`.
- Filtres de la liste :
  - `state` ;
  - `followed=true` (mes groupes) ;
  - `reviewable=true` (celles que je peux valider).

  Avec un de ces filtres, la liste est triée de la plus récemment changée à la plus ancienne.
- Modèle `ProofEvent`, migration `pae.0005_proof_workflow`.

## Démo

- Nathan a trois preuves dans le circuit :
  - « Vérifier la station » est validée par Inès Bertrand (`demo.tp301`) ;
  - le comparatif des microcontrôleurs est soumis, à examiner ;
  - la mise en service est à retravailler (Karim Haddad, `demo.sae302`).
- Franck a une preuve soumise.
- `demo.tp301` suit le groupe TP3A, et `demo.sae301` le groupe TD3.

## Questions ouvertes

- Une preuve validée peut-elle être rouverte ?
- Seules les preuves validées doivent-elles compter dans « AC prouvés » ?
