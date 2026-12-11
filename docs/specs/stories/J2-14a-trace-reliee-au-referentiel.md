# Story J2-14a : Trace reliée aux AC, CE et situations professionnelles dès le dépôt

**Estimation** : S
**Dépendances** : M6 (traces), M7 (PAÉ et preuves), J1-08b (situations professionnelles)
**Décision** : `.apmp/decisions/2026-12-11-trace-reliee-au-referentiel.md`

## Contexte

Jusqu'ici, une trace n'était reliée aux AC et CE qu'en devenant une preuve. L'étudiant veut indiquer
dès le dépôt ce que sa trace montre, pour retrouver ensuite les traces de chaque AC en construisant son PAÉ.

## Règles

- `Trace.outcomes`, `Trace.components`, `Trace.professional_situations` (M2M, facultatifs).
- Seulement des éléments **ouverts pour l'étudiant**, ceux de son PAÉ : AC des compétences ouvertes
  (communes et de son parcours) jusqu'au niveau de son année ; CE et situations professionnelles de ces
  compétences. Sinon 400.
- Posés au dépôt (multipart, listes en clés répétées) ou ensuite (`PATCH`, JSON).
- `GET /api/v1/traces/?outcome=<uuid>` : les traces qui montrent cet AC.
- Une preuve créée sans `outcomes` reprend les AC de la trace ouverts dans ce PAÉ ; sans `components`,
  les CE de la trace de la compétence du PAÉ. Envoyer des listes (même vides) garde le choix explicite.

## Front

- Dépôt : volet repliable « Ce que cette trace montre (facultatif) », chargé à l'ouverture ; une section par
  compétence du PAÉ (AC, CE, situations professionnelles), avec le nombre d'éléments cochés.
- Page d'une trace : section « Ce que cette trace montre » (liste ; bouton « Indiquer ce que la trace montre »
  pour son auteur).

## Suite

J2-14b : en construisant le PAÉ, choisir parmi les traces de l'AC visé (`?outcome=`).
