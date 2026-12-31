#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=build-env.sh
source "$ROOT/scripts/build-env.sh"
OUTPUT=${1:-"$ROOT/artifacts/evidence"}

python3 "$ROOT/scripts/export_evidence.py" --self-test "$ROOT/scripts/test_vectors.json"
(
  cd "$ROOT"
  python3 -m unittest discover -s scripts -p 'test_*.py'
)

LEAN_ROOT_LAKE=${ASM_PROOFS_LEAN_ROOT_LAKE:-"${CARGO_TARGET_DIR}-asm-proofs"}
mkdir -p "$LEAN_ROOT_LAKE"
if [[ ! -e "$ROOT/lean/.lake" && ! -L "$ROOT/lean/.lake" ]]; then
  ln -s "$LEAN_ROOT_LAKE" "$ROOT/lean/.lake"
fi
(
  cd "$ROOT/lean"
  lake update
  lake build
)

WORK=$(mktemp -d "${TMPDIR:-/tmp}/asm-proofs-export.XXXXXX")
printf 'export workspace: %s\n' "$WORK"
if ! TMPDIR="$WORK" "$ROOT/scripts/spike-leaf.sh" >"$WORK/spike.log" 2>&1; then
  tail -100 "$WORK/spike.log" >&2
  exit 1
fi
RAW=$(grep -m1 '^artifacts: ' "$WORK/spike.log")
RAW=${RAW#artifacts: }
if [[ ! -d "$RAW" ]]; then
  printf 'ERROR: spike did not report its artifact directory\n' >&2
  exit 1
fi

(
  cd "$ROOT/lean"
  lake env lean AsmProofs/Statement.lean
) >"$RAW/statement.txt"
(
  cd "$ROOT/lean"
  lake env lean AsmProofs/Audit.lean
) >"$RAW/axioms.txt"

BIN="$CARGO_TARGET_DIR/release/nocompiler"
THEOREM=NoCompiler.ISA.AArch64.Export.add.meets_add
"$BIN" proof inspect "$RAW/Add.lean" --theorem "$THEOREM" --json \
  >"$RAW/trust-report.json" 2>"$RAW/trust-report.log"
set +e
"$BIN" proof check "$RAW/Add.lean" --theorem "$THEOREM" --kernel-only \
  --timeout 300 --mem 4G --json \
  >"$RAW/generic-audit.json" 2>"$RAW/generic-audit.log"
AUDIT_STATUS=$?
set -e
printf '%s\n' "$AUDIT_STATUS" >"$RAW/generic-audit.status"

python3 "$ROOT/scripts/export_evidence.py" \
  --root "$ROOT" --work "$RAW" --output "$OUTPUT"
