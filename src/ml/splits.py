"""Deterministic stratified train/test split creation and persistence."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd
import sklearn
from sklearn.model_selection import train_test_split

DEFAULT_RANDOM_SEED = 42
DEFAULT_TEST_SIZE = 0.2


def create_stratified_split(
    target: Sequence[int] | pd.Series | np.ndarray,
    *,
    test_size: float = DEFAULT_TEST_SIZE,
    random_seed: int = DEFAULT_RANDOM_SEED,
) -> tuple[np.ndarray, np.ndarray]:
    """Return positional train/test indices stratified by the target."""
    labels = np.asarray(target)
    if labels.ndim != 1:
        raise ValueError("Target must be one-dimensional.")
    if labels.size < 2:
        raise ValueError("At least two labeled rows are required.")
    if pd.isna(labels).any():
        raise ValueError("Target contains missing values.")
    if not 0 < test_size < 1:
        raise ValueError("test_size must be between 0 and 1.")
    classes, class_counts = np.unique(labels, return_counts=True)
    if classes.size < 2:
        raise ValueError("Stratified splitting requires at least two target classes.")
    if class_counts.min() < 2:
        raise ValueError("Each target class must contain at least two rows.")

    positions = np.arange(labels.size, dtype=np.int64)
    train_indices, test_indices = train_test_split(
        positions,
        test_size=test_size,
        random_state=random_seed,
        stratify=labels,
    )
    return train_indices, test_indices


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def save_split_indices(
    train_indices: np.ndarray,
    test_indices: np.ndarray,
    *,
    target: Sequence[int] | pd.Series | np.ndarray,
    source_path: str | Path,
    output_dir: str | Path,
    random_seed: int = DEFAULT_RANDOM_SEED,
    test_size: float = DEFAULT_TEST_SIZE,
) -> tuple[Path, Path]:
    """Persist split positions and provenance metadata without applicant records."""
    labels = np.asarray(target)
    train_indices = np.asarray(train_indices, dtype=np.int64)
    test_indices = np.asarray(test_indices, dtype=np.int64)
    source = Path(source_path)
    output = Path(output_dir)

    if not source.is_file():
        raise FileNotFoundError(f"Split source file not found: {source}")
    combined = np.concatenate((train_indices, test_indices))
    expected = np.arange(labels.size, dtype=np.int64)
    if combined.size != labels.size or not np.array_equal(np.sort(combined), expected):
        raise ValueError("Train and test indices must partition every row exactly once.")
    if np.intersect1d(train_indices, test_indices).size:
        raise ValueError("Train and test indices must not overlap.")

    output.mkdir(parents=True, exist_ok=True)
    indices_path = output / "train_test_indices.npz"
    metadata_path = output / "split_metadata.json"
    np.savez_compressed(
        indices_path,
        train_indices=train_indices,
        test_indices=test_indices,
    )

    train_counts = pd.Series(labels[train_indices]).value_counts().sort_index()
    test_counts = pd.Series(labels[test_indices]).value_counts().sort_index()
    metadata = {
        "source_file": source.name,
        "source_sha256": sha256_file(source),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": int(random_seed),
        "test_size": float(test_size),
        "stratified_on": "TARGET",
        "row_count": int(labels.size),
        "train_row_count": int(train_indices.size),
        "test_row_count": int(test_indices.size),
        "train_target_counts": {str(key): int(value) for key, value in train_counts.items()},
        "test_target_counts": {str(key): int(value) for key, value in test_counts.items()},
        "train_positive_rate": float(np.mean(labels[train_indices] == 1)),
        "test_positive_rate": float(np.mean(labels[test_indices] == 1)),
        "split_indices_sha256": sha256_file(indices_path),
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "scikit_learn_version": sklearn.__version__,
    }
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return indices_path, metadata_path


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    source_path = project_root / "data" / "application_train.csv"
    if not source_path.is_file():
        raise FileNotFoundError(f"Training data not found: {source_path}")

    target = pd.read_csv(source_path, usecols=["TARGET"])["TARGET"]
    train_indices, test_indices = create_stratified_split(target)
    indices_path, metadata_path = save_split_indices(
        train_indices,
        test_indices,
        target=target,
        source_path=source_path,
        output_dir=project_root / "reports" / "splits" / "v1",
    )
    print(f"Saved split indices: {indices_path}")
    print(f"Saved split metadata: {metadata_path}")
    print(f"Train rows: {len(train_indices):,}; test rows: {len(test_indices):,}")


if __name__ == "__main__":
    main()
