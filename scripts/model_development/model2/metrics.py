"""Record-level and participant-level evaluation utilities."""
from dataclasses import dataclass
from typing import Any, Literal, Sequence

import numpy as np
import pandas as pd
from scipy.stats import binomtest, norm, spearmanr


@dataclass(frozen=True)
class BootstrapResult:
    point_estimate: float | None
    ci_lower: float | None
    ci_upper: float | None
    half_width: float | None
    n_participants: int
    n_resamples: int
    method: str
    seed: int
    degenerate: bool
    reason: str


@dataclass(frozen=True)
class SignFlipResult:
    observed_stat: float | None
    p_value_one_sided: float | None
    n_participants: int
    mode: str
    n_permutations: int
    seed: int
    degenerate: bool
    reason: str


@dataclass(frozen=True)
class ConsistencyResult:
    n_comparable: int
    n_improved: int
    n_tied: int
    n_worse: int
    fraction_improved: float | None
    majority_improved: bool
    sign_test_p_one_sided: float | None
    degenerate: bool
    reason: str


def _vectors(*values, allow_empty=False):
    arrays = tuple(np.asarray(v, dtype=float) for v in values)
    for a in arrays:
        if a.ndim != 1 or a.shape != arrays[0].shape or not np.isfinite(a).all():
            raise ValueError("Expected aligned finite vectors")
    if not allow_empty and not arrays[0].size:
        raise ValueError("Expected at least one row")
    return arrays


def _ids(participant_ids, length):
    ids = np.asarray(participant_ids, dtype=object)
    if ids.shape != (length,) or pd.isna(ids).any():
        raise ValueError("Expected one participant identifier per row")
    return ids


def participant_mae_table(participant_ids, y_true, y_pred) -> pd.DataFrame:
    y, pred = _vectors(y_true, y_pred)
    errors = pd.DataFrame(dict(participant_id=_ids(participant_ids, len(y)),
                               absolute=abs(y-pred), squared=(y-pred)**2))
    table = errors.groupby("participant_id").agg(n_labels=("absolute", "size"),
                                                mae=("absolute", "mean"), rmse=("squared", "mean"))
    table["rmse"] = np.sqrt(table.rmse)
    return table.reset_index()


def macro_mae(participant_ids, y_true, y_pred) -> float:
    return float(participant_mae_table(participant_ids, y_true, y_pred).mae.mean())


def micro_mae(y_true, y_pred) -> float:
    y, pred = _vectors(y_true, y_pred)
    return float(np.mean(abs(y - pred)))


def rmse(y_true, y_pred) -> float:
    y, pred = _vectors(y_true, y_pred)
    return float(np.sqrt(np.mean((y - pred)**2)))


def relative_skill(mae_candidate: float, mae_comparator: float) -> float:
    if mae_comparator < 0:
        raise ValueError("Comparator MAE must be nonnegative")
    return float(1 - mae_candidate / mae_comparator) if mae_comparator else float("nan")


def spearman_corr(y_true, y_pred) -> float:
    y, pred = _vectors(y_true, y_pred, allow_empty=True)
    if len(y) < 3 or np.ptp(y) == 0 or np.ptp(pred) == 0:
        return float("nan")
    return float(spearmanr(y, pred).statistic)


def _subset_mae(y, pred, mask):
    count = int(mask.sum())
    return (micro_mae(y[mask], pred[mask]) if count else float("nan"), count)


def change_day_mae(y_true, y_pred, persistence_ref) -> tuple[float, int]:
    y, pred, ref = _vectors(y_true, y_pred, persistence_ref, allow_empty=True)
    return _subset_mae(y, pred, y != ref)


def tail_mae(y_true, y_pred, *, direction: Literal["low", "high"], threshold: float) -> tuple[float, int]:
    y, pred = _vectors(y_true, y_pred, allow_empty=True)
    if direction not in ("low", "high") or not np.isfinite(threshold):
        raise ValueError("Expected a tail direction and finite threshold")
    return _subset_mae(y, pred, y <= threshold if direction == "low" else y >= threshold)


