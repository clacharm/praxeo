# Story J2-14b : Choisir parmi les traces d'un AC en construisant le PAÉ

**Estimation** : S
**Dépendances** : J2-14a (trace reliée au référentiel)

## Contexte

L'étudiant relie ses traces aux AC dès le dépôt (J2-14a). En construisant son PAÉ, il veut piocher
directement parmi les traces de l'AC qu'il cherche à prouver.

## Comportement

- Le formulaire « Ajouter une preuve » du PAÉ propose d'abord un **AC à prouver (facultatif)**. Chaque AC
  ouvert indique combien de traces de l'étudiant lui sont reliées.
- Un AC choisi, la liste des traces est rangée en deux groupes : « Traces reliées à cet AC », puis
  « Autres traces ». Sans trace reliée, un message l'indique et renvoie à la page d'une trace.
- La preuve créée porte l'AC choisi, plus les autres AC de ce PAÉ que la trace montre déjà.
- Sans AC choisi, rien ne change : la preuve reprend les AC et CE de la trace qui relèvent du PAÉ (J2-14a).

Aucun changement d'API : le front utilise les `outcomes` de chaque trace (et `?outcome=` reste disponible).
