"""Model 2 Phase E2 baseline experiment orchestrator.

Executes reproducible B0-B3 baseline experiments across all four independent
supervised tracks:
  - SoccerMon / day_readiness (O1 confirmatory)
  - SoccerMon / day_fatigue   (O2 secondary)
  - PMData    / day_readiness (O1 confirmatory; limited-evidence track)
  - PMData    / day_fatigue   (O2 secondary; limited-evidence track)

Covers:
  - Full 50-player SoccerMon D-1 exact parity verification against Phase D v1.0
    (closing the remaining E2.1 2-player sample limitation during E2 execution).
  - D-1 (primary) and D-2 (conservative 1-day lag sensitivity) reconstructions.
  - V1 (LOPO for PMData; 5-fold grouped K-fold + Leave-TeamA/B-Out for SoccerMon).
  - V2 (chronological holdout with primary 29-day purge + minimal-gap sensitivity).
  - V3 (prospective personalization history curves & S0 abstention strata).
  - Inner-fold-only B2 window selection (never peeking at outer test folds).
  - Strongest applicable inner-fold comparator selection.
  - Identical evaluation support enforcement + separate prediction availability.
  - Participant-cluster BCa bootstrap (>=10,000), one-sided sign-flip permutation,
    improvement consistency, and PMData baseline-vs-baseline resolvability CI half-width.
  - Participant-level label distributions for pre-E3 `n_min` freeze.
  - Complete SHA-256 provenance manifests stored outside protected data directories.

Depends on Codex-owned modules:
  - `scripts.model_development.model2.baselines`
  - `scripts.model_development.model2.metrics`
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd

from . import baselines, metrics
from .d2_sensitivity import (
    ReconstructedFeatureResult,
    attach_original_targets,
    reconstruct_features_for_lag,
)
from .data_loader import Model2Dataset, load_model2_dataset
from .history import CausalHistoryStore
from .protocol import REPO_ROOT, ProtocolConfig, load_protocol
from .reproducibility import (
    EvaluationSupportLedger,
    build_experiment_manifest,
    write_experiment_manifest,
)
from .splits import (
    EvaluationSplit,
    generate_v1_inner_splits,
    generate_v1_outer_splits,
    generate_v2_chronological_splits,
    generate_v3_prospective_trajectories,
)

SUPERVISED_TRACKS: tuple[tuple[str, str], ...] = (
    ("SoccerMon", "day_readiness"),
    ("SoccerMon", "day_fatigue"),
    ("PMData", "day_readiness"),
    ("PMData", "day_fatigue"),
)

DEFAULT_B2_WINDOW_GRID: tuple[int, ...] = (7, 14, 28)
DEFAULT_B2_MIN_OBS: int = 3
DEFAULT_V3_HISTORY_GRID: tuple[int, ...] = (0, 7, 14, 28, 56, 84)


@dataclass(frozen=True)
class E2RunConfig:
    """Configurable diagnostic settings for E2 baseline execution.

    Note: `b2_window_grid`, `b2_min_obs`, and `v3_history_grid` are E2
    diagnostic defaults explicitly flagged as pending pre-E3 owner freeze.
    """

    output_dir: Path
    b2_window_grid: tuple[int, ...] = DEFAULT_B2_WINDOW_GRID
    b2_min_obs: int = DEFAULT_B2_MIN_OBS
    v3_history_grid: tuple[int, ...] = DEFAULT_V3_HISTORY_GRID
    s0_min_evaluated_history: int = 1
    bootstrap_resamples: int = 10000
    exact_permutation_max_n: int = 16
    mc_permutations: int = 20000
    verify_hashes: bool = True
    require_backup_verified: bool = True
    include_soccermon_full_d1_parity: bool = True
    tracks: tuple[tuple[str, str], ...] = SUPERVISED_TRACKS

    def __post_init__(self) -> None:
        if not self.b2_window_grid or any(w < 1 for w in self.b2_window_grid):
            raise ValueError(f"Invalid b2_window_grid: {self.b2_window_grid}")
        if self.b2_min_obs < 1:
            raise ValueError(f"b2_min_obs must be >= 1, got {self.b2_min_obs}")
        if self.bootstrap_resamples < 10000:
            raise ValueError(
                f"Pre-registered protocol requires bootstrap_resamples >= 10000, got {self.bootstrap_resamples}."
            )
        for tr, tid in self.tracks:
            if (tr, tid) not in SUPERVISED_TRACKS:
                raise ValueError(
                    f"Unsupported confirmatory/secondary track pair ({tr}, {tid}). "
                    "O3, REST, and WEEE must not enter E2 confirmatory/secondary execution."
                )


def _norm_output_guard(output_dir: Path) -> Path:
    resolved = output_dir.resolve()
    norm = str(resolved).replace("\\", "/")
    for protected in (
        "/datasets/recovery_performance/raw",
        "/datasets/recovery_performance/processed",
        "/datasets/recovery_performance/features",
    ):
        if protected in norm:
            raise PermissionError(
                f"Refusing to write E2 artifacts inside protected data directory: {resolved}"
            )
    return resolved


def _verify_full_d1_parity(
    reconstructed_d1: ReconstructedFeatureResult,
    dataset: Model2Dataset,
) -> dict[str, Any]:
    """Verify full-dataset D-1 feature reconstruction matches published Phase D v1.0."""
    pub = dataset.frame[
        ["participant_id", "anchor_date", "history_end", "feature_eligible", *dataset.predictor_cols]
    ]
    cmp_df = reconstructed_d1.features.merge(
        pub,
        on=["participant_id", "anchor_date"],
        suffixes=("_rec", "_pub"),
        validate="one_to_one",
    )
    if len(cmp_df) != len(pub):
        raise AssertionError(
            f"{dataset.track} full D-1 parity row count mismatch ({len(cmp_df)} vs {len(pub)})."
        )
    if not (cmp_df["history_end_rec"] == cmp_df["history_end_pub"]).all():
        raise AssertionError(f"{dataset.track} full D-1 parity history_end mismatch.")
    if not (cmp_df["feature_eligible_rec"] == cmp_df["feature_eligible_pub"]).all():
        raise AssertionError(f"{dataset.track} full D-1 parity feature_eligible mismatch.")

    mismatched_cols: list[str] = []
    for col in dataset.predictor_cols:
        a = cmp_df[f"{col}_rec"].to_numpy(dtype=float)
        b = cmp_df[f"{col}_pub"].to_numpy(dtype=float)
        if not np.allclose(a, b, equal_nan=True, atol=1e-12):
            mismatched_cols.append(col)
    if mismatched_cols:
        raise AssertionError(
            f"{dataset.track} full D-1 parity value mismatch on columns: {mismatched_cols}"
        )
    return {
        "track": dataset.track,
        "status": "PASS",
        "rows_verified": int(len(cmp_df)),
        "participants_verified": int(cmp_df["participant_id"].nunique()),
        "predictors_verified": len(dataset.predictor_cols),
    }


def _cutoff_str(anchor_date_str: str, lag_days: int) -> str:
    return (date.fromisoformat(anchor_date_str) - timedelta(days=lag_days)).isoformat()


def _select_b2_window_and_comparator_inner(
    df: pd.DataFrame,
    outer_split: EvaluationSplit,
    history_store: CausalHistoryStore,
    *,
    protocol: ProtocolConfig,
    lag_days: int,
    b2_window_grid: tuple[int, ...],
    b2_min_obs: int,
    availability: Literal["D_minus_1", "D_minus_2"],
) -> tuple[int, str, dict[str, float]]:
    """Select B2 window and strongest applicable baseline strictly inside training partition.

    For V1/V1_team_sensitivity: uses nested participant-grouped inner folds.
    For V2: splits `outer_split.train_idx` chronologically with the exact same
    lag-aware minimal-gap label-availability rule (never touching outer test rows!).
    """
    inner_preds: dict[str, list[tuple[str, float, float]]] = {}
    cand_names = ["B0", "B1_median", "B3_median"] + [f"B2_median_w{w}" for w in b2_window_grid]
    for c in cand_names:
        inner_preds[c] = []

    if outer_split.regime in ("V1", "V1_team_sensitivity"):
        inner_splits = generate_v1_inner_splits(outer_split, df, protocol=protocol)
        iter_splits = [(sp.train_idx, sp.test_idx) for sp in inner_splits]
    else:
        # V2 inner chronological validation strictly inside outer train_idx
        tr_sub = df.iloc[outer_split.train_idx]
        u_dates = sorted(pd.to_datetime(tr_sub["anchor_date"]).dt.date.unique())
        horizon = int(protocol.target_spec(outer_split.target_id)["horizon_days"])
        min_sep = lag_days + horizon
        if len(u_dates) < min_sep + 4:
            # Degenerate ultra-short inner train span: fall back to deterministic defaults
            return b2_window_grid[0], "B1_median", {"fallback_short_inner_span": float("nan")}
        split_pt = max(1, int(round(len(u_dates) * 0.75)))
        val_start = u_dates[split_pt]
        max_in_tr = val_start - timedelta(days=min_sep)
        a_dates = pd.to_datetime(df["anchor_date"]).dt.date
        tr_mask = np.zeros(len(df), dtype=bool)
        tr_mask[outer_split.train_idx] = True
        in_tr_idx = np.flatnonzero(tr_mask & (a_dates <= max_in_tr).to_numpy())
        in_val_idx = np.flatnonzero(tr_mask & (a_dates >= val_start).to_numpy())
        if len(in_tr_idx) == 0 or len(in_val_idx) == 0:
            return b2_window_grid[0], "B1_median", {"fallback_empty_inner_split": float("nan")}
        iter_splits = [(in_tr_idx, in_val_idx)]

    for in_tr_idx, in_val_idx in iter_splits:
        y_in_tr = df.iloc[in_tr_idx]["target_value"].to_numpy(dtype=float)
        b3_val = baselines.fit_b3_population(y_in_tr, stat="median")
        val_df = df.iloc[in_val_idx]
        for row in val_df.itertuples(index=False):
            pid = str(row.participant_id)
            y_true = float(row.target_value)
            cutoff = _cutoff_str(str(row.anchor_date), lag_days)

            p_b0 = baselines.predict_b0_persistence(history_store, pid, cutoff, max_date_guard=cutoff)
            if p_b0.status == "issued" and p_b0.value is not None:
                inner_preds["B0"].append((pid, y_true, p_b0.value))

            p_b1 = baselines.predict_b1_expanding(
                history_store, pid, cutoff, stat="median", min_obs=1, max_date_guard=cutoff
            )
            if p_b1.status == "issued" and p_b1.value is not None:
                inner_preds["B1_median"].append((pid, y_true, p_b1.value))

            p_b3 = baselines.predict_b3_population(b3_val, stat="median")
            if p_b3.status == "issued" and p_b3.value is not None:
                inner_preds["B3_median"].append((pid, y_true, p_b3.value))

            for w in b2_window_grid:
                p_b2 = baselines.predict_b2_window(
                    history_store,
                    pid,
                    cutoff,
                    window_days=w,
                    stat="median",
                    min_obs=b2_min_obs,
                    max_date_guard=cutoff,
                    fallback_to_b1=True,
                )
                if p_b2.status == "issued" and p_b2.value is not None:
                    inner_preds[f"B2_median_w{w}"].append((pid, y_true, p_b2.value))

    inner_macro_mae: dict[str, float] = {}
    for c, recs in inner_preds.items():
        if not recs:
            inner_macro_mae[c] = float("nan")
            continue
        pids, yt, yp = zip(*recs)
        inner_macro_mae[c] = float(metrics.macro_mae(list(pids), list(yt), list(yp)))

    valid_b2 = [
        (w, inner_macro_mae[f"B2_median_w{w}"])
        for w in b2_window_grid
        if np.isfinite(inner_macro_mae[f"B2_median_w{w}"])
    ]
    selected_w = min(valid_b2, key=lambda pair: (pair[1], pair[0]))[0] if valid_b2 else b2_window_grid[0]

    # Strongest applicable baseline among B0, B1_median, B2_median (selected_w)
    applicable = {
        "B0": inner_macro_mae.get("B0", float("nan")),
        "B1_median": inner_macro_mae.get("B1_median", float("nan")),
        "B2_median": inner_macro_mae.get(f"B2_median_w{selected_w}", float("nan")),
    }
    finite_app = [(k, v) for k, v in applicable.items() if np.isfinite(v)]
    selected_comparator = (
        min(finite_app, key=lambda pair: (pair[1], pair[0]))[0] if finite_app else "B1_median"
    )
    return int(selected_w), selected_comparator, inner_macro_mae


def _evaluate_split_group(
    *,
    regime_label: str,
    df: pd.DataFrame,
    splits: list[EvaluationSplit],
    history_store: CausalHistoryStore,
    protocol: ProtocolConfig,
    track: str,
    target_id: str,
    availability: Literal["D_minus_1", "D_minus_2"],
    lag_days: int,
    cfg: E2RunConfig,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run all B0-B3 baselines over a list of outer splits and collect OOF predictions."""
    pred_rows: list[dict[str, Any]] = []
    fold_selections: list[dict[str, Any]] = []

    for sp in splits:
        # Strict training-only B2 window and comparator selection
        selected_w, selected_comp, inner_maes = _select_b2_window_and_comparator_inner(
            df,
            sp,
            history_store,
            protocol=protocol,
            lag_days=lag_days,
            b2_window_grid=cfg.b2_window_grid,
            b2_min_obs=cfg.b2_min_obs,
            availability=availability,
        )
        fold_selections.append(
            {
                "split_id": sp.split_id,
                "n_train": sp.n_train,
                "n_test": sp.n_test,
                "n_train_participants": len(sp.train_participants),
                "n_test_participants": len(sp.test_participants),
                "exclusions": dict(sp.exclusions),
                "selected_b2_window_days": selected_w,
                "selected_inner_comparator": selected_comp,
                "inner_macro_mae": {k: (None if not np.isfinite(v) else float(v)) for k, v in inner_maes.items()},
                "split_metadata": dict(sp.metadata),
            }
        )

        # Training-population-only B3 fit (never sees outer test observations)
        y_train = df.iloc[sp.train_idx]["target_value"].to_numpy(dtype=float)
        b3_med = baselines.fit_b3_population(y_train, stat="median")
        b3_avg = baselines.fit_b3_population(y_train, stat="mean")

        test_df = df.iloc[sp.test_idx]
        for row in test_df.itertuples(index=False):
            pid = str(row.participant_id)
            a_date = str(row.anchor_date)
            cutoff = _cutoff_str(a_date, lag_days)
            y_true = float(row.target_value)
            team_id = str(getattr(row, "team_id", "")) if "team_id" in test_df.columns else ""

            preds = {
                "B0": baselines.predict_b0_persistence(history_store, pid, cutoff, max_date_guard=cutoff),
                "B1_median": baselines.predict_b1_expanding(
                    history_store, pid, cutoff, stat="median", min_obs=1, max_date_guard=cutoff
                ),
                "B1_mean": baselines.predict_b1_expanding(
                    history_store, pid, cutoff, stat="mean", min_obs=1, max_date_guard=cutoff
                ),
                "B2_median": baselines.predict_b2_window(
                    history_store,
                    pid,
                    cutoff,
                    window_days=selected_w,
                    stat="median",
                    min_obs=cfg.b2_min_obs,
                    max_date_guard=cutoff,
                    fallback_to_b1=True,
                ),
                "B2_mean": baselines.predict_b2_window(
                    history_store,
                    pid,
                    cutoff,
                    window_days=selected_w,
                    stat="mean",
                    min_obs=cfg.b2_min_obs,
                    max_date_guard=cutoff,
                    fallback_to_b1=True,
                ),
                "B3_median": baselines.predict_b3_population(b3_med, stat="median"),
                "B3_mean": baselines.predict_b3_population(b3_avg, stat="mean"),
            }

            rec: dict[str, Any] = {
                "track": track,
                "target_id": target_id,
                "regime_label": regime_label,
                "availability": availability,
                "split_id": sp.split_id,
                "participant_id": pid,
                "team_id": team_id,
                "anchor_date": a_date,
                "cutoff_date": cutoff,
                "y_true": y_true,
                "selected_b2_window_days": selected_w,
                "selected_inner_comparator": selected_comp,
            }
            for name, p in preds.items():
                rec[f"pred_{name}"] = np.nan if p.value is None else float(p.value)
                rec[f"status_{name}"] = p.status
                rec[f"n_obs_{name}"] = int(p.n_obs)
            pred_rows.append(rec)

    oof = pd.DataFrame(pred_rows)
    if oof.empty:
        return oof, {"regime_label": regime_label, "status": "EMPTY", "folds": fold_selections}

    # Build identical-support ledger across eligible evaluation anchors
    eligible_keys = [(str(r.participant_id), str(r.anchor_date)) for r in oof.itertuples(index=False)]
    # In V2 expanding or multi-split, deduplicate by (split_id, pid, anchor_date) if needed
    unique_keys = len(set(eligible_keys)) == len(eligible_keys)
    ledger_summary: dict[str, Any]
    if unique_keys:
        cand_statuses = {
            name: {
                (str(r.participant_id), str(r.anchor_date)): str(getattr(r, f"status_{name}"))
                for r in oof.itertuples(index=False)
            }
            for name in baselines.BASELINE_NAMES
        }
        ledger = EvaluationSupportLedger(
            track=track,
            target_id=target_id,
            regime=regime_label,
            split_id=f"{regime_label}_{availability}",
            eligible_anchor_keys=tuple(eligible_keys),
            candidate_predictions=cand_statuses,
            is_primary_comparison=True,
            uncertainty_dependent_abstention_used=False,
        )
        common_keys = set(ledger.identical_support_keys(list(baselines.BASELINE_NAMES)))
        avail_report = ledger.candidate_availability_report()
        common_mask = oof.apply(
            lambda r: (str(r["participant_id"]), str(r["anchor_date"])) in common_keys, axis=1
        )
        ledger_summary = {
            "eligible_anchors": len(eligible_keys),
            "identical_support_anchors": int(common_mask.sum()),
            "availability": avail_report,
        }
    else:
        common_mask = np.ones(len(oof), dtype=bool)
        for name in baselines.BASELINE_NAMES:
            common_mask &= oof[f"status_{name}"].to_numpy() == "issued"
        ledger_summary = {
            "eligible_anchors": int(len(oof)),
            "identical_support_anchors": int(common_mask.sum()),
            "availability": {
                name: {
                    "eligible_anchors": int(len(oof)),
                    "predictions_issued": int((oof[f"status_{name}"] == "issued").sum()),
                }
                for name in baselines.BASELINE_NAMES
            },
        }

    oof_common = oof.loc[common_mask].copy()
    tail_dir = "low" if target_id == "day_readiness" else "high"
    tail_thr = float(np.quantile(oof_common["y_true"].to_numpy(dtype=float), 0.2 if tail_dir == "low" else 0.8)) if len(oof_common) else float("nan")

    # Metrics on identical support for every baseline (median primary, mean secondary)
    metrics_by_baseline: dict[str, Any] = {}
    if not oof_common.empty:
        pids_c = oof_common["participant_id"].tolist()
        yt_c = oof_common["y_true"].to_numpy(dtype=float)
        pers_c = oof_common["pred_B0"].to_numpy(dtype=float)
        for name in baselines.BASELINE_NAMES:
            yp_c = oof_common[f"pred_{name}"].to_numpy(dtype=float)
            bundle = metrics.compute_metric_bundle(
                pids_c,
                yt_c,
                yp_c,
                persistence_ref=pers_c,
                tail_direction=tail_dir,
                tail_threshold=tail_thr,
            )
            metrics_by_baseline[name] = bundle

        # Team breakdown for SoccerMon
        team_breakdown: dict[str, Any] = {}
        if track == "SoccerMon" and "team_id" in oof_common.columns:
            for team in sorted(oof_common["team_id"].unique()):
                sub_t = oof_common.loc[oof_common["team_id"] == team]
                if not sub_t.empty:
                    team_breakdown[team] = {
                        name: float(
                            metrics.macro_mae(
                                sub_t["participant_id"].tolist(),
                                sub_t["y_true"].to_numpy(dtype=float),
                                sub_t[f"pred_{name}"].to_numpy(dtype=float),
                            )
                        )
                        for name in baselines.BASELINE_NAMES
                    }
    else:
        team_breakdown = {}

    # Pairwise baseline-vs-baseline contrasts (required for PMData resolvability & E2 reporting)
    contrasts: dict[str, Any] = {}
    if not oof_common.empty:
        pids_c = oof_common["participant_id"].tolist()
        yt_c = oof_common["y_true"].to_numpy(dtype=float)
        for cand, comp in (
            ("B1_median", "B0"),
            ("B2_median", "B0"),
            ("B2_median", "B1_median"),
            ("B1_median", "B3_median"),
            ("B2_median", "B3_median"),
            ("B0", "B3_median"),
        ):
            yc = oof_common[f"pred_{cand}"].to_numpy(dtype=float)
            yb = oof_common[f"pred_{comp}"].to_numpy(dtype=float)
            diffs_df = metrics.participant_paired_mae_diffs(pids_c, yt_c, yc, yb, min_labels_per_participant=1)
            boot = metrics.participant_cluster_bca_bootstrap(
                pids_c,
                yt_c,
                yc,
                yb,
                n_resamples=cfg.bootstrap_resamples,
                ci_level=0.95,
                seed=int(protocol.raw["acceptance_criteria"]["statistical_superiority"]["bootstrap_seed"]),
                estimand="relative_macro_mae_skill",
            )
            perm = metrics.sign_flip_permutation_test(
                diffs_df["mae_diff"].to_numpy(dtype=float),
                seed=int(protocol.raw["acceptance_criteria"]["statistical_superiority"]["permutation_seed"]),
                exact_max_n=cfg.exact_permutation_max_n,
                n_mc_permutations=cfg.mc_permutations,
            )
            cons = metrics.participant_improvement_consistency(diffs_df["mae_diff"].to_numpy(dtype=float))
            contrasts[f"{cand}_vs_{comp}"] = {
                "bootstrap_skill": boot.__dict__,
                "sign_flip_permutation": perm.__dict__,
                "consistency": cons.__dict__,
            }

    # Outer-test best baseline shown purely as conservative sensitivity (never for selection)
    outer_best = None
    if metrics_by_baseline:
        primary_cands = ("B0", "B1_median", "B2_median")
        outer_best = min(primary_cands, key=lambda n: metrics_by_baseline[n]["macro_mae"])

    summary = {
        "regime_label": regime_label,
        "availability": availability,
        "support_ledger": ledger_summary,
        "tail_diagnostic": {"direction": tail_dir, "threshold": None if not np.isfinite(tail_thr) else tail_thr},
        "metrics_identical_support": metrics_by_baseline,
        "outer_test_best_baseline_sensitivity": outer_best,
        "team_macro_mae_identical_support": team_breakdown,
        "pairwise_baseline_contrasts": contrasts,
        "folds": fold_selections,
    }
    return oof, summary


