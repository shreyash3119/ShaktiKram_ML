"""Fold-specific preprocessing contracts for Model 2 Phase E.

Supports:
  - Training-fold-only median imputation.
  - Missingness indicator generation where applicable.
  - Training-fold-only standard scaling for regularized linear/ordinal models.
  - Native missing-value preservation for compatible tree models.
  - Training-fold-derived empirical ordinal support and provisional prediction bounds.

Strict isolation:
  - Transformations NEVER accept validation or test data during `fit(...)`.
  - PMData native scale semantics remain distinct from eligible observed training
    ranges; zero-value semantics are explicitly marked unresolved.
  - No ML model training occurs in this module.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import pandas as pd

from .data_loader import assert_no_forbidden_predictors

PreprocessingMode = Literal["linear_scaled", "linear_unscaled", "native_nan"]


class PreprocessingLeakageError(ValueError):
    """Raised on any attempt to fit preprocessing outside training-fold scope or misuse state."""


@dataclass(frozen=True)
class EmpiricalOrdinalSupport:
    """Training-fold-derived ordinal category support and provisional bounds.

    Never derived from validation, test, or pooled eligible ranges.
    """

    fold_id: str
    track: str
    target_id: str
    native_scale: tuple[float, float]
    observed_categories: tuple[float, ...]
    empirical_min: float
    empirical_max: float
    zero_semantics_established: bool
    bounds_status: str

    def clip_prediction_provisional(self, values: np.ndarray) -> np.ndarray:
        """Clip display predictions to training-fold empirical support (no extrapolation)."""
        return np.clip(values, self.empirical_min, self.empirical_max)


def derive_empirical_ordinal_support(
    y_train: pd.Series | np.ndarray,
    *,
    fold_id: str,
    track: str,
    target_id: str,
    native_scale: tuple[float, float],
    zero_semantics_established: bool,
    validation_or_test_seen: bool = False,
) -> EmpiricalOrdinalSupport:
    """Compute ordinal category support and provisional bounds strictly from y_train."""
    if validation_or_test_seen:
        raise PreprocessingLeakageError(
            f"{fold_id}: empirical ordinal support cannot use validation or test labels."
        )
    arr = np.asarray(y_train, dtype=float)
    valid = arr[np.isfinite(arr)]
    if valid.size == 0:
        raise PreprocessingLeakageError(f"{fold_id}: y_train contains zero finite target values.")
    cats = tuple(float(c) for c in np.unique(valid))
    status = (
        "empirical_provisional_zero_semantics_unresolved"
        if not zero_semantics_established
        else "training_fold_empirical_support"
    )
    return EmpiricalOrdinalSupport(
        fold_id=fold_id,
        track=track,
        target_id=target_id,
        native_scale=(float(native_scale[0]), float(native_scale[1])),
        observed_categories=cats,
        empirical_min=float(cats[0]),
        empirical_max=float(cats[-1]),
        zero_semantics_established=bool(zero_semantics_established),
        bounds_status=status,
    )


@dataclass
class FoldPreprocessor:
    """Fold-isolated feature preprocessor strictly fitted on a single training partition."""

    mode: PreprocessingMode
    predictor_cols: tuple[str, ...]
    add_missing_indicators: bool = True
    indicator_policy: Literal["train_missing_only", "all_predictors"] = "train_missing_only"

    _fitted: bool = field(default=False, init=False, repr=False)
    _fold_id: str | None = field(default=None, init=False, repr=False)
    _medians: dict[str, float] = field(default_factory=dict, init=False, repr=False)
    _means: dict[str, float] = field(default_factory=dict, init=False, repr=False)
    _stds: dict[str, float] = field(default_factory=dict, init=False, repr=False)
    _indicator_cols: tuple[str, ...] = field(default=(), init=False, repr=False)
    _output_cols: tuple[str, ...] = field(default=(), init=False, repr=False)
    _fit_row_count: int = field(default=0, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.mode not in ("linear_scaled", "linear_unscaled", "native_nan"):
            raise ValueError(f"Unsupported preprocessing mode '{self.mode}'.")
        assert_no_forbidden_predictors(self.predictor_cols)

    @property
    def is_fitted(self) -> bool:
        return self._fitted

    @property
    def output_columns(self) -> tuple[str, ...]:
        if not self._fitted:
            raise PreprocessingLeakageError("FoldPreprocessor has not been fitted.")
        return self._output_cols

    @property
    def fit_metadata(self) -> dict[str, Any]:
        if not self._fitted:
            raise PreprocessingLeakageError("FoldPreprocessor has not been fitted.")
        return {
            "fold_id": self._fold_id,
            "mode": self.mode,
            "n_input_features": len(self.predictor_cols),
            "n_output_features": len(self._output_cols),
            "indicator_cols": list(self._indicator_cols),
            "fit_row_count": self._fit_row_count,
            "medians": dict(self._medians) if self.mode != "native_nan" else None,
            "means": dict(self._means) if self.mode == "linear_scaled" else None,
            "stds": dict(self._stds) if self.mode == "linear_scaled" else None,
        }

    def fit(
        self,
        X_train: pd.DataFrame,
        *,
        fold_id: str,
        partition: str = "train",
    ) -> "FoldPreprocessor":
        """Fit preprocessing statistics strictly on a training partition."""
        if partition != "train":
            raise PreprocessingLeakageError(
                f"FoldPreprocessor.fit called with partition='{partition}'; only 'train' is allowed."
            )
        if not fold_id or not str(fold_id).strip():
            raise PreprocessingLeakageError("fold_id must be a non-empty string.")
        missing = [c for c in self.predictor_cols if c not in X_train.columns]
        if missing:
            raise PreprocessingLeakageError(f"{fold_id}: missing predictor columns {missing}")
        if len(X_train) == 0:
            raise PreprocessingLeakageError(f"{fold_id}: cannot fit on empty training partition.")

        sub = X_train.loc[:, list(self.predictor_cols)].astype("float64")
        self._fold_id = str(fold_id)
        self._fit_row_count = len(sub)
        self._medians = {}
        self._means = {}
        self._stds = {}

        if self.mode == "native_nan":
            # Preserve native missingness for tree-based candidates
            self._indicator_cols = ()
            self._output_cols = tuple(self.predictor_cols)
            self._fitted = True
            return self

        ind_cols: list[str] = []
        if self.add_missing_indicators:
            for col in self.predictor_cols:
                if self.indicator_policy == "all_predictors" or bool(sub[col].isna().any()):
                    ind_cols.append(col)

        imputed = pd.DataFrame(index=sub.index)
        for col in self.predictor_cols:
            vals = sub[col].to_numpy(dtype=float)
            finite = vals[np.isfinite(vals)]
            if finite.size == 0:
                raise PreprocessingLeakageError(
                    f"{fold_id}: predictor '{col}' is entirely missing in training fold; "
                    "cannot compute training-fold median."
                )
            med = float(np.median(finite))
            self._medians[col] = med
            col_imp = np.where(np.isfinite(vals), vals, med)
            imputed[col] = col_imp

            if self.mode == "linear_scaled":
                mu = float(np.mean(col_imp))
                sd = float(np.std(col_imp, ddof=0))
                # Constant column guard: scale by 1.0 (centered to 0.0) without dividing by zero
                self._means[col] = mu
                self._stds[col] = sd if sd > 0.0 else 1.0

        self._indicator_cols = tuple(ind_cols)
        self._output_cols = tuple(self.predictor_cols) + tuple(
            f"missing__{c}" for c in self._indicator_cols
        )
        self._fitted = True
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Apply fitted training-fold statistics without refitting or inspecting target/batch stats."""
        if not self._fitted:
            raise PreprocessingLeakageError("Call fit(...) strictly on training fold before transform(...).")
        missing = [c for c in self.predictor_cols if c not in X.columns]
        if missing:
            raise PreprocessingLeakageError(f"{self._fold_id}: missing predictor columns in transform: {missing}")

        sub = X.loc[:, list(self.predictor_cols)].astype("float64")
        if self.mode == "native_nan":
            return sub.copy()

        out: dict[str, np.ndarray] = {}
        for col in self.predictor_cols:
            vals = sub[col].to_numpy(dtype=float)
            imp = np.where(np.isfinite(vals), vals, self._medians[col])
            if self.mode == "linear_scaled":
                imp = (imp - self._means[col]) / self._stds[col]
            out[col] = imp

        for col in self._indicator_cols:
            vals = sub[col].to_numpy(dtype=float)
            out[f"missing__{col}"] = (~np.isfinite(vals)).astype("float64")

        return pd.DataFrame(out, index=sub.index, columns=list(self._output_cols))

    def fit_transform(
        self,
        X_train: pd.DataFrame,
        *,
        fold_id: str,
        partition: str = "train",
    ) -> pd.DataFrame:
        return self.fit(X_train, fold_id=fold_id, partition=partition).transform(X_train)
