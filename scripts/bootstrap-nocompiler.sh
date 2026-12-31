#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=build-env.sh
source "$ROOT/scripts/build-env.sh"

PIN=c9a6bd63810fdda8e635d7c8df550f65f07c7599
UPSTREAM="$ROOT/.upstream/NoCompiler"
URL=https://github.com/nocompiler-dev/NoCompiler.git
mkdir -p "$ROOT/.upstream"
if [[ ! -d "$UPSTREAM/.git" ]]; then
  git clone --filter=blob:none --no-checkout "$URL" "$UPSTREAM"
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
