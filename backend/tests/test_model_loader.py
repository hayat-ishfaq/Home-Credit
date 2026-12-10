import json
import tempfile
import unittest
from pathlib import Path

from backend.app.services.model_loader import ModelLoader, ModelLoadError, sha256_file


class ModelLoaderTests(unittest.TestCase):
    def test_sha256_is_deterministic(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "artifact.pkl"
            path.write_bytes(b"creditlens")

            self.assertEqual(sha256_file(path), sha256_file(path))
            self.assertEqual(len(sha256_file(path)), 64)

    def test_model_metadata_requires_a_nonblank_version(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model_dir = Path(temporary_directory)
            (model_dir / "metadata.json").write_text(
                json.dumps({"variants": {}}),
                encoding="utf-8",
            )
            (model_dir / "checksums.sha256").write_text("", encoding="utf-8")

            with self.assertRaisesRegex(ModelLoadError, "valid version"):
                ModelLoader(model_dir).load()

    def test_project_artifacts_load_with_valid_checksums(self):
        project_root = Path(__file__).resolve().parents[2]
        loader = ModelLoader(project_root / "models" / "v1")

        loaded = loader.load()

        self.assertEqual(set(loaded), {"standard", "thin_file"})
        with self.assertRaisesRegex(ValueError, "Unknown model variant"):
            loader.get("unknown")


if __name__ == "__main__":
    unittest.main()
