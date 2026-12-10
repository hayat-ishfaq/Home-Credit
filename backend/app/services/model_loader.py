"""Trusted loading and checksum verification for CreditLens model artifacts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import joblib


class ModelLoadError(RuntimeError):
    """Raised when model artifacts cannot be safely loaded."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class ModelLoader:
    """Load verified standard and thin-file model pipelines."""

    def __init__(self, model_dir: Path):
        self.model_dir = model_dir
        self.metadata_path = model_dir / "metadata.json"
        self.manifest_path = model_dir / "checksums.sha256"
        self.metadata: dict[str, Any] | None = None
        self.models: dict[str, Any] = {}

    def load(self) -> dict[str, Any]:
        required = (self.metadata_path, self.manifest_path)
        for path in required:
            if not path.is_file():
                raise ModelLoadError(f"Required model file not found: {path.name}")

        try:
            metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ModelLoadError("Model metadata is not valid JSON.") from exc

        version = metadata.get("version")
        if not isinstance(version, str) or not version.strip():
            raise ModelLoadError("Model metadata does not contain a valid version.")

        manifest: dict[str, str] = {}
        for line in self.manifest_path.read_text(encoding="utf-8").splitlines():
            parts = line.split(maxsplit=1)
            if len(parts) == 2:
                manifest[parts[1].strip().lstrip("*")] = parts[0].lower()

        variants = metadata.get("variants")
        if not isinstance(variants, dict):
            raise ModelLoadError("Model metadata does not contain registered variants.")

        loaded: dict[str, Any] = {}
        for variant_name in ("standard", "thin_file"):
            variant = variants.get(variant_name)
            if not isinstance(variant, dict):
                raise ModelLoadError(f"Metadata is missing the {variant_name} variant.")
            filename = variant.get("artifact_file")
            if filename not in ("standard.pkl", "thin_file.pkl"):
                raise ModelLoadError(f"Invalid artifact filename for {variant_name}.")

            artifact_path = self.model_dir / filename
            if not artifact_path.is_file():
                raise ModelLoadError(f"Model artifact not found: {filename}")
            actual_hash = sha256_file(artifact_path)
            manifest_hash = manifest.get(filename)
            metadata_hash = variant.get("sha256")
            if manifest_hash is None:
                raise ModelLoadError(f"Checksum manifest lacks {filename}.")
            if actual_hash != manifest_hash:
                raise ModelLoadError(f"Checksum mismatch for {filename}.")
            if metadata_hash != actual_hash:
                raise ModelLoadError(f"Metadata checksum mismatch for {filename}.")

            try:
                loaded[variant_name] = joblib.load(artifact_path)
            except Exception as exc:
                raise ModelLoadError(f"Unable to load {filename}.") from exc

        self.metadata = metadata
        self.models = loaded
        return loaded

    def get(self, variant: str = "standard") -> Any:
        if variant not in ("standard", "thin_file"):
            raise ValueError("Unknown model variant.")
        if not self.models:
            self.load()
        return self.models[variant]
