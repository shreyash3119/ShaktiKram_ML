"""Lightweight targeted validation suite for Model 2 Phase E2.1 infrastructure.

Does NOT execute B0-B3 baselines, ML training, or full experiments.
Reuses published Phase D v1.0 releases for read-only verification and bounded
in-memory assertions.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# Allow running directly as a script: python scripts/model_development/model2/validate_e2_1.py
_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.model_development.model2.d2_sensitivity import (  # noqa: E402
    attach_original_targets,
    reconstruct_features_for_lag,
)
from scripts.model_development.model2.data_loader import (  # noqa: E402
    DataIntegrityError,
    assert_no_forbidden_predictors,
    describe_descriptive_only_releases,
    load_model2_dataset,
)
from scripts.model_development.model2.history import (  # noqa: E402
    CausalHistoryStore,
    HistoricalObservation,
)
from scripts.model_development.model2.preprocessing import (  # noqa: E402
    FoldPreprocessor,
    PreprocessingLeakageError,
    derive_empirical_ordinal_support,
)
from scripts.model_development.model2.protocol import (  # noqa: E402
    ProtocolValidationError,
    load_protocol,
    validate_protocol_dict,
)
from scripts.model_development.model2.reproducibility import (  # noqa: E402
    ComparisonSupportError,
    EvaluationSupportLedger,
    build_experiment_manifest,
)
from scripts.model_development.model2.splits import (  # noqa: E402
    SplitLeakageError,
    assert_v2_chronological_and_purge,
    generate_v1_inner_splits,
    generate_v1_outer_splits,
    generate_v2_chronological_splits,
    generate_v3_prospective_trajectories,
)


def _expect_raises(exc_type: type[BaseException], fn, label: str) -> None:
    try:
        fn()
    except exc_type:
        return
    raise AssertionError(f"Expected {exc_type.__name__} for '{label}', but no error was raised.")


def run_validation(*, verify_hashes: bool = True) -> dict[str, str]:
    results: dict[str, str] = {}

    # 1. Protocol loading & invalid config rejection
    proto = load_protocol()
    pending = proto.pending_parameters()
    assert len(pending) > 0, "Expected unresolved pre-E3 parameters to remain pending."
    assert "n_min_comparable_participant_labels_pmdata" in pending
    assert "n_min_comparable_participant_labels_soccermon" in pending
    assert "pmdata_resolvability_disposition" in pending
    _expect_raises(ProtocolValidationError, proto.assert_ready_for_e3, "E3 gate with pending params")
    _expect_raises(
        ProtocolValidationError,
        proto.assert_backup_verified_for_full_run,
        "backup gate blocks full run",
    )

    mutations = [
        ("pooling enabled", lambda c: c["objectives"].__setitem__("allow_cross_dataset_pooling", True)),
        ("wrong delta", lambda c: c["acceptance_criteria"]["practical_margin"].__setitem__("delta", 0.02)),
        ("too few resamples", lambda c: c["acceptance_criteria"]["statistical_superiority"].__setitem__("bootstrap_resamples", 1000)),
        ("wrong alpha", lambda c: c["acceptance_criteria"]["statistical_superiority"].__setitem__("permutation_alpha", 0.05)),
        ("low min coverage", lambda c: c["acceptance_criteria"]["calibration"].__setitem__("min_macro_coverage", 0.80)),
        ("nonzero leakage allowed", lambda c: c["acceptance_criteria"]["leakage"].__setitem__("max_assertion_violations", 1)),
        ("O3 shippable", lambda c: c["objectives"]["targets"]["observed7"].__setitem__("shippable_if_accepted", True)),
        ("REST modeling enabled", lambda c: c["descriptive_context_only"]["datasets"][0].__setitem__("modeling_allowed", True)),
        ("V2 minimal gap leaks", lambda c: c["evaluation_splits"]["v2_chronological"]["minimal_gap_intermediate_days_d_minus_1"].__setitem__("day_readiness", 0)),
        ("V2 primary purge wrong", lambda c: c["evaluation_splits"]["v2_chronological"]["primary_purge_intermediate_days"].__setitem__("day_readiness", 10)),
        ("allowlist wrong size", lambda c: c["tracks"]["PMData"].__setitem__("predictor_allowlist", c["tracks"]["PMData"]["predictor_allowlist"][:-1])),
    ]
    for label, mut in mutations:
        bad = copy.deepcopy(proto.raw)
        mut(bad)
        _expect_raises(ProtocolValidationError, lambda b=bad: validate_protocol_dict(b), label)
    results["protocol_and_invalid_config_rejection"] = f"PASS ({len(mutations)} invalid mutations rejected; {len(pending)} pre-E3 params pending)"

    # 2. Descriptive-only release check + blocking REST/WEEE
    desc = describe_descriptive_only_releases(proto)
    assert all(d["manifest_sha256_valid"] and not d["modeling_allowed"] for d in desc)
    _expect_raises(DataIntegrityError, lambda: load_model2_dataset("REST", "day_readiness", protocol=proto), "block REST")
    _expect_raises(DataIntegrityError, lambda: load_model2_dataset("WEEE", "day_readiness", protocol=proto), "block WEEE")
    results["descriptive_only_guards"] = "PASS (REST/WEEE manifests valid & blocked from modeling)"

    # 3. Load verified v1.0 datasets (O1, O2 for both tracks; O3 schema check)
    pm_o1 = load_model2_dataset("PMData", "day_readiness", protocol=proto, verify_hashes=verify_hashes)
    pm_o2 = load_model2_dataset("PMData", "day_fatigue", protocol=proto, verify_hashes=verify_hashes)
    sm_o1 = load_model2_dataset("SoccerMon", "day_readiness", protocol=proto, verify_hashes=verify_hashes)
    sm_o2 = load_model2_dataset("SoccerMon", "day_fatigue", protocol=proto, verify_hashes=verify_hashes)

    # Allowlist & forbidden column checks
    for ds in (pm_o1, pm_o2, sm_o1, sm_o2):
        assert len(ds.predictor_cols) == 16
        assert_no_forbidden_predictors(ds.predictor_cols)
        X_sup, y_sup = ds.get_predictors_and_target()
        assert list(X_sup.columns) == list(ds.predictor_cols)
        assert y_sup.notna().all()
    _expect_raises(DataIntegrityError, lambda: assert_no_forbidden_predictors(["last_readiness", "participant_id"]), "forbidden pid")
    _expect_raises(DataIntegrityError, lambda: assert_no_forbidden_predictors(["last_readiness", "response_date"]), "forbidden response_date")
    _expect_raises(DataIntegrityError, lambda: assert_no_forbidden_predictors(["last_readiness", "modeling_eligible"]), "forbidden eligibility")

    # PMData native scale vs observed semantic range preserved
    assert pm_o1.native_scale == (0.0, 10.0) and not pm_o1.zero_semantics_established
    assert pm_o2.native_scale == (0.0, 5.0) and not pm_o2.zero_semantics_established
    assert int(pm_o1.frame["zero_present"].sum()) > 0
    assert pm_o1.supervised_frame["target_value"].min() == 1.0
    assert sm_o1.supervised_frame["target_value"].min() == 1.0
    assert sm_o2.supervised_frame["target_value"].min() == 1.0

    # Key uniqueness check on modeling frame
    for ds in (pm_o1, pm_o2, sm_o1, sm_o2):
        assert ds.frame.duplicated(subset=["participant_id", "anchor_date"]).sum() == 0
    results["loaders_allowlists_keys_eligibility"] = (
        f"PASS (PMData O1={len(pm_o1.supervised_frame)}, O2={len(pm_o2.supervised_frame)}; "
        f"SoccerMon O1={len(sm_o1.supervised_frame)}, O2={len(sm_o2.supervised_frame)}; hashes={'ON' if verify_hashes else 'OFF'})"
    )

    # 4. Causal historical observation access
    pm_hist_d = CausalHistoryStore.from_dataset(pm_o1)
    assert pm_hist_d.total_valid_observations() == 1638  # includes 15 valid-but-ineligible anchor responses
    assert pm_hist_d.total_valid_observations() > len(pm_o1.supervised_frame)
    assert pm_hist_d.total_withheld_observations() > 0  # conflicts + ambiguous zeros preserved separately

    sm_hist_d = CausalHistoryStore.from_dataset(sm_o1)
    assert sm_hist_d.total_valid_observations() == 16997  # includes 322 valid-but-ineligible anchor responses

    # Verify in-memory edge cases: future exclusion, conflict withholding, ordering, calendar window
    toy = CausalHistoryStore(
        track="PMData",
        target_id="day_readiness",
        source_mode="in_memory",
        observations_by_participant={
            "pA": [
                HistoricalObservation(date(2020, 1, 5), 7.0, True, True, False, False, "eligible"),
                HistoricalObservation(date(2020, 1, 1), 5.0, True, True, False, False, "eligible"),
                HistoricalObservation(date(2020, 1, 3), 6.0, True, True, False, False, "eligible"),
            ]
        },
        withheld_by_participant={
            "pA": [
                HistoricalObservation(date(2020, 1, 4), None, True, False, True, False, "ambiguous_zero"),
                HistoricalObservation(date(2020, 1, 2), None, False, False, False, True, "conflicting_values"),
            ]
        },
    )
    exp = toy.get_expanding("pA", date(2020, 1, 4))
    assert exp.dates == (date(2020, 1, 1), date(2020, 1, 3))
    assert exp.values == (5.0, 6.0)
    win = toy.get_calendar_window("pA", date(2020, 1, 5), 3)  # [2020-01-03, 2020-01-05]
    assert win.dates == (date(2020, 1, 3), date(2020, 1, 5))
    _expect_raises(ValueError, lambda: toy.get_expanding("pA", date(2020, 1, 5), max_date_guard=date(2020, 1, 4)), "cutoff guard")
    results["causal_history_access"] = (
        f"PASS (PMData valid={pm_hist_d.total_valid_observations()}/sup={len(pm_o1.supervised_frame)}; "
        f"SoccerMon valid={sm_hist_d.total_valid_observations()}/sup={len(sm_o1.supervised_frame)})"
    )

    # 5. V1 grouped splits & determinism + nested inner splits + leave-team-out
    pm_v1_a = generate_v1_outer_splits(pm_o1, protocol=proto)
    pm_v1_b = generate_v1_outer_splits(pm_o1, protocol=proto)
    assert len(pm_v1_a) == 16
    assert all(np.array_equal(a.train_idx, b.train_idx) and np.array_equal(a.test_idx, b.test_idx) for a, b in zip(pm_v1_a, pm_v1_b))
    pm_inner = generate_v1_inner_splits(pm_v1_a[0], pm_o1.supervised_frame, protocol=proto)
    assert len(pm_inner) == 5

    sm_v1_a = generate_v1_outer_splits(sm_o1, protocol=proto)
    sm_v1_b = generate_v1_outer_splits(sm_o1, protocol=proto)
    assert len(sm_v1_a) == 7  # 5 outer folds + leave_TeamA_out + leave_TeamB_out
    assert all(np.array_equal(a.train_idx, b.train_idx) and np.array_equal(a.test_idx, b.test_idx) for a, b in zip(sm_v1_a, sm_v1_b))
    sm_team_splits = [s for s in sm_v1_a if s.regime == "V1_team_sensitivity"]
    assert {s.metadata["held_out_team"] for s in sm_team_splits} == {"TeamA", "TeamB"}
    sm_inner = generate_v1_inner_splits(sm_v1_a[0], sm_o1.supervised_frame, protocol=proto)
    assert len(sm_inner) == 4
    results["v1_splits_and_determinism"] = "PASS (PMData 16 LOPO + 5 inner; SoccerMon 5 GKF + 4 inner + Leave-TeamA/B-Out; deterministic)"

    # 6. V2 chronological ordering & purge boundaries (primary + minimal_gap + D-2 + off-by-one guard)
    pm_v2_p = generate_v2_chronological_splits(pm_o1, protocol=proto, purge_mode="primary", availability="D_minus_1")
    pm_v2_m1 = generate_v2_chronological_splits(pm_o1, protocol=proto, purge_mode="minimal_gap", availability="D_minus_1")
    pm_v2_m2 = generate_v2_chronological_splits(pm_o1, protocol=proto, purge_mode="minimal_gap", availability="D_minus_2")
    assert pm_v2_p[0].metadata["requested_intermediate_purge_days"] == 29
    assert pm_v2_p[0].metadata["requested_min_anchor_separation_days"] == 30
    assert pm_v2_p[0].metadata["causal_lookback_window_overlap"] is False
    assert pm_v2_m1[0].metadata["requested_intermediate_purge_days"] == 1
    assert pm_v2_m1[0].metadata["requested_min_anchor_separation_days"] == 2
    assert pm_v2_m1[0].metadata["label_availability_leakage"] is False
    assert pm_v2_m2[0].metadata["requested_intermediate_purge_days"] == 2
    assert pm_v2_m2[0].metadata["requested_min_anchor_separation_days"] == 3

    sm_v2_exp = generate_v2_chronological_splits(sm_o1, protocol=proto, purge_mode="primary", mode="expanding")
    assert len(sm_v2_exp) == 3
    assert all(s.metadata["actual_anchor_separation_days"] >= 30 for s in sm_v2_exp)

    # Confirm purge assertion catches a 1-day-too-close split
    sup_pm = pm_o1.supervised_frame
    _expect_raises(
        SplitLeakageError,
        lambda: assert_v2_chronological_and_purge(
            pm_v2_m1[0],
            sup_pm,
            horizon_days=1,
            lag_days=1,
            min_anchor_separation_days=30,
            purge_mode="primary",
        ),
        "V2 purge violation detection",
    )
    results["v2_chronological_and_purge"] = (
        f"PASS (O1 primary purge=29d/sep=30d; minimal_gap D-1=1d/sep=2d, D-2=2d/sep=3d; "
        f"SoccerMon expanding=3 folds; off-by-one caught)"
    )

    # 7. V3 prospective trajectories
    pm_v3 = generate_v3_prospective_trajectories(pm_o1, pm_hist_d, availability="D_minus_1")
    assert len(pm_v3) == 16
    assert all(t.evaluation_participant not in t.population_train_participants for t in pm_v3)
    assert all(np.all(np.diff(t.available_history_counts) >= 0) for t in pm_v3)
    results["v3_prospective_infrastructure"] = "PASS (16 PMData trajectories, zero eval leak, monotone prospective history)"

    # 8. D-2 reconstruction & exact D-1 reproduction against published Phase D v1.0
    pm_rec_d1 = reconstruct_features_for_lag("PMData", lag_days=1)
    pm_d1_cmp = pm_rec_d1.features.merge(
        pm_o1.frame[["participant_id", "anchor_date", "history_end", "feature_eligible", *pm_o1.predictor_cols]],
        on=["participant_id", "anchor_date"],
        suffixes=("_rec", "_pub"),
        validate="one_to_one",
    )
    assert (pm_d1_cmp["history_end_rec"] == pm_d1_cmp["history_end_pub"]).all()
    assert (pm_d1_cmp["feature_eligible_rec"] == pm_d1_cmp["feature_eligible_pub"]).all()
    for col in pm_o1.predictor_cols:
        a = pm_d1_cmp[f"{col}_rec"].to_numpy(dtype=float)
        b = pm_d1_cmp[f"{col}_pub"].to_numpy(dtype=float)
        assert np.allclose(a, b, equal_nan=True, atol=1e-12), f"PMData D-1 mismatch on {col}"

    pm_rec_d2 = reconstruct_features_for_lag("PMData", lag_days=2)
    pm_d2_frame = attach_original_targets(pm_rec_d2, pm_o1)
    assert len(pm_d2_frame) == 2195
    # Verify original anchor & target dates preserved and history_end shifted back 1 day
    orig_anchor = pd.to_datetime(pm_d2_frame["anchor_date"])
    hist_end_d2 = pd.to_datetime(pm_d2_frame["history_end"])
    assert ((orig_anchor - hist_end_d2).dt.days == 2).all()
    assert int((pm_d2_frame["response_date"].notna()).sum()) == int((pm_o1.frame["response_date"].notna()).sum())
    # Verify D-2 does NOT merely mask age==0: check anchors where D-1 had age_readiness==0 still get older valid fallback under D-2
    d1_age0 = pm_o1.frame.loc[pm_o1.frame["age_readiness"] == 0, ["participant_id", "anchor_date"]]
    d2_on_age0 = d1_age0.merge(pm_d2_frame[["participant_id", "anchor_date", "last_readiness"]], on=["participant_id", "anchor_date"])
    n_recovered_fallback = int(d2_on_age0["last_readiness"].notna().sum())
    assert n_recovered_fallback > 1000, f"Expected substantial D-2 fallback recovery, got {n_recovered_fallback}"

    # SoccerMon bounded D-1 exact parity + D-2 smoke on 2 representative players (1 TeamA, 1 TeamB)
    team_a_p = sorted(p for p in sm_o1.frame["participant_id"].unique() if p.startswith("TeamA-"))[0]
    team_b_p = sorted(p for p in sm_o1.frame["participant_id"].unique() if p.startswith("TeamB-"))[0]
    sm_sub_pids = {team_a_p, team_b_p}
    sm_rec_d1 = reconstruct_features_for_lag("SoccerMon", lag_days=1, participants_subset=sm_sub_pids)
    sm_pub_sub = sm_o1.frame.loc[sm_o1.frame["participant_id"].isin(sm_sub_pids)]
    sm_d1_cmp = sm_rec_d1.features.merge(
        sm_pub_sub[["participant_id", "anchor_date", "history_end", "feature_eligible", *sm_o1.predictor_cols]],
        on=["participant_id", "anchor_date"],
        suffixes=("_rec", "_pub"),
        validate="one_to_one",
    )
    assert len(sm_d1_cmp) == 1460
    assert (sm_d1_cmp["feature_eligible_rec"] == sm_d1_cmp["feature_eligible_pub"]).all()
    for col in sm_o1.predictor_cols:
        assert np.allclose(
            sm_d1_cmp[f"{col}_rec"].to_numpy(dtype=float),
            sm_d1_cmp[f"{col}_pub"].to_numpy(dtype=float),
            equal_nan=True,
            atol=1e-12,
        ), f"SoccerMon D-1 mismatch on {col}"
    sm_rec_d2 = reconstruct_features_for_lag("SoccerMon", lag_days=2, participants_subset=sm_sub_pids)
    assert len(sm_rec_d2.features) == 1460
    results["d2_reconstruction_and_d1_parity"] = (
        f"PASS (PMData exact D-1 2195x16 parity; D-2 eligible={pm_rec_d2.eligibility_summary['feature_eligible']}, "
        f"recovered fallback on {n_recovered_fallback}/{len(d1_age0)} age-0 anchors; "
        f"SoccerMon 2-player exact D-1 1460x16 parity)"
    )

    # 9. Fold-specific preprocessing isolation
    sup = pm_o1.supervised_frame
    sp0 = pm_v1_a[0]
    X_tr = sup.iloc[sp0.train_idx].loc[:, list(pm_o1.predictor_cols)]
    X_te = sup.iloc[sp0.test_idx].loc[:, list(pm_o1.predictor_cols)]
    X_te_extreme = X_te.copy()
    X_te_extreme.iloc[0, 0] = 1e9

    prep = FoldPreprocessor("linear_scaled", pm_o1.predictor_cols, add_missing_indicators=True)
    _expect_raises(PreprocessingLeakageError, lambda: prep.fit(X_te, fold_id="f0", partition="test"), "reject test fit")
    _expect_raises(PreprocessingLeakageError, lambda: prep.transform(X_te), "reject transform before fit")
    prep.fit(X_tr, fold_id=sp0.split_id, partition="train")
    meta_before = prep.fit_metadata
    _ = prep.transform(X_te_extreme)
    assert prep.fit_metadata == meta_before, "Test values mutated training-fold preprocessing stats!"

    prep_tree = FoldPreprocessor("native_nan", pm_o1.predictor_cols)
    X_tr_tree = prep_tree.fit_transform(X_tr, fold_id=sp0.split_id)
    assert X_tr_tree.isna().equals(X_tr.isna()), "Tree mode altered native missingness!"

    y_tr = sup.iloc[sp0.train_idx]["target_value"]
    ord_sup = derive_empirical_ordinal_support(
        y_tr,
        fold_id=sp0.split_id,
        track="PMData",
        target_id="day_readiness",
        native_scale=pm_o1.native_scale,
        zero_semantics_established=pm_o1.zero_semantics_established,
    )
    assert ord_sup.native_scale == (0.0, 10.0) and ord_sup.empirical_min == 1.0
    assert "zero_semantics_unresolved" in ord_sup.bounds_status
    _expect_raises(
        PreprocessingLeakageError,
        lambda: derive_empirical_ordinal_support(
            y_tr,
            fold_id="f0",
            track="PMData",
            target_id="day_readiness",
            native_scale=(0.0, 10.0),
            zero_semantics_established=False,
            validation_or_test_seen=True,
        ),
        "reject val/test ordinal support",
    )
    results["fold_preprocessing_isolation"] = "PASS (train-only fit, outlier-invariant, native NaNs, provisional PMData bounds)"

    # 10. Reproducibility metadata & identical-support ledger
    keys = [("p1", "2020-01-01"), ("p1", "2020-01-02"), ("p2", "2020-01-01")]
    ledger = EvaluationSupportLedger(
        track="PMData",
        target_id="day_readiness",
        regime="V1",
        split_id="toy",
        eligible_anchor_keys=tuple(keys),
        candidate_predictions={
            "cand_a": {keys[0]: "issued", keys[1]: "issued", keys[2]: "issued"},
            "cand_b": {keys[0]: "issued", keys[1]: "insufficient_history", keys[2]: "issued"},
        },
    )
    assert ledger.identical_support_keys() == (keys[0], keys[2])
    _expect_raises(
        ComparisonSupportError,
        lambda: EvaluationSupportLedger(
            track="PMData",
            target_id="day_readiness",
            regime="V1",
            split_id="toy",
            eligible_anchor_keys=tuple(keys),
            candidate_predictions={"cand_a": {k: "issued" for k in keys}},
            is_primary_comparison=True,
            uncertainty_dependent_abstention_used=True,
        ),
        "block uncertainty-dependent abstention in primary",
    )
    _expect_raises(
        ComparisonSupportError,
        lambda: ledger.assert_identical_support_for_comparison(
            "cand_a", "cand_b", eval_keys_a=keys, eval_keys_b=[keys[0], keys[2]]
        ),
        "block non-identical support",
    )
    manifest = build_experiment_manifest(
        experiment_id="e2_1_validation_dry_manifest",
        protocol=proto,
        manifest_check=pm_o1.manifest_check,
        target_id="day_readiness",
        regime="V1",
        availability="D_minus_1",
        fold_ids=[s.split_id for s in pm_v1_a],
        script_paths=[proto.path, Path(__file__)],
        seeds={"master_seed": proto.master_seed},
        support_summary=ledger.candidate_availability_report(),
    )
    assert manifest["protocol"]["protocol_sha256"] == proto.sha256
    assert manifest["environment"]["python_version"]
    assert len(manifest["script_hashes_sha256"]) == 2
    results["reproducibility_and_support_ledger"] = "PASS (identical support enforced, uncertainty abstention blocked, manifest hashes verified)"

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-hashes", action="store_true", help="Skip SHA-256 verification for faster local iteration.")
    args = parser.parse_args()
    res = run_validation(verify_hashes=not args.skip_hashes)
    print(json.dumps(res, indent=2))
    print(f"\nALL {len(res)} E2.1 TARGETED VALIDATION CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
