# asm-proofs interface specification

Schema: `asm-proofs.v1`  
Package version: 0.0.1  
Status: Phase 0; the leaf spike and portable evidence export are implemented; consumer approval is next

## 1. Purpose and boundaries

`asm-proofs` defines portable commitments, evidence bundles, approval envelopes,
and verification behavior for safe machine-code calls. It is independent of jsaw,
DreamComp, and any assembler repository.

NoCompiler proves eligible machine-code properties. Aeneas translates eligible
safe-Rust implementations into Lean. Neither engine is reimplemented here.
Final acceptance always requires kernel checking of the expected statement.

A hash identifies input. It does not prove safety. A successful Lean build does
not prove the intended statement. A model digest does not prove hardware fidelity.

## 2. Normative terms

- **Image**: the exact final linked bytes that will be mapped for execution.
- **Opening**: image bytes, typed annotations, proof artifacts, producer reports,
  and external models supplied for verification.
- **Assembly commitment**: the digest of the code, model, ABI, contract, link,
  and runtime claims.
- **Evidence bundle**: the statement, proof, kernel, axioms, and artifact digests
  produced by verification.
- **Compile approval**: authorization to use one assembly commitment in one
  compilation context.
- **Proof capability**: an unforgeable host value issued only after approval and
  image loading. It is not a caller-supplied hash.

## 3. Canonical binary encoding

Digests use SHA3-256 over the following encoding, not over display JSON.

```text
canonical(domain, fields) =
  u16be(domain.byte_length) || domain |
  u32be(field_count) || fields

field =
  u16be(tag) || u32be(value.byte_length) || value
```

Fields sort by unsigned tag, then must be unique. Strings are UTF-8. Hashes are
32 raw bytes. Integers use their stated fixed width and big-endian order.
Decoders reject trailing bytes, duplicate or out-of-order tags, invalid UTF-8,
wrong value lengths, and unknown schema versions.

A string list is `u32be(count)` followed by length-delimited strings sorted by
their UTF-8 bytes. An artifact list is `u32be(count)` followed by records sorted
by path bytes:

```text
artifact = u32be(path.byte_length) || path || digest[32] || size:u64be
```

A source-tree digest is `digest_fields(domain, [(1, artifact_list(files))])`.
Files sort by relative POSIX path, and each file digest is SHA3-256 of its bytes.
Model and decoder trees use `asm-proofs.model-tree.v1\0` and
`asm-proofs.decoder-tree.v1\0` as their respective domains. Policy JSON files
use sorted keys and no insignificant whitespace; their file bytes are hashed
directly.

JSON is a transport format only. Hash fields use 64 lowercase hex characters.
Revisions use 40 lowercase hex characters. Binary artifacts use padded standard
base64. Version-1 decoders reject unknown fields.

## 4. Assembly commitment

Domain: `asm-proofs.assembly-commitment.v1\0`.

| Tag | Value | Meaning |
|---|---|---|
| 1 | string | Exactly `asm-proofs.assembly.v1` |
| 2 | string | ISA identifier, such as `aarch64` |
| 3 | string | Canonical model repository URL |
| 4 | string | Full model source revision |
| 5 | hash | Model source and configuration digest |
| 6 | hash | Decoder implementation digest |
| 7 | hash | Exact final image digest |
| 8 | u64 | Image entry-point address |
| 9 | hash | Machine ABI digest, including hidden proof parameter |
| 10 | hash | Memory, control-flow, termination, and environment contract |
| 11 | hash | Relocation and link-layout policy |
| 12 | hash | Runtime enforcement policy |

The ABI and contract digest inputs must have their own versioned canonical
schemas. Implementations must not substitute a display signature or assembly
listing for those schemas.

Phase 1 approves only a final linked image. A relocatable object requires either
a proof for every permitted link or a new proof of each final image.

## 5. Evidence bundle

Domain: `asm-proofs.evidence.v1\0`.

| Tag | Value | Meaning |
|---|---|---|
| 1 | string | Exactly `asm-proofs.evidence.v1` |
| 2 | hash | Assembly commitment |
| 3 | hash | Expected statement canonical bytes |
| 4 | hash | Proof term or kernel-export digest |
| 5 | hash | Exact final image digest |
| 6 | hash | Model source and configuration digest |
| 7 | string | Kernel implementation name |
| 8 | string | Kernel revision |
| 9 | hash | Kernel implementation digest |
| 10 | string | Accepted theorem name |
| 11 | string | `total` or `partial` |
| 12 | string list | Sorted, unique transitive axiom names |
| 13 | hash | Canonical artifact-list digest |
| 14 | string | Verifier implementation measurement |
| 15 | string list | Sorted trusted-definition names |
| 16 | string | `accepted` or `review-required` audit status |

The transport object has `schema_version`, `assembly`, `assembly_commitment`,
`evidence`, and `evidence_digest` fields. The assembly and evidence objects
mirror their tables above. Artifact entries contain `path`, `digest`, `size`,
and optional `content_b64`. Small artifacts are embedded; large tools and source
trees are external content-addressed references. Every artifact appears in the
artifact list, which excludes display content from its digest.

Producers normalize local paths before export, and exporters reject absolute
local paths in the bundle. The verifier recomputes the expected statement from
the image and contract; a supplied statement digest alone is insufficient.
Bundle digests cover the canonical fields, not the display JSON.

Default auto-approval accepts only `total` evidence, exactly these axioms:
`Classical.choice`, `Quot.sound`, and `propext`, an `accepted` audit status, and
a trusted-definition set that exactly matches the pinned policy allowlist. Any
other policy is explicit and visible in the resulting claims. `sorryAx`, user
axioms, and native-compiler axioms are rejected by default.

## 6. Compile approval

Domain: `asm-proofs.compile-approval.v1\0`.

