#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=build-env.sh
source "$ROOT/scripts/build-env.sh"

PIN=$(sed -n '/^\[nocompiler\]/,/^\[/ s/^rev = "\([0-9a-f]\{40\}\)"$/\1/p' "$ROOT/tools.lock")
URL=$(sed -n '/^\[nocompiler\]/,/^\[/ s/^repo = "\(.*\)"$/\1/p' "$ROOT/tools.lock")
LOCK_TOOLCHAIN=$(sed -n '/^\[nocompiler\]/,/^\[/ s/^lean_toolchain = "\(.*\)"$/\1/p' "$ROOT/tools.lock")
if [[ ! "$PIN" =~ ^[0-9a-f]{40}$ || -z "$URL" || -z "$LOCK_TOOLCHAIN" ]]; then
  printf 'ERROR: invalid NoCompiler pins in %s\n' "$ROOT/tools.lock" >&2
  exit 1
fi
UPSTREAM="$ROOT/.upstream/NoCompiler"
mkdir -p "$ROOT/.upstream"
if [[ ! -d "$UPSTREAM/.git" ]]; then
  git clone --filter=blob:none "$URL" "$UPSTREAM"
fi
EXCLUDE="$UPSTREAM/.git/info/exclude"
if ! grep -Fqx "/lean/.lake" "$EXCLUDE"; then
  printf "/lean/.lake\n" >>"$EXCLUDE"
fi
if [[ -n "$(git -C "$UPSTREAM" status --porcelain)" ]]; then
  printf 'ERROR: %s has local changes; refusing to overwrite them\n' "$UPSTREAM" >&2
  exit 1
fi
git -C "$UPSTREAM" fetch --depth=1 origin "$PIN"
git -C "$UPSTREAM" checkout --detach "$PIN"
ACTUAL=$(git -C "$UPSTREAM" rev-parse HEAD)
if [[ "$ACTUAL" != "$PIN" ]]; then
  printf 'ERROR: expected NoCompiler %s, found %s\n' "$PIN" "$ACTUAL" >&2
  exit 1
fi

TOOLCHAIN=$(<"$UPSTREAM/lean/lean-toolchain")
if [[ "$TOOLCHAIN" != "$LOCK_TOOLCHAIN" ]]; then
  printf 'ERROR: NoCompiler toolchain %s does not match tools.lock %s\n' \
    "$TOOLCHAIN" "$LOCK_TOOLCHAIN" >&2
  exit 1
fi
if ! elan toolchain list | grep -Fqx "$TOOLCHAIN"; then
  elan toolchain install "$TOOLCHAIN"
fi

if [[ ! -e "$UPSTREAM/lean/.lake" && ! -L "$UPSTREAM/lean/.lake" ]]; then
  ln -s "$ASM_PROOFS_LAKE_DIR" "$UPSTREAM/lean/.lake"
fi

(
  cd /tmp
  cargo build --locked --release -p nocompiler-cli \
    --manifest-path "$UPSTREAM/Cargo.toml"
)
(
  cd "$UPSTREAM/lean"
  lake build NoCompiler Arm64 SharedModel RV64Model AArch64Extensions
)

printf 'NoCompiler %s ready at %s/release/nocompiler\n' "$PIN" "$CARGO_TARGET_DIR"
