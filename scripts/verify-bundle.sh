#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=build-env.sh
source "$ROOT/scripts/build-env.sh"
BUNDLE=${1:-"$ROOT/evidence/portable/evidence.json"}
if [[ $# -gt 0 ]]; then
  shift
fi
BUNDLE=$(python3 -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$BUNDLE")
export CARGO_TARGET_DIR=${ASM_PROOFS_CLI_TARGET_DIR:-"${CARGO_TARGET_DIR}-cli"}
cd /tmp
cargo run --manifest-path "$ROOT/Cargo.toml" -p asm-proofs-cli -- \
  verify "$BUNDLE" "$@"
