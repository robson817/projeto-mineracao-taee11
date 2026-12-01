import unittest

import numpy as np
import pandas as pd

from src.data_pipeline import CORE_FEATURE_COLUMNS, FEATURE_COLUMNS
from src.modeling import evaluate_models


class EvaluateModelsTests(unittest.TestCase):
    def test_evaluation_purges_training_targets_that_reach_the_test_period(self):
        size = 64
        rng = np.random.default_rng(42)
        dataset = pd.DataFrame(
            {column: rng.normal(size=size) for column in FEATURE_COLUMNS}
        )
        dataset["filing_date"] = pd.date_range("2011-05-15", periods=size, freq="80D")
        dataset["price_start_date"] = (
            dataset["filing_date"] + pd.Timedelta(days=1)
        ).map(lambda value: pd.bdate_range(value, periods=1)[0])
        dataset["price_end_date"] = dataset["price_start_date"].map(
            lambda value: pd.bdate_range(value, periods=64)[-1]
        )
        dataset["target_up"] = np.tile([0, 1], size // 2)

        result = evaluate_models(dataset)
        current_features_result = evaluate_models(
            dataset,
            feature_columns=CORE_FEATURE_COLUMNS,
        )

        self.assertLess(result["n_train"], int(size * 0.8))
        self.assertEqual(result["n_test"], size - int(size * 0.8))
        self.assertEqual(result["feature_columns"], FEATURE_COLUMNS)
        self.assertEqual(
            current_features_result["feature_columns"],
            CORE_FEATURE_COLUMNS,
        )
        self.assertEqual(
            list(result["test_predictions"]["filing_date"]),
            sorted(result["test_predictions"]["filing_date"]),
        )


if __name__ == "__main__":
    unittest.main()
