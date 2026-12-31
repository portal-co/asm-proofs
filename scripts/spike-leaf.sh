#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=build-env.sh
source "$ROOT/scripts/build-env.sh"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/asm-proofs-leaf.XXXXXX")
printf 'artifacts: %s\n' "$WORK"

"$ROOT/scripts/bootstrap-nocompiler.sh"
BIN="$CARGO_TARGET_DIR/release/nocompiler"
CLANG=${CLANG:-clang}
LD_LLD=${LD_LLD:-ld.lld}

"$CLANG" --target=aarch64-unknown-elf -c "$ROOT/fixtures/aarch64/add.s" -o "$WORK/add.o"
"$CLANG" --target=aarch64-unknown-elf -c "$ROOT/fixtures/aarch64/start.s" -o "$WORK/start.o"
"$LD_LLD" -m aarch64elf --no-relax -Ttext=0x40000000 -e _start \
  -o "$WORK/leaf.elf" "$WORK/start.o" "$WORK/add.o"

"$BIN" safe check --target aarch64 "$ROOT/fixtures/aarch64/add.s" \
  --object "$WORK/add.o" --ledger "$WORK/check.json"
jq -e '.status == "checker-accepted"' "$WORK/check.json" >/dev/null

NOCOMPILER_KERNEL_ONLY=1 "$BIN" safe prove --kernel-only --target aarch64 \
  "$ROOT/fixtures/aarch64/add.s" --image "$WORK/leaf.elf" \
  --export-lean "$WORK/Add.lean" --ledger "$WORK/prove.json" \
  --timeout 300 --mem 4G >"$WORK/prove.log" 2>&1
jq -e '
  .status == "proved" and
  .target == "aarch64" and
  (.functions | length == 1) and
  .functions[0].evidence.kind == "total" and
  ((.functions[0].evidence.axioms | sort) == ["Classical.choice", "Quot.sound", "propext"])
' "$WORK/prove.json" >/dev/null

"$ROOT/scripts/qemu-leaf.sh" "$WORK/leaf.elf" "$WORK/qemu.log"
grep -q "PASS: add(3,4)=7" "$WORK/qemu.log"

python3 "$ROOT/scripts/mutate_add.py" "$WORK/leaf.elf" "$WORK/mutated.elf" add
if NOCOMPILER_KERNEL_ONLY=1 "$BIN" safe prove --kernel-only --target aarch64 \
  "$ROOT/fixtures/aarch64/add.s" --image "$WORK/mutated.elf" \
  --export-lean "$WORK/Mutated.lean" --ledger "$WORK/mutated.json" \
  --timeout 300 --mem 4G >"$WORK/mutated.log" 2>&1; then
  printf 'ERROR: one-byte mutation was accepted\n' >&2
  exit 1
fi
grep -q "not proved" "$WORK/mutated.log"
grep -q "declaration type mismatch" "$WORK/mutated.log"

if NOCOMPILER_KERNEL_ONLY=1 "$BIN" safe prove --kernel-only --target aarch64 \
  "$ROOT/fixtures/aarch64/add.s" --export-lean "$WORK/Missing.lean" \
  --ledger "$WORK/missing.json" --timeout 300 --mem 4G \
  >"$WORK/missing.log" 2>&1; then
  printf 'ERROR: missing linked image was accepted\n' >&2
  exit 1
fi
grep -q "linked proof needs both --image and --export-lean" "$WORK/missing.log"

if "$BIN" safe check --target aarch64 "$ROOT/fixtures/aarch64/unsupported.s" \
  --ledger "$WORK/unsupported.json" >"$WORK/unsupported.log" 2>&1; then
  printf 'ERROR: unsupported indirect branch was accepted\n' >&2
  exit 1
fi
grep -q "unsupported: REJECTED" "$WORK/unsupported.log"
grep -q "computed jump" "$WORK/unsupported.log"

printf 'PASS: kernel-only leaf executed in QEMU; mutation, missing image, and unsupported branch rejected\n'
