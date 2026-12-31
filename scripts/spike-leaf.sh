#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
WORK=$(mktemp -d "${TMPDIR:-/tmp}/asm-proofs-leaf.XXXXXX")
printf 'artifacts: %s\n' "$WORK"

"$ROOT/scripts/bootstrap-nocompiler.sh"
BIN="${CARGO_TARGET_DIR:-$ROOT/.build/cargo}/release/nocompiler"
CLANG=${CLANG:-clang}
LD_LLD=${LD_LLD:-ld.lld}

"$CLANG" --target=aarch64-unknown-elf -c "$ROOT/fixtures/aarch64/add.s" -o "$WORK/add.o"
"$LD_LLD" -m aarch64elf --no-relax -e add -o "$WORK/add.elf" "$WORK/add.o"

"$BIN" safe check --target aarch64 "$ROOT/fixtures/aarch64/add.s" \
  --object "$WORK/add.o" --ledger "$WORK/check.json"
jq -e '.status == "checker-accepted"' "$WORK/check.json" >/dev/null

NOCOMPILER_KERNEL_ONLY=1 "$BIN" safe prove --kernel-only --target aarch64 \
  "$ROOT/fixtures/aarch64/add.s" --image "$WORK/add.elf" \
  --export-lean "$WORK/Add.lean" --ledger "$WORK/prove.json" \
  --timeout 300 --mem 4G >"$WORK/prove.log" 2>&1
jq -e '.status == "proved"' "$WORK/prove.json" >/dev/null

python3 "$ROOT/scripts/mutate_add.py" "$WORK/add.elf" "$WORK/mutated.elf" add
if NOCOMPILER_KERNEL_ONLY=1 "$BIN" safe prove --kernel-only --target aarch64 \
  "$ROOT/fixtures/aarch64/add.s" --image "$WORK/mutated.elf" \
  --export-lean "$WORK/Mutated.lean" --ledger "$WORK/mutated.json" \
  --timeout 300 --mem 4G >"$WORK/mutated.log" 2>&1; then
  printf 'ERROR: one-byte mutation was accepted\n' >&2
  exit 1
fi

if NOCOMPILER_KERNEL_ONLY=1 "$BIN" safe prove --kernel-only --target aarch64 \
  "$ROOT/fixtures/aarch64/add.s" --export-lean "$WORK/Missing.lean" \
  --ledger "$WORK/missing.json" --timeout 300 --mem 4G \
  >"$WORK/missing.log" 2>&1; then
  printf 'ERROR: missing linked image was accepted\n' >&2
  exit 1
fi

if "$BIN" safe check --target aarch64 "$ROOT/fixtures/aarch64/unsupported.s" \
  --ledger "$WORK/unsupported.json" >"$WORK/unsupported.log" 2>&1; then
  printf 'ERROR: unsupported indirect branch was accepted\n' >&2
  exit 1
fi

printf 'PASS: kernel-only leaf accepted; mutation, missing image, and unsupported branch rejected\n'