| Tag | Value | Meaning |
|---|---|---|
| 1 | string | Exactly `asm-proofs.compile-approval.v1` |
| 2 | hash | Assembly commitment |
| 3 | hash | Signed module-set digest |
| 4 | string | Compilation target |
| 5 | hash | Backend-plan fingerprint |
| 6 | hash | Assumption-set digest |
| 7 | string | Enclave compiler measurement |
| 8 | string | Verifier measurement |
| 9 | u64 | Issue time, Unix seconds |
| 10 | u64 | Expiry time, Unix seconds |
| 11 | u64 | Revocation epoch |

Approval signature bytes are:

```text
u16be(33) || "asm-proofs.approval-signature.v1\0" ||
approval_digest[32] || evidence_digest[32]
```

The envelope names the signature algorithm and verification key. The key must be
bound to the attested enclave session or to a pinned standalone approver.
Approvals are verified before jsaw conversion and again by a standalone host when
that host is the trust boundary.

## 7. Verification algorithm

1. Authenticate every source module and authorize the assembly capability.
2. Parse the opening with fixed size, time, memory, and artifact-count limits.
3. Recompute the image, model, ABI, contract, link, and runtime digests.
4. Recompute the assembly commitment and require the declared value to match.
5. Generate the expected statement from those exact inputs.
6. Run untrusted producers only in an isolated builder with a clean module path.
7. Kernel-check the proof against the expected statement.
8. Audit the theorem, transitive axioms, trusted definitions, and external models.
9. Recompute the evidence digest and issue a signed compile approval on success.
10. On any error, timeout, missing artifact, or policy mismatch, reject the whole
    compilation. Never fall back to ordinary native FFI.

The Lean compiler and elaborator may construct proof terms. They are not the
final acceptance authority. Native `native_decide` evidence is not accepted by
default because it adds the Lean compiler and runtime to the trusted base.

## 8. Runtime loading

The loader must:

- verify the approval and proof capability before mapping memory;
- recompute the final image digest and compare it with the approved digest;
- map the image read-only and executable, with no writable alias;
- preserve the proved stack, memory, control-flow, and environment assumptions;
- pass the hidden proof capability as the trailing machine-ABI argument;
- reject missing, forged, expired, revoked, or replayed capabilities;
- stop before the machine-code entry point on every mismatch.

Wasm and MiniBC use registered host trampolines. C and Rust use linked native
trampolines. None of these targets gains arbitrary inline native execution.
`scripts/load-leaf.sh` is only a Phase 0 test loader; production W^X mapping is
still required. `evidence/qemu/` records digest rejection before QEMU, missing
binary status 69, and timeout status 124 with preserved logs.

## 9. NoCompiler adapter

The pinned adapter invokes `nocompiler safe check` and
`nocompiler safe prove --kernel-only` against typed assembly and the final ELF.
The Rust checker and annotations are hints. Lean re-checks decoded image words.

The adapter records the ledger status, theorem, evidence kind, transitive axioms,
model revision, exported Lean module, and exact image digest. `checker-accepted`
is not `proved`. A nonzero prover exit, a missing ledger, or an incomplete axiom
report is rejection.

## 10. Aeneas adapter

Aeneas uses a separate Lean project because its pinned toolchain differs from
NoCompiler's. A consumer with the required CLIs installed runs:

```sh
charon cargo --preset=aeneas --dest-file=crate.llbc
aeneas -backend lean crate.llbc -dest proofs -split-files
cd proofs && lake build
```

The consumer reviews every generated external type and function model. Aeneas
currently targets a subset of safe sequential Rust. Unsafe, concurrent, or
unsupported code requires a newer model or a refactor. It must not be hidden
behind an assumed contract. The final specification proofs still require kernel
checking and an axiom audit.

The repository's current `aeneas_import_smoke` theorem tests only importability.
It is not a Rust translation proof and must not be reported as one.

## 11. Repository and dependency contract

The framework builds from a clean checkout without jsaw, DreamComp, `asm-arch`,
`asm-common`, Trust-Lean, or local sibling checkouts. Production consumers use
Git dependencies at full revisions. Local path patches belong only in a parent
Cargo config, never in this repository.

`tools.lock` pins NoCompiler, Aeneas, both Lean toolchains, and the vendored
AArch64 model. CI runs the standalone Rust tests, both Lean projects, a fresh
portable export, bundle verification, the QEMU leaf spike, an offline replay
with OS-level network denial, and loader rejection tests. Missing tools,
sandboxes, or guest prerequisites are reported as open coverage rather than
replaced with host results.

## 12. Current Phase 0 evidence

`evidence/leaf/` contains raw NoCompiler output for the final AArch64 ELF, the
exported theorem, the QEMU log, and negative logs. The theorem is total and uses
only the three standard axioms. QEMU prints `PASS: add(3,4)=7`.

`evidence/portable/evidence.json` is the normalized transport bundle. Its
statement digest is SHA3-256 of `lake env lean AsmProofs/Statement.lean` output,
and its proof digest is SHA3-256 of the exported `Add.lean`. The kernel digest
is SHA3-256 of the selected Lean binary. Rust and Python tests recompute both
bundle digests and validate every embedded artifact.

`evidence/replay/` records a second clean build with no producer cache and no
network access. It reproduces the statement digest and rejects a one-word proof
mutation with a kernel declaration type mismatch.

The one-byte `add`→`sub` mutation fails with a Lean declaration type mismatch.
The mutated image is not executed. Direct Lean builds accept the theorem, while
the generic `proof check` rejects elaboration extensions in the pinned Arm model.
The evidence therefore has `review-required` status until that trust policy is
reviewed. Absolute paths in raw producer output record the producer's local
layout; portable evidence must use Section 5.