def participant_paired_mae_diffs(participant_ids, y_true, y_pred_candidate, y_pred_comparator, *,
                                 min_labels_per_participant: int = 1) -> pd.DataFrame:
    if min_labels_per_participant < 1:
        raise ValueError("Minimum label count must be positive")
    table = participant_mae_table(participant_ids, y_true, y_pred_candidate)
    table = table.drop(columns="rmse").rename(columns={"mae": "mae_candidate"})
    table["mae_comparator"] = participant_mae_table(participant_ids, y_true, y_pred_comparator).mae
    table = table.loc[table.n_labels >= min_labels_per_participant].copy()
    table["mae_diff"] = table.mae_comparator - table.mae_candidate
    table["relative_skill"] = 1 - table.mae_candidate / table.mae_comparator.replace(0, np.nan)
    table["improved"] = (table.mae_diff > 1e-12).astype(int)
    return table.reset_index(drop=True)


def compute_metric_bundle(participant_ids, y_true, y_pred, *, persistence_ref=None,
                          tail_direction=None, tail_threshold=None) -> dict[str, Any]:
    table = participant_mae_table(participant_ids, y_true, y_pred)
    result = dict(macro_mae=float(table.mae.mean()), micro_mae=micro_mae(y_true, y_pred),
                  rmse=rmse(y_true, y_pred), spearman_corr=spearman_corr(y_true, y_pred),
                  n_labels=len(y_true), n_participants=len(table))
    if persistence_ref is not None:
        result["change_day_mae"], result["n_change_days"] = change_day_mae(y_true, y_pred, persistence_ref)
    if (tail_direction is None) != (tail_threshold is None):
        raise ValueError("Specify both tail direction and threshold")
    if tail_direction is not None:
        result["tail_mae"], result["n_tail_days"] = tail_mae(y_true, y_pred, direction=tail_direction,
                                                              threshold=tail_threshold)
    return {k: v if np.isfinite(v) else None for k, v in result.items()}


