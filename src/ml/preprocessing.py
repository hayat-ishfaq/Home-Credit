"""Leakage-safe preprocessing for the Home Credit application table."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils.validation import check_is_fitted

TARGET_COLUMN = "TARGET"
IDENTIFIER_COLUMN = "SK_ID_CURR"
EMPLOYED_SENTINEL = 365243
DAY_COLUMNS = ("DAYS_BIRTH", "DAYS_EMPLOYED")
EXTERNAL_SCORE_COLUMNS = ("EXT_SOURCE_1", "EXT_SOURCE_2", "EXT_SOURCE_3")


def prepare_features_target(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.Series]:
    """Separate the target and remove the applicant identifier from features."""
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("Expected a pandas DataFrame.")
    if TARGET_COLUMN not in frame.columns:
        raise ValueError(f"Required target column {TARGET_COLUMN!r} is missing.")
    if IDENTIFIER_COLUMN not in frame.columns:
        raise ValueError(f"Required identifier column {IDENTIFIER_COLUMN!r} is missing.")

    y = frame[TARGET_COLUMN].copy()
    if y.isna().any():
        raise ValueError(f"Target column {TARGET_COLUMN!r} contains missing values.")
    if not y.isin([0, 1]).all():
        raise ValueError(f"Target column {TARGET_COLUMN!r} must contain only 0 and 1.")

    X = frame.drop(columns=[TARGET_COLUMN, IDENTIFIER_COLUMN]).copy()
    if X.empty:
        raise ValueError("No predictor columns remain after removing target and identifier.")
    return X, y


def exclude_external_scores(X: pd.DataFrame) -> pd.DataFrame:
    """Return a copy without the three EXT_SOURCE predictors."""
    missing_columns = [column for column in EXTERNAL_SCORE_COLUMNS if column not in X.columns]
    if missing_columns:
        raise ValueError(f"Cannot build thin-file features; columns are missing: {missing_columns}")
    return X.drop(columns=list(EXTERNAL_SCORE_COLUMNS)).copy()


class ApplicationFeatureCleaner(BaseEstimator, TransformerMixin):
    """Apply deterministic application-table cleanup without learning statistics."""

    def fit(self, X: pd.DataFrame, y: Any = None) -> ApplicationFeatureCleaner:
        self._validate_input(X)
        self.feature_names_in_ = np.asarray(X.columns, dtype=object)
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        check_is_fitted(self, "feature_names_in_")
        self._validate_input(X)
        if not np.array_equal(np.asarray(X.columns, dtype=object), self.feature_names_in_):
            raise ValueError("Input columns or their order differ from the fitted feature schema.")

        cleaned = X.copy()
        for column in DAY_COLUMNS:
            if column not in cleaned.columns:
                raise ValueError(f"Required day-count feature {column!r} is missing.")
            try:
                values = pd.to_numeric(cleaned[column], errors="raise").astype("float64")
            except (TypeError, ValueError) as error:
                raise ValueError(f"Feature {column!r} must contain numeric day counts.") from error

            if column == "DAYS_EMPLOYED":
                cleaned["DAYS_EMPLOYED_ANOMALY"] = values.eq(EMPLOYED_SENTINEL).astype("int8")
                values = values.mask(values.eq(EMPLOYED_SENTINEL))
                output_column = "EMPLOYED_YEARS"
            else:
                output_column = "AGE_YEARS"

            cleaned[output_column] = -values / 365.25
            cleaned = cleaned.drop(columns=column)

        for column in cleaned.columns:
            if pd.api.types.is_string_dtype(cleaned[column].dtype):
                cleaned[column] = cleaned[column].replace("XNA", np.nan)

        return cleaned

    @staticmethod
    def _validate_input(X: pd.DataFrame) -> None:
        if not isinstance(X, pd.DataFrame):
            raise TypeError("Application preprocessing requires a pandas DataFrame.")
        if X.columns.has_duplicates:
            raise ValueError("Input feature columns must be unique.")


def _numeric_columns(frame: pd.DataFrame) -> list[str]:
    return frame.select_dtypes(include=[np.number]).columns.tolist()


def _categorical_columns(frame: pd.DataFrame) -> list[str]:
    return frame.select_dtypes(include=["object", "string", "category", "bool"]).columns.tolist()


def build_preprocessor() -> Pipeline:
    """Build a cloneable preprocessing pipeline; fit it only on training rows."""
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent", keep_empty_features=True)),
            ("one_hot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    column_transformer = ColumnTransformer(
        transformers=[
            ("numeric", numeric_pipeline, _numeric_columns),
            ("categorical", categorical_pipeline, _categorical_columns),
        ],
        remainder="drop",
        sparse_threshold=1.0,
    )
    return Pipeline(
        steps=[
            ("application_cleaner", ApplicationFeatureCleaner()),
            ("column_transformer", column_transformer),
        ]
    )