def _evaluate_v3_baselines(
    *,
    df: pd.DataFrame,
    dataset: Model2Dataset,
    history_store: CausalHistoryStore,
    availability: Literal["D_minus_1", "D_minus_2"],
    cfg: E2RunConfig,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Evaluate B0-B3 prospectively across history-length strata (V3)."""
    trajs = generate_v3_prospective_trajectories(
        dataset,
        history_store,
        frame=df,
        availability=availability,
        history_grid=cfg.v3_history_grid,
        min_evaluated_s0_history=cfg.s0_min_evaluated_history,
    )
    rows: list[dict[str, Any]] = []
    for tr in trajs:
        y_pop = df.iloc[tr.population_train_idx]["target_value"].to_numpy(dtype=float)
        b3_med = baselines.fit_b3_population(y_pop, stat="median")
        eval_sub = df.iloc[tr.evaluation_idx]
        for row, cutoff, h_count, stratum, s0_st in zip(
            eval_sub.itertuples(index=False),
            tr.history_cutoffs,
            tr.available_history_counts,
            tr.history_strata,
            tr.s0_support_status,
        ):
            pid = tr.evaluation_participant
            y_true = float(row.target_value)
            p_b0 = baselines.predict_b0_persistence(history_store, pid, cutoff, max_date_guard=cutoff)
            p_b1 = baselines.predict_b1_expanding(
                history_store, pid, cutoff, stat="median", min_obs=1, max_date_guard=cutoff
            )
            p_b2 = baselines.predict_b2_window(
                history_store,
                pid,
                cutoff,
                window_days=14,
                stat="median",
                min_obs=cfg.b2_min_obs,
                max_date_guard=cutoff,
                fallback_to_b1=True,
            )
            p_b3 = baselines.predict_b3_population(b3_med, stat="median", descriptive_only=True)
            rows.append(
                {
                    "participant_id": pid,
                    "anchor_date": str(row.anchor_date),
                    "cutoff_date": cutoff,
                    "available_history_count": int(h_count),
                    "history_stratum": stratum,
                    "s0_support_status": s0_st,
                    "y_true": y_true,
                    "pred_B0": np.nan if p_b0.value is None else float(p_b0.value),
                    "status_B0": p_b0.status,
                    "pred_B1_median": np.nan if p_b1.value is None else float(p_b1.value),
                    "status_B1_median": p_b1.status,
                    "pred_B2_w14_median": np.nan if p_b2.value is None else float(p_b2.value),
                    "status_B2_w14_median": p_b2.status,
                    "pred_B3_median_descriptive": np.nan if p_b3.value is None else float(p_b3.value),
                    "status_B3_median_descriptive": p_b3.status,
                }
            )
    v3_df = pd.DataFrame(rows)
    strata_summary: dict[str, Any] = {}
    for stratum, sub in v3_df.groupby("history_stratum", sort=True):
        s_info: dict[str, Any] = {
            "n_anchors": int(len(sub)),
            "n_participants": int(sub["participant_id"].nunique()),
            "s0_abstentions": int((sub["s0_support_status"] == "abstain_insufficient_history").sum()),
        }
        for col_name in ("B0", "B1_median", "B2_w14_median", "B3_median_descriptive"):
            ok = sub.loc[sub[f"status_{col_name}"] == "issued"]
            if not ok.empty:
                s_info[f"macro_mae_{col_name}"] = float(
                    metrics.macro_mae(
                        ok["participant_id"].tolist(),
                        ok["y_true"].to_numpy(dtype=float),
                        ok[f"pred_{col_name}"].to_numpy(dtype=float),
                    )
                )
            else:
                s_info[f"macro_mae_{col_name}"] = None
        strata_summary[str(stratum)] = s_info

    return v3_df, {
        "availability": availability,
        "history_grid_diagnostic_only": list(cfg.v3_history_grid),
        "s0_abstention_policy": "abstain_insufficient_history; B3 descriptive_only",
        "s2_adaptation_implemented": False,
        "strata": strata_summary,
    }


def _participant_label_distribution(df: pd.DataFrame) -> dict[str, Any]:
    counts = df.groupby("participant_id").size().sort_index()
    vals = counts.to_numpy(dtype=float)
    return {
        "n_participants": int(len(vals)),
        "total_labels": int(vals.sum()),
        "min": int(vals.min()),
        "p10": float(np.quantile(vals, 0.10)),
        "p25": float(np.quantile(vals, 0.25)),
        "median": float(np.quantile(vals, 0.50)),
        "p75": float(np.quantile(vals, 0.75)),
        "max": int(vals.max()),
        "per_participant": {str(k): int(v) for k, v in counts.items()},
        "note": "Informs pre-E3 freeze of n_min comparable participant label count.",
    }


def run_e2_suite(cfg: E2RunConfig, *, protocol: ProtocolConfig | None = None) -> dict[str, Any]:
    """Run the complete Model 2 Phase E2 baseline suite across all configured tracks."""
    proto = protocol or load_protocol()
    if cfg.require_backup_verified:
        proto.assert_backup_verified_for_full_run()

    out_root = _norm_output_guard(cfg.output_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    delta = float(proto.raw["acceptance_criteria"]["practical_margin"]["delta"])

    suite_summary: dict[str, Any] = {
        "protocol_id": proto.protocol_id,
        "protocol_sha256": proto.sha256,
        "practical_margin_delta": delta,
        "diagnostic_config": {
            "b2_window_grid_pending_freeze": list(cfg.b2_window_grid),
            "b2_min_obs_pending_freeze": cfg.b2_min_obs,
            "v3_history_grid_pending_freeze": list(cfg.v3_history_grid),
            "bootstrap_resamples": cfg.bootstrap_resamples,
            "exact_permutation_max_n": cfg.exact_permutation_max_n,
            "mc_permutations": cfg.mc_permutations,
        },
        "full_d1_parity_checks": {},
        "tracks": {},
        "pmdata_resolvability_summary": {},
    }

    # Cache Phase C D-1 / D-2 reconstructions per dataset track so each CSV is parsed once
    d1_cache: dict[str, ReconstructedFeatureResult] = {}
    d2_cache: dict[str, ReconstructedFeatureResult] = {}
    hist_cache: dict[tuple[str, str], CausalHistoryStore] = {}

    for track, target_id in cfg.tracks:
        track_dir = out_root / f"{track}_{target_id}"
        track_dir.mkdir(parents=True, exist_ok=True)

        dataset = load_model2_dataset(
            track,
            target_id,
            protocol=proto,
            verify_hashes=cfg.verify_hashes,
        )
        # Full-track D-1 parity check (once per dataset track; covers all 50 SoccerMon players!)
        if track not in d1_cache and (cfg.include_soccermon_full_d1_parity or track == "PMData"):
            d1_rec = reconstruct_features_for_lag(track, lag_days=1)
            d1_cache[track] = d1_rec
            suite_summary["full_d1_parity_checks"][track] = _verify_full_d1_parity(d1_rec, dataset)

        if track not in d2_cache:
            d2_rec = reconstruct_features_for_lag(track, lag_days=2)
            d2_cache[track] = d2_rec
            # Save separate D-2 sensitivity feature table (never inside Phase D release!)
            d2_path = out_root / f"{track}_d2_reconstructed_features.csv"
            d2_rec.features.to_csv(d2_path, index=False)

        # Build causal history store from Phase C daily wellness (includes participant day 0)
        hist_key = (track, target_id)
        if hist_key not in hist_cache:
            hist_cache[hist_key] = CausalHistoryStore.from_phase_c_daily(track, target_id)
        history_store = hist_cache[hist_key]

        # Also cross-check Phase D target-table history store count (auditable provenance)
        hist_d = CausalHistoryStore.from_dataset(dataset)

        # Prepare D-1 and D-2 supervised DataFrames (exact original anchor/target dates preserved)
        sup_d1 = dataset.supervised_frame
        d2_full = attach_original_targets(d2_cache[track], dataset)
        sup_d2 = d2_full.loc[d2_full["modeling_eligible"] == 1].reset_index(drop=True)

        track_results: dict[str, Any] = {
            "track": track,
            "target_id": target_id,
            "evidence_class": dataset.evidence_class,
            "history_store_counts": {
                "phase_c_daily_valid_observations": history_store.total_valid_observations(),
                "phase_c_daily_withheld_observations": history_store.total_withheld_observations(),
                "phase_d_target_table_valid_observations": hist_d.total_valid_observations(),
            },
            "label_distribution_d1": _participant_label_distribution(sup_d1),
            "label_distribution_d2": _participant_label_distribution(sup_d2),
            "evaluations": {},
        }

        all_fold_ids: list[str] = []
        for avail_id, lag_days, sup_df in (
            ("D_minus_1", 1, sup_d1),
            ("D_minus_2", 2, sup_d2),
        ):
            # V1 outer (+ SoccerMon leave-team-out sensitivities separated)
            v1_all = generate_v1_outer_splits(
                dataset,
                frame=sup_df,
                protocol=proto,
                include_team_sensitivities=(track == "SoccerMon"),
            )
            v1_core = [s for s in v1_all if s.regime == "V1"]
            v1_team = [s for s in v1_all if s.regime == "V1_team_sensitivity"]

            oof_v1, sum_v1 = _evaluate_split_group(
                regime_label="V1",
                df=sup_df,
                splits=v1_core,
                history_store=history_store,
                protocol=proto,
                track=track,
                target_id=target_id,
                availability=avail_id,
                lag_days=lag_days,
                cfg=cfg,
            )
            oof_v1.to_csv(track_dir / f"oof_V1_{avail_id}.csv", index=False)
            track_results["evaluations"][f"V1_{avail_id}"] = sum_v1
            all_fold_ids.extend(s.split_id for s in v1_core)

            if v1_team:
                oof_lto, sum_lto = _evaluate_split_group(
                    regime_label="V1_leave_team_out",
                    df=sup_df,
                    splits=v1_team,
                    history_store=history_store,
                    protocol=proto,
                    track=track,
                    target_id=target_id,
                    availability=avail_id,
                    lag_days=lag_days,
                    cfg=cfg,
                )
                oof_lto.to_csv(track_dir / f"oof_V1_leave_team_out_{avail_id}.csv", index=False)
                track_results["evaluations"][f"V1_leave_team_out_{avail_id}"] = sum_lto
                all_fold_ids.extend(s.split_id for s in v1_team)

            # V2 primary purge + minimal-gap sensitivity
            for purge_mode in ("primary", "minimal_gap"):
                v2_splits = generate_v2_chronological_splits(
                    dataset,
                    frame=sup_df,
                    protocol=proto,
                    purge_mode=purge_mode,
                    availability=avail_id,
                    b2_max_window_days=max(cfg.b2_window_grid),
                    mode="holdout",
                )
                oof_v2, sum_v2 = _evaluate_split_group(
                    regime_label=f"V2_{purge_mode}",
                    df=sup_df,
                    splits=v2_splits,
                    history_store=history_store,
                    protocol=proto,
                    track=track,
                    target_id=target_id,
                    availability=avail_id,
                    lag_days=lag_days,
                    cfg=cfg,
                )
                oof_v2.to_csv(track_dir / f"oof_V2_{purge_mode}_{avail_id}.csv", index=False)
                track_results["evaluations"][f"V2_{purge_mode}_{avail_id}"] = sum_v2
                all_fold_ids.extend(s.split_id for s in v2_splits)

            # V3 prospective personalization curves
            v3_df, v3_sum = _evaluate_v3_baselines(
                df=sup_df,
                dataset=dataset,
                history_store=history_store,
                availability=avail_id,
                cfg=cfg,
            )
            v3_df.to_csv(track_dir / f"v3_prospective_{avail_id}.csv", index=False)
            track_results["evaluations"][f"V3_{avail_id}"] = v3_sum

        # PMData baseline-vs-baseline resolvability assessment (CI half-width vs delta)
        if track == "PMData":
            res_map: dict[str, Any] = {}
            for key_eval in ("V1_D_minus_1", "V2_primary_D_minus_1"):
                contrasts = track_results["evaluations"][key_eval]["pairwise_baseline_contrasts"]
                hw_list = {
                    cname: cval["bootstrap_skill"]["half_width"]
                    for cname, cval in contrasts.items()
                }
                max_hw = max(
                    (float(v) for v in hw_list.values() if v is not None and np.isfinite(v)),
                    default=float("nan"),
                )
                res_map[key_eval] = {
                    "delta": delta,
                    "contrast_ci_half_widths": hw_list,
                    "max_ci_half_width": None if not np.isfinite(max_hw) else float(max_hw),
                    "exploratory_only_flag": bool(np.isfinite(max_hw) and max_hw >= delta),
                    "rule": "If CI half-width >= delta (0.05), PMData candidate tests are exploratory.",
                }
            suite_summary["pmdata_resolvability_summary"][target_id] = res_map

        # Write per-track results and reproducibility manifest
        (track_dir / "e2_track_summary.json").write_text(
            json.dumps(track_results, indent=2) + "\n", encoding="utf-8"
        )
        manifest = build_experiment_manifest(
            experiment_id=f"model2_e2_baselines_{track}_{target_id}",
            protocol=proto,
            manifest_check=dataset.manifest_check,
            target_id=target_id,
            regime="V1_V2_V3",
            availability="D_minus_1_and_D_minus_2",
            fold_ids=all_fold_ids,
            script_paths=[
                proto.path,
                Path(__file__),
                Path(baselines.__file__),
                Path(metrics.__file__),
            ],
            seeds={
                "master_seed": proto.master_seed,
                "bootstrap_seed": int(
                    proto.raw["acceptance_criteria"]["statistical_superiority"]["bootstrap_seed"]
                ),
                "permutation_seed": int(
                    proto.raw["acceptance_criteria"]["statistical_superiority"]["permutation_seed"]
                ),
            },
            notes=[
                "B2 window grid and V3 history grid are diagnostic defaults pending pre-E3 freeze.",
                "O3, REST, and WEEE are excluded from confirmatory/secondary E2 execution.",
            ],
        )
        write_experiment_manifest(manifest, track_dir / "experiment_manifest.json")
        suite_summary["tracks"][f"{track}_{target_id}"] = track_results

    suite_path = out_root / "e2_suite_summary.json"
    suite_path.write_text(json.dumps(suite_summary, indent=2) + "\n", encoding="utf-8")
    return suite_summary
