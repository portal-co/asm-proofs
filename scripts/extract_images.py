#!/usr/bin/env python3
"""Extract and validate the original and mutated images embedded in a bundle."""

import argparse
import base64
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import export_evidence as exporter


def extract_images(bundle_path: Path, output: Path) -> dict[str, Path]:
    bundle = exporter.read_json(bundle_path)
    artifacts = bundle["evidence"]["artifacts"]
    extracted = {}
    for logical_path in ["image/leaf.elf", "image/mutated.elf"]:
        matches = [item for item in artifacts if item["path"] == logical_path]
        if len(matches) != 1 or "content_b64" not in matches[0]:
            raise exporter.ExportError(f"missing embedded image: {logical_path}")
        artifact = matches[0]
        try:
            content = base64.b64decode(artifact["content_b64"], validate=True)
        except ValueError as error:
            raise exporter.ExportError(f"invalid image base64: {logical_path}") from error
        if exporter.hash_bytes(content).hex() != artifact["digest"]:
            raise exporter.ExportError(f"image digest mismatch: {logical_path}")
        if len(content) != artifact["size"]:
            raise exporter.ExportError(f"image size mismatch: {logical_path}")
        destination = output / Path(logical_path).name
        exporter.write_bytes(destination, content)
        extracted[logical_path] = destination
    return extracted


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    try:
        extracted = extract_images(arguments.bundle, arguments.output)
    except (exporter.ExportError, KeyError, ValueError) as error:
        raise SystemExit(f"image extraction failed: {error}") from error
    for logical_path, destination in extracted.items():
        print(f"{logical_path}: {destination}")


if __name__ == "__main__":
    main()
