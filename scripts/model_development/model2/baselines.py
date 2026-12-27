"""Personal and training-population baselines. Thresholds are caller-configurable."""
from dataclasses import dataclass, replace
from datetime import date
from math import floor
from typing import Literal, Sequence

import numpy as np
import pandas as pd

from .history import CausalHistoryStore

BASELINE_NAMES: tuple[str, ...] = (
    "B0", "B1_median", "B1_mean", "B2_median", "B2_mean", "B3_median", "B3_mean",
)


@dataclass(frozen=True)
class BaselinePrediction:
    value: float | None
    status: str
    n_obs: int
    source_baseline: str
    display_rounded: int | None = None
    last_obs_age_days: int | None = None


def _values(values):
    a = np.asarray(values, dtype=float)
    if a.ndim != 1 or not a.size or not np.isfinite(a).all():
        raise ValueError("Expected a non-empty vector of finite values")
    return a


def unrounded_median(values: Sequence[float]) -> float:
    return float(np.median(_values(values)))


def unrounded_mean(values: Sequence[float]) -> float:
    return float(np.mean(_values(values)))


def _statistic(stat):
    if stat == "mean":
        return unrounded_mean
    if stat == "median":
        return unrounded_median
    raise ValueError("stat must be mean or median")


def _issued(value, count, source, age=None):
    return BaselinePrediction(float(value), "issued", count, source, floor(value + 0.5), age)


def predict_b0_persistence(history_store: CausalHistoryStore, participant_id: str,
                           cutoff_date: str | date, *, max_date_guard: str | date | None = None
                           ) -> BaselinePrediction:
    hist = history_store.get_expanding(participant_id, cutoff_date, max_date_guard=max_date_guard)
    if not hist.count:
        return BaselinePrediction(None, "no_prior_observation", 0, "B0")
    return _issued(hist.values[-1], 1, "B0", (hist.cutoff_date - hist.dates[-1]).days)


def predict_b1_expanding(history_store: CausalHistoryStore, participant_id: str,
                         cutoff_date: str | date, *, stat: Literal["median", "mean"] = "median",
                         min_obs: int = 1, max_date_guard: str | date | None = None
                         ) -> BaselinePrediction:
    statistic = _statistic(stat)
    if min_obs < 1:
        raise ValueError("min_obs must be positive")
    hist = history_store.get_expanding(participant_id, cutoff_date, max_date_guard=max_date_guard)
    source = f"B1_{stat}"
    if hist.count < min_obs:
        return BaselinePrediction(None, "insufficient_history", hist.count, source)
    return _issued(statistic(hist.values), hist.count, source, (hist.cutoff_date - hist.dates[-1]).days)


def predict_b2_window(history_store: CausalHistoryStore, participant_id: str,
                      cutoff_date: str | date, window_days: int, *,
                      stat: Literal["median", "mean"] = "median", min_obs: int = 1,
                      max_date_guard: str | date | None = None, fallback_to_b1: bool = True
                      ) -> BaselinePrediction:
    statistic = _statistic(stat)
    if min(window_days, min_obs) < 1:
        raise ValueError("window_days and min_obs must be positive")
    hist = history_store.get_calendar_window(participant_id, cutoff_date, window_days,
                                             max_date_guard=max_date_guard)
    source = f"B2_{stat}_w{window_days}"
    if hist.count >= min_obs:
        return _issued(statistic(hist.values), hist.count, source, (hist.cutoff_date - hist.dates[-1]).days)
    if fallback_to_b1:
        pred = predict_b1_expanding(history_store, participant_id, cutoff_date, stat=stat,
                                    min_obs=1, max_date_guard=max_date_guard)
        return replace(pred, source_baseline=f"{source}_fallback_B1_{stat}")
    return BaselinePrediction(None, "insufficient_window_history", hist.count, source)


def fit_b3_population(y_train: Sequence[float] | np.ndarray | pd.Series, *,
                      stat: Literal["median", "mean"] = "median") -> float:
    labels = np.asarray(y_train, dtype=float)
    return _statistic(stat)(labels[np.isfinite(labels)])


def predict_b3_population(fitted_value: float | None, *, stat: Literal["median", "mean"] = "median",
                          descriptive_only: bool = False) -> BaselinePrediction:
    _statistic(stat)
    source = f"B3_{stat}" + ("_descriptive" if descriptive_only else "")
    if fitted_value is None or not np.isfinite(fitted_value):
        return BaselinePrediction(None, "no_training_population_labels", 0, source)
    return _issued(float(fitted_value), 0, source)


def batch_predict_personal_baselines(history_store, participant_ids, cutoff_dates, *,
                                     b2_window_days: int, b2_min_obs: int = 1,
                                     b1_min_obs: int = 1) -> dict[str, list[BaselinePrediction]]:
    result = {name: [] for name in BASELINE_NAMES[:5]}
    for pid, cutoff in zip(participant_ids, cutoff_dates, strict=True):
        args = (history_store, pid, cutoff)
        result["B0"].append(predict_b0_persistence(*args))
        for stat in ("median", "mean"):
            result[f"B1_{stat}"].append(predict_b1_expanding(*args, stat=stat, min_obs=b1_min_obs))
            result[f"B2_{stat}"].append(predict_b2_window(*args, b2_window_days, stat=stat, min_obs=b2_min_obs))
    return result
