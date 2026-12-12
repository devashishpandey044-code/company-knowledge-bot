#!/usr/bin/env bash
# Runs ON THE SERVER during every deploy. Called by .github/workflows/deploy.yml:
#   the workflow copies this file and docker-compose.yml to /opt/cairn, then runs it with
#   IMAGE_TAG (the commit to deploy) and GHCR_USER set, and a short-lived token on stdin.
set -euo pipefail
cd /opt/cairn

: "${IMAGE_TAG:?IMAGE_TAG is required}"
: "${GHCR_USER:?GHCR_USER is required}"
if [ ! -f .env ]; then
  echo "Missing /opt/cairn/.env - create it first (see docs/deployment.md)." >&2
  exit 1
fi

# The token arrives on stdin, so it never appears in the process list or shell history
docker login ghcr.io --username "$GHCR_USER" --password-stdin
trap 'docker logout ghcr.io > /dev/null 2>&1 || true' EXIT

export IMAGE_TAG
echo "==> Pulling images for ${IMAGE_TAG}"
docker compose pull --quiet

echo "==> Running database migrations"
docker compose run --rm --no-deps api alembic upgrade head

echo "==> Starting the new version"
docker compose up -d --remove-orphans --wait --wait-timeout 240

# Remember versions, so a rollback is one command (see docs/deployment.md)
if [ -f deployed-version ] && [ "$(cat deployed-version)" != "$IMAGE_TAG" ]; then
  cp deployed-version previous-version
fi
echo "$IMAGE_TAG" > deployed-version

docker image prune -f > /dev/null
docker compose ps
