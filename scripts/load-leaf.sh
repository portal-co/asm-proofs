#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
  printf 'usage: load-leaf.sh IMAGE.elf WORK_DIR [BUNDLE.json]\n' >&2
  exit 2
fi
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=build-env.sh
source "$ROOT/scripts/build-env.sh"
IMAGE=$1
WORK=$2
BUNDLE=${3:-"$ROOT/evidence/portable/evidence.json"}
mkdir -p "$WORK"
rm -f "$WORK/qemu.log" "$WORK/reject.log" "$WORK/approval.json"

EXPECTED=$(jq -r '.assembly.image_digest' "$BUNDLE")
ACTUAL=$(python3 -c 'import hashlib, pathlib, sys; print(hashlib.sha3_256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())' "$IMAGE")
if [[ "$ACTUAL" != "$EXPECTED" ]]; then
  printf 'image digest mismatch: expected %s, got %s\n' "$EXPECTED" "$ACTUAL" \
    >"$WORK/reject.log"
  exit 77
fi

"$ROOT/scripts/verify-bundle.sh" "$BUNDLE" >"$WORK/bundle-verify.log" 2>&1
BIN="$CARGO_TARGET_DIR/release/nocompiler"
NOCOMPILER_KERNEL_ONLY=1 "$BIN" safe prove --kernel-only --target aarch64 \
  "$ROOT/fixtures/aarch64/add.s" --image "$IMAGE" \
  --export-lean "$WORK/Approved.lean" --ledger "$WORK/approval.json" \
  --timeout 300 --mem 4G >"$WORK/approval.log" 2>&1
jq -e '
  .status == "proved" and
  (.functions | length == 1) and
  .functions[0].evidence.kind == "total" and
  ((.functions[0].evidence.axioms | sort) == ["Classical.choice", "Quot.sound", "propext"])
' "$WORK/approval.json" >/dev/null

"$ROOT/scripts/qemu-leaf.sh" "$IMAGE" "$WORK/qemu.log"
grep -q "PASS: add(3,4)=7" "$WORK/qemu.log"
