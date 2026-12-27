"""Standalone Phase E2 assertions, using in-memory observations only."""
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "scripts.model_development.model2"

from . import baselines as b
from . import metrics as m
from .history import CausalHistoryStore, HistoricalObservation


def test_baselines():
    observations = [
        HistoricalObservation(date(2026, 1, day), value, True, True, False, False, "valid")
        for day, value in [(1, 4.), (3, 5.), (5, 9.)]
    ]
    store = CausalHistoryStore(track="test", target_id="test", source_mode="in_memory",
                               observations_by_participant={"p": observations})
    cutoff = date(2026, 1, 4)  # D-2 for January 6
    args = store, "p", cutoff
    pred = b.predict_b0_persistence(*args, max_date_guard=cutoff)
    assert (pred.value, pred.n_obs, pred.last_obs_age_days) == (5., 1, 1)
    assert b.predict_b0_persistence(store, "absent", cutoff).status == "no_prior_observation"
    for stat in ("mean", "median"):
        pred = b.predict_b1_expanding(*args, stat=stat)
        assert (pred.value, pred.display_rounded) == (4.5, 5)
        assert b.predict_b2_window(*args, 2, stat=stat).value == 5.
        fallback = b.predict_b2_window(*args, 1, stat=stat)
        assert fallback.source_baseline == f"B2_{stat}_w1_fallback_B1_{stat}"
        assert (fallback.value, fallback.n_obs, fallback.last_obs_age_days) == (4.5, 2, 1)
    assert b.predict_b2_window(*args, 1, fallback_to_b1=False).status == "insufficient_window_history"
    assert b.predict_b1_expanding(*args, min_obs=3).status == "insufficient_history"
    fitted = b.fit_b3_population([4, np.inf, np.nan, 5])
    descriptive = b.predict_b3_population(fitted, descriptive_only=True)
    assert (descriptive.value, descriptive.status, descriptive.source_baseline) == (4.5, "issued", "B3_median_descriptive")
    assert b.predict_b3_population(None).status == "no_training_population_labels"
    personal = b.batch_predict_personal_baselines(store, ["p"], [cutoff], b2_window_days=2)
    assert tuple(personal) == b.BASELINE_NAMES[:5]


def test_metrics():
    ids, y, pred = ["b", "b", "a"], [1, 2, 3], [1, 2, 0]
    bundle = m.compute_metric_bundle(ids, y, pred, persistence_ref=[1, 2, 2],
                                     tail_direction="high", tail_threshold=3)
    assert bundle["micro_mae"] == 1 and bundle["macro_mae"] == 1.5
    assert np.isclose(bundle["rmse"], np.sqrt(3))
    assert bundle["change_day_mae"] == bundle["tail_mae"] == 3
    assert bundle["n_change_days"] == bundle["n_tail_days"] == 1
    assert m.tail_mae(y, pred, direction="low", threshold=1) == (0., 1)
    assert np.isnan(m.relative_skill(1, 0)) and m.relative_skill(1, 2) == .5
    json.dumps(m.compute_metric_bundle(ids, y, y, persistence_ref=y), allow_nan=False)
    with np.testing.assert_raises(ValueError):
        m.relative_skill(0, -1)
    lo, hi = m.outward_round_integer_interval([-1.2, 2], [0.3, 3.5])
    np.testing.assert_array_equal(lo, [-2, 2])
    np.testing.assert_array_equal(hi, [1, 4])
    coverage = m.interval_coverage(ids, y, [1, 1, 0], [1, 2, 1])
    assert coverage["micro_coverage"] == 2/3 and coverage["macro_coverage"] == .5
    assert list(coverage["per_participant"].participant_id) == ["a", "b"]
    np.testing.assert_array_equal(m.winkler_interval_score([0, 2, 4], [1]*3, [3]*3), [22, 2, 22])


def test_inference():
    bootstrap = m.participant_cluster_bca_bootstrap
    args = list("abcd"), [0]*4, [1, 1, 2, 1], [3, 5, 3, 4]
    with np.testing.assert_raises(ValueError):
        bootstrap(*args, n_resamples=9999)
    for estimand in ("relative_macro_mae_skill", "macro_mae_diff"):
        result = bootstrap(*args, estimand=estimand)
        assert result == bootstrap(*args, estimand=estimand)
        assert not result.degenerate and 0 < result.ci_lower < result.point_estimate < result.ci_upper
    for comp, reason in [([0, 0], "zero_comparator_macro_mae"),
                         ([0, 1], "zero_denominator_bootstrap_resample"),
                         ([2, 2], "zero_bootstrap_variance")]:
        result = bootstrap(["a", "b"], [0, 0], [1, 1], comp)
        assert result.degenerate and result.reason == reason
        assert result.ci_lower is result.ci_upper is result.half_width is None
    exact = m.sign_flip_permutation_test([1]*8)
    assert exact.mode == "exact" and exact.p_value_one_sided == 1/256
    mc = m.sign_flip_permutation_test([1]*25)
    assert mc.mode == "monte_carlo" and 0 < mc.p_value_one_sided < .01
    assert mc == m.sign_flip_permutation_test([1]*25)
    assert m.sign_flip_permutation_test([0, 0]).p_value_one_sided == 1.
    consistency = m.participant_improvement_consistency([2., 1e-13, 0., -1.])
    assert (consistency.n_improved, consistency.n_tied, consistency.n_worse) == (1, 2, 1)
    assert not consistency.majority_improved and consistency.sign_test_p_one_sided == 15/16


if __name__ == "__main__":
    test_baselines()
    test_metrics()
    test_inference()
    print("All Phase E2 core assertions passed.")
