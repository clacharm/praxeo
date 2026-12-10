#!/usr/bin/env bash
# Régénère le schéma OpenAPI (openapi.yaml) puis le client du front (orval).
# La CI vérifie que les deux sont à jour (git diff --exit-code).
set -euo pipefail
cd "$(dirname "$0")/.."
uv run python manage.py spectacular --file openapi.yaml --validate --fail-on-warn
(cd frontend && npm run --silent gen:api)
