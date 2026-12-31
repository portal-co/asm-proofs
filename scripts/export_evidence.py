#!/usr/bin/env python3
"""Export portable safe-assembly commitments and evidence bundles."""

import argparse
import base64
import hashlib
import json
import re
import shutil
import struct
import subprocess
import tomllib
from pathlib import Path
from typing import Any

ASSEMBLY_DOMAIN = b"asm-proofs.assembly-commitment.v1\0"
EVIDENCE_DOMAIN = b"asm-proofs.evidence.v1\0"
APPROVAL_SIGNATURE_DOMAIN = b"asm-proofs.approval-signature.v1\0"
MODEL_TREE_DOMAIN = b"asm-proofs.model-tree.v1\0"
DECODER_TREE_DOMAIN = b"asm-proofs.decoder-tree.v1\0"
STANDARD_AXIOMS = {"Classical.choice", "Quot.sound", "propext"}


class ExportError(Exception):
    """An input or canonicalization error that must fail closed."""


def read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise ExportError(f"unable to read {path}: {error}") from error


def read_text(path: Path) -> str:
    try:
        return read_bytes(path).decode("utf-8")
    except UnicodeDecodeError as error:
        raise ExportError(f"invalid UTF-8 in {path}: {error}") from error


def write_bytes(path: Path, data: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    except OSError as error:
        raise ExportError(f"unable to write {path}: {error}") from error


def read_json(path: Path) -> Any:
    try:
        return json.loads(read_text(path))
    except json.JSONDecodeError as error:
        raise ExportError(f"invalid JSON in {path}: {error}") from error


def canonical_json(value) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def write_json(path: Path, value) -> None:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    write_bytes(path, text.encode("utf-8"))


def run_command(arguments: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(
            arguments, cwd=cwd, capture_output=True, check=False, timeout=300
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ExportError(f"unable to run {arguments[0]}: {error}") from error
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace")
        raise ExportError(f"command {arguments[0]} failed: {detail}")
    return result


def hash_bytes(data: bytes) -> bytes:
    return hashlib.sha3_256(data).digest()


def hash_file(path: Path) -> bytes:
    digest = hashlib.sha3_256()
    try:
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as error:
        raise ExportError(f"unable to hash {path}: {error}") from error
    return digest.digest()


def canonical(domain: bytes, fields: list[tuple[int, bytes]]) -> bytes:
    if len(domain) > 0xFFFF:
        raise ExportError("domain is too long")
    tags = [tag for tag, _ in fields]
    if tags != sorted(tags) or len(tags) != len(set(tags)):
        raise ExportError("fields are not in strictly increasing tag order")
    output = struct.pack(">H", len(domain)) + domain + struct.pack(">I", len(fields))
    for tag, value in fields:
        output += struct.pack(">HI", tag, len(value)) + value
    return output


def digest_fields(domain: bytes, fields: list[tuple[int, bytes]]) -> bytes:
    return hash_bytes(canonical(domain, fields))


def string_list(strings: set[str] | list[str]) -> bytes:
    values = sorted(set(strings))
    output = struct.pack(">I", len(values))
    for value in values:
        encoded = value.encode("utf-8")
        output += struct.pack(">I", len(encoded)) + encoded
    return output


def validate_artifact_path(path: str) -> None:
    components = path.split("/")
    if (
        not path
        or path.startswith("/")
        or "\\" in path
        or "\0" in path
        or any(component in {"", ".", ".."} for component in components)
    ):
        raise ExportError(f"invalid artifact path: {path!r}")


def artifact_list(artifacts: list[dict]) -> bytes:
    paths = [artifact["path"] for artifact in artifacts]
    if paths != sorted(paths) or len(paths) != len(set(paths)):
        raise ExportError("artifacts are not sorted and unique")
    output = struct.pack(">I", len(artifacts))
    for artifact in artifacts:
        validate_artifact_path(artifact["path"])
        encoded_path = artifact["path"].encode("utf-8")
        output += struct.pack(">I", len(encoded_path)) + encoded_path
        output += artifact["digest"] + struct.pack(">Q", artifact["size"])
    return output


def make_artifact(path: str, data: bytes, embed: bool = True) -> dict:
    validate_artifact_path(path)
    return {
        "path": path,
        "digest": hash_bytes(data),
        "size": len(data),
        "content_b64": base64.b64encode(data).decode("ascii") if embed else None,
    }


def external_artifact(path: Path, logical_path: str) -> dict:
    validate_artifact_path(logical_path)
    try:
        size = path.stat().st_size
    except OSError as error:
        raise ExportError(f"unable to stat {path}: {error}") from error
    return {
        "path": logical_path,
        "digest": hash_file(path),
        "size": size,
        "content_b64": None,
    }


def artifact_json(artifact: dict) -> dict:
    return {
        "path": artifact["path"],
        "digest": artifact["digest"].hex(),
        "size": artifact["size"],
        **(
            {"content_b64": artifact["content_b64"]}
            if artifact["content_b64"] is not None
            else {}
        ),
    }


def tree_digest(domain: bytes, root: Path) -> bytes:
    try:
        files = [path for path in root.rglob("*") if path.is_file()]
        files.sort(key=lambda path: path.relative_to(root).as_posix())
    except OSError as error:
        raise ExportError(f"unable to walk {root}: {error}") from error
    if not files:
        raise ExportError(f"empty source tree: {root}")
    artifacts = [
        make_artifact(path.relative_to(root).as_posix(), read_bytes(path), embed=False)
        for path in files
    ]
    return digest_fields(domain, [(1, artifact_list(artifacts))])


def normalize_value(value: Any, root: Path, work: Path) -> Any:
    if isinstance(value, str):
        return value.replace(str(work), "<work>").replace(str(root), "<root>")
    if isinstance(value, list):
        return [normalize_value(item, root, work) for item in value]
    if isinstance(value, dict):
        return {key: normalize_value(item, root, work) for key, item in value.items()}
    return value


def normalized_text(path: Path, root: Path, work: Path) -> bytes:
    text = read_text(path)
    text = text.replace(str(work), "<work>").replace(str(root), "<root>")
    text = re.sub(r"/var/folders/[^\s\"]+/nocompiler-proof-[^\s/\"]+", "<proof>", text)
    text = re.sub(r"/tmp/[^\s\"]+", "<tmp>", text)
    return text.encode("utf-8")


def normalized_json(path: Path, root: Path, work: Path) -> bytes:
    return canonical_json(normalize_value(read_json(path), root, work))


def validate_ledger(ledger: dict) -> dict:
    if ledger.get("status") != "proved" or ledger.get("target") != "aarch64":
        raise ExportError("ledger is not a proved AArch64 result")
    functions = ledger.get("functions", [])
    if len(functions) != 1 or functions[0].get("status") != "proved":
        raise ExportError("ledger must contain exactly one proved function")
    evidence = functions[0].get("evidence", {})
    if evidence.get("kind") not in {"total", "partial"}:
        raise ExportError("ledger has invalid evidence kind")
    if set(evidence.get("axioms", [])) != STANDARD_AXIOMS:
        raise ExportError("ledger has a non-standard axiom set")
    if not evidence.get("theorem"):
        raise ExportError("ledger has no theorem name")
    return evidence


def self_test(vector_path: Path) -> None:
    vector = read_json(vector_path)
    domain = bytes.fromhex(vector["domain_hex"])
    fields = [
        (field["tag"], bytes.fromhex(field["value_hex"]))
        for field in vector["fields"]
    ]
    encoded = canonical(domain, fields)
    if encoded.hex() != vector["canonical_hex"]:
        raise ExportError("canonical test vector mismatch")
    if hash_bytes(encoded).hex() != vector["sha3_256"]:
        raise ExportError("digest test vector mismatch")
    if len(APPROVAL_SIGNATURE_DOMAIN) != vector["approval_signature_domain_length"]:
        raise ExportError("approval signature domain length mismatch")


def symbol_address(image: Path, symbol: str) -> int:
    llvm_nm = shutil.which("llvm-nm") or "/opt/homebrew/opt/llvm/bin/llvm-nm"
    listing = run_command([llvm_nm, str(image)]).stdout.decode("utf-8")
    addresses = [
        int(parts[0], 16)
        for line in listing.splitlines()
        if len(parts := line.split()) >= 3 and parts[-1] == symbol
    ]
    if len(addresses) != 1:
        raise ExportError(f"expected one {symbol} symbol, found {len(addresses)}")
    return addresses[0]


def kernel_identity(root: Path) -> tuple[Path, str]:
    lean_root = root / "lean"
    binary = Path(
        run_command(["elan", "which", "lean"], cwd=lean_root).stdout.decode().strip()
    )
    version = run_command([str(binary), "--version"], cwd=lean_root).stdout.decode()
    match = re.search(r"commit ([0-9a-f]{40})", version)
    if not match:
        raise ExportError("unable to determine the Lean kernel revision")
    return binary, match.group(1)


def assert_portable(value, root: Path, work: Path) -> None:
    if isinstance(value, str):
        forbidden = [str(root), str(work), "/Users/", "/Volumes/", "/var/folders/", "/tmp/"]
        if any(marker in value for marker in forbidden):
            raise ExportError(f"local path leaked into portable evidence: {value}")
    elif isinstance(value, list):
        for item in value:
            assert_portable(item, root, work)
    elif isinstance(value, dict):
        for item in value.values():
            assert_portable(item, root, work)


def export(root: Path, work: Path, output: Path) -> dict:
    root = root.resolve()
    work = work.resolve()
    ledger = read_json(work / "prove.json")
    ledger_evidence = validate_ledger(ledger)
    tools = tomllib.loads(read_text(root / "tools.lock"))

    policy = {}
    for name in ["abi", "contract", "link-policy", "runtime-policy"]:
        path = root / "fixtures" / "aarch64" / f"{name}.json"
        policy[name] = read_bytes(path)
        read_json(path)

    model_root = (
        root / ".upstream/NoCompiler/lean/isa/aarch64/Arm64/Trusted/ISA"
    )
    decoder_root = root / ".upstream/NoCompiler/lean/isa/aarch64"
    model_digest = tree_digest(MODEL_TREE_DOMAIN, model_root)
    decoder_digest = tree_digest(DECODER_TREE_DOMAIN, decoder_root)
    image = read_bytes(work / "leaf.elf")
    image_digest = hash_bytes(image)
    assembly = {
        "isa": "aarch64",
        "model_repo": tools["isa"]["aarch64"]["repo"],
        "model_rev": tools["isa"]["aarch64"]["rev"],
        "model_digest": model_digest,
        "decoder_digest": decoder_digest,
        "image_digest": image_digest,
        "entry": symbol_address(work / "leaf.elf", "add"),
        "abi_digest": hash_bytes(policy["abi"]),
        "contract_digest": hash_bytes(policy["contract"]),
        "link_policy_digest": hash_bytes(policy["link-policy"]),
        "runtime_policy_digest": hash_bytes(policy["runtime-policy"]),
    }
    assembly_commitment = digest_fields(
        ASSEMBLY_DOMAIN,
        [
            (1, b"asm-proofs.assembly.v1"),
            (2, assembly["isa"].encode()),
            (3, assembly["model_repo"].encode()),
            (4, assembly["model_rev"].encode()),
            (5, model_digest),
            (6, decoder_digest),
            (7, image_digest),
            (8, struct.pack(">Q", assembly["entry"])),
            (9, assembly["abi_digest"]),
            (10, assembly["contract_digest"]),
            (11, assembly["link_policy_digest"]),
            (12, assembly["runtime_policy_digest"]),
        ],
    )

    trust_report = read_json(work / "trust-report.json")
    generic_audit = read_json(work / "generic-audit.json")
    generic_status = int(read_text(work / "generic-audit.status").strip())
    audit = trust_report.get("audit", {})
    trusted = set(audit.get("statement_deps", [])) | set(
        audit.get("untrusted_modules", [])
    )
    if not trusted:
        raise ExportError("trusted-definition report is empty")
    violations = audit.get("violations", [])
    accepted = (
        generic_status == 0
        and generic_audit.get("status") == "proved"
        and not violations
        and not generic_audit.get("details", {}).get("error")
    )
    audit_status = "accepted" if accepted else "review-required"

    kernel_binary, kernel_rev = kernel_identity(root)
    kernel_digest = hash_file(kernel_binary)
    statement = normalized_text(work / "statement.txt", root, work)
    proof = normalized_text(work / "Add.lean", root, work)
    verifier_measurement = hash_bytes(
        read_bytes(Path(__file__)) + b"\0" + read_bytes(root / "tools.lock")
    ).hex()

    normalized_ledger = normalize_value(ledger, root, work)
    normalized_ledger["file"] = "fixtures/aarch64/add.s"
    normalized_ledger["functions"][0]["evidence"]["lean_module"] = "proof/Add.lean"
    artifacts = [
        make_artifact("image/leaf.elf", image),
        make_artifact("image/mutated.elf", read_bytes(work / "mutated.elf")),
        make_artifact("proof/Add.lean", proof),
        make_artifact("statement/statement.txt", statement),
        make_artifact("ledger/prove.json", canonical_json(normalized_ledger)),
        make_artifact(
            "ledger/check.json", normalized_json(work / "check.json", root, work)
        ),
        make_artifact(
            "audit/trust-report.json",
            normalized_json(work / "trust-report.json", root, work),
        ),
        make_artifact(
            "audit/generic-audit.json",
            normalized_json(work / "generic-audit.json", root, work),
        ),
        make_artifact(
            "audit/generic-audit.status", f"{generic_status}\n".encode()
        ),
        make_artifact("runtime/qemu.log", normalized_text(work / "qemu.log", root, work)),
        make_artifact(
            "negative/mutated.log", normalized_text(work / "mutated.log", root, work)
        ),
        make_artifact(
            "negative/missing.log", normalized_text(work / "missing.log", root, work)
        ),
        make_artifact(
            "negative/unsupported.log",
            normalized_text(work / "unsupported.log", root, work),
        ),
        make_artifact("policy/abi.json", policy["abi"]),
        make_artifact("policy/contract.json", policy["contract"]),
        make_artifact("policy/link-policy.json", policy["link-policy"]),
        make_artifact("policy/runtime-policy.json", policy["runtime-policy"]),
        external_artifact(kernel_binary, "kernel/lean"),
    ]
    artifacts.sort(key=lambda artifact: artifact["path"])

    evidence = {
        "assembly_commitment": assembly_commitment,
        "statement_digest": hash_bytes(statement),
        "proof_digest": hash_bytes(proof),
        "image_digest": image_digest,
        "model_digest": model_digest,
        "kernel_name": "Lean",
        "kernel_rev": kernel_rev,
        "kernel_digest": kernel_digest,
        "theorem": ledger_evidence["theorem"],
        "kind": ledger_evidence["kind"],
        "axioms": sorted(ledger_evidence["axioms"]),
        "artifacts": artifacts,
        "verifier_measurement": verifier_measurement,
        "trusted_definitions": sorted(trusted),
        "audit_status": audit_status,
    }
    evidence_digest = digest_fields(
        EVIDENCE_DOMAIN,
        [
            (1, b"asm-proofs.evidence.v1"),
            (2, assembly_commitment),
            (3, evidence["statement_digest"]),
            (4, evidence["proof_digest"]),
            (5, image_digest),
            (6, model_digest),
            (7, b"Lean"),
            (8, kernel_rev.encode()),
            (9, kernel_digest),
            (10, evidence["theorem"].encode()),
            (11, evidence["kind"].encode()),
            (12, string_list(evidence["axioms"])),
            (13, hash_bytes(artifact_list(artifacts))),
            (14, verifier_measurement.encode()),
            (15, string_list(evidence["trusted_definitions"])),
            (16, audit_status.encode()),
        ],
    )

    def hashes_to_hex(value):
        return value.hex() if isinstance(value, bytes) else value

    bundle = {
        "schema_version": 1,
        "assembly": {key: hashes_to_hex(value) for key, value in assembly.items()},
        "assembly_commitment": assembly_commitment.hex(),
        "evidence": {
            key: (
                [artifact_json(artifact) for artifact in artifacts]
                if key == "artifacts"
                else hashes_to_hex(value)
            )
            for key, value in evidence.items()
        },
        "evidence_digest": evidence_digest.hex(),
    }
    assert_portable(bundle, root, work)
    write_json(output / "evidence.json", bundle)
    write_bytes(output / "assembly-commitment.txt", (assembly_commitment.hex() + "\n").encode())
    write_bytes(output / "evidence-digest.txt", (evidence_digest.hex() + "\n").encode())
    return {
        "assembly_commitment": assembly_commitment.hex(),
        "evidence_digest": evidence_digest.hex(),
        "audit_status": audit_status,
        "output": str(output),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--self-test", type=Path)
    arguments = parser.parse_args()
    if arguments.self_test:
        self_test(arguments.self_test)
        print("PASS: canonical self-test")
        return
    if not arguments.root or not arguments.work or not arguments.output:
        parser.error("--root, --work, and --output are required")
    try:
        summary = export(arguments.root, arguments.work, arguments.output)
    except (ExportError, ValueError, KeyError, tomllib.TOMLDecodeError) as error:
        raise SystemExit(f"export failed: {error}") from error
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
