#!/usr/bin/env bash
# Shared artifact locations; source this file from repository scripts.

ASM_PROOFS_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
if [[ -z "${CARGO_TARGET_DIR:-}" ]]; then
  if [[ -d "/Volumes/Large Files" && -w "/Volumes/Large Files" ]]; then
    export CARGO_TARGET_DIR="/Volumes/Large Files/asm-proofs/cargo-nocompiler"
  else
    export CARGO_TARGET_DIR="$ASM_PROOFS_ROOT/.build/cargo-nocompiler"
  fi
fi
export ASM_PROOFS_LAKE_DIR="${ASM_PROOFS_LAKE_DIR:-${CARGO_TARGET_DIR}-lake}"
mkdir -p "$CARGO_TARGET_DIR" "$ASM_PROOFS_LAKE_DIR"