def participant_cluster_bca_bootstrap(
    participant_ids, y_true, y_pred_candidate, y_pred_comparator, *,
    n_resamples: int = 10000, ci_level: float = 0.95, seed: int = 20261219,
    min_labels_per_participant: int = 1,
    estimand: Literal["relative_macro_mae_skill", "macro_mae_diff"] = "relative_macro_mae_skill",
) -> BootstrapResult:
    if n_resamples < 10000 or not 0 < ci_level < 1:
        raise ValueError("Require at least 10000 resamples and 0 < ci_level < 1")
    if estimand not in ("relative_macro_mae_skill", "macro_mae_diff"):
        raise ValueError("Unknown bootstrap estimand")
    relative = estimand == "relative_macro_mae_skill"
    y, cand, comp = _vectors(y_true, y_pred_candidate, y_pred_comparator, allow_empty=True)
    _ids(participant_ids, len(y))
    if min_labels_per_participant < 1:
        raise ValueError("Minimum label count must be positive")
    if len(y):
        table = participant_paired_mae_diffs(participant_ids, y, cand, comp,
                                             min_labels_per_participant=min_labels_per_participant)
        cand, comp = table.mae_candidate.to_numpy(), table.mae_comparator.to_numpy()
    n = len(comp)
    point = None

    def invalid(reason):
        return BootstrapResult(point, None, None, None, n, int(n_resamples), "bca", int(seed), True, reason)

    def estimate(c, b):
        return 1 - c / b if relative else b - c

    if n and (not relative or comp.mean() > 0):
        point = float(estimate(cand.mean(), comp.mean()))
    if n < 2:
        return invalid("insufficient_participants")
    if point is None:
        return invalid("zero_comparator_macro_mae")

    rng = np.random.default_rng(seed)
    boot = np.empty(n_resamples)
    chunk = max(1, min(4096, 1000000 // n))
    for start in range(0, n_resamples, chunk):
        size = min(chunk, n_resamples - start)
        indices = rng.integers(n, size=(size, n))
        denom = comp[indices].mean(axis=1)
        if relative and np.any(denom == 0):
            return invalid("zero_denominator_bootstrap_resample")
        boot[start:start+size] = estimate(cand[indices].mean(axis=1), denom)

    # Prefix/suffix sums avoid subtracting a dominant omitted observation.
    def leave_one_out(a):
        before = np.r_[0., np.cumsum(a[:-1])]
        after = np.r_[np.cumsum(a[:0:-1])[::-1], 0.]
        return (before + after) / (n - 1)

    denom = leave_one_out(comp)
    if relative and np.any(denom == 0):
        return invalid("undefined_jackknife")
    jack = estimate(leave_one_out(cand), denom)
    if not np.isfinite(jack).all():
        return invalid("undefined_jackknife")
    if not np.isfinite(boot).all() or not np.isfinite(point):
        return invalid("undefined_estimate")
    if np.ptp(boot) == 0:
        return invalid("zero_bootstrap_variance")
    delta = jack.mean() - jack
    constant = np.ptp(jack) == 0
    acceleration = 0.
    if not constant:
        delta /= np.max(abs(delta))
        acceleration = np.sum(delta**3) / (6 * np.sum(delta**2)**1.5)
    prob = np.clip(np.mean(boot < point), .5/n_resamples, 1-.5/n_resamples)
    bias = norm.ppf(prob)
    alpha = (1 - ci_level) / 2
    z = bias + norm.ppf([alpha, 1-alpha])
    divisor = 1 - acceleration*z
    if np.any(divisor <= 0):
        return invalid("undefined_bca_quantiles")
    quantiles = np.clip(norm.cdf(bias + z/divisor), 1e-6, 1-1e-6)
    lo, hi = map(float, np.quantile(boot, quantiles))
    return BootstrapResult(point, lo, hi, (hi-lo)/2, n, int(n_resamples),
                           "bias_corrected_percentile" if constant else "bca", int(seed),
                           bool(constant), "zero_jackknife_variance" if constant else "ok")


def sign_flip_permutation_test(mae_diffs: Sequence[float], *, seed: int = 20261220,
                               exact_max_n: int = 16, n_mc_permutations: int = 20000) -> SignFlipResult:
    diffs, = _vectors(mae_diffs, allow_empty=True)
    n = len(diffs)
    obs = float(diffs.mean()) if n else None
    if not np.any(diffs):
        return SignFlipResult(obs, 1., n, "degenerate", 0, int(seed), True, "all_zero" if n else "empty")
    if exact_max_n < 0 or n_mc_permutations < 1:
        raise ValueError("Invalid permutation limits")
    exact = n <= exact_max_n
    total = 2**n if exact else int(n_mc_permutations)
    rng = np.random.default_rng(seed)
    count = 0
    for start in range(0, total, 4096):
        stop = min(start+4096, total)
        if exact:
            bits = (np.arange(start, stop)[:, None] >> np.arange(n)) & 1
        else:
            bits = rng.integers(2, size=(stop-start, n))
        means = ((2*bits-1) * diffs).mean(axis=1)
        count += int(np.count_nonzero(means >= obs - 1e-12))
    p = count/total if exact else (count+1)/(total+1)
    return SignFlipResult(obs, p, n, "exact" if exact else "monte_carlo", total, int(seed), False, "ok")


def participant_improvement_consistency(mae_diffs: Sequence[float]) -> ConsistencyResult:
    diffs, = _vectors(mae_diffs, allow_empty=True)
    n = len(diffs)
    if not n:
        return ConsistencyResult(0, 0, 0, 0, None, False, None, True, "empty")
    improved = int(np.count_nonzero(diffs > 1e-12))
    tied = int(np.count_nonzero(abs(diffs) <= 1e-12))
    p = binomtest(improved, n, .5, alternative="greater").pvalue
    return ConsistencyResult(n, improved, tied, n-improved-tied, improved/n, improved > n/2,
                             float(p), False, "ok")


def _bounds(lower, upper):
    if np.any(lower > upper):
        raise ValueError("Lower bound exceeds upper bound")


def outward_round_integer_interval(lower, upper) -> tuple[np.ndarray, np.ndarray]:
    lo, hi = _vectors(np.atleast_1d(lower), np.atleast_1d(upper), allow_empty=True)
    _bounds(lo, hi)
    return np.floor(lo), np.ceil(hi)


def interval_coverage(participant_ids, y_true, lower, upper) -> dict[str, Any]:
    y, lo, hi = _vectors(y_true, lower, upper)
    _bounds(lo, hi)
    covered = (lo <= y) & (y <= hi)
    frame = pd.DataFrame(dict(participant_id=_ids(participant_ids, len(y)), covered=covered))
    table = frame.groupby("participant_id").covered.agg(n_issued="size", n_covered="sum",
                                                        coverage="mean").reset_index()
    return dict(micro_coverage=float(covered.mean()), macro_coverage=float(table.coverage.mean()),
                n_issued=len(y), n_covered=int(covered.sum()), n_participants=len(table),
                per_participant=table)


def winkler_interval_score(y_true, lower, upper, *, alpha: float = 0.10) -> np.ndarray:
    y, lo, hi = _vectors(y_true, lower, upper)
    _bounds(lo, hi)
    if not 0 < alpha < 1:
        raise ValueError("alpha must lie between zero and one")
    return hi-lo + (2/alpha) * (np.maximum(lo-y, 0) + np.maximum(y-hi, 0))
