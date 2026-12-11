# J1-08c — Référentiel en onglets par parcours, blocs communs repérés

## Besoin

« Même chose pour le référentiel : des onglets par parcours, avec les blocs communs identifiés. »

## Ce qui change

- Un onglet par parcours (`Parcours ESE`, `Parcours EGE`…). Chacun montre :
  - une phrase de synthèse, par exemple « 3 compétences communes à tous les parcours, 1 propre au parcours ESE » ;
  - une section **Commun à tous les parcours** ;
  - une section **Propre au parcours** ;
  - sur chaque carte, une étiquette « commune » ou « parcours ESE ».
- **Onglet ouvert par défaut** :
  - un étudiant arrive sur l'onglet de son parcours, que `GET /api/v1/me` renvoie désormais dans `tracks` (codes des parcours de ses inscriptions actives) ;
  - les autres utilisateurs arrivent sur le premier onglet ;
  - l'onglet est dans l'adresse : `?parcours=EGE`.
- **Administration** (ajouter ou renommer un parcours, ajouter une compétence) : elle passe dans un onglet du même nom, réservé à qui peut modifier.
- Un référentiel sans parcours s'affiche d'un seul tenant, sans onglets.
- Le radio « Tous les parcours » disparaît : un parcours ne se lit qu'avec ses blocs communs.
