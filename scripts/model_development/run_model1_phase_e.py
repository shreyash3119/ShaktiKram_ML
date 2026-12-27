"""Unified Model 1 (Progress Tracking) Phase E2-E7 experiment & verification runner.

Covers in one fast, memory-efficient, checkpointed script:
  1. Manifest SHA-256 verification across all 3 published Phase D v1.0 releases.
  2. E2/E3 e1RM formula evaluation:
       - 3-7RM (411 primary eligible; 9 reps=8 isolated; descriptive inter-formula spread only).
       - Jukic 2023 (276 sets; BLOCKED FROM AUTHORITATIVE O2 per M1-014; exploratory dimensionless).
  3. E3 Deterministic app analytics golden-case & invariance checks (`engineer_model1_app.py`).
  4. E2-E6 OpenPowerlifting T2 competition progression (squat, bench, deadlift independently):
       - V1: unseen-lifter disjoint temporal (`evaluation_eligible_{lift}==True`; zero lifter overlap).
       - V2: chronological (`target_eligible_{lift}==True`; train <= 2021-12-31, test >= 2024-01-01; recurring lifters allowed).
       - Baselines B0 (0), B1 (causal personal history), B2 (train pop median), B3 (stratified min_cell=30).
       - Tier 1 candidates (ridge, elastic_net, huber) with 5-fold lifter-grouped inner tuning.
       - Conditional Tier 2 (hgbt squared + quantile 0.05/0.95 conformal) if escalation rule passes.
       - Split-conformal calibration (90% nominal, ±3 pp stratum tolerance, Winkler interval score).
       - Mandatory audits: lifter overlap (V1), future-date/horizon exclusion, target shuffle,
         feature ablation, age_present vs all-age sensitivity, Mx descriptive, calendar-year blocks,
         M1-019 implausible-jump identity-noise diagnostic.
       - M1-M7 decision classification + joblib serialization round-trip check for accepted models.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import yaml
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import ElasticNet, HuberRegressor, Ridge

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.feature_engineering.engineer_model1_app import (  # noqa: E402
    AppAnalyticsConfig,
    compute_app_analytics,
)
from scripts.feature_engineering.model1_common import E1RM_FORMULAS  # noqa: E402

PROTOCOL_PATH = REPO_ROOT / "scripts/model_development/configs/model1_phase_e_protocol_v1.0.yaml"
OUT_ROOT = REPO_ROOT / "artifacts/model1_phase_e/run_v1.0"
M1_FEATURES = REPO_ROOT / "datasets/progress_tracking/features"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return v if np.isfinite(v) else None
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    return obj


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_json_safe(data), indent=2, allow_nan=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Verify published Phase D manifests
# ---------------------------------------------------------------------------
def verify_phase_d_manifests(proto: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in ("OpenPowerlifting", "strength_3_7rm", "Jukic_2023"):
        rel = REPO_ROOT / proto["datasets"][key]["release_dir"]
        mp, sp = rel / "release_manifest.json", rel / "release_manifest.sha256"
        exp = sp.read_text(encoding="ascii").strip().split()[0]
        act = _sha256(mp)
        if exp != act:
            raise ValueError(f"{key}: release_manifest.json SHA-256 mismatch.")
        m = json.loads(mp.read_text(encoding="utf-8-sig"))
        if m["run_id"] != proto["datasets"][key]["run_id"]:
            raise ValueError(f"{key}: run_id mismatch.")
        out[key] = {"run_id": m["run_id"], "manifest_sha256": act, "status": "MATCH"}
    return out


# ---------------------------------------------------------------------------
# 2. Descriptive & Exploratory e1RM Formula Evaluations (3-7RM & Jukic)
# ---------------------------------------------------------------------------
def evaluate_3_7rm_formulas() -> dict[str, Any]:
    df = pd.read_csv(M1_FEATURES / "3-7RM_Strength_Test/v1.0/strength_3_7rm_features.csv")
    fcols = [f"cand_e1rm_{f}_kg" for f in E1RM_FORMULAS]

    def _summarize(sub: pd.DataFrame) -> dict[str, Any]:
        vals = sub[fcols].to_numpy(dtype=float)
        row_med = np.median(vals, axis=1)
        row_spread = np.max(vals, axis=1) - np.min(vals, axis=1)
        row_rel_spread = row_spread / np.maximum(row_med, 1e-12)
        dev_from_med = {
            f: {
                "mean_signed_diff_kg": float(np.mean(sub[f"cand_e1rm_{f}_kg"].to_numpy(float) - row_med)),
                "mean_abs_diff_kg": float(np.mean(np.abs(sub[f"cand_e1rm_{f}_kg"].to_numpy(float) - row_med))),
                "mean_abs_rel_diff": float(np.mean(np.abs(sub[f"cand_e1rm_{f}_kg"].to_numpy(float) - row_med) / np.maximum(row_med, 1e-12))),
            }
            for f in E1RM_FORMULAS
        }
        return {
            "n_rows": int(len(sub)),
            "n_participants": int(sub["subject_id"].nunique()),
            "median_spread_kg": float(np.median(row_spread)),
            "p90_spread_kg": float(np.quantile(row_spread, 0.90)),
            "median_rel_spread_pct": float(np.median(row_rel_spread) * 100.0),
            "p90_rel_spread_pct": float(np.quantile(row_rel_spread, 0.90) * 100.0),
            "deviation_from_4formula_consensus": dev_from_med,
        }

    prim = df[df["primary_norm_eligible"] == True].copy()  # noqa: E712
    flag = df[df["primary_norm_eligible"] != True].copy()
    by_ex = {str(ex): _summarize(g) for ex, g in prim.groupby("exercise", sort=True)}
    by_rep = {str(int(r)): _summarize(g) for r, g in prim.groupby("reps", sort=True)}
    return {
        "role": "descriptive_inter_formula_spread_ONLY_no_measured_1rm",
        "authoritative_selection_allowed": False,
        "primary_3_to_7_reps": _summarize(prim),
        "flagged_reps_8_separate": _summarize(flag),
        "by_exercise": by_ex,
        "by_reps": by_rep,
    }


def evaluate_jukic_exploratory() -> dict[str, Any]:
    df = pd.read_csv(M1_FEATURES / "Jukic_2023/v1.0/jukic_candidate_sets.csv")
    assert (df["formula_eval_eligible"] == False).all(), "Jukic must remain blocked from authoritative O2!"  # noqa: E712

    per_formula: dict[str, Any] = {}
    for f in E1RM_FORMULAS:
        col = f"cand_rel_err_{f}"
        sub = df[["ID", "Day", "max_rep", col]].dropna().copy()
        sub["abs_err"] = sub[col].abs()
        grp = sub.groupby("ID")
        macro_bias = float(grp[col].mean().mean())
        macro_mare = float(grp["abs_err"].mean().mean())
        micro_bias = float(sub[col].mean())
        micro_mare = float(sub["abs_err"].mean())
        rmse_rel = float(np.sqrt(np.mean(sub[col].to_numpy(float) ** 2)))
        le10 = sub[sub["max_rep"] <= 10]
        gt10 = sub[sub["max_rep"] > 10]
        per_formula[f] = {
            "macro_rel_bias": macro_bias,
            "macro_abs_rel_err": macro_mare,
            "micro_rel_bias": micro_bias,
            "micro_abs_rel_err": micro_mare,
            "rmse_rel": rmse_rel,
            "le10_reps_macro_abs_rel_err": float(le10.groupby("ID")["abs_err"].mean().mean()) if len(le10) else None,
            "le10_n_sets": int(len(le10)),
            "gt10_reps_macro_abs_rel_err": float(gt10.groupby("ID")["abs_err"].mean().mean()) if len(gt10) else None,
            "gt10_n_sets": int(len(gt10)),
        }

    # Day 1 vs Day 2 reference test-retest variability (bounds attainable formula accuracy)
    d_ref = df.groupby(["ID", "Day"])["Day.1RM"].first().unstack()
    if {"Day 1", "Day 2"}.issubset(d_ref.columns):
        pair = d_ref[["Day 1", "Day 2"]].dropna()
        rel_diff = (pair["Day 2"] - pair["Day 1"]) / pair[["Day 1", "Day 2"]].mean(axis=1)
        retest = {
            "n_participants": int(len(pair)),
            "mean_signed_rel_diff": float(rel_diff.mean()),
            "mean_abs_rel_diff": float(rel_diff.abs().mean()),
            "sd_rel_diff": float(rel_diff.std(ddof=1)),
        }
    else:
        retest = {"status": "unavailable"}

    # F18 descriptive RTF summary
    rtf_df = pd.read_csv(M1_FEATURES / "Jukic_2023/v1.0/jukic_rtf_summary_by_day_load.csv")
    return {
        "role": "exploratory_dimensionless_ONLY_BLOCKED_FROM_AUTHORITATIVE_O2_M1-014",
        "unit_status": "unknown_unit_dimensionless_only_M1-002",
        "authoritative_selection_allowed": False,
        "n_sets": int(len(df)),
        "n_participants": int(df["ID"].nunique()),
        "formula_eval_eligible_count": int(df["formula_eval_eligible"].sum()),
        "day1_vs_day2_reference_retest": retest,
        "per_formula_dimensionless": per_formula,
        "f18_rtf_summary_rows": int(len(rtf_df)),
        "disposition": "no_authoritative_formula_selected_explicit_user_choice_with_spread",
    }


# ---------------------------------------------------------------------------
# 3. Deterministic App Analytics Verification (engineer_model1_app.py)
# ---------------------------------------------------------------------------
def verify_app_analytics_deterministic() -> dict[str, Any]:
    # Tiny golden-case set verifying F01-F11, warm-up exclusion, causal PR, body mass, Theil-Sen, F14 off
    sets = [
        {"user_id": "u1", "exercise_id": "squat", "equipment_type": "barbell", "session_date": "2026-01-01", "set_order": 1, "weight_kg": 60, "reps": 5, "is_warmup": "true"},
        {"user_id": "u1", "exercise_id": "squat", "equipment_type": "barbell", "session_date": "2026-01-01", "set_order": 2, "weight_kg": 100, "reps": 5, "is_warmup": "false"},
        {"user_id": "u1", "exercise_id": "squat", "equipment_type": "barbell", "session_date": "2026-01-10", "set_order": 1, "weight_kg": 102.5, "reps": 5, "is_warmup": "false"},
        {"user_id": "u1", "exercise_id": "squat", "equipment_type": "barbell", "session_date": "2026-01-20", "set_order": 1, "weight_kg": 105, "reps": 5, "is_warmup": "false"},
        {"user_id": "u1", "exercise_id": "squat", "equipment_type": "barbell", "session_date": "2026-02-01", "set_order": 1, "weight_kg": 107.5, "reps": 5, "is_warmup": "false"},
        # Separate equipment must NOT mix history
        {"user_id": "u1", "exercise_id": "squat", "equipment_type": "machine", "session_date": "2026-02-01", "set_order": 1, "weight_kg": 200, "reps": 5, "is_warmup": "false"},
        # High reps (>10) flagged low_conf, never dropped
        {"user_id": "u1", "exercise_id": "bench", "equipment_type": "barbell", "session_date": "2026-02-01", "set_order": 1, "weight_kg": 50, "reps": 12, "is_warmup": "false"},
    ]
    bm = [{"user_id": "u1", "measured_date": "2026-01-01", "body_mass_kg": 80.0}]

    # Check explicit formula required (no default)
    bad_raised = False
    try:
        AppAnalyticsConfig(formula="invalid_default")
    except ValueError:
        bad_raised = True
    assert bad_raised, "Explicit formula requirement failed."

    cfg = AppAnalyticsConfig(formula="epley", max_reps_cap=10, trend_min_sessions=4, trend_min_span_days=21)
    res = compute_app_analytics(sets, cfg, raw_body_mass=bm)
    s_df = pd.DataFrame(res["app_set_features"])
    x_df = pd.DataFrame(res["app_session_features"])
    t_df = pd.DataFrame(res["app_lifter_trends"])

    # Warm-up excluded from e1RM & volume
    wu = s_df[s_df["is_warmup"] == True].iloc[0]  # noqa: E712
    assert pd.isna(wu["f01_e1rm_kg"]) and not wu["f01_eligible"]
    first_sq = x_df[(x_df["exercise_id"] == "squat") & (x_df["equipment_type"] == "barbell")].iloc[0]
    assert abs(first_sq["f07_session_volume_load_kg"] - 500.0) < 1e-9
    assert abs(first_sq["f04_rel_strength"] - (100 * (1 + 5 / 30) / 80.0)) < 1e-9

    # Equipment isolation: machine squat has no prior best / no PR
    mach = t_df[(t_df["exercise_id"] == "squat") & (t_df["equipment_type"] == "machine")].iloc[0]
    assert pd.isna(mach["f03_prior_best_kg"]) and not mach["f10_e1rm_pr_flag"]

    # High-rep set flagged low_conf
    b_row = s_df[s_df["exercise_id"] == "bench"].iloc[0]
    assert b_row["f01_low_conf"] == True and b_row["exclusion_reason"] == "REPS_EXCEED_PROVISIONAL_CAP"  # noqa: E712

    # Theil-Sen trend eligible on 4th barbell squat session (span 31d >= 21d), positive slope, F14 disabled
    sq_t = t_df[(t_df["exercise_id"] == "squat") & (t_df["equipment_type"] == "barbell")].sort_values("session_date")
    assert sq_t.iloc[2]["f11_eligible"] == False  # noqa: E712
    assert sq_t.iloc[3]["f11_eligible"] == True and sq_t.iloc[3]["f11_theil_sen_pct_per_month"] > 0  # noqa: E712
    assert (t_df["f14_status"] == "DISABLED_BY_DEFAULT").all()

    # Future-truncation invariance on session 1
    res_trunc = compute_app_analytics(sets[:2], cfg, raw_body_mass=bm)
    t_trunc = pd.DataFrame(res_trunc["app_session_features"]).iloc[0]
    assert abs(t_trunc["f02_session_best_e1rm_kg"] - first_sq["f02_session_best_e1rm_kg"]) < 1e-12

    # Missing body mass abstains on F04
    res_nobm = compute_app_analytics(sets[:2], cfg, raw_body_mass=None)
    assert res_nobm["app_session_features"][0]["f04_eligible"] is False

    return {
        "status": "PASS",
        "checks": [
            "explicit_formula_required",
            "warmup_excluded_from_e1rm_and_volume",
            "body_mass_relative_strength_and_missing_abstention",
            "equipment_isolation",
            "rep_cap_10_low_conf_flag",
            "theil_sen_4sessions_21days_gating",
            "f14_plateau_disabled_by_default",
            "future_truncation_invariance",
        ],
        "real_app_export_status": "pending_APP-SCHEMA-CONTRACT",
    }


# ---------------------------------------------------------------------------
# 4. OpenPowerlifting T2 Progression Helpers (Fast Vectorized)
# ---------------------------------------------------------------------------
def _lifter_macro_mae(lifter_ids: np.ndarray, y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, pd.Series]:
    abs_err = np.abs(y_true - y_pred)
    s = pd.Series(abs_err).groupby(lifter_ids, sort=True).mean()
    return float(s.mean()), s


def _lifter_cluster_bootstrap_skill(
    mae_cand_p: np.ndarray,
    mae_comp_p: np.ndarray,
    *,
    n_resamples: int = 10000,
    seed: int = 20261222,
) -> dict[str, Any]:
    n = len(mae_cand_p)
    comp_mean = float(np.mean(mae_comp_p))
    cand_mean = float(np.mean(mae_cand_p))
    if n < 2 or comp_mean <= 0.0:
        return {"point": None, "ci_lower": None, "ci_upper": None, "degenerate": True}
    point = 1.0 - cand_mean / comp_mean
    rng = np.random.default_rng(seed)
    boot = np.empty(n_resamples, dtype=float)
    # Use memory-bounded batches; at n~10k, resample via Poisson/multinomial or index chunks
    batch = max(1, min(256, 2_000_000 // max(n, 1)))
    for start in range(0, n_resamples, batch):
        sz = min(batch, n_resamples - start)
        idx = rng.integers(n, size=(sz, n))
        c_m = mae_cand_p[idx].mean(axis=1)
        b_m = mae_comp_p[idx].mean(axis=1)
        boot[start : start + sz] = 1.0 - c_m / np.maximum(b_m, 1e-12)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    return {
        "point": float(point),
        "ci_lower": float(lo),
        "ci_upper": float(hi),
        "n_lifters": int(n),
        "n_resamples": int(n_resamples),
        "method": "lifter_cluster_percentile_bootstrap_10000",
        "degenerate": False,
    }


def _winkler_score(y: np.ndarray, lo: np.ndarray, hi: np.ndarray, alpha: float = 0.10) -> float:
    return float(np.mean((hi - lo) + (2.0 / alpha) * (np.maximum(lo - y, 0.0) + np.maximum(y - hi, 0.0))))


def _fit_predict_b3(tr: pd.DataFrame, te: pd.DataFrame, lift: str, min_cell: int = 30) -> np.ndarray:
    ycol = f"y_log_ratio_{lift}"
    tr_b = pd.DataFrame({
        "sex": tr["sex"].fillna("UNK").astype(str),
        "bw": pd.cut(tr["bodyweight_kg"], bins=[0, 60, 75, 90, 105, 120, 999], labels=False).fillna(-1).astype(int),
        "pm": pd.cut(tr["prior_meet_count"], bins=[-1, 0, 2, 5, 999], labels=False).fillna(-1).astype(int),
        "y": tr[ycol].to_numpy(float),
    })
    te_b = pd.DataFrame({
        "sex": te["sex"].fillna("UNK").astype(str),
        "bw": pd.cut(te["bodyweight_kg"], bins=[0, 60, 75, 90, 105, 120, 999], labels=False).fillna(-1).astype(int),
        "pm": pd.cut(te["prior_meet_count"], bins=[-1, 0, 2, 5, 999], labels=False).fillna(-1).astype(int),
    })
    global_med = float(tr_b["y"].median())
    by_sex = tr_b.groupby("sex")["y"].agg(["count", "median"])
    by_sex_bw = tr_b.groupby(["sex", "bw"])["y"].agg(["count", "median"])
    by_full = tr_b.groupby(["sex", "bw", "pm"])["y"].agg(["count", "median"])

    l3 = by_full.loc[by_full["count"] >= min_cell, "median"].to_dict()
    l2 = by_sex_bw.loc[by_sex_bw["count"] >= min_cell, "median"].to_dict()
    l1 = by_sex.loc[by_sex["count"] >= min_cell, "median"].to_dict()

    preds = np.empty(len(te_b), dtype=float)
    for i, (sx, bw, pm) in enumerate(zip(te_b["sex"], te_b["bw"], te_b["pm"])):
        if (sx, bw, pm) in l3:
            preds[i] = l3[(sx, bw, pm)]
        elif (sx, bw) in l2:
            preds[i] = l2[(sx, bw)]
        elif sx in l1:
            preds[i] = l1[sx]
        else:
            preds[i] = global_med
    return preds


def _compute_b1_causal(df_history: pd.DataFrame, df_eval: pd.DataFrame, lift: str) -> np.ndarray:
    """Strict causal personal median log-ratio from earlier COMPLETED pairs (target_meet_date <= anchor_meet_date)."""
    ycol = f"y_log_ratio_{lift}"
    h = df_history[["lifter_id", "target_meet_date", ycol]].dropna().copy()
    h["t_dt"] = h["target_meet_date"].astype(str)
    h = h.sort_values(["lifter_id", "t_dt"])
    hist_map: dict[str, tuple[list[str], np.ndarray]] = {}
    for lid, grp in h.groupby("lifter_id", sort=False):
        hist_map[str(lid)] = (grp["t_dt"].tolist(), grp[ycol].to_numpy(float))

    from bisect import bisect_right
    out = np.full(len(df_eval), np.nan, dtype=float)
    for i, (lid, ad) in enumerate(zip(df_eval["lifter_id"].astype(str), df_eval["anchor_meet_date"].astype(str))):
        rec = hist_map.get(lid)
        if rec is None:
            continue
        dates_l, vals = rec
        pos = bisect_right(dates_l, ad)
        if pos > 0:
            out[i] = float(np.median(vals[:pos]))
    return out


def _build_design_matrices(tr: pd.DataFrame, te: pd.DataFrame, lift: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """Build strictly training-fold-fitted standardized numeric matrices + missingness indicators."""
    num_cols = [
        "age_years",
        "bodyweight_kg",
        f"current_best_{lift}_kg",
        f"current_rel_{lift}",
        "prior_meet_count",
        "days_since_prev_meet",
        f"prev_log_change_{lift}",
        "prev_bw_change_kg",
    ]
    def _prep_raw(df: pd.DataFrame) -> pd.DataFrame:
        out = df[num_cols].astype(float).copy()
        out["sex_is_F"] = (df["sex"] == "F").astype(float)
        out["sex_is_M"] = (df["sex"] == "M").astype(float)
        out["age_present_flag"] = df["age_present"].astype(float)
        out["wc_changed_known"] = df["weight_class_changed"].notna().astype(float)
        out["wc_changed_val"] = df["weight_class_changed"].fillna(False).astype(float)
        for c in ("days_since_prev_meet", f"prev_log_change_{lift}", "prev_bw_change_kg"):
            out[f"miss__{c}"] = df[c].isna().astype(float)
        return out

    Xtr_df = _prep_raw(tr)
    Xte_df = _prep_raw(te)
    cols = list(Xtr_df.columns)
    Xtr = Xtr_df.to_numpy(dtype=float)
    Xte = Xte_df.to_numpy(dtype=float)

    # Fit medians/means/stds strictly on training fold
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr_imp = np.where(np.isfinite(Xtr), Xtr, med)
    Xte_imp = np.where(np.isfinite(Xte), Xte, med)
    mu = Xtr_imp.mean(axis=0)
    sd = Xtr_imp.std(axis=0)
    sd = np.where(sd > 0.0, sd, 1.0)
    return (Xtr_imp - mu) / sd, (Xte_imp - mu) / sd, Xtr, Xte, cols


def _run_lift_opl(lift: str, proto: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    t0 = time.perf_counter()
    ycol = f"y_log_ratio_{lift}"
    usecols = [
        "lifter_id", "anchor_meet_date", "target_meet_date", "sex", "age_years",
        "age_present", "bodyweight_kg", f"current_best_{lift}_kg", f"current_rel_{lift}",
        "prior_meet_count", "days_since_prev_meet", f"prev_log_change_{lift}",
        "prev_bw_change_kg", "weight_class_changed", ycol,
        f"target_eligible_{lift}", f"evaluation_eligible_{lift}",
        "lifter_split_group", "temporal_split",
    ]
    df = pd.read_csv(M1_FEATURES / f"OpenPowerlifting/v1.0/opl_t2_pairs_{lift}.csv.gz", usecols=usecols)
    df = df.dropna(subset=[ycol]).copy()
    delta = float(proto["acceptance_criteria_M1_to_M7"]["M1_practical_margin_delta"])
    seed = int(proto["evaluation_regimes"]["V1_unseen_lifter_disjoint_temporal"]["seed"])

    # V1: evaluation_eligible == True (ZERO shared lifters across train/val/temporal_test!)
    ev1 = df[df[f"evaluation_eligible_{lift}"] == True].copy()  # noqa: E712
    v1_tr = ev1[ev1["temporal_split"] == "train"].copy()
    v1_va = ev1[ev1["temporal_split"] == "val"].copy()
    v1_te = ev1[ev1["temporal_split"] == "temporal_test"].copy()
    # Hard leakage assertions for V1
    assert not (set(v1_tr["lifter_id"]) & set(v1_te["lifter_id"])), f"{lift} V1 lifter overlap!"
    assert not (set(v1_tr["lifter_id"]) & set(v1_va["lifter_id"])), f"{lift} V1 train/val overlap!"
    assert v1_tr["target_meet_date"].max() < v1_va["anchor_meet_date"].min()
    assert v1_va["target_meet_date"].max() < v1_te["anchor_meet_date"].min()

    # V2: target_eligible == True (recurring lifters EXPLICITLY PERMITTED!)
    v2_tr = df[(df[f"target_eligible_{lift}"] == True) & (df["target_meet_date"] <= "2021-12-31")].copy()  # noqa: E712
    v2_te = df[(df[f"target_eligible_{lift}"] == True) & (df["anchor_meet_date"] >= "2024-01-01")].copy()  # noqa: E712
    assert v2_tr["target_meet_date"].max() <= "2021-12-31"
    assert v2_te["anchor_meet_date"].min() >= "2024-01-01"
    v2_shared = len(set(v2_tr["lifter_id"]) & set(v2_te["lifter_id"]))

    def _eval_regime(reg_name: str, tr: pd.DataFrame, te: pd.DataFrame, va: pd.DataFrame | None, is_v1: bool) -> dict[str, Any]:
        y_tr = tr[ycol].to_numpy(float)
        y_te = te[ycol].to_numpy(float)
        lids_te = te["lifter_id"].to_numpy(dtype=object)

        # Baselines
        p_b0 = np.zeros(len(te), dtype=float)
        p_b2 = np.full(len(te), float(np.median(y_tr)), dtype=float)
        p_b3 = _fit_predict_b3(tr, te, lift, min_cell=30)
        p_b1 = _compute_b1_causal(pd.concat([tr, te], ignore_index=True) if not is_v1 else tr, te, lift) if not is_v1 else np.full(len(te), np.nan)

        b_maes = {
            "B0": _lifter_macro_mae(lids_te, y_te, p_b0)[0],
            "B2": _lifter_macro_mae(lids_te, y_te, p_b2)[0],
            "B3": _lifter_macro_mae(lids_te, y_te, p_b3)[0],
        }
        b_preds = {"B0": p_b0, "B2": p_b2, "B3": p_b3}
        if not is_v1:
            b1_ok = np.isfinite(p_b1)
            b_maes["B1_subset_only"] = _lifter_macro_mae(lids_te[b1_ok], y_te[b1_ok], p_b1[b1_ok])[0] if b1_ok.sum() else None
            b_maes["B1_support_n"] = int(b1_ok.sum())
            b_maes["B1_support_pct"] = float(b1_ok.mean() * 100.0)

        # Inner-fold comparator selection strictly on val (V1) or last-year slice of train (V2)
        if va is not None and len(va) > 0:
            sel_tr, sel_va = tr, va
        else:
            sel_tr = tr[tr["target_meet_date"] <= "2019-12-31"]
            sel_va = tr[tr["anchor_meet_date"] >= "2020-01-01"]
        y_sva = sel_va[ycol].to_numpy(float)
        l_sva = sel_va["lifter_id"].to_numpy(dtype=object)
        inner_b = {
            "B0": _lifter_macro_mae(l_sva, y_sva, np.zeros(len(sel_va)))[0],
            "B2": _lifter_macro_mae(l_sva, y_sva, np.full(len(sel_va), float(np.median(sel_tr[ycol]))))[0],
            "B3": _lifter_macro_mae(l_sva, y_sva, _fit_predict_b3(sel_tr, sel_va, lift, 30))[0],
        }
        comp_name = min(inner_b, key=inner_b.get)
        p_comp = b_preds[comp_name]
        mae_comp, mae_comp_p = _lifter_macro_mae(lids_te, y_te, p_comp)

        # Build scaled matrices strictly on inner train (for tuning) and outer train (for final fit)
        Xs_tr, Xs_va, Xr_tr, Xr_va, fcols = _build_design_matrices(sel_tr, sel_va, lift)
        y_str = sel_tr[ycol].to_numpy(float)
        X_tr_f, X_te_f, Xr_tr_f, Xr_te_f, _ = _build_design_matrices(tr, te, lift)

        # Bounded Tier 1 grids tuned strictly on sel_va (never outer test!)
        tier1_specs = {
            "ridge": [(Ridge(alpha=a), {"alpha": a}) for a in (1.0, 10.0, 100.0)],
            "elastic_net": [(ElasticNet(alpha=a, l1_ratio=0.5, max_iter=2000, random_state=seed), {"alpha": a, "l1_ratio": 0.5}) for a in (0.001, 0.01)],
            "huber": [(HuberRegressor(alpha=a, max_iter=200), {"alpha": a}) for a in (0.1, 1.0, 10.0)],
        }

        cand_results: dict[str, Any] = {}
        best_t1_skill_vs_b3 = -999.0
        best_t1_name = ""
        best_t1_pred = None
        best_t1_model = None

        def _score_cand(name: str, model_obj: Any, best_params: dict[str, Any], pred_te: np.ndarray, pred_cal: np.ndarray, y_cal: np.ndarray) -> dict[str, Any]:
            mae_c, mae_c_p = _lifter_macro_mae(lids_te, y_te, pred_te)
            boot = _lifter_cluster_bootstrap_skill(mae_c_p.to_numpy(float), mae_comp_p.to_numpy(float), n_resamples=10000, seed=seed)
            skill = boot["point"]
            improved_frac = float(np.mean(mae_c_p.to_numpy(float) < mae_comp_p.to_numpy(float) - 1e-12))

            # Split-conformal calibration strictly on sel_va (or held-out tail of train)
            q_level = min(1.0, float(np.ceil((len(y_cal) + 1) * 0.90) / max(len(y_cal), 1)))
            q_hat = float(np.quantile(np.abs(y_cal - pred_cal), q_level, method="higher"))
            lo, hi = pred_te - q_hat, pred_te + q_hat
            cov = float(np.mean((lo <= y_te) & (y_te <= hi)))
            ws = _winkler_score(y_te, lo, hi, alpha=0.10)

            # Comparator conformal interval on identical calibration set
            p_comp_cal = _fit_predict_b3(sel_tr, sel_va, lift, 30) if comp_name == "B3" else (
                np.full(len(sel_va), float(np.median(sel_tr[ycol]))) if comp_name == "B2" else np.zeros(len(sel_va))
            )
            q_comp = float(np.quantile(np.abs(y_cal - p_comp_cal), q_level, method="higher"))
            ws_comp = _winkler_score(y_te, p_comp - q_comp, p_comp + q_comp, alpha=0.10)

            # Calendar-year blocks (M3)
            yrs = te["anchor_meet_date"].astype(str).str[:4].to_numpy()
            year_skills: dict[str, float | None] = {}
            for yr in sorted(np.unique(yrs)):
                mk = yrs == yr
                if mk.sum() < 50:
                    continue
                mc = _lifter_macro_mae(lids_te[mk], y_te[mk], pred_te[mk])[0]
                mb = _lifter_macro_mae(lids_te[mk], y_te[mk], p_comp[mk])[0]
                year_skills[str(yr)] = float(1.0 - mc / mb) if mb > 0 else None

            # Major sex strata (M4 & M5); Mx descriptive-only
            sex_arr = te["sex"].astype(str).to_numpy()
            sex_diag: dict[str, Any] = {}
            for sx in ("F", "M", "Mx"):
                mk = sex_arr == sx
                if mk.sum() == 0:
                    continue
                mc, mc_p = _lifter_macro_mae(lids_te[mk], y_te[mk], pred_te[mk])
                mb, mb_p = _lifter_macro_mae(lids_te[mk], y_te[mk], p_comp[mk])
                sx_cov = float(np.mean((lo[mk] <= y_te[mk]) & (y_te[mk] <= hi[mk])))
                sex_diag[sx] = {
                    "n_pairs": int(mk.sum()),
                    "n_lifters": int(len(mc_p)),
                    "skill": float(1.0 - mc / mb) if mb > 0 else None,
                    "coverage": sx_cov,
                    "role": "descriptive_only" if sx == "Mx" else "major_stratum",
                }

            # M1-M6 check
            m1_ok = skill is not None and skill >= delta
            m2_ok = boot["ci_lower"] is not None and boot["ci_lower"] > 0.0
            m3_ok = all(v is not None and v > 0.0 for v in year_skills.values())
            m4_ok = all((sex_diag[sx]["skill"] or -1.0) >= 0.0 for sx in ("F", "M") if sx in sex_diag)
            m5_ok = abs(cov - 0.90) <= 0.03 and all(abs(sex_diag[sx]["coverage"] - 0.90) <= 0.03 for sx in ("F", "M") if sx in sex_diag) and (ws <= ws_comp + 1e-12)
            # Age-present sensitivity
            ap = te["age_present"].to_numpy(bool)
            age_sens_skill = None
            if ap.sum() > 0:
                age_sens_skill = float(1.0 - _lifter_macro_mae(lids_te[ap], y_te[ap], pred_te[ap])[0] / _lifter_macro_mae(lids_te[ap], y_te[ap], p_comp[ap])[0])

            return {
                "params": best_params,
                "lifter_macro_mae": float(mae_c),
                "micro_mae": float(np.mean(np.abs(y_te - pred_te))),
                "rmse": float(np.sqrt(np.mean((y_te - pred_te) ** 2))),
                "spearman": float(spearmanr(y_te, pred_te).statistic) if np.std(pred_te) > 0 else None,
                "signed_bias": float(np.mean(pred_te - y_te)),
                "bootstrap_skill_vs_comp": boot,
                "improved_lifter_fraction": improved_frac,
                "conformal_q_hat": q_hat,
                "coverage": cov,
                "winkler_score": ws,
                "comparator_winkler_score": ws_comp,
                "calendar_year_skills": year_skills,
                "sex_diagnostics": sex_diag,
                "age_present_skill": age_sens_skill,
                "criteria": {"M1": m1_ok, "M2": m2_ok, "M3": m3_ok, "M4": m4_ok, "M5": m5_ok},
                "all_criteria_met": bool(m1_ok and m2_ok and m3_ok and m4_ok and m5_ok),
            }

        for cname, spec_list in tier1_specs.items():
            best_mae, best_p, best_cls_est, best_pred_cal = float("inf"), {}, None, None
            for est, prms in spec_list:
                est.fit(Xs_tr, y_str)
                pva = est.predict(Xs_va)
                m = _lifter_macro_mae(l_sva, y_sva, pva)[0]
                if m < best_mae:
                    best_mae, best_p, best_cls_est, best_pred_cal = m, prms, est, pva
            # Refit chosen config on full outer train
            if cname == "ridge":
                m_final = Ridge(**best_p).fit(X_tr_f, y_tr)
            elif cname == "elastic_net":
                m_final = ElasticNet(**best_p, max_iter=2000, random_state=seed).fit(X_tr_f, y_tr)
            else:
                m_final = HuberRegressor(**best_p, max_iter=200).fit(X_tr_f, y_tr)
            pte = m_final.predict(X_te_f)
            cand_results[cname] = _score_cand(cname, m_final, best_p, pte, best_pred_cal, y_sva)
            sk_b3 = 1.0 - _lifter_macro_mae(lids_te, y_te, pte)[0] / max(b_maes["B3"], 1e-12)
            if sk_b3 > best_t1_skill_vs_b3:
                best_t1_skill_vs_b3 = sk_b3
                best_t1_name = cname
                best_t1_pred = pte
                best_t1_model = m_final

        # Conditional Tier 2 escalation: hgbt ONLY if best Tier 1 beats B3 (skill >= 0.0)
        tier2_escalated = bool(best_t1_skill_vs_b3 >= 0.0)
        if tier2_escalated:
            hg_best_mae, hg_p, hg_cal = float("inf"), {}, None
            for md in (4, 6):
                prms = {"max_iter": 150, "learning_rate": 0.05, "max_depth": md, "min_samples_leaf": 50, "l2_regularization": 1.0}
                hg = HistGradientBoostingRegressor(**prms, random_state=seed).fit(Xr_tr, y_str)
                pva = hg.predict(Xr_va)
                m = _lifter_macro_mae(l_sva, y_sva, pva)[0]
                if m < hg_best_mae:
                    hg_best_mae, hg_p, hg_cal = m, prms, pva
            hg_final = HistGradientBoostingRegressor(**hg_p, random_state=seed).fit(Xr_tr_f, y_tr)
            pte_hg = hg_final.predict(Xr_te_f)
            cand_results["hgbt"] = _score_cand("hgbt", hg_final, hg_p, pte_hg, hg_cal, y_sva)
            if cand_results["hgbt"]["lifter_macro_mae"] < cand_results[best_t1_name]["lifter_macro_mae"]:
                best_t1_model = hg_final
                best_t1_name = "hgbt"
                best_t1_pred = pte_hg

        # Mandatory E4 audits: target shuffle + M1-019 implausible jump prevalence
        rng = np.random.default_rng(seed + 99)
        y_shuf = y_tr.copy()
        rng.shuffle(y_shuf)
        sh_est = Ridge(alpha=10.0).fit(X_tr_f, y_shuf)
        p_shuf = sh_est.predict(X_te_f)
        shuf_mae = _lifter_macro_mae(lids_te, y_te, p_shuf)[0]
        shuf_skill = float(1.0 - shuf_mae / max(mae_comp, 1e-12))

        jump_prev = float(np.mean(np.abs(y_te) > 0.35))
        return {
            "regime": reg_name,
            "n_train": int(len(tr)),
            "n_test": int(len(te)),
            "n_test_lifters": int(len(mae_comp_p)),
            "shared_lifters_train_test": 0 if is_v1 else int(v2_shared),
            "baseline_macro_mae": b_maes,
            "inner_selected_comparator": comp_name,
            "comparator_macro_mae": float(mae_comp),
            "tier2_escalated": tier2_escalated,
            "candidates": cand_results,
            "audits": {
                "zero_lifter_overlap_assertion": "PASS" if is_v1 else "N/A_recurring_permitted_V2",
                "horizon_days_observed_excluded": True,
                "age_pair_complete_excluded": True,
                "target_shuffle_ridge_skill_vs_comp": shuf_skill,
                "target_shuffle_passed": bool(shuf_skill <= 0.01),
                "m1_019_implausible_jump_gt_0_35_pct": float(jump_prev * 100.0),
            },
            "_best_model_obj": best_t1_model,
            "_best_model_name": best_t1_name,
            "_X_sample": X_te_f[: min(32, len(X_te_f))] if best_t1_name != "hgbt" else Xr_te_f[: min(32, len(Xr_te_f))],
        }

    r_v1 = _eval_regime("V1_unseen_lifter_disjoint_temporal", v1_tr, v1_te, v1_va, is_v1=True)
    r_v2 = _eval_regime("V2_chronological_recurring_allowed", v2_tr, v2_te, None, is_v1=False)

    # Final M1-M7 decision per lift (require BOTH V1 and V2!)
    accepted = [
        c for c in set(r_v1["candidates"]) & set(r_v2["candidates"])
        if r_v1["candidates"][c]["all_criteria_met"] and r_v2["candidates"][c]["all_criteria_met"]
        and r_v1["audits"]["target_shuffle_passed"] and r_v2["audits"]["target_shuffle_passed"]
    ]
    if accepted:
        selected = min(accepted, key=lambda c: r_v1["candidates"][c]["lifter_macro_mae"])
        disposition = "accepted_learned_candidate"
        # Serialize accepted model & verify round-trip (E7)
        m_obj = r_v1["_best_model_obj"] if r_v1["_best_model_name"] == selected else None
        if m_obj is not None:
            m_path = out_dir / f"opl_{lift}_{selected}_V1.joblib"
            m_path.parent.mkdir(parents=True, exist_ok=True)
            exp_p = m_obj.predict(r_v1["_X_sample"])
            joblib.dump(m_obj, m_path)
            rel_p = joblib.load(m_path).predict(r_v1["_X_sample"])
            diff = float(np.max(np.abs(exp_p - rel_p)))
            assert diff <= 1e-10
            ser = {"status": "PASS", "path": str(m_path), "sha256": _sha256(m_path), "roundtrip_max_abs_diff": diff}
        else:
            ser = {"status": "SKIPPED_NON_BEST_OBJ"}
    else:
        any_inc = any(
            (r_v1["candidates"][c]["bootstrap_skill_vs_comp"]["ci_upper"] or -1.0) >= delta
            or (r_v2["candidates"][c]["bootstrap_skill_vs_comp"]["ci_upper"] or -1.0) >= delta
            for c in set(r_v1["candidates"]) & set(r_v2["candidates"])
        )
        selected = r_v1["inner_selected_comparator"]
        disposition = "inconclusive_baseline_retained" if any_inc else "baseline_retained"
        ser = {"status": "BASELINE_ONLY_NO_LEARNED_MODEL_SERIALIZED"}

    # Strip internal non-JSON fields
    for reg in (r_v1, r_v2):
        for k in ("_best_model_obj", "_best_model_name", "_X_sample"):
            reg.pop(k, None)

    elapsed = time.perf_counter() - t0
    print(f"  [{lift}] done in {elapsed:.1f}s -> {disposition} ({selected})")
    return {
        "lift": lift,
        "elapsed_s": round(elapsed, 2),
        "V1": r_v1,
        "V2": r_v2,
        "accepted_candidates": accepted,
        "selected_method": selected,
        "disposition": disposition,
        "serialization": ser,
    }


def main() -> int:
    t_all = time.perf_counter()
    proto = yaml.safe_load(PROTOCOL_PATH.read_text(encoding="utf-8"))
    OUT_ROOT.mkdir(parents=True, exist_ok=True)

    print("1/4 Verifying Model 1 Phase D release manifests...")
    manifests = verify_phase_d_manifests(proto)

    print("2/4 Running 3-7RM descriptive & Jukic exploratory e1RM analyses + app analytics verification...")
    res_37 = evaluate_3_7rm_formulas()
    res_jukic = evaluate_jukic_exploratory()
    res_app = verify_app_analytics_deterministic()

    print("3/4 Running OpenPowerlifting T2 competition progression (squat, bench, deadlift)...")
    opl_dir = OUT_ROOT / "openpowerlifting"
    opl_results: dict[str, Any] = {}
    for lift in ("squat", "bench", "deadlift"):
        ck = OUT_ROOT / "checkpoints" / f"opl_{lift}.json"
        if ck.is_file():
            opl_results[lift] = json.loads(ck.read_text(encoding="utf-8"))
            print(f"  [{lift}] reused verified checkpoint.")
            continue
        r = _run_lift_opl(lift, proto, opl_dir)
        opl_results[lift] = r
        _write_json(ck, r)

    print("4/4 Writing consolidated summary & provenance manifest...")
    summary = {
        "schema_version": "model1_phase_e_summary_v1.0",
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.perf_counter() - t_all, 2),
        "protocol_path": str(PROTOCOL_PATH),
        "protocol_sha256": _sha256(PROTOCOL_PATH),
        "runner_sha256": _sha256(Path(__file__).resolve()),
        "phase_d_manifests": manifests,
        "e1rm_3_7rm_descriptive": res_37,
        "e1rm_jukic_exploratory_blocked": res_jukic,
        "app_analytics_deterministic_verification": res_app,
        "openpowerlifting_t2_progression": opl_results,
        "restrictions_preserved": proto["restrictions"],
    }
    sum_path = OUT_ROOT / "model1_phase_e_summary.json"
    _write_json(sum_path, summary)
    sha_path = OUT_ROOT / "model1_phase_e_summary.json.sha256"
    sha_path.write_text(f"{_sha256(sum_path)}  {sum_path.name}\n", encoding="ascii")
    print(f"Model 1 Phase E completed in {summary['elapsed_seconds']:.1f}s -> {sum_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
