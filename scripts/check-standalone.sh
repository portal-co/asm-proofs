#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"

for path in \
  README.md SPEC.md LICENSE-MIT LICENSE-APACHE tools.lock \
  .github/workflows/ci.yml lean/lakefile.toml aeneas/lakefile.toml; do
  if [[ ! -f "$path" ]]; then
    printf 'MISSING: %s\n' "$path" >&2
    exit 1
  fi
done

grep -Fqx 'rev = "c9a6bd63810fdda8e635d7c8df550f65f07c7599"' tools.lock
grep -Fqx 'rev = "f06cd91e15348b9f52dd41a932ba96f5c3cfbb95"' tools.lock
grep -Fqx 'rev = "8c8d371f1962ac73435c8eb148678991f5c3470d"' tools.lock
grep -Fqx 'lean_toolchain = "leanprover/lean4:v4.35.0"' tools.lock
grep -Fqx 'lean_toolchain = "leanprover/lean4:v4.38.0-rc2"' tools.lock

if rg -n '/Users/|path\s*=\s*"(\.\./)+' \
  Cargo.toml crates lean aeneas --glob 'Cargo.toml' --glob '*.toml' --glob '*.lean'; then
  printf 'ERROR: standalone manifests contain an external path dependency\n' >&2
  exit 1
fi

BASE=${ASM_PROOFS_STANDALONE_TMP:-${TMPDIR:-/tmp}}
mkdir -p "$BASE"
CLEAN=$(mktemp -d "$BASE/asm-proofs-standalone.XXXXXX")
printf 'standalone copy: %s\n' "$CLEAN"
tar -cf - \
  --exclude='./.git' \
  --exclude='./.upstream' \
  --exclude='./.build' \
  --exclude='./target' \
  --exclude='./artifacts' \
  --exclude='./__pycache__' \
  --exclude='./.DS_Store' \
  . | tar -xf - -C "$CLEAN"

if [[ -e "$CLEAN/.git" || -e "$CLEAN/.upstream" ]]; then
  printf 'ERROR: standalone copy retained local repository state\n' >&2
  exit 1
fi

cd "$CLEAN"
cargo test --workspace --locked
(
  cd "$CLEAN/lean"
  lake update
  lake build
)
(
  cd "$CLEAN/aeneas"
  lake update
  if [[ -d .lake/packages/mathlib ]]; then
    if ! (cd .lake/packages/mathlib && lake exe cache get); then
      printf 'WARNING: mathlib cache unavailable; building from source\n' >&2
    fi
  fi
  lake build
)

mkdir -p "$CLEAN/tmp"
(
  cd "$CLEAN"
  export CARGO_TARGET_DIR="$CLEAN/cargo-nocompiler"
  export ASM_PROOFS_LAKE_DIR="$CLEAN/lake-nocompiler"
  export TMPDIR="$CLEAN/tmp"
  ./scripts/export-evidence.sh "$CLEAN/exported"
  ./scripts/verify-bundle.sh "$CLEAN/exported/evidence.json"
  if ./scripts/verify-bundle.sh \
    "$CLEAN/exported/evidence.json" --require-auto-approval \
    >"$CLEAN/auto-approval.log" 2>&1; then
    printf 'ERROR: review-required bundle was auto-approved\n' >&2
    exit 1
  fi
  grep -q "bundle is not auto-approvable" "$CLEAN/auto-approval.log"
  ./scripts/replay-offline.sh "$CLEAN/exported/evidence.json"
  ./scripts/test-qemu-loader.sh "$CLEAN/exported/evidence.json"
)

MISSING=()
for tool in charon aeneas; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    MISSING+=("$tool")
  fi
done
if (( ${#MISSING[@]} )); then
  printf 'COVERAGE MISSING: Aeneas Rust translation; missing %s\n' "${MISSING[*]}"
else
  printf 'COVERAGE OPEN: Aeneas Rust translation is not part of the Task 02 smoke test\n'
fi
printf 'PASS: independent Rust, Lean, portable evidence, and QEMU checks completed\n'
