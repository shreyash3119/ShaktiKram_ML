"""E5 C1-C9 model selection, E6 split-conformal calibration, and V3 personalization (S0-S3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from . import metrics
from .history import CausalHistoryStore
from .protocol import ProtocolConfig


@dataclass(frozen=True)
class ConformalIntervalResult:
    """Out-of-fold split-conformal intervals calibrated strictly on non-test data."""

    lower: np.ndarray
    upper: np.ndarray
    q_hat: float | None
    alpha: float
    n_calibration: int
    outward_rounded: bool
    degenerate: bool
    reason: str


def calibrate_split_conformal(
    y_cal: np.ndarray,
    y_pred_cal: np.ndarray,
    y_pred_eval: np.ndarray,
    *,
    alpha: float = 0.10,
    min_cal_samples: int = 20,
    clip_bounds: tuple[float, float] | None = None,
    round_outward_integer: bool = True,
) -> ConformalIntervalResult:
    """Compute finite-sample split-conformal prediction intervals (no exchangeability guarantee claimed).

    Uses absolute residuals |y_cal - y_pred_cal| with the finite-sample quantile
    ceil((n_cal + 1) * (1 - alpha)) / n_cal. Explicit handling when calibration
    support is insufficient (`n_cal < min_cal_samples`).
    """
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must be in (0, 1), got {alpha}.")
    yc = np.asarray(y_cal, dtype=float)
    pc = np.asarray(y_pred_cal, dtype=float)
    pe = np.asarray(y_pred_eval, dtype=float)
    valid = np.isfinite(yc) & np.isfinite(pc)
    yc = yc[valid]
    pc = pc[valid]
    n_cal = len(yc)
    if n_cal < min_cal_samples:
        nan_arr = np.full(len(pe), np.nan, dtype=float)
        return ConformalIntervalResult(
            lower=nan_arr,
            upper=nan_arr.copy(),
            q_hat=None,
            alpha=alpha,
            n_calibration=n_cal,
            outward_rounded=round_outward_integer,
            degenerate=True,
            reason=f"insufficient_calibration_samples_{n_cal}_lt_{min_cal_samples}",
        )

    abs_res = np.abs(yc - pc)
    level = min(1.0, float(np.ceil((n_cal + 1) * (1.0 - alpha)) / n_cal))
    q_hat = float(np.quantile(abs_res, level, method="higher"))
    lo = pe - q_hat
    hi = pe + q_hat
    if round_outward_integer:
        lo, hi = metrics.outward_round_integer_interval(lo, hi)
    if clip_bounds is not None:
        b_lo, b_hi = float(clip_bounds[0]), float(clip_bounds[1])
        lo = np.clip(lo, b_lo, b_hi)
        hi = np.clip(hi, b_lo, b_hi)
        lo = np.minimum(lo, hi)
    return ConformalIntervalResult(
        lower=lo,
        upper=hi,
        q_hat=q_hat,
        alpha=alpha,
        n_calibration=n_cal,
        outward_rounded=round_outward_integer,
        degenerate=False,
        reason="ok",
    )


def evaluate_regime_c1_to_c6(
    *,
    track: str,
    target_id: str,
    regime: str,
    candidate_name: str,
    comparator_name: str,
    participant_ids: list[str],
    y_true: np.ndarray,
    y_pred_candidate: np.ndarray,
    y_pred_comparator: np.ndarray,
    conformal_candidate: ConformalIntervalResult,
    conformal_comparator: ConformalIntervalResult,
    leakage_assertion_violations: int,
    target_shuffle_passed: bool,
    protocol: ProtocolConfig,
    min_labels_per_participant: int,
    team_ids: list[str] | None = None,
    stratum_shortfall_limit_pp: float | None = 10.0,
) -> dict[str, Any]:
    """Evaluate criteria C1-C6 for one candidate vs comparator in one regime (V1 or V2)."""
    ac = protocol.raw["acceptance_criteria"]
    delta = float(ac["practical_margin"]["delta"])
    sens_margins = [float(m) for m in ac["practical_margin"]["sensitivity_margins"]]
    stat_cfg = ac["statistical_superiority"]
    cal_cfg = ac["calibration"]
    alpha = 1.0 - float(cal_cfg["nominal_coverage"])
    min_macro_cov = float(cal_cfg["min_macro_coverage"])
    min_micro_cov = float(cal_cfg["min_micro_coverage"])

    diffs_df = metrics.participant_paired_mae_diffs(
        participant_ids,
        y_true,
        y_pred_candidate,
        y_pred_comparator,
        min_labels_per_participant=min_labels_per_participant,
    )
    all_pids = set(participant_ids)
    comp_pids = set(diffs_df["participant_id"].tolist())
    n_excluded_participants = len(all_pids - comp_pids)

    # C1: Practical margin delta + sensitivity margins (0%, 5%, 10%)
    mae_cand = float(metrics.macro_mae(participant_ids, y_true, y_pred_candidate))
    mae_comp = float(metrics.macro_mae(participant_ids, y_true, y_pred_comparator))
    skill = float(metrics.relative_skill(mae_cand, mae_comp))
    c1_pass = bool(np.isfinite(skill) and skill >= delta)
    sensitivity_pass = {f"{int(round(m * 100))}pct": bool(np.isfinite(skill) and skill >= m) for m in sens_margins}

    # C2: BCa bootstrap + one-sided sign-flip agreement + SoccerMon team consistency
    boot = metrics.participant_cluster_bca_bootstrap(
        participant_ids,
        y_true,
        y_pred_candidate,
        y_pred_comparator,
        n_resamples=int(stat_cfg["bootstrap_resamples"]),
        ci_level=float(stat_cfg["ci_level"]),
        seed=int(stat_cfg["bootstrap_seed"]),
        min_labels_per_participant=min_labels_per_participant,
        estimand="relative_macro_mae_skill",
    )
    perm = metrics.sign_flip_permutation_test(
        diffs_df["mae_diff"].to_numpy(dtype=float),
        seed=int(stat_cfg["permutation_seed"]),
        exact_max_n=16,
        n_mc_permutations=20000,
    )
    perm_alpha = float(stat_cfg["permutation_alpha"])

    team_consistency_pass = True
    team_skills: dict[str, float | None] = {}
    if track == "SoccerMon" and team_ids is not None:
        t_arr = np.asarray(team_ids, dtype=object)
        for team in sorted(set(t_arr.tolist())):
            mask = t_arr == team
            if mask.sum() == 0:
                continue
            p_sub = [participant_ids[i] for i in np.flatnonzero(mask)]
            tc = metrics.macro_mae(p_sub, y_true[mask], y_pred_candidate[mask])
            tb = metrics.macro_mae(p_sub, y_true[mask], y_pred_comparator[mask])
            ts = metrics.relative_skill(tc, tb)
            team_skills[str(team)] = None if not np.isfinite(ts) else float(ts)
            if not (np.isfinite(ts) and ts > 0.0):
                team_consistency_pass = False

    boot_pass = bool(not boot.degenerate and boot.ci_lower is not None and boot.ci_lower > 0.0)
    perm_pass = bool(not perm.degenerate and perm.p_value_one_sided is not None and perm.p_value_one_sided <= perm_alpha)
    c2_pass = bool(boot_pass and perm_pass and team_consistency_pass)

    # C3: Majority participant improvement (consistency check only)
    cons = metrics.participant_improvement_consistency(diffs_df["mae_diff"].to_numpy(dtype=float))
    c3_pass = bool(cons.majority_improved)

    # C4 & C5: Coverage floor (macro & micro >= 85%) + interval score non-inferiority
    cal_degenerate = bool(conformal_candidate.degenerate or conformal_comparator.degenerate)
    stratum_alerts: dict[str, Any] = {}
    if not cal_degenerate:
        cov_cand = metrics.interval_coverage(participant_ids, y_true, conformal_candidate.lower, conformal_candidate.upper)
        cov_comp = metrics.interval_coverage(participant_ids, y_true, conformal_comparator.lower, conformal_comparator.upper)
        is_cand = float(np.mean(metrics.winkler_interval_score(y_true, conformal_candidate.lower, conformal_candidate.upper, alpha=alpha)))
        is_comp = float(np.mean(metrics.winkler_interval_score(y_true, conformal_comparator.lower, conformal_comparator.upper, alpha=alpha)))
        mean_width_cand = float(np.mean(conformal_candidate.upper - conformal_candidate.lower))
        mean_width_comp = float(np.mean(conformal_comparator.upper - conformal_comparator.lower))
        c4_pass = bool(cov_cand["macro_coverage"] >= min_macro_cov and cov_cand["micro_coverage"] >= min_micro_cov)
        c5_pass = bool(is_cand <= is_comp + 1e-12)
        c4_summary = {
            "macro_coverage": cov_cand["macro_coverage"],
            "micro_coverage": cov_cand["micro_coverage"],
            "comparator_macro_coverage": cov_comp["macro_coverage"],
            "comparator_micro_coverage": cov_comp["micro_coverage"],
            "mean_width": mean_width_cand,
            "comparator_mean_width": mean_width_comp,
            "q_hat": conformal_candidate.q_hat,
            "n_calibration": conformal_candidate.n_calibration,
            "passed": c4_pass,
        }
        c5_summary = {
            "mean_interval_score": is_cand,
            "comparator_mean_interval_score": is_comp,
            "passed": c5_pass,
        }
        if stratum_shortfall_limit_pp is not None and track == "SoccerMon" and team_ids is not None:
            nom = float(cal_cfg["nominal_coverage"])
            t_arr = np.asarray(team_ids, dtype=object)
            for team in sorted(set(t_arr.tolist())):
                mask = t_arr == team
                p_sub = [participant_ids[i] for i in np.flatnonzero(mask)]
                tcov = metrics.interval_coverage(p_sub, y_true[mask], conformal_candidate.lower[mask], conformal_candidate.upper[mask])
                shortfall_pp = (nom - tcov["micro_coverage"]) * 100.0
                stratum_alerts[str(team)] = {
                    "micro_coverage": tcov["micro_coverage"],
                    "shortfall_pp": shortfall_pp,
                    "exceeds_limit": bool(shortfall_pp > stratum_shortfall_limit_pp),
                }
    else:
        c4_pass = False
        c5_pass = False
        c4_summary = {
            "passed": False,
            "degenerate": True,
            "reason": conformal_candidate.reason if conformal_candidate.degenerate else conformal_comparator.reason,
        }
        c5_summary = {"passed": False, "degenerate": True}

    # C6: Leakage
    c6_pass = bool(leakage_assertion_violations == 0 and target_shuffle_passed)

    # C9: Outcome classification for this regime
    all_met = bool(c1_pass and c2_pass and c3_pass and c4_pass and c5_pass and c6_pass)
    clearly_rejected = bool(
        (
            np.isfinite(skill)
            and skill < delta
            and boot.ci_upper is not None
            and boot.ci_upper < delta
        )
        or (not c6_pass)
        or (not cal_degenerate and not c4_pass)
    )
    if all_met:
        outcome = "accept"
    elif clearly_rejected:
        outcome = "reject"
    else:
        outcome = "inconclusive"

    return {
        "track": track,
        "target_id": target_id,
        "regime": regime,
        "candidate": candidate_name,
        "comparator": comparator_name,
        "min_labels_per_participant": min_labels_per_participant,
        "n_comparable_participants": int(len(diffs_df)),
        "n_excluded_participants": int(n_excluded_participants),
        "C1_practical_margin": {
            "delta": delta,
            "macro_mae_candidate": mae_cand,
            "macro_mae_comparator": mae_comp,
            "relative_skill": None if not np.isfinite(skill) else skill,
            "sensitivity_pass": sensitivity_pass,
            "passed": c1_pass,
        },
        "C2_statistical_superiority": {
            "bootstrap": boot.__dict__,
            "sign_flip": perm.__dict__,
            "team_skills": team_skills,
            "team_consistency_passed": team_consistency_pass,
            "passed": c2_pass,
        },
        "C3_consistency": {**cons.__dict__, "passed": c3_pass},
        "C4_calibration": c4_summary,
        "C5_interval_quality": c5_summary,
        "C6_leakage": {
            "assertion_violations": leakage_assertion_violations,
            "target_shuffle_passed": target_shuffle_passed,
            "passed": c6_pass,
        },
        "stratum_coverage_alerts": stratum_alerts,
        "outcome": outcome,
    }


def decide_c7_to_c9_final(
    v1_eval: dict[str, Any],
    v2_eval: dict[str, Any],
    *,
    pmdata_exploratory_only: bool = False,
) -> dict[str, Any]:
    """Apply C7 (V1 AND V2 required) and C9 (retain baseline on reject/inconclusive)."""
    if v1_eval["outcome"] == "accept" and v2_eval["outcome"] == "accept":
        final_class = "accept_exploratory_limited_evidence" if pmdata_exploratory_only else "accept"
        selected = v1_eval["candidate"] if not pmdata_exploratory_only else v1_eval["comparator"]
    elif v1_eval["outcome"] == "reject" or v2_eval["outcome"] == "reject":
        final_class = "reject"
        selected = v1_eval["comparator"]
    else:
        final_class = "inconclusive"
        selected = v1_eval["comparator"]
    return {
        "final_class": final_class,
        "selected_method": selected,
        "retained_baseline_fallback": bool(final_class != "accept"),
        "v1_outcome": v1_eval["outcome"],
        "v2_outcome": v2_eval["outcome"],
        "pmdata_exploratory_only": pmdata_exploratory_only,
    }


def evaluate_v3_personalization_s2(
    v3_df: pd.DataFrame,
    history_store: CausalHistoryStore,
    *,
    pop_pred_col: str,
    b1_pred_col: str,
    history_grid: tuple[int, ...],
    shrinkage_k: float = 14.0,
    delta: float = 0.05,
    bootstrap_resamples: int = 10000,
    seed: int = 20261219,
) -> dict[str, Any]:
    """Evaluate strictly prospective S2 residual-offset personalization vs B1 in V3.

    Update formula at prediction time t with cutoff H = t - lag_days:
      resid_past = [y_obs(d) - pred_pop(d) for past prediction days with response <= H]
      pred_S2(t) = pred_pop(t) + (n / (n + shrinkage_k)) * mean(resid_past)

    Zero retrospective fitting. S2 trigger is the smallest h in `history_grid`
    where S2 beats B1 under C1/C2/C3 and remains true for all larger h in grid.
    """
    if v3_df.empty or pop_pred_col not in v3_df.columns or b1_pred_col not in v3_df.columns:
        return {
            "s2_enabled": False,
            "s2_trigger_h": None,
            "s3_status": "disabled_until_prospective_app_data_exist",
            "reason": "missing_required_v3_columns",
        }

    # Strictly prospective causal residual accumulation per participant
    rows: list[dict[str, Any]] = []
    for pid, grp in v3_df.groupby("participant_id", sort=True):
        grp_s = grp.sort_values("anchor_date", kind="mergesort")
        past_resids: list[tuple[str, float]] = []  # (response_date, y - pop_pred)
        for row in grp_s.itertuples(index=False):
            cutoff = str(row.cutoff_date)
            # Include ONLY residuals whose target response date is <= cutoff
            avail_r = [r for d_resp, r in past_resids if d_resp <= cutoff]
            n_r = len(avail_r)
            pop_p = float(getattr(row, pop_pred_col))
            b1_p = float(getattr(row, b1_pred_col))
            if np.isfinite(pop_p) and n_r > 0:
                offset = (n_r / (n_r + shrinkage_k)) * float(np.mean(avail_r))
                s2_p = pop_p + offset
            else:
                s2_p = np.nan
            rows.append(
                {
                    "participant_id": str(pid),
                    "anchor_date": str(row.anchor_date),
                    "h_count": int(row.available_history_count),
                    "y_true": float(row.y_true),
                    "pred_pop": pop_p,
                    "pred_b1": b1_p,
                    "pred_s2": s2_p,
                }
            )
            # Record this row's residual keyed by its response_date (or next calendar day if absent)
            resp_d = getattr(row, "response_date", None)
            if resp_d is None or (isinstance(resp_d, float) and np.isnan(resp_d)):
                resp_str = (pd.Timestamp(row.anchor_date) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            else:
                resp_str = str(resp_d)
            if np.isfinite(pop_p):
                past_resids.append((resp_str, float(row.y_true) - pop_p))

    res_df = pd.DataFrame(rows)
    grid_sorted = sorted(set(int(h) for h in history_grid if int(h) > 0))
    by_h: dict[int, dict[str, Any]] = {}
    pass_by_h: list[tuple[int, bool]] = []

    for h in grid_sorted:
        sub = res_df.loc[
            (res_df["h_count"] >= h)
            & np.isfinite(res_df["pred_s2"])
            & np.isfinite(res_df["pred_b1"])
        ]
        if sub["participant_id"].nunique() < 2:
            by_h[h] = {"passed": False, "reason": "insufficient_participants", "n_anchors": int(len(sub))}
            pass_by_h.append((h, False))
            continue
        pids = sub["participant_id"].tolist()
        yt = sub["y_true"].to_numpy(dtype=float)
        ps2 = sub["pred_s2"].to_numpy(dtype=float)
        pb1 = sub["pred_b1"].to_numpy(dtype=float)
        mae_s2 = float(metrics.macro_mae(pids, yt, ps2))
        mae_b1 = float(metrics.macro_mae(pids, yt, pb1))
        skill = float(metrics.relative_skill(mae_s2, mae_b1))
        boot = metrics.participant_cluster_bca_bootstrap(
            pids, yt, ps2, pb1, n_resamples=bootstrap_resamples, seed=seed
        )
        diffs_df = metrics.participant_paired_mae_diffs(pids, yt, ps2, pb1)
        perm = metrics.sign_flip_permutation_test(diffs_df["mae_diff"].to_numpy(dtype=float), seed=seed + 1)
        cons = metrics.participant_improvement_consistency(diffs_df["mae_diff"].to_numpy(dtype=float))
        passed = bool(
            np.isfinite(skill)
            and skill >= delta
            and not boot.degenerate
            and (boot.ci_lower is not None and boot.ci_lower > 0.0)
            and not perm.degenerate
            and (perm.p_value_one_sided is not None and perm.p_value_one_sided <= 0.025)
            and cons.majority_improved
        )
        by_h[h] = {
            "n_anchors": int(len(sub)),
            "n_participants": int(sub["participant_id"].nunique()),
            "macro_mae_s2": mae_s2,
            "macro_mae_b1": mae_b1,
            "relative_skill_vs_b1": None if not np.isfinite(skill) else skill,
            "bootstrap_ci_lower": boot.ci_lower,
            "sign_flip_p": perm.p_value_one_sided,
            "majority_improved": cons.majority_improved,
            "passed": passed,
        }
        pass_by_h.append((h, passed))

    # Smallest h where passed AND remains true for all larger h in grid
    trigger_h: int | None = None
    for idx, (h, ok) in enumerate(pass_by_h):
        if ok and all(later_ok for _, later_ok in pass_by_h[idx:]):
            trigger_h = h
            break

    return {
        "s0_policy": "abstain_insufficient_history; B3 descriptive_only",
        "s1_policy": "personal_history_context_B1_B2",
        "s2_enabled": trigger_h is not None,
        "s2_trigger_h": trigger_h,
        "s2_shrinkage_k": shrinkage_k,
        "s2_by_history_threshold": {str(k): v for k, v in by_h.items()},
        "s3_status": "disabled_until_prospective_app_data_exist",
        "exchangeability_note": (
            "No formal exchangeability guarantee is claimed for prospective rolling "
            "personalization under participant and temporal dependence."
        ),
    }
