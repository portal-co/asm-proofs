import tempfile
import unittest
from pathlib import Path

from scripts import export_evidence as exporter
from scripts import extract_images as extractor


ROOT = Path(__file__).resolve().parent.parent


class ExtractImagesTests(unittest.TestCase):
    def test_embedded_images_match_their_bundle_digests(self) -> None:
        bundle_path = ROOT / "evidence/portable/evidence.json"
        bundle = exporter.read_json(bundle_path)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            extracted = extractor.extract_images(bundle_path, output)
            original = exporter.read_bytes(extracted["image/leaf.elf"])
            mutated = exporter.read_bytes(extracted["image/mutated.elf"])
        self.assertEqual(
            exporter.hash_bytes(original).hex(), bundle["assembly"]["image_digest"]
        )
        self.assertEqual(
            exporter.hash_bytes(original).hex(), bundle["evidence"]["image_digest"]
        )
        self.assertNotEqual(exporter.hash_bytes(original), exporter.hash_bytes(mutated))

    def test_missing_bundle_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(exporter.ExportError):
                extractor.extract_images(Path(directory) / "missing.json", Path(directory))


if __name__ == "__main__":
    unittest.main()
