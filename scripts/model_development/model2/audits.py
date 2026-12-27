"""Mandatory scientific leakage audits and subgroup diagnostics for Model 2 Phase E4."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from . import metrics
from .candidates import fit_candidate_on_fold
from .splits import EvaluationSplit


def within_participant_target_shuffle_audit(
    df: pd.DataFrame,
    split: EvaluationSplit,
    candidate_name: str,
    params: dict[str, Any],
    *,
    predictor_cols: tuple[str, ...],
    track: str,
    target_id: str,
    native_scale: tuple[float, float],
    zero_semantics_established: bool,
    y_comparator_test: np.ndarray,
    seed: int = 20261221,
) -> dict[str, Any]:
    """Shuffle training labels strictly within each participant and confirm skill collapses.

    Criterion C6: shuffled skill 95% CI contains 0 or is negative (point estimate
    does not retain spurious positive skill).
    """
    rng = np.random.default_rng(seed)
    tr_df = df.iloc[split.train_idx].copy()
    te_df = df.iloc[split.test_idx]
    y_shuf = tr_df["target_value"].to_numpy(dtype=float).copy()
    pids_tr = tr_df["participant_id"].to_numpy()
    for pid in np.unique(pids_tr):
        idx = np.flatnonzero(pids_tr == pid)
        rng.shuffle(y_shuf[idx])

    fitted = fit_candidate_on_fold(
        candidate_name,
        params,
        tr_df.loc[:, list(predictor_cols)],
        y_shuf,
        predictor_cols=predictor_cols,
        track=track,
        target_id=target_id,
        fold_id=f"{split.split_id}__target_shuffle_audit",
        native_scale=native_scale,
        zero_semantics_established=zero_semantics_established,
        groups_train=pids_tr,
        seed=seed,
    )
    y_pred_shuf = fitted.predict(te_df.loc[:, list(predictor_cols)])
    pids_te = te_df["participant_id"].tolist()
    y_te = te_df["target_value"].to_numpy(dtype=float)

    boot = metrics.participant_cluster_bca_bootstrap(
        pids_te,
        y_te,
        y_pred_shuf,
        y_comparator_test,
        n_resamples=10000,
        ci_level=0.95,
        seed=seed,
        estimand="relative_macro_mae_skill",
    )
    ci_ok = (
        (boot.ci_lower is not None and boot.ci_lower <= 0.0)
        or (boot.point_estimate is not None and boot.point_estimate <= 0.0)
    )
    passed = bool(not boot.degenerate and ci_ok)
    return {
        "audit": "within_participant_target_shuffle",
        "candidate": candidate_name,
        "split_id": split.split_id,
        "shuffled_macro_mae": float(metrics.macro_mae(pids_te, y_te, y_pred_shuf)),
        "bootstrap_skill": boot.__dict__,
        "passed": passed,
    }


def one_day_feature_shift_probe(
    df: pd.DataFrame,
    split: EvaluationSplit,
    candidate_name: str,
    params: dict[str, Any],
    *,
    predictor_cols: tuple[str, ...],
    track: str,
    target_id: str,
    native_scale: tuple[float, float],
    zero_semantics_established: bool,
    y_pred_unshifted: np.ndarray,
    seed: int = 20261222,
) -> dict[str, Any]:
    """Shift each participant's test predictor rows 1 extra record backward as a timing probe."""
    te_df = df.iloc[split.test_idx].copy()
    tr_df = df.iloc[split.train_idx]
    shifted_X = te_df.loc[:, list(predictor_cols)].copy()
    for _, grp_idx in te_df.groupby("participant_id").groups.items():
        pos = te_df.index.get_indexer(grp_idx)
        shifted_X.iloc[pos] = shifted_X.iloc[pos].shift(1)
    # Rows where shift introduced NaN on first row of participant are evaluated on common finite rows
    valid_mask = shifted_X.notna().any(axis=1).to_numpy()
    if valid_mask.sum() < 5:
        return {"audit": "one_day_feature_shift_probe", "status": "INSUFFICIENT_SUPPORT"}

    fitted = fit_candidate_on_fold(
        candidate_name,
        params,
        tr_df.loc[:, list(predictor_cols)],
        tr_df["target_value"].to_numpy(dtype=float),
        predictor_cols=predictor_cols,
        track=track,
        target_id=target_id,
        fold_id=f"{split.split_id}__shift_probe",
        native_scale=native_scale,
        zero_semantics_established=zero_semantics_established,
        groups_train=tr_df["participant_id"].to_numpy(),
        seed=seed,
    )
    y_pred_shift = fitted.predict(shifted_X.loc[valid_mask])
    pids = te_df.loc[valid_mask, "participant_id"].tolist()
    y_te = te_df.loc[valid_mask, "target_value"].to_numpy(dtype=float)
    mae_un = float(metrics.macro_mae(pids, y_te, y_pred_unshifted[valid_mask]))
    mae_sh = float(metrics.macro_mae(pids, y_te, y_pred_shift))
    return {
        "audit": "one_day_feature_shift_probe",
        "candidate": candidate_name,
        "split_id": split.split_id,
        "n_evaluated": int(valid_mask.sum()),
        "macro_mae_unshifted": mae_un,
        "macro_mae_shifted_1row": mae_sh,
        "mae_degradation": float(mae_sh - mae_un),
        "note": "Diagnostic probe: positive degradation indicates temporal sensitivity as expected.",
    }


