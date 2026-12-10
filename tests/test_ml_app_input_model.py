import unittest

import pandas as pd

from src.ml.app_input_model import (
    APP_INPUT_FEATURES,
    FEATURES_BY_VARIANT,
    select_app_input_features,
)


class AppInputModelTests(unittest.TestCase):
    def test_selected_field_set_and_thin_file_variant(self):
        self.assertEqual(len(APP_INPUT_FEATURES), 14)
        self.assertEqual(len(set(APP_INPUT_FEATURES)), 14)
        self.assertIn("DAYS_BIRTH", APP_INPUT_FEATURES)
        self.assertIn("CODE_GENDER", APP_INPUT_FEATURES)
        self.assertEqual(len(FEATURES_BY_VARIANT["thin_file"]), 13)
        self.assertNotIn("EXT_SOURCE_1", FEATURES_BY_VARIANT["thin_file"])
        self.assertFalse({"EXT_SOURCE_2", "EXT_SOURCE_3"} & set(APP_INPUT_FEATURES))

    def test_selects_features_in_declared_order(self):
        frame = pd.DataFrame(
            {
                feature: [index]
                for index, feature in reversed(list(enumerate(APP_INPUT_FEATURES)))
            }
        )

        selected = select_app_input_features(frame, "standard")

        self.assertEqual(selected.columns.tolist(), list(APP_INPUT_FEATURES))
        self.assertEqual(
            select_app_input_features(frame, "thin_file").columns.tolist(),
            list(FEATURES_BY_VARIANT["thin_file"]),
        )

    def test_rejects_unknown_variant_and_missing_fields(self):
        with self.assertRaisesRegex(ValueError, "Unknown app-input model variant"):
            select_app_input_features(pd.DataFrame(), "unexpected")
        with self.assertRaisesRegex(ValueError, "missing selected fields"):
            select_app_input_features(pd.DataFrame({"AMT_CREDIT": [1]}), "standard")


if __name__ == "__main__":
    unittest.main()
