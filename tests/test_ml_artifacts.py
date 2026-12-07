import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from src.ml.model_artifacts import (
    _preserve_existing_thin_variant,
    verify_checksum_manifest,
)


class ModelArtifactTests(unittest.TestCase):
    def test_checksum_manifest_accepts_matching_file_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model_path = Path(temporary_directory) / "standard.pkl"
            manifest_path = Path(temporary_directory) / "checksums.sha256"
            model_path.write_bytes(b"trusted project model")
            digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
            manifest_path.write_text(f"{digest}  {model_path.name}\n", encoding="utf-8")

            self.assertEqual(verify_checksum_manifest(model_path, manifest_path), digest)

            model_path.write_bytes(b"changed model")
            with self.assertRaisesRegex(ValueError, "SHA-256 verification failed"):
                verify_checksum_manifest(model_path, manifest_path)

    def test_existing_thin_file_variant_is_preserved_and_verified(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model_dir = Path(temporary_directory)
            metadata_path = model_dir / "metadata.json"
            manifest_path = model_dir / "checksums.sha256"
            thin_model_path = model_dir / "thin_file.pkl"
            thin_model_path.write_bytes(b"thin-file model")
            thin_hash = hashlib.sha256(thin_model_path.read_bytes()).hexdigest()
            source_hash = "source-hash"
            split_hash = "split-hash"
            thin_variant = {"sha256": thin_hash, "model": "xgboost"}
            metadata_path.write_text(
                json.dumps(
                    {
                        "source_sha256": source_hash,
                        "split_indices_sha256": split_hash,
                        "variants": {"thin_file": thin_variant},
                    }
                ),
                encoding="utf-8",
            )
            manifest_path.write_text(
                f"{thin_hash}  {thin_model_path.name}\n",
                encoding="utf-8",
            )

            preserved_metadata, preserved_hash = _preserve_existing_thin_variant(
                model_dir,
                metadata_path,
                manifest_path,
                source_hash,
                split_hash,
            )

            self.assertEqual(preserved_metadata, thin_variant)
            self.assertEqual(preserved_hash, thin_hash)

            thin_model_path.write_bytes(b"tampered model")
            with self.assertRaisesRegex(ValueError, "SHA-256 verification failed"):
                _preserve_existing_thin_variant(
                    model_dir,
                    metadata_path,
                    manifest_path,
                    source_hash,
                    split_hash,
                )


if __name__ == "__main__":
    unittest.main()
