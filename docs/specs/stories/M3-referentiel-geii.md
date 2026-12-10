# Story M3 : Référentiel GEII (tranche MVP)

**Estimation** : M
**Dépendances** : J0-05 (permissions), J0-02 (front)
**Reprend en partie** : stories 7 (import Orébut) et 8 (consultation) du plan

## Contexte

Le PAÉ (M7) et l'évaluation des AC (M8) s'appuient sur le référentiel de
compétences. Sans export Orébut officiel, la tranche MVP charge le **PN 2027
GEII** depuis un fichier YAML versionné dans le dépôt. Il est construit à
partir des extraits de la pré-version (*PN2027-referentiel_GEII_complet-NonValidé.pdf*,
mai 2026, **non validée CCN**). L'import Orébut remplacera ce fichier sans
changer les modèles.

La pré-version ne contient ni les composantes essentielles ni les intitulés
de niveaux. Chaque élément porte donc sa **provenance** :

| Provenance | Sens | Affichage |
|---|---|---|
| `pn2027` | Texte de la pré-version 2027 | normal |
| `pn2022` | Repris du PN 2022 (CE et niveaux de Concevoir et Vérifier) | « à vérifier » |
| `inferred` | Déduit (ex. code AC32.01 absent de l'extrait) | « à vérifier » |
| `missing` | Absent des sources (CE et niveaux de Maintenir et des compétences de parcours) | « à compléter » |

## Modèle (`apps/referentials`)

- `Programme` : code (`GEII`), nom, version (`PN 2027`), statut (`draft` ou
  `official`), avertissement affiché.
- `Track` (parcours) : ESE, EGE, ARI.
- `Competence` : numéro (1 à 4), nom court (Concevoir…), intitulé ; un
  parcours si c'est une compétence de parcours (n° 4), sinon commune.
- `EssentialComponent` (CE) : code, texte, provenance.
- `Level` : numéro (= année de BUT), intitulé, provenance.
- `LearningOutcome` (AC) : code, texte, ordre, provenance.

Le référentiel est une donnée de référence nationale : **tout utilisateur
connecté** le lit. Il est en lecture seule dans l'API ; seul l'admin Django
le modifie.

## Chargement

`uv run python manage.py load_referential apps/referentials/data/geii_pn2027.yaml` :
idempotent (mise à jour par les codes), transactionnel, avec un compte rendu
(créés, mis à jour). Un fichier invalide ne modifie rien.

## API

- `GET /api/v1/programmes/` : liste.
- `GET /api/v1/programmes/{uuid}/` : programme complet (parcours,
  compétences, CE, niveaux, AC), pour la page de consultation.

## Front

Page `/referentiel` :
- bandeau « pré-version non validée » ;
- filtre par parcours ;
- une carte par compétence, avec ses CE, ses niveaux et ses AC ;
- badges « à vérifier » et « à compléter ».

Lien dans l'en-tête.

## Tests

- Chargement : comptes attendus (4 + 3 compétences, 3 parcours, AC des 3
  années), idempotence, fichier invalide sans effet.
- API : 401 sans connexion ; lecture pour tout utilisateur connecté ;
  structure imbriquée ; aucune écriture possible.
- Front : rendu de la page, filtre de parcours, badges de provenance.

## Hors périmètre

Import Orébut, SAÉ et ressources du PN (les SAÉ deviennent des situations en
M5), versions multiples d'un même PN, emprunts entre parcours.
