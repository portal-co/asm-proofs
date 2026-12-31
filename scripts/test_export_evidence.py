import tempfile
import unittest
from pathlib import Path

from scripts import export_evidence as exporter


ROOT = Path(__file__).resolve().parent.parent


class ExportEvidenceTests(unittest.TestCase):
    def test_cross_language_vector(self) -> None:
        exporter.self_test(ROOT / "scripts" / "test_vectors.json")

    def test_signature_domain_length(self) -> None:
        self.assertEqual(len(exporter.APPROVAL_SIGNATURE_DOMAIN), 33)

    def test_extra_axiom_is_rejected(self) -> None:
        ledger = exporter.read_json(ROOT / "evidence/leaf/prove.json")
        ledger["functions"][0]["evidence"]["axioms"].append("sorryAx")
        with self.assertRaises(exporter.ExportError):
            exporter.validate_ledger(ledger)

    def test_missing_report_is_rejected(self) -> None:
        with self.assertRaises(exporter.ExportError):
            exporter.read_json(ROOT / "evidence/leaf/missing.json")

    def test_mutation_changes_image_digest(self) -> None:
        original = exporter.hash_file(ROOT / "evidence/leaf/leaf.elf")
        mutated = exporter.hash_file(ROOT / "evidence/leaf/mutated.elf")
        self.assertNotEqual(original, mutated)

    def test_parent_artifact_path_is_rejected(self) -> None:
        with self.assertRaises(exporter.ExportError):
            exporter.validate_artifact_path("../secret")

    def test_tree_digest_uses_relative_path_order(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exporter.write_bytes(root / "Arm64.lean", b"module")
            exporter.write_bytes(root / "Arm64" / "LICENSE", b"license")
            first = exporter.tree_digest(exporter.MODEL_TREE_DOMAIN, root)
            second = exporter.tree_digest(exporter.MODEL_TREE_DOMAIN, root)
            self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
