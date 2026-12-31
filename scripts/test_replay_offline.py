import unittest
from pathlib import Path

from scripts import export_evidence as exporter
from scripts import replay_offline as replay


ROOT = Path(__file__).resolve().parent.parent


class ReplayOfflineTests(unittest.TestCase):
    def test_mutate_proof_changes_exactly_one_word(self) -> None:
        source = exporter.read_bytes(ROOT / "lean/AsmProofs/Leaf.lean")
        mutated = replay.mutate_proof(source)
        self.assertNotEqual(source, mutated)
        self.assertEqual(source.count(b"0x8b010000#32"), 1)
        self.assertEqual(mutated.count(b"0xcb010000#32"), 1)
        self.assertEqual(len(source), len(mutated))

    def test_mutate_proof_rejects_unexpected_source(self) -> None:
        with self.assertRaises(exporter.ExportError):
            replay.mutate_proof(b"not a proof module")

    def test_missing_bundle_is_rejected(self) -> None:
        with self.assertRaises(exporter.ExportError):
            exporter.read_json(ROOT / "evidence/portable/missing.json")


if __name__ == "__main__":
    unittest.main()
