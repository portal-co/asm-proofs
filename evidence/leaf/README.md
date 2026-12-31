# AArch64 leaf spike evidence

Produced by `./scripts/spike-leaf.sh` on 2026-12-31.

- NoCompiler: `c9a6bd63810fdda8e635d7c8df550f65f07c7599`.
- Lean: `leanprover/lean4:v4.35.0`.
- Proof: `NoCompiler.ISA.AArch64.Export.add.meets_add`.
- Evidence: total, with only `propext`, `Classical.choice`, and `Quot.sound`.
- Runtime: QEMU `virt`, `cortex-a57`, semihosting, 15-second bound.
- Result: `PASS: add(3,4)=7`.
- Mutation: one byte at ELF file offset `0x1007b`, `8b` to `cb` (`add` to `sub`).
- Negative result: Lean declaration type mismatch; mutated code was not executed.

`prove.json` and `Add.lean` are raw producer outputs. Their absolute paths record
the producer's local layout. The normalized bundle is `../portable/evidence.json`.
The `_start` wrapper is test harness code, not part of the safety claim.
The proof covers `add` inside the exact final `leaf.elf` executed by QEMU.

Direct Lean builds accept the theorem with standard axioms. The generic
`proof check` rejects elaboration extensions in the pinned Arm model, so the
portable evidence remains `review-required` rather than auto-approvable.
