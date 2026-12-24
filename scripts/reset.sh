#!/usr/bin/env bash
# Start over: forget the login, keys and anything Home Assistant saved. Your own files stay as they are.
# Run it on your computer (not inside the workspace), then set up again.
set -euo pipefail
cd "$(dirname "$0")/.."
if ! command -v docker >/dev/null; then
  echo "Run this outside the workspace. In Codespaces, delete the codespace and make a new one instead." >&2
  exit 1
fi
docker compose up -d net workspace robot-sim   # so this also works when everything is stopped
docker compose stop homeassistant robot-api
docker compose run --rm --no-deps -T --entrypoint sh homeassistant -c \
  'cd /config && rm -rf .storage .cache deps tts custom_components/__pycache__ .HA_VERSION home-assistant.log*'
ports=$(grep -E '^(HA_PORT|ROBOT_API_PORT)=' .env 2>/dev/null || true)   # keep your own port choices
rm -f .env .sandbox/keys.json .sandbox/audit.jsonl
[ -z "$ports" ] || echo "$ports" > .env
docker compose up -d --force-recreate homeassistant robot-api
docker compose exec -T workspace python scripts/bootstrap.py
