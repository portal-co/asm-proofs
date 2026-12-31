#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
BUNDLE=${1:-"$ROOT/evidence/portable/evidence.json"}
WORK=$(mktemp -d "${TMPDIR:-/tmp}/asm-proofs-qemu-test.XXXXXX")
printf 'QEMU test artifacts: %s\n' "$WORK"
mkdir -p "$WORK/images"
python3 "$ROOT/scripts/extract_images.py" "$BUNDLE" "$WORK/images"
ORIGINAL_IMAGE="$WORK/images/leaf.elf"
MUTATED_IMAGE="$WORK/images/mutated.elf"

"$ROOT/scripts/load-leaf.sh" \
  "$ORIGINAL_IMAGE" "$WORK/original" "$BUNDLE"
grep -q "PASS: add(3,4)=7" "$WORK/original/qemu.log"

if "$ROOT/scripts/load-leaf.sh" \
  "$MUTATED_IMAGE" "$WORK/mutated" "$BUNDLE" \
  >"$WORK/mutated.log" 2>&1; then
  printf 'ERROR: mutated image reached the loader success path\n' >&2
  exit 1
fi
grep -q "image digest mismatch" "$WORK/mutated/reject.log"
if [[ -e "$WORK/mutated/qemu.log" ]]; then
  printf 'ERROR: mutated image reached QEMU\n' >&2
  exit 1
fi

set +e
QEMU_SYSTEM_AARCH64=/nonexistent/qemu \
  "$ROOT/scripts/qemu-leaf.sh" \
  "$ORIGINAL_IMAGE" "$WORK/missing-qemu.log" \
  >"$WORK/missing-qemu.stdout" 2>&1
MISSING_STATUS=$?
ASM_PROOFS_QEMU_TIMEOUT=0.001 \
  "$ROOT/scripts/qemu-leaf.sh" \
  "$ORIGINAL_IMAGE" "$WORK/timeout.log" \
  >"$WORK/timeout.stdout" 2>&1
TIMEOUT_STATUS=$?
set -e

if [[ "$MISSING_STATUS" -ne 69 ]]; then
  printf 'ERROR: missing QEMU returned %s instead of 69\n' "$MISSING_STATUS" >&2
  exit 1
fi
grep -q "PREREQUISITE MISSING" "$WORK/missing-qemu.stdout"
if [[ "$TIMEOUT_STATUS" -ne 124 ]]; then
  printf 'ERROR: QEMU timeout returned %s instead of 124\n' "$TIMEOUT_STATUS" >&2
  exit 1
fi
if [[ ! -f "$WORK/timeout.log" ]]; then
  printf 'ERROR: QEMU timeout did not preserve its log\n' >&2
  exit 1
fi
grep -q "QEMU timeout after" "$WORK/timeout.log"

printf 'PASS: loader rejected mutation before entry; QEMU prerequisite and timeout checks passed\n'
