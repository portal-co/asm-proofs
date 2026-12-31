#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"

for path in \
  evidence/leaf/README.md \
  evidence/portable/evidence.json \
  evidence/replay/summary.json \
  evidence/qemu/summary.json \
  evidence/phase-0-status.md; do
  if [[ ! -f "$path" ]]; then
    printf 'MISSING PHASE 0 EVIDENCE: %s\n' "$path" >&2
    exit 1
  fi
done

jq -e '.evidence.audit_status == "review-required"' \
  evidence/portable/evidence.json >/dev/null
jq -e '.mutation_rejected == true and .producer_cache_used == false' \
  evidence/replay/summary.json >/dev/null
jq -e '.mutated_qemu_invoked == false and .missing_qemu_exit == 69 and .timeout_exit == 124' \
  evidence/qemu/summary.json >/dev/null

if [[ -d ../asm-arch ]]; then
  NOTE=../asm-arch/docs/safe-assembly-verification.md
  if [[ ! -f "$NOTE" ]]; then
    printf 'MISSING: asm-arch proof handoff\n' >&2
    exit 1
  fi
  grep -q 'Aeneas' "$NOTE"
  grep -q 'Formal verification of `asm-arch`: not started' "$NOTE"
else
  printf 'COVERAGE OPEN: asm-arch checkout is not present\n'
fi

./scripts/check-standalone.sh

WORK=$(mktemp -d "${TMPDIR:-/tmp}/asm-proofs-phase-0.XXXXXX")
./scripts/verify-bundle.sh evidence/portable/evidence.json >"$WORK/integrity.log" 2>&1
if ./scripts/verify-bundle.sh \
  evidence/portable/evidence.json --require-auto-approval \
  >"$WORK/auto-approval.log" 2>&1; then
  printf 'ERROR: review-required evidence was auto-approved\n' >&2
  exit 1
fi
grep -q "bundle is not auto-approvable" "$WORK/auto-approval.log"

printf 'PASS: Phase 0 evidence is complete; production auto-approval remains NO-GO\n'
printf 'Decision record: %s\n' "$ROOT/evidence/phase-0-status.md"
