# Offline replay evidence

`./scripts/replay-offline.sh` completed on 2026-12-31 with these results:

- Bundle integrity verification passed before isolation.
- Model, decoder, image, and proof artifacts matched the portable bundle.
- No producer Git state or Lake build cache was copied.
- `sandbox-exec` denied a loopback connection with `PermissionError`.
- A clean 2,048-job Lean build completed from path-only pinned sources.
- The replayed statement SHA3-256 matched the bundle exactly:
  `875247ee7e80d8c339f98e2c61cc09140c3ed82d80faf736fb03b00fb7279fe0`.
- The axiom audit contained only `propext`, `Classical.choice`, and `Quot.sound`.
- Changing `0x8b010000#32` to `0xcb010000#32` caused a kernel declaration
  type mismatch in `AsmProofs.Mutated`.

Full build and mutation logs are preserved in this directory. The bundle remains
`review-required`; offline replay does not resolve the generic auditor's trusted
model-extension policy.
