# Phase 0 decision — safe assembly

Date: 2026-12-31  
Decision: **narrowed GO for research and schema-only work**  
Production auto-approval: **NO-GO**

## Decision boundary

Continue the standalone proof framework, canonical schemas, and refactor research.
Do not enable production auto-approval, claim x86-64 support, or claim that
`asm-arch` is formally verified. Jsaw and DreamComp production integration remains
outside the completed evidence.

## Completed gates

| Gate | Result | Evidence |
|---|---|---|
| Standalone public framework | Go | `portal-co/asm-proofs` is public and builds without consumer checkouts |
| AArch64 leaf proof | Go for this fixture only | Total kernel-only theorem with three standard axioms |
| Exact final image | Go for this fixture only | QEMU prints `PASS: add(3,4)=7` |
| Mutation rejection | Go for this fixture only | One-byte code and proof mutations fail before execution |
| Portable evidence | Go with review required | Rust and Python reproduce both digests; CLI verifies artifacts |
| Offline replay | Go for this fixture only | Clean sources, denied network, matching statement digest |
| Loader prerequisites | Go | Digest rejection before QEMU, status 69 for missing QEMU, status 124 for timeout |
| `asm-arch` handoff | Documentation complete | Proof matrix, refactor order, and acceptance gates are recorded |
| Fail-open temp fallback | Fixed | Four regression tests and the full `asm-arch` workspace suite pass |

Task briefs 01–06 are complete. This report and `scripts/check-phase-0.sh` close task 07.

## Open blockers

1. **Trust-policy review**: direct Lean builds accept the leaf, but generic `proof check` rejects elaboration extensions in the pinned Arm model. Evidence remains `review-required`, and `--require-auto-approval` fails.
2. **Aeneas proof work**: Charon and the Aeneas CLI are unavailable. Only the Lean import smoke test has run. No `asm-arch` crate is proved.
3. **x86-64 model selection**: Kraken, Zellic, x86lean, and sail-x86 still need an exact-byte spike. No x86-64 auto-approval is permitted.
4. **RV64 coverage**: the initial spike selected AArch64. RV64 remains untested.
5. **Consumer integration**: jsaw FFI lowering, DreamComp sealed openings, signed compile approvals, and production runtime mapping have not been implemented.
6. **Linux CI sandbox and fixtures**: the sudo offline replay passed on Linux. The loader then exposed a cross-platform fixture mismatch, so tests now extract the exact images embedded in each fresh bundle. Static and fresh-bundle loader tests pass locally; the complete Linux run is still pending. Earlier standalone and Task 03 public runs passed.

## Required next decisions

- Review and explicitly allowlist or replace the pinned model extensions before changing audit status to `accepted`.
- Install Charon and Aeneas, then execute the `asm-arch` proof plan starting with typed errors and `InstCodeI4`/`InstCodeSlice`.
- Run the x86-64 exact-byte model spike before adding that ISA to policy.
- Keep production auto-approval disabled until the trust review and consumer integration gates pass.

## Verification

Run `./scripts/check-phase-0.sh`. It requires the complete standalone suite, verifies the checked-in bundle, and requires auto-approval to be refused. Missing tools or coverage remain explicit rather than being converted into passes.

The final gate passed in 1,358 seconds. `phase-0-resources.txt` records the wall time, 2,048-job clean Lean build, sandbox, and artifact volume.
