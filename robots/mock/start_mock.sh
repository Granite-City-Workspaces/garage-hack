#!/usr/bin/env bash
# Starts Valetudo's own simulated robot on http://127.0.0.1:8780 (needs git, Node 20+ and python3).
set -euo pipefail
VERSION=2026.12.0
COMMIT=9769b5dcdbc633c6cf452a5e8ad75be845a0cdbc   # what that version must be
DIR="${ROBOT_MOCK_DIR:-$HOME/.cache/garage-robot-mock}"
PORT="${ROBOT_MOCK_PORT:-8780}"
mkdir -p "$DIR"
SRC="$DIR/valetudo-$VERSION"
if [ ! -d "$SRC" ]; then
  git clone -q --depth 1 --branch "$VERSION" https://github.com/Hypfer/Valetudo "$SRC.tmp"
  [ "$(git -C "$SRC.tmp" rev-parse HEAD)" = "$COMMIT" ] || { echo "Valetudo $VERSION is not the code we checked. Stopping." >&2; exit 1; }
  mv "$SRC.tmp" "$SRC"
fi
cd "$SRC"
[ -d node_modules ] || npm ci --ignore-scripts -w backend
# One file is generated at build time; the tool is a dev dependency that a backend-only install skips.
GEN=backend/lib/robots/midea/generated/midea_protobufs.js
[ -s "$GEN" ] || (cd backend && npx --yes pbjs@0.0.14 --es5 "./${GEN#backend/}" ../assets/protobuf/midea.proto)
mkdir -p frontend/build
python3 - "$DIR/config.json" "$PORT" <<'PY'
import json, sys
c = json.load(open("backend/lib/res/default_config.json"))
c["embedded"] = False
c["robot"]["implementation"] = "MockValetudoRobot"
c["webserver"]["port"] = int(sys.argv[2])
c["ntpClient"]["enabled"] = False
c["networkAdvertisement"]["enabled"] = False
json.dump(c, open(sys.argv[1], "w"))
PY
[ -z "${ROBOT_MOCK_PREPARE_ONLY:-}" ] || exit 0   # used by docker/robot-sim.Dockerfile
exec env VALETUDO_CONFIG_PATH="$DIR/config.json" node backend/index.js
