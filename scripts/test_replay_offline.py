import unittest
from pathlib import Path
from unittest import mock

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

    def test_linux_sudo_network_namespace_fallback(self) -> None:
        with (
            mock.patch.object(replay.platform, "system", return_value="Linux"),
            mock.patch.object(replay.shutil, "which", return_value="/usr/bin/sudo"),
            mock.patch.object(replay.subprocess, "run") as run,
        ):
            run.side_effect = [
                replay.subprocess.CompletedProcess([], 1, stderr=b"denied"),
                replay.subprocess.CompletedProcess([], 0, stderr=b""),
            ]
            prefix, name = replay.sandbox_prefix()
        self.assertEqual(name, "sudo-unshare")
        self.assertEqual(prefix[:2], ["sudo", "-n"])
        self.assertEqual(run.call_count, 2)

    def test_linux_network_prerequisite_fails_closed(self) -> None:
        with (
            mock.patch.object(replay.platform, "system", return_value="Linux"),
            mock.patch.object(replay.shutil, "which", return_value=None),
            mock.patch.object(replay.subprocess, "run") as run,
        ):
            run.return_value = replay.subprocess.CompletedProcess([], 1, stderr=b"denied")
            with self.assertRaises(replay.PrerequisiteError):
                replay.sandbox_prefix()


if __name__ == "__main__":
    unittest.main()
