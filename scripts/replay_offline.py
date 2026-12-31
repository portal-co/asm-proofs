#!/usr/bin/env python3
"""Replay portable evidence from clean sources with network access denied."""

import argparse
import base64
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import export_evidence as exporter


class PrerequisiteError(exporter.ExportError):
    """A required offline-test capability is unavailable."""


def mutate_proof(source: bytes) -> bytes:
    original = b"0x8b010000#32"
    mutated = b"0xcb010000#32"
    if source.count(original) != 1:
        raise exporter.ExportError("expected exactly one add instruction word")
    return source.replace(original, mutated, 1)


def ignore_build_state(_directory: str, names: list[str]) -> set[str]:
    return {
        name
        for name in names
        if name in {".git", ".lake", ".build", "target", "__pycache__", ".DS_Store"}
    }


def copy_source(source: Path, destination: Path) -> None:
    if not source.is_dir():
        raise exporter.ExportError(f"missing source directory: {source}")
    try:
        shutil.copytree(
            source, destination, ignore=ignore_build_state, symlinks=True
        )
    except OSError as error:
        raise exporter.ExportError(f"unable to copy {source}: {error}") from error
    try:
        symlinks = [path for path in destination.rglob("*") if path.is_symlink()]
    except OSError as error:
        raise exporter.ExportError(f"unable to inspect {destination}: {error}") from error
    if symlinks:
        raise exporter.ExportError(f"source copy contains symlinks: {symlinks[:3]}")
    for name in [".git", ".lake", ".build", "target"]:
        if (destination / name).exists():
            raise exporter.ExportError(f"producer state copied: {destination / name}")


def artifact_content(bundle: dict[str, Any], path: str) -> bytes:
    artifacts = bundle["evidence"]["artifacts"]
    matches = [artifact for artifact in artifacts if artifact["path"] == path]
    if len(matches) != 1 or "content_b64" not in matches[0]:
        raise exporter.ExportError(f"missing embedded artifact: {path}")
    try:
        content = base64.b64decode(matches[0]["content_b64"], validate=True)
    except ValueError as error:
        raise exporter.ExportError(f"invalid artifact base64 for {path}") from error
    if exporter.hash_bytes(content).hex() != matches[0]["digest"]:
        raise exporter.ExportError(f"artifact digest mismatch: {path}")
    if len(content) != matches[0]["size"]:
        raise exporter.ExportError(f"artifact size mismatch: {path}")
    return content


def prepare_sources(root: Path, bundle_path: Path, clean: Path) -> dict[str, Any]:
    bundle = exporter.read_json(bundle_path)
    if bundle.get("schema_version") != 1:
        raise exporter.ExportError("unsupported bundle schema")
    copy_source(root / "lean", clean / "lean")
    copy_source(
        root / ".upstream/NoCompiler", clean / "vendor/NoCompiler"
    )
    exporter.write_bytes(
        clean / "evidence/portable/evidence.json", exporter.read_bytes(bundle_path)
    )

    assembly = bundle["assembly"]
    model_root = clean / "vendor/NoCompiler/lean/isa/aarch64/Arm64/Trusted/ISA"
    decoder_root = clean / "vendor/NoCompiler/lean/isa/aarch64"
    if exporter.tree_digest(exporter.MODEL_TREE_DOMAIN, model_root).hex() != assembly[
        "model_digest"
    ]:
        raise exporter.ExportError("model tree digest mismatch")
    if exporter.tree_digest(exporter.DECODER_TREE_DOMAIN, decoder_root).hex() != assembly[
        "decoder_digest"
    ]:
        raise exporter.ExportError("decoder tree digest mismatch")

    proof = artifact_content(bundle, "proof/Add.lean")
    if exporter.hash_bytes(proof).hex() != bundle["evidence"]["proof_digest"]:
        raise exporter.ExportError("proof digest mismatch")
    if proof != exporter.read_bytes(clean / "lean/AsmProofs/Leaf.lean"):
        raise exporter.ExportError("clean Lean source differs from the proof artifact")
    image = artifact_content(bundle, "image/leaf.elf")
    if exporter.hash_bytes(image).hex() != assembly["image_digest"]:
        raise exporter.ExportError("image digest mismatch")
    if exporter.hash_bytes(image).hex() != bundle["evidence"]["image_digest"]:
        raise exporter.ExportError("evidence image digest mismatch")

    lakefile = b'''name = "asm-proofs"
version = "0.0.1"
defaultTargets = ["AsmProofs"]

[[require]]
name = "nocompiler"
path = "../vendor/NoCompiler/lean"

[[lean_lib]]
name = "AsmProofs"
roots = ["AsmProofs"]
globs = ["AsmProofs.+"]
'''
    exporter.write_bytes(clean / "lean/lakefile.toml", lakefile)
    try:
        (clean / "lean/lake-manifest.json").unlink(missing_ok=True)
    except OSError as error:
        raise exporter.ExportError(f"unable to remove inherited manifest: {error}") from error
    return bundle


