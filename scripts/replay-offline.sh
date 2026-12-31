#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=build-env.sh
source "$ROOT/scripts/build-env.sh"
BUNDLE=${1:-"$ROOT/evidence/portable/evidence.json"}
WORK=${ASM_PROOFS_REPLAY_TMP:-${TMPDIR:-/tmp}}
python3 "$ROOT/scripts/replay_offline.py" \
  --root "$ROOT" --bundle "$BUNDLE" --work "$WORK"