def participant_identity_probe(
    df: pd.DataFrame,
    split: EvaluationSplit,
    predictor_cols: tuple[str, ...],
) -> dict[str, Any]:
    """Diagnostic checking how strongly participant-level target variance is captured by predictors."""
    tr_df = df.iloc[split.train_idx]
    te_df = df.iloc[split.test_idx]
    y_tr = tr_df["target_value"].to_numpy(dtype=float)
    y_te = te_df["target_value"].to_numpy(dtype=float)
    # Within-train global variance vs between-participant variance (ICC-like diagnostic)
    grand_mean = float(np.mean(y_tr))
    grp_means = tr_df.groupby("participant_id")["target_value"].mean()
    counts = tr_df.groupby("participant_id").size()
    between_ss = float(np.sum(counts * (grp_means - grand_mean) ** 2))
    total_ss = float(np.sum((y_tr - grand_mean) ** 2))
    eta_sq = (between_ss / total_ss) if total_ss > 0 else 0.0

    # Simple Ridge probe on predictors predicting train participant means vs raw target
    X_tr = tr_df.loc[:, list(predictor_cols)].fillna(tr_df.loc[:, list(predictor_cols)].median())
    X_te = te_df.loc[:, list(predictor_cols)].fillna(tr_df.loc[:, list(predictor_cols)].median())
    # Guard if a column is all-NaN in train
    X_tr = X_tr.fillna(0.0)
    X_te = X_te.fillna(0.0)
    reg = Ridge(alpha=10.0).fit(X_tr, y_tr)
    pred_te = reg.predict(X_te)
    return {
        "audit": "participant_identity_probe",
        "split_id": split.split_id,
        "train_between_participant_variance_share": float(eta_sq),
        "test_pred_std": float(np.std(pred_te)),
        "test_target_std": float(np.std(y_te)),
        "note": "Participant IDs are excluded from predictor allowlists; high eta^2 reflects repeated-measures clustering.",
    }


def top_feature_ablation_audit(
    df: pd.DataFrame,
    split: EvaluationSplit,
    candidate_name: str,
    params: dict[str, Any],
    *,
    predictor_cols: tuple[str, ...],
    track: str,
    target_id: str,
    native_scale: tuple[float, float],
    zero_semantics_established: bool,
    base_macro_mae: float,
    seed: int = 20261223,
) -> dict[str, Any]:
    """Ablate primary self-history feature (`last_readiness` or `last_fatigue`) and report MAE impact."""
    primary_feat = "last_fatigue" if target_id == "day_fatigue" else "last_readiness"
    if primary_feat not in predictor_cols:
        return {"audit": "top_feature_ablation", "status": "PRIMARY_FEATURE_NOT_FOUND"}
    reduced_cols = tuple(c for c in predictor_cols if c != primary_feat)
    tr_df = df.iloc[split.train_idx]
    te_df = df.iloc[split.test_idx]
    fitted = fit_candidate_on_fold(
        candidate_name,
        params,
        tr_df.loc[:, list(reduced_cols)],
        tr_df["target_value"].to_numpy(dtype=float),
        predictor_cols=reduced_cols,
        track=track,
        target_id=target_id,
        fold_id=f"{split.split_id}__ablate_{primary_feat}",
        native_scale=native_scale,
        zero_semantics_established=zero_semantics_established,
        groups_train=tr_df["participant_id"].to_numpy(),
        seed=seed,
    )
    preds = fitted.predict(te_df.loc[:, list(reduced_cols)])
    ablated_mae = float(
        metrics.macro_mae(
            te_df["participant_id"].tolist(),
            te_df["target_value"].to_numpy(dtype=float),
            preds,
        )
    )
    return {
        "audit": "top_feature_ablation",
        "ablated_feature": primary_feat,
        "base_macro_mae": float(base_macro_mae),
        "ablated_macro_mae": ablated_mae,
        "delta_mae_when_removed": float(ablated_mae - base_macro_mae),
    }


def subgroup_diagnostics(
    oof_df: pd.DataFrame,
    pred_col: str,
    *,
    track: str,
    target_id: str,
) -> dict[str, Any]:
    """Report non-gating subgroup macro MAE diagnostics (team, day-of-week, tail, missingness)."""
    if oof_df.empty:
        return {"status": "EMPTY"}
    work = oof_df.copy()
    work["dow"] = pd.to_datetime(work["anchor_date"]).dt.day_name()
    out: dict[str, Any] = {}

    if track == "SoccerMon" and "team_id" in work.columns:
        team_map: dict[str, float] = {}
        for team, sub in work.groupby("team_id", sort=True):
            team_map[str(team)] = float(
                metrics.macro_mae(sub["participant_id"].tolist(), sub["y_true"].to_numpy(float), sub[pred_col].to_numpy(float))
            )
        out["by_team"] = team_map

    dow_map: dict[str, float] = {}
    for dow, sub in work.groupby("dow", sort=True):
        dow_map[str(dow)] = float(
            metrics.macro_mae(sub["participant_id"].tolist(), sub["y_true"].to_numpy(float), sub[pred_col].to_numpy(float))
        )
    out["by_day_of_week"] = dow_map

    if "n_missing_predictors" in work.columns:
        miss_map: dict[str, float] = {}
        for m_cnt, sub in work.groupby("n_missing_predictors", sort=True):
            miss_map[str(int(m_cnt))] = float(
                metrics.macro_mae(sub["participant_id"].tolist(), sub["y_true"].to_numpy(float), sub[pred_col].to_numpy(float))
            )
        out["by_missing_predictor_count"] = miss_map

    tail_dir = "low" if target_id == "day_readiness" else "high"
    thr = float(np.quantile(work["y_true"].to_numpy(float), 0.2 if tail_dir == "low" else 0.8))
    t_mae, t_n = metrics.tail_mae(work["y_true"].to_numpy(float), work[pred_col].to_numpy(float), direction=tail_dir, threshold=thr)
    out["tail"] = {"direction": tail_dir, "threshold": thr, "n_days": t_n, "mae": None if not np.isfinite(t_mae) else float(t_mae)}
    return out