def sandbox_prefix() -> tuple[list[str], str]:
    system = platform.system()
    if system == "Darwin":
        return [
            "sandbox-exec",
            "-p",
            "(version 1)(allow default)(deny network-outbound)",
        ], "sandbox-exec"
    if system != "Linux":
        raise PrerequisiteError(f"no offline sandbox for {system}")

    attempts: list[tuple[list[str], str]] = [
        (["unshare", "--user", "--map-root-user", "--net"], "unshare-user")
    ]
    if shutil.which("sudo"):
        attempts.append(
            (
                [
                    "sudo",
                    "-n",
                    "env",
                    f"PATH={os.environ.get('PATH', '')}",
                    f"HOME={os.environ.get('HOME', '')}",
                    "unshare",
                    "--net",
                ],
                "sudo-unshare",
            )
        )

    errors = []
    for prefix, name in attempts:
        try:
            result = subprocess.run(
                prefix + ["true"], capture_output=True, timeout=10, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            errors.append(f"{name}: {error}")
            continue
        if result.returncode == 0:
            return prefix, name
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        errors.append(f"{name}: {detail}")
    raise PrerequisiteError(
        "network namespace is unavailable; no host fallback: " + "; ".join(errors)
    )


def offline_environment() -> dict[str, str]:
    environment = os.environ.copy()
    environment.update(
        {
            "http_proxy": "http://127.0.0.1:9",
            "https_proxy": "http://127.0.0.1:9",
            "ALL_PROXY": "http://127.0.0.1:9",
            "all_proxy": "http://127.0.0.1:9",
            "NO_PROXY": "",
            "no_proxy": "",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "http.proxy",
            "GIT_CONFIG_VALUE_0": "http://127.0.0.1:9",
        }
    )
    return environment


def run_process(
    arguments: list[str],
    cwd: Path,
    log_path: Path,
    sandbox: list[str],
    timeout: int = 1800,
    check: bool = True,
) -> subprocess.CompletedProcess:
    command = sandbox + arguments
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            env=offline_environment(),
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise exporter.ExportError(f"command timed out: {command[:3]}") from error
    except OSError as error:
        raise exporter.ExportError(f"unable to run {command[:3]}: {error}") from error
    log = (
        b"--- stdout ---\n"
        + (result.stdout or b"")
        + b"\n--- stderr ---\n"
        + (result.stderr or b"")
    )
    exporter.write_bytes(log_path, log)
    if check and result.returncode != 0:
        raise exporter.ExportError(f"command failed; see {log_path}")
    return result


def verify_network_denied(clean: Path, sandbox: list[str]) -> None:
    run_process(
        [sys.executable, "-c", "print('sandbox-ok')"],
        clean,
        clean / "sandbox-check.log",
        sandbox,
        timeout=30,
    )
    result = run_process(
        [
            sys.executable,
            "-c",
            "import socket; s=socket.socket(); s.settimeout(2); s.connect(('127.0.0.1', 9))",
        ],
        clean,
        clean / "network-check.log",
        sandbox,
        timeout=30,
        check=False,
    )
    if result.returncode == 0:
        raise exporter.ExportError("network sandbox allowed a loopback connection")


def replay(root: Path, bundle_path: Path, work: Path) -> dict[str, Any]:
    root = root.resolve()
    bundle_path = bundle_path.resolve()
    try:
        work.mkdir(parents=True, exist_ok=True)
        clean = Path(tempfile.mkdtemp(prefix="asm-proofs-replay-", dir=work))
    except OSError as error:
        raise exporter.ExportError(f"unable to create replay directory: {error}") from error
    print(f"replay directory: {clean}")

    run_process(
        [str(root / "scripts/verify-bundle.sh"), str(bundle_path)],
        root,
        clean / "bundle-verify.log",
        [],
        timeout=300,
    )
    bundle = prepare_sources(root, bundle_path, clean)
    sandbox, isolation = sandbox_prefix()
    verify_network_denied(clean, sandbox)

    run_process(
        ["lake", "update"], clean / "lean", clean / "lake-update.log", sandbox, 300
    )
    run_process(
        ["lake", "--no-cache", "build"],
        clean / "lean",
        clean / "replay-build.log",
        sandbox,
        1800,
    )
    build_log = exporter.read_text(clean / "replay-build.log")
    if "Build completed successfully" not in build_log:
        raise exporter.ExportError("clean Lean build did not complete")

    statement_result = run_process(
        ["lake", "env", "lean", "AsmProofs/Statement.lean"],
        clean / "lean",
        clean / "statement.log",
        sandbox,
        300,
    )
    statement = statement_result.stdout or b""
    exporter.write_bytes(clean / "statement.txt", statement)
    statement_digest = exporter.hash_bytes(statement).hex()
    if statement_digest != bundle["evidence"]["statement_digest"]:
        raise exporter.ExportError("replayed statement digest mismatch")

    audit_result = run_process(
        ["lake", "env", "lean", "AsmProofs/Audit.lean"],
        clean / "lean",
        clean / "audit.log",
        sandbox,
        300,
    )
    audit = (audit_result.stdout or b"").decode("utf-8", errors="replace")
    if "depends on axioms: [propext, Classical.choice, Quot.sound]" not in audit:
        raise exporter.ExportError("standard axiom audit missing")
    for forbidden in ["sorryAx", "Lean.ofReduceBool", "Lean.trustCompiler"]:
        if forbidden in audit:
            raise exporter.ExportError(f"forbidden axiom in replay: {forbidden}")

    mutated = mutate_proof(exporter.read_bytes(clean / "lean/AsmProofs/Leaf.lean"))
    exporter.write_bytes(clean / "lean/AsmProofs/Mutated.lean", mutated)
    mutation = run_process(
        ["lake", "--no-cache", "build", "AsmProofs.Mutated"],
        clean / "lean",
        clean / "mutation-build.log",
        sandbox,
        300,
        check=False,
    )
    if mutation.returncode == 0:
        raise exporter.ExportError("mutated proof was accepted")
    mutation_log = exporter.read_text(clean / "mutation-build.log")
    if "declaration type mismatch" not in mutation_log:
        raise exporter.ExportError("mutation failed for an unexpected reason")

    return {
        "audit_status": bundle["evidence"]["audit_status"],
        "clean": str(clean),
        "mutation_rejected": True,
        "network_isolation": isolation,
        "statement_digest": statement_digest,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    arguments = parser.parse_args()
    try:
        summary = replay(arguments.root, arguments.bundle, arguments.work)
    except PrerequisiteError as error:
        raise SystemExit(f"PREREQUISITE MISSING: {error}") from error
    except (exporter.ExportError, OSError, ValueError, KeyError) as error:
        raise SystemExit(f"replay failed: {error}") from error
    import json

    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
