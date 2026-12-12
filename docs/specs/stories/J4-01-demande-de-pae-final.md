# J4-01 — Demande de PAÉ final, remise et déblocage

## Besoin

Décision `2026-12-12-pae-final-document-global-et-deblocage` :
- un **document global** par étudiant, une partie par compétence ;
- on peut ne demander qu'**une partie des compétences** (1/4, 2/4, 3/4 en BUT2 et BUT3) ;
- un étudiant en retard doit pouvoir être **débloqué** pour finaliser son PAÉ.

## Ce qui change

- **Demande** :
  - le directeur des études choisit un semestre, les compétences demandées, l'échéance (23 h 59), un titre et des consignes (page « PAÉ finaux ») ;
  - les compétences restent modifiables tant qu'aucun étudiant n'a commencé ; la demande ne se supprime plus ensuite.
- **Document de l'étudiant** (page « PAÉ final ») :
  - il est créé à la première consultation, avec une partie par compétence demandée **et ouverte pour l'étudiant**. Une compétence de parcours ne concerne que les étudiants de ce parcours : demander les trois « compétence 4 » donne à chacun celle de son parcours ;
  - l'étudiant rédige chaque partie (texte pour l'instant ; les blocs, preuves et trames viennent en J4-02).
- **Remise** :
  - elle se fait en deux temps (confirmation) ;
  - elle fige le document et garde un instantané dans l'historique ;
  - il faut au moins une partie rédigée.
- **Échéance passée** : le document n'est plus modifiable, et l'étudiant est invité à demander un déblocage.
- **Déblocage** :
  - le directeur des études ou le référent PAÉ de l'étudiant lui donne une nouvelle échéance, avec un motif facultatif ;
  - un document remis redevient modifiable ;
  - on peut débloquer un étudiant qui n'avait pas commencé ;
  - l'historique garde chaque remise et chaque déblocage.
- **Suivi** : pour chaque demande, la liste des étudiants suivis donne l'état (pas commencé, en cours, remis), l'échéance propre et le retard. Elle offre un lien vers le document et le bouton « Débloquer ».

## API et modèle

- Nouvelle app `apps/finals` :
  - `FinalRequest` (semestre, compétences, échéance) ;
  - `FinalPortfolio` (état, remise, `extended_until`) ;
  - `FinalPart` (une par compétence) ;
  - `FinalEvent` (remises avec instantané, déblocages).
- Routes `final-requests/` :
  - CRUD par le directeur des études ;
  - `targets/` : les semestres et leurs compétences ;
  - `{uuid}/roster/` ;
  - `{uuid}/unlock/` (avec `student`).
- Routes `finals/` :
  - liste et lecture ;
  - `save-part/`, `submit/`, `unlock/`.
