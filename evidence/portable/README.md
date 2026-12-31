# Portable leaf evidence

`evidence.json` is the normalized Phase 0 transport bundle defined in `SPEC.md`.

- Assembly commitment: `bd3db8aaabbe97c11b8633f291b35cfd09d797d459c3afa2f79d23a922c299a3`.
- Evidence digest: `f733f836e7467964aa86eb286ec03c631f455967c1137b2ed70e045ccccff3d4`.
- Audit status: `review-required`.

Small artifacts are embedded as base64. The Lean kernel and source trees are
external references pinned by digest. Producer-local absolute paths are removed,
and the exporter rejects any that remain.

Validate the bundle and both implementations with:

```sh
cargo test -p asm-proofs-core portable_bundle_matches_python
python3 -m unittest discover -s scripts -p 'test_*.py'
./scripts/verify-bundle.sh
```

The bundle is not auto-approvable. Direct Lean builds accept the theorem with
standard axioms, but the generic `proof check` rejects elaboration extensions in
the pinned Arm model. That trust-policy review remains open.
