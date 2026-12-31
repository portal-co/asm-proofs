#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUTPUT=${1:-"$ROOT/artifacts/evidence"}
python3 "$ROOT/scripts/export_evidence.py" --root "$ROOT" --output "$OUTPUT"
