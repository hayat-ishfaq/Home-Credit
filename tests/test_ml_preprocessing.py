import unittest

import numpy as np
import pandas as pd
from sklearn.base import clone

from src.ml.preprocessing import (
    ApplicationFeatureCleaner,
    build_preprocessor,
    exclude_external_scores,
    prepare_features_target,
)
from src.ml.splits import create_stratified_split


class ApplicationPreprocessingTests(unittest.TestCase):
    def setUp(self):
        self.features = pd.DataFrame(
            {
                "DAYS_BIRTH": [-10957, -14610, -18262, -21915, -25567, -29220],
                "DAYS_EMPLOYED": [-365, 365243, -730, -1095, -1460, -1825],
                "AMT_INCOME_TOTAL": [100000.0, 120000.0, np.nan, 90000.0, 150000.0, 110000.0],
                "CODE_GENDER": ["F", "M", "XNA", "F", "M", "F"],
            }
        )

    def test_feature_target_helper_excludes_identifier_and_target(self):
        frame = self.features.assign(SK_ID_CURR=np.arange(6), TARGET=[0, 1, 0, 0, 1, 0])
        X, y = prepare_features_target(frame)

        self.assertNotIn("TARGET", X.columns)
        self.assertNotIn("SK_ID_CURR", X.columns)
        self.assertEqual(y.tolist(), [0, 1, 0, 0, 1, 0])

    def test_thin_file_features_remove_only_external_scores(self):
        frame = self.features.assign(
            EXT_SOURCE_1=[0.1] * 6,
            EXT_SOURCE_2=[0.2] * 6,
            EXT_SOURCE_3=[0.3] * 6,
        )

        thin_features = exclude_external_scores(frame)

        self.assertTrue(set(("EXT_SOURCE_1", "EXT_SOURCE_2", "EXT_SOURCE_3")).isdisjoint(thin_features.columns))
        self.assertEqual(set(thin_features.columns), set(self.features.columns))
        self.assertEqual(len(frame.columns), len(thin_features.columns) + 3)

    def test_cleaner_replaces_sentinel_converts_day_counts_and_does_not_mutate_input(self):
        original = self.features.copy(deep=True)
        cleaner = ApplicationFeatureCleaner().fit(self.features)
        cleaned = cleaner.transform(self.features)

        self.assertTrue(self.features.equals(original))
        self.assertAlmostEqual(cleaned.loc[0, "AGE_YEARS"], 30.0, places=1)
        self.assertAlmostEqual(cleaned.loc[0, "EMPLOYED_YEARS"], 1.0, places=2)
        self.assertTrue(np.isnan(cleaned.loc[1, "EMPLOYED_YEARS"]))
        self.assertEqual(cleaned.loc[1, "DAYS_EMPLOYED_ANOMALY"], 1)
        self.assertTrue(pd.isna(cleaned.loc[2, "CODE_GENDER"]))

    def test_preprocessor_fits_and_transforms_training_features(self):
        preprocessor = clone(build_preprocessor())
        transformed = preprocessor.fit_transform(self.features)

        self.assertEqual(transformed.shape[0], len(self.features))
        self.assertGreater(transformed.shape[1], self.features.shape[1])
        self.assertTrue(np.isfinite(transformed.toarray() if hasattr(transformed, "toarray") else transformed).all())

    def test_held_out_values_do_not_change_fitted_preprocessing(self):
        training = self.features.drop(index=1)
        held_out = self.features.iloc[[1]].copy()
        held_out.loc[:, "AMT_INCOME_TOTAL"] = 999_000_000.0
        held_out.loc[:, "CODE_GENDER"] = "UNSEEN"

        preprocessor = build_preprocessor().fit(training)
        numeric_imputer = (
            preprocessor.named_steps["column_transformer"]
            .named_transformers_["numeric"]
            .named_steps["imputer"]
        )
        categorical_encoder = (
            preprocessor.named_steps["column_transformer"]
            .named_transformers_["categorical"]
            .named_steps["one_hot"]
        )
        training_medians = numeric_imputer.statistics_.copy()
        training_categories = [category.copy() for category in categorical_encoder.categories_]

        transformed = preprocessor.transform(held_out)

        np.testing.assert_array_equal(numeric_imputer.statistics_, training_medians)
        for actual, expected in zip(categorical_encoder.categories_, training_categories):
            np.testing.assert_array_equal(actual, expected)
        self.assertEqual(transformed.shape[0], 1)

    def test_cleaner_rejects_reordered_features(self):
        cleaner = ApplicationFeatureCleaner().fit(self.features)
        with self.assertRaisesRegex(ValueError, "columns or their order"):
            cleaner.transform(self.features[self.features.columns[::-1]])


if __name__ == "__main__":
    unittest.main()
