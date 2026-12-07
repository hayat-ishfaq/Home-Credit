import unittest

from sklearn.model_selection import ParameterGrid

from src.ml.model_selection import build_searches


class ModelSelectionTests(unittest.TestCase):
    def test_every_model_gets_three_candidate_parameter_sets(self):
        searches = build_searches()

        self.assertEqual(
            {name: len(list(ParameterGrid(parameters))) for name, (_, parameters) in searches.items()},
            {
                "logistic_regression": 3,
                "lightgbm": 3,
                "xgboost": 3,
            },
        )
        self.assertTrue(
            all(
                "preprocessing" in pipeline.named_steps
                and "classifier" in pipeline.named_steps
                for pipeline, _ in searches.values()
            )
        )


if __name__ == "__main__":
    unittest.main()
