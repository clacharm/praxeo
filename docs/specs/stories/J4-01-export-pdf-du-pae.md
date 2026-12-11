# Story J4-01 : Export PDF du PAÉ

**Estimation** : S
**Dépendances** : J4-00 (export HTML et Markdown)
**Décisions** : `.apmp/decisions/2026-12-10-infra-pdf-forge-hebergement.md` (Gotenberg),
`.apmp/decisions/2026-12-11-export-pdf-par-gotenberg.md` (adaptation pour cet export)

## Comportement

- Page d'un PAÉ : « Exporter ce PAÉ : … · document PDF ». Le bouton affiche « PDF en préparation… »
  pendant la conversion, puis télécharge `pae-<compétence>-<étudiant>.pdf`. En cas d'échec, le message du
  serveur s'affiche à côté du bouton.
- Le PDF reprend le document de J4-00 (même gabarit HTML), en A4, avec la pagination en pied de page.
  Les images des traces sont intégrées sous chaque preuve, avec leur légende ; les autres fichiers sont
  cités par leur nom.

## API

`GET /api/v1/portfolios/<uuid>/export/?as=pdf` : `application/pdf` en pièce jointe. Même visibilité que
le PAÉ. 503 `{detail}` si le service PDF n'est pas configuré, ne répond pas ou échoue.

## Conversion

`apps/pae/pdf.py::html_to_pdf` envoie à Gotenberg (`POST /forms/chromium/convert/html`) :
`index.html`, `footer.html` et les images, citées dans le HTML par leur nom (`<sha256>.<ext>`), chacune
une seule fois. Aucune URL n'est à charger : Gotenberg n'accède ni au site ni à Internet. Rendu synchrone,
limite de 60 s.

## Configuration

- `GOTENBERG_URL` (ex. `http://localhost:3030`). Vide : export PDF désactivé (503), HTML et Markdown
  restent disponibles.
- Développement : `docker compose --env-file .env -f docker/compose.dev.yml --profile pdf up -d`.
  Chromium n'y lit que les fichiers envoyés (`--chromium-allow-list=^file:///tmp/.*`), sans JavaScript.
  Limite de mémoire : 1 Go.
- Production : même conteneur, sur le réseau interne uniquement (jamais exposé).

## Tests

Gotenberg simulé (respx) : requête envoyée (format, fichiers, images jointes une fois et citées), réponse
PDF, échecs (erreur, réponse qui n'est pas un PDF, service injoignable), service non configuré.

Rendu réel vérifié le 2026-12-11 avec `gotenberg/gotenberg:8` sur un PAÉ de démonstration : image
intégrée sous la preuve, titres gardés avec leur contenu, pagination centrée en pied de page.
