# Aeneas interface smoke test

This project pins the Aeneas Lean backend at
`f06cd91e15348b9f52dd41a932ba96f5c3cfbb95` and Lean `v4.38.0-rc2`.

`aeneas_import_smoke` proves only that the backend imports and Lean accepts a
trivial theorem. It does not translate Rust and does not prove `asm-arch`.

A real consumer must install Charon and the Aeneas CLI, translate an eligible
safe-Rust crate, review every generated external model, and kernel-check the
resulting specification proofs. Unsafe or concurrent code needs an explicit
model or a refactor; it must not be hidden behind an assumed contract.
