# J2-22 — Dévalider une preuve ; AC prouvés et degré de preuve

## Besoin

- « Une preuve validée doit pouvoir être dévalidée. »
- « Le compteur AC prouvés ne doit compter que les AC avec preuves validées, avec un degré de preuve : une seule preuve, validation faible ; quatre preuves, validation forte. »
- Décision : `2026-12-12-reponses-preuves-et-gantt`, avec les choix de détail de l'agent.

## Ce qui change

- **Dévalider** :
  - peut le faire toute personne qui peut valider la preuve (responsable ou enseignant d'une SAÉ de ses traces), jamais l'étudiant ;
  - le motif est obligatoire ;
  - la preuve repasse « à retravailler » : l'étudiant la reprend, puis la soumet à nouveau ;
  - l'historique garde l'étape « Dévalidée », avec son auteur, sa date et son motif.
- **AC prouvés** : un AC n'est prouvé que si au moins une preuve **validée** le vise. Cela vaut pour les cartes des PAÉ, le titre « Apprentissages critiques (N / M prouvés) » et l'export.
- **Degré de preuve** d'un AC, selon le nombre de preuves validées qui le visent :

  | Preuves validées | Degré |
  | --- | --- |
  | 0 | non prouvé |
  | 1 | preuve faible |
  | 2 ou 3 | preuve moyenne |
  | 4 ou plus | preuve forte |

  Dans le PAÉ, chaque AC affiche quatre crans, un par preuve validée, avec son degré et le nombre de preuves encore en cours.
- **Export** : pour chaque AC, son degré de preuve ; pour chaque preuve, son état.

## API

- `POST /api/v1/proofs/{uuid}/revoke/` (`comment`, obligatoire) ; `can_revoke` sur la preuve ; nouvel événement `revoked`.
- AC d'un PAÉ : `validated_proof_count` et `strength` (`none`, `weak`, `medium`, `strong`).
- `proven_outcome_count` ne compte plus que les AC avec une preuve validée.
- Migration `pae.0006_proof_event_revoked`.

## Démo

Le PAÉ « Vérifier » de Nathan compte 1 AC prouvé sur 4 (AC22.01, preuve faible) ; AC22.02 n'est pas prouvé, avec une preuve en cours.
