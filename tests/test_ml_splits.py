import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.ml.splits import create_stratified_split, save_split_indices


class StratifiedSplitTests(unittest.TestCase):
    def test_split_is_reproducible_disjoint_and_preserves_class_ratio(self):
        target = np.array([0] * 920 + [1] * 80)
        train_a, test_a = create_stratified_split(target, random_seed=17)
        train_b, test_b = create_stratified_split(target, random_seed=17)

        np.testing.assert_array_equal(train_a, train_b)
        np.testing.assert_array_equal(test_a, test_b)
        self.assertEqual(len(train_a), 800)
        self.assertEqual(len(test_a), 200)
        self.assertEqual(set(target[train_a]), {0, 1})
        self.assertEqual(set(target[test_a]), {0, 1})
        self.assertAlmostEqual(target[train_a].mean(), target.mean(), places=2)
        self.assertAlmostEqual(target[test_a].mean(), target.mean(), places=2)
        self.assertEqual(np.intersect1d(train_a, test_a).size, 0)

    def test_split_validates_target_and_test_fraction(self):
        with self.assertRaisesRegex(ValueError, "one-dimensional"):
            create_stratified_split(np.array([[0, 1], [1, 0]]))
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            create_stratified_split([0, 1], test_size=1)
        with self.assertRaisesRegex(ValueError, "at least two"):
            create_stratified_split([0, 0, 0])

    def test_save_persists_only_indices_and_reproducibility_metadata(self):
        target = np.array([0] * 92 + [1] * 8)
        train, test = create_stratified_split(target, random_seed=19)
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = Path(temporary_directory) / "application_train.csv"
            source.write_text("TARGET\n0\n1\n", encoding="utf-8")
            indices_path, metadata_path = save_split_indices(
                train,
                test,
                target=target,
                source_path=source,
                output_dir=Path(temporary_directory) / "split",
                random_seed=19,
            )

            with np.load(indices_path) as saved:
                np.testing.assert_array_equal(saved["train_indices"], train)
                np.testing.assert_array_equal(saved["test_indices"], test)
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["random_seed"], 19)
            self.assertEqual(metadata["row_count"], 100)
            self.assertEqual(metadata["train_row_count"], 80)
            self.assertEqual(metadata["test_row_count"], 20)
            self.assertEqual(len(metadata["source_sha256"]), 64)
            self.assertEqual(len(metadata["split_indices_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
