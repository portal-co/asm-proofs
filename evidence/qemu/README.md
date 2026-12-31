# QEMU loader evidence

`./scripts/test-qemu-loader.sh` completed on 2026-12-31:

- The approved final ELF passed bundle verification and kernel-only approval,
  then printed `PASS: add(3,4)=7` under bounded QEMU emulation.
- The one-byte mutated ELF failed its approved image-digest comparison with
  exit 77. `mutated/reject.log` records both digests, and no `qemu.log` exists
  for that run, proving the loader did not invoke QEMU.
- A nonexistent QEMU binary returned prerequisite status 69.
- A 0.001-second deadline returned status 124 and preserved
  `QEMU timeout after 0.001 seconds` in `timeout.log`.

These are software-emulated guest results, not macOS host or Linux coverage.
The loader is a Phase 0 test harness, not the production W^X memory mapper.
The test now extracts original and mutated images from the bundle being tested,
so fresh Linux and macOS links cannot be confused with tracked fixture bytes.
