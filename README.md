# asm-proofs

Standalone, open-source proof interfaces and adapters for safe assembly.

`asm-proofs` does not contain a proof engine. It consumes:

- [NoCompiler](https://github.com/nocompiler-dev/NoCompiler) for typed machine-code safety proofs.
- [Aeneas](https://github.com/AeneasVerif/aeneas) for eligible safe-Rust implementation proofs.
- Lean kernels for final acceptance.

Jsaw, DreamComp, and `asm-arch` are consumers, not dependencies of this repository.

## Current status

Phase 0 has a reproducible AArch64 leaf spike:

- NoCompiler `c9a6bd63810fdda8e635d7c8df550f65f07c7599`.
- Lean `v4.35.0` for NoCompiler and `v4.38.0-rc2` for Aeneas.
- A total kernel-only proof with only Lean's three standard axioms.
- QEMU execution of `add(3,4)=7` in the exact final ELF.
- Rejection of a one-byte `add`→`sub` mutation before execution.

Raw producer evidence is in `evidence/leaf/`. The normalized, cross-checked
bundle is in `evidence/portable/evidence.json`. Its audit status is
`review-required`: direct Lean builds pass, but the generic auditor rejects
pinned model extensions. Consumer auto-approval remains blocked pending review.

Export a fresh bundle with `./scripts/export-evidence.sh`. The Rust and Python
implementations must reproduce the same commitments and evidence digest.
`./scripts/replay-offline.sh` also rebuilt the proof from clean pinned sources
with network access denied, reproduced the statement digest, and rejected a
one-word proof mutation. Replay evidence is in `evidence/replay/`.
`./scripts/test-qemu-loader.sh` also verifies digest rejection before QEMU,
missing-binary status 69, and bounded-timeout status 124 with preserved logs.
Loader evidence is in `evidence/qemu/`.

The [Phase 0 decision](evidence/phase-0-status.md) is a narrowed GO for research
and schema-only work. Production auto-approval, x86-64 support, and any claim
that `asm-arch` is proved remain NO-GO. Full Linux CI run `52959049759` passed.
Run `./scripts/check-phase-0.sh` to check the complete gate and confirm that
auto-approval is refused.

Aeneas and Charon CLIs are not installed in the current environment. The Aeneas
Lean project is only an import smoke test, not a Rust translation proof.

## Build

```sh
cargo test --workspace --locked
(cd lean && lake update && lake build)
(cd aeneas && lake update && lake build)
./scripts/spike-leaf.sh
./scripts/export-evidence.sh
./scripts/replay-offline.sh
./scripts/test-qemu-loader.sh
./scripts/check-phase-0.sh
```

Run the complete isolated acceptance test:

```sh
./scripts/check-standalone.sh
```

That script copies the working tree to a fresh directory, hides Git state and
sibling checkouts, rebuilds both Lean projects, and reruns the QEMU spike.
Build artifacts default to `/Volumes/Large Files/asm-proofs` when that volume is
available, otherwise to `.build/` inside this repository.

## Layout

- `crates/asm-proofs-core`: standalone Rust schema crate, version 0.0.1.
- `crates/asm-proofs-cli`: bundle integrity and auto-approval verification.
- `lean`: NoCompiler interface and leaf proof, using Lean 4.35.0.
- `aeneas`: Aeneas import smoke test, using Lean 4.38.0-rc2.
- `fixtures`: typed assembly and the test-harness wrapper.
- `scripts`: pinned bootstrap, proof spike, QEMU runner, and standalone checks.
- `evidence`: raw artifacts, normalized portable bundles, and digest checks.
- `SPEC.md`: normative wire formats, verification flow, and trust boundaries.

## License

MIT OR Apache-2.0. Upstream projects retain their own licenses.
