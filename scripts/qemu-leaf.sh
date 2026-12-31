#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  printf 'usage: qemu-leaf.sh IMAGE.elf OUTPUT.log\n' >&2
  exit 2
fi
IMAGE=$1
LOG=$2
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
QEMU=${QEMU_SYSTEM_AARCH64:-qemu-system-aarch64}
TIMEOUT=${ASM_PROOFS_QEMU_TIMEOUT:-15}

if ! command -v "$QEMU" >/dev/null 2>&1; then
  printf 'PREREQUISITE MISSING: %s\n' "$QEMU" >&2
  exit 69
fi

python3 "$ROOT/scripts/run_qemu.py" --timeout "$TIMEOUT" --log "$LOG" -- \
  "$QEMU" \
  -machine virt \
  -cpu cortex-a57 \
  -nographic \
  -semihosting \
  -no-reboot \
  -kernel "$IMAGE"
