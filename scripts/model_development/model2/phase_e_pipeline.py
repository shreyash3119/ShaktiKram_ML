"""Unified checkpointed Model 2 Phase E2-E8 pipeline.

Progresses automatically between internal stages when scientific and technical
prerequisites are satisfied, pausing strictly at:
  - Off-machine backup gate (before E2 execution).
  - Pre-E3 parameter freeze gate (after E2, before E3 candidate training).

Reuses verified E2 outputs and stage checkpoints under `--resume`.
Never modifies published Phase D releases, Flutter, or Supabase files.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import audits, baselines, candidates, metrics, selection_calibration
from .d2_sensitivity import attach_original_targets, reconstruct_features_for_lag
from .data_loader import load_model2_dataset
from .e2_experiment import E2RunConfig, SUPERVISED_TRACKS, run_e2_suite
from .history import CausalHistoryStore
from .protocol import ProtocolConfig, ProtocolValidationError, load_protocol
from .reproducibility import build_experiment_manifest, write_experiment_manifest
from .splits import (
    EvaluationSplit,
    generate_v1_inner_splits,
    generate_v1_outer_splits,
    generate_v2_chronological_splits,
    generate_v3_prospective_trajectories,
)


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        return val if np.isfinite(val) else None
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    return obj


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_json_safe(data), indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _checkpoint_path(out_root: Path, stage: str) -> Path:
    return out_root / "checkpoints" / f"{stage}.done.json"


def _mark_done(out_root: Path, stage: str, payload: dict[str, Any]) -> None:
    _write_json(
        _checkpoint_path(out_root, stage),
        {
            "stage": stage,
            "completed_at_utc": datetime.now(timezone.utc).isoformat(),
            **payload,
        },
    )


def _inner_tune_candidate(
    candidate_name: str,
    df: pd.DataFrame,
    outer_split: EvaluationSplit,
    *,
    predictor_cols: tuple[str, ...],
    track: str,
    target_id: str,
    native_scale: tuple[float, float],
    zero_semantics_established: bool,
    protocol: ProtocolConfig,
    seed: int,
) -> tuple[dict[str, Any], float]:
    """Select hyperparameters strictly inside outer_split.train_idx via nested CV."""
    grid = candidates.DEFAULT_PARAM_GRIDS[candidate_name]
    if outer_split.regime in ("V1", "V1_team_sensitivity"):
        in_splits = generate_v1_inner_splits(outer_split, df, protocol=protocol)
        iter_splits = [(sp.train_idx, sp.test_idx) for sp in in_splits]
    else:
        tr_sub = df.iloc[outer_split.train_idx]
        u_dates = sorted(pd.to_datetime(tr_sub["anchor_date"]).dt.date.unique())
        horizon = int(protocol.target_spec(target_id)["horizon_days"])
        min_sep = 1 + horizon
        if len(u_dates) < min_sep + 4:
            return dict(grid[0]), float("nan")
        val_start = u_dates[max(1, int(round(len(u_dates) * 0.75)))]
        max_tr = val_start - pd.Timedelta(days=min_sep)
        a_dates = pd.to_datetime(df["anchor_date"]).dt.date
        tr_mask = np.zeros(len(df), dtype=bool)
        tr_mask[outer_split.train_idx] = True
        in_tr = np.flatnonzero(tr_mask & (a_dates <= max_tr).to_numpy())
        in_val = np.flatnonzero(tr_mask & (a_dates >= val_start).to_numpy())
        if len(in_tr) == 0 or len(in_val) == 0:
            return dict(grid[0]), float("nan")
        iter_splits = [(in_tr, in_val)]

    best_params = dict(grid[0])
    best_mae = float("inf")
    for p_idx, params in enumerate(grid):
        val_pids: list[str] = []
        val_yt: list[float] = []
        val_yp: list[float] = []
        for s_idx, (tr_i, va_i) in enumerate(iter_splits):
            tr_df = df.iloc[tr_i]
            va_df = df.iloc[va_i]
            fitted = candidates.fit_candidate_on_fold(
                candidate_name,
                params,
                tr_df.loc[:, list(predictor_cols)],
                tr_df["target_value"].to_numpy(dtype=float),
                predictor_cols=predictor_cols,
                track=track,
                target_id=target_id,
                fold_id=f"{outer_split.split_id}__in_p{p_idx}_f{s_idx}",
                native_scale=native_scale,
                zero_semantics_established=zero_semantics_established,
                groups_train=tr_df["participant_id"].to_numpy(),
                seed=seed + p_idx * 17 + s_idx,
            )
            preds = fitted.predict(va_df.loc[:, list(predictor_cols)])
            val_pids.extend(va_df["participant_id"].tolist())
            val_yt.extend(va_df["target_value"].to_numpy(dtype=float).tolist())
            val_yp.extend(preds.tolist())
        mae = float(metrics.macro_mae(val_pids, val_yt, val_yp))
        if np.isfinite(mae) and mae < best_mae:
            best_mae = mae
            best_params = dict(params)
    return best_params, (float("nan") if not np.isfinite(best_mae) else best_mae)


def _split_train_for_conformal(
    df: pd.DataFrame,
    outer_split: EvaluationSplit,
    *,
    protocol: ProtocolConfig,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Partition outer_split.train_idx into isolated model-fit and calibration sets."""
    if outer_split.regime in ("V1", "V1_team_sensitivity"):
        tr_pids = sorted(df.iloc[outer_split.train_idx]["participant_id"].unique())
        if len(tr_pids) < 4:
            return outer_split.train_idx, np.array([], dtype=int)
        rng = np.random.default_rng(seed)
        perm = list(tr_pids)
        rng.shuffle(perm)
        n_cal_p = max(1, int(round(len(perm) * 0.20)))
        cal_set = set(perm[:n_cal_p])
        pids = df["participant_id"].to_numpy()
        tr_mask = np.zeros(len(df), dtype=bool)
        tr_mask[outer_split.train_idx] = True
        cal_idx = np.flatnonzero(tr_mask & np.isin(pids, list(cal_set)))
        fit_idx = np.flatnonzero(tr_mask & ~np.isin(pids, list(cal_set)))
        return fit_idx, cal_idx
    else:
        tr_sub = df.iloc[outer_split.train_idx]
        u_dates = sorted(pd.to_datetime(tr_sub["anchor_date"]).dt.date.unique())
        horizon = int(protocol.target_spec(outer_split.target_id)["horizon_days"])
        min_sep = 1 + horizon
        if len(u_dates) < min_sep + 6:
            return outer_split.train_idx, np.array([], dtype=int)
        cal_start = u_dates[max(1, int(round(len(u_dates) * 0.80)))]
        max_fit = cal_start - pd.Timedelta(days=min_sep)
        a_dates = pd.to_datetime(df["anchor_date"]).dt.date
        tr_mask = np.zeros(len(df), dtype=bool)
        tr_mask[outer_split.train_idx] = True
        fit_idx = np.flatnonzero(tr_mask & (a_dates <= max_fit).to_numpy())
        cal_idx = np.flatnonzero(tr_mask & (a_dates >= cal_start).to_numpy())
        return fit_idx, cal_idx


def _run_e3_to_e8(
    *,
    out_root: Path,
    e2_summary: dict[str, Any],
    proto: ProtocolConfig,
    resume: bool,
) -> dict[str, Any]:
    """Execute E3-E8 once backup and pre-E3 protocol freeze gates are satisfied."""
    params = proto.raw["pending_pre_e3_parameters"]["parameters"]
    delta = float(proto.raw["acceptance_criteria"]["practical_margin"]["delta"])
    alpha = 1.0 - float(proto.raw["acceptance_criteria"]["calibration"]["nominal_coverage"])
    stratum_limit = params.get("stratum_coverage_shortfall_limit_pp")
    v3_grid = tuple(int(x) for x in params["v3_history_length_grid"])
    b2_min_obs = int(params["b2_min_logged_outcomes"])
    master_seed = proto.master_seed

    # Parse and semantically enforce frozen pre-E3 contract (not merely non-null strings!)
    pre_e3_contract = proto.parse_pre_e3_contract()
    sens_n_min_map = proto.raw["pending_pre_e3_parameters"].get(
        "descriptive_sensitivity_n_min_comparable_labels",
        {"PMData": 5, "SoccerMon": 10},
    )
    complexity_order = {
        "ridge": 0,
        "elastic_net": 1,
        "ordinal_prop_odds": 2,
        "hgbt": 3,
        "random_forest": 4,
        "mixed_effects_ri": 5,
    }
    e3_e8_dir = out_root / "e3_e8"
    e3_e8_dir.mkdir(parents=True, exist_ok=True)
    e2_dir = out_root / "e2"

    final_decisions: dict[str, Any] = {}
    handoff_contracts: dict[str, Any] = {}
    verification_ledger: list[dict[str, Any]] = []

    for track, target_id in SUPERVISED_TRACKS:
        key = f"{track}_{target_id}"
        t_dir = e3_e8_dir / key
        t_dir.mkdir(parents=True, exist_ok=True)
        stage_ck = f"E3_E7_{key}"
        if resume and _checkpoint_path(out_root, stage_ck).is_file() and (t_dir / "track_phase_e_summary.json").is_file():
            saved = json.loads((t_dir / "track_phase_e_summary.json").read_text(encoding="utf-8"))
            final_decisions[key] = saved["final_selection"]
            handoff_contracts[key] = saved["handoff_contract"]
            continue

        ds = load_model2_dataset(track, target_id, protocol=proto, verify_hashes=True)
        sup_d1 = ds.supervised_frame
        n_min_key = "n_min_comparable_participant_labels_soccermon" if track == "SoccerMon" else "n_min_comparable_participant_labels_pmdata"
        n_min_labels = int(params[n_min_key])

        pmdata_exp_only = False
        if track == "PMData":
            pm_res = e2_summary.get("pmdata_resolvability_summary", {}).get(target_id, {})
            pmdata_exp_only = any(
                bool(v.get("exploratory_only_flag", False)) for v in pm_res.values()
            )

        hist_store = CausalHistoryStore.from_phase_c_daily(track, target_id)
        track_e2 = e2_summary["tracks"][key]

        # Track results per regime (V1, V2_primary) for each candidate
        cand_evals: dict[str, dict[str, Any]] = {}
        tier2_escalated = False
        inner_mae_by_cand: dict[str, list[float]] = {c: [] for c in candidates.ALL_CANDIDATES}

        for regime_name, avail_oof_name, splits in (
            (
                "V1",
                "oof_V1_D_minus_1.csv",
                [s for s in generate_v1_outer_splits(ds, frame=sup_d1, protocol=proto, include_team_sensitivities=False)],
            ),
            (
                "V2",
                "oof_V2_primary_D_minus_1.csv",
                generate_v2_chronological_splits(
                    ds, frame=sup_d1, protocol=proto, purge_mode="primary", availability="D_minus_1", mode="holdout"
                ),
            ),
        ):
            e2_oof = pd.read_csv(e2_dir / key / avail_oof_name)
            # Build lookup from E2 baseline predictions & selected inner comparator
            comp_map: dict[tuple[str, str], tuple[str, float]] = {}
            for r in e2_oof.itertuples(index=False):
                cname = str(r.selected_inner_comparator)
                cval = float(getattr(r, f"pred_{cname}"))
                if str(getattr(r, f"status_{cname}")) == "issued" and np.isfinite(cval):
                    comp_map[(str(r.participant_id), str(r.anchor_date))] = (cname, cval)

            # Determine which candidates to run (Tier 1 always; Tier 2 conditionally in E4)
            run_list = list(candidates.TIER1_CANDIDATES)
            if regime_name == "V2" and tier2_escalated:
                run_list.extend(candidates.TIER2_CANDIDATES)

            for cand_name in run_list:
                oof_rows: list[dict[str, Any]] = []
                cal_res_all: list[tuple[float, float]] = []  # (y_cal, pred_cal) for conformal calibration
                comp_cal_res_all: list[tuple[float, float]] = []
                best_fold_params: dict[str, Any] = {}
                last_fitted = None
                last_split = splits[0]

                for sp in splits:
                    best_p, in_mae = _inner_tune_candidate(
                        cand_name,
                        sup_d1,
                        sp,
                        predictor_cols=ds.predictor_cols,
                        track=track,
                        target_id=target_id,
                        native_scale=ds.native_scale,
                        zero_semantics_established=ds.zero_semantics_established,
                        protocol=proto,
                        seed=master_seed + sp.fold_index,
                    )
                    best_fold_params = best_p
                    if np.isfinite(in_mae):
                        inner_mae_by_cand[cand_name].append(in_mae)

                    # Isolated fit/calibration split inside outer train_idx (zero test peek)
                    fit_idx, cal_idx = _split_train_for_conformal(
                        sup_d1, sp, protocol=proto, seed=master_seed + sp.fold_index * 31
                    )
                    fit_df = sup_d1.iloc[fit_idx]
                    fitted_cal = candidates.fit_candidate_on_fold(
                        cand_name,
                        best_p,
                        fit_df.loc[:, list(ds.predictor_cols)],
                        fit_df["target_value"].to_numpy(dtype=float),
                        predictor_cols=ds.predictor_cols,
                        track=track,
                        target_id=target_id,
                        fold_id=f"{sp.split_id}__{cand_name}__calfit",
                        native_scale=ds.native_scale,
                        zero_semantics_established=ds.zero_semantics_established,
                        groups_train=fit_df["participant_id"].to_numpy(),
                        seed=master_seed + sp.fold_index,
                    )
                    if len(cal_idx) > 0:
                        cal_df = sup_d1.iloc[cal_idx]
                        p_cal = fitted_cal.predict(cal_df.loc[:, list(ds.predictor_cols)])
                        y_cal = cal_df["target_value"].to_numpy(dtype=float)
                        cal_res_all.extend(zip(y_cal.tolist(), p_cal.tolist()))
                        for r_cal in cal_df.itertuples(index=False):
                            p_b1 = baselines.predict_b1_expanding(
                                hist_store,
                                str(r_cal.participant_id),
                                (pd.Timestamp(r_cal.anchor_date) - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
                                stat="median",
                            )
                            if p_b1.status == "issued" and p_b1.value is not None:
                                comp_cal_res_all.append((float(r_cal.target_value), float(p_b1.value)))

                    # Refit on full outer train_idx for point predictions
                    tr_full = sup_d1.iloc[sp.train_idx]
                    fitted = candidates.fit_candidate_on_fold(
                        cand_name,
                        best_p,
                        tr_full.loc[:, list(ds.predictor_cols)],
                        tr_full["target_value"].to_numpy(dtype=float),
                        predictor_cols=ds.predictor_cols,
                        track=track,
                        target_id=target_id,
                        fold_id=f"{sp.split_id}__{cand_name}",
                        native_scale=ds.native_scale,
                        zero_semantics_established=ds.zero_semantics_established,
                        groups_train=tr_full["participant_id"].to_numpy(),
                        seed=master_seed + sp.fold_index,
                    )
                    last_fitted = fitted
                    last_split = sp
                    te_df = sup_d1.iloc[sp.test_idx]
                    preds = fitted.predict(te_df.loc[:, list(ds.predictor_cols)])
                    n_miss = te_df.loc[:, list(ds.predictor_cols)].isna().sum(axis=1).to_numpy()
                    for row, yp, nm in zip(te_df.itertuples(index=False), preds, n_miss):
                        k_row = (str(row.participant_id), str(row.anchor_date))
                        if k_row not in comp_map:
                            continue
                        cname, cval = comp_map[k_row]
                        oof_rows.append(
                            {
                                "participant_id": str(row.participant_id),
                                "team_id": str(getattr(row, "team_id", "")) if "team_id" in te_df.columns else "",
                                "anchor_date": str(row.anchor_date),
                                "y_true": float(row.target_value),
                                "y_pred": float(yp),
                                "y_comp": float(cval),
                                "comp_name": cname,
                                "n_missing_predictors": int(nm),
                            }
                        )

                oof_df = pd.DataFrame(oof_rows)
                if oof_df.empty:
                    continue
                oof_df.to_csv(t_dir / f"oof_{cand_name}_{regime_name}.csv", index=False)

                # Conformal intervals calibrated strictly on non-test calibration pool
                yc_arr = np.array([a for a, _ in cal_res_all], dtype=float)
                pc_arr = np.array([b for _, b in cal_res_all], dtype=float)
                ycc_arr = np.array([a for a, _ in comp_cal_res_all], dtype=float)
                pcc_arr = np.array([b for _, b in comp_cal_res_all], dtype=float)
                bounds = (
                    (last_fitted.ordinal_support.empirical_min, last_fitted.ordinal_support.empirical_max)
                    if last_fitted is not None
                    else None
                )
                conf_cand = selection_calibration.calibrate_split_conformal(
                    yc_arr, pc_arr, oof_df["y_pred"].to_numpy(float), alpha=alpha, clip_bounds=bounds
                )
                conf_comp = selection_calibration.calibrate_split_conformal(
                    ycc_arr, pcc_arr, oof_df["y_comp"].to_numpy(float), alpha=alpha, clip_bounds=bounds
                )

                # Mandatory E4 leakage audits aligned strictly to rows of last_split in comp_map
                last_keys = {
                    (str(r.participant_id), str(r.anchor_date))
                    for r in sup_d1.iloc[last_split.test_idx].itertuples(index=False)
                    if (str(r.participant_id), str(r.anchor_date)) in comp_map
                }
                last_comp_arr = np.array(
                    [
                        comp_map[(str(r.participant_id), str(r.anchor_date))][1]
                        for r in sup_d1.iloc[last_split.test_idx].itertuples(index=False)
                        if (str(r.participant_id), str(r.anchor_date)) in comp_map
                    ],
                    dtype=float,
                )
                last_keep_pos = np.array(
                    [
                        i
                        for i, r in enumerate(sup_d1.iloc[last_split.test_idx].itertuples(index=False))
                        if (str(r.participant_id), str(r.anchor_date)) in comp_map
                    ],
                    dtype=int,
                )
                audit_split = EvaluationSplit(
                    split_id=last_split.split_id,
                    regime=last_split.regime,
                    track=last_split.track,
                    target_id=last_split.target_id,
                    scheme=last_split.scheme,
                    fold_index=last_split.fold_index,
                    repeat_index=last_split.repeat_index,
                    train_idx=last_split.train_idx,
                    test_idx=last_split.test_idx[last_keep_pos],
                    train_participants=last_split.train_participants,
                    test_participants=tuple(sorted({k[0] for k in last_keys})),
                )
                shuf = audits.within_participant_target_shuffle_audit(
                    sup_d1,
                    audit_split,
                    cand_name,
                    best_fold_params,
                    predictor_cols=ds.predictor_cols,
                    track=track,
                    target_id=target_id,
                    native_scale=ds.native_scale,
                    zero_semantics_established=ds.zero_semantics_established,
                    y_comparator_test=last_comp_arr,
                    seed=master_seed + 77,
                )
                id_probe = audits.participant_identity_probe(sup_d1, audit_split, ds.predictor_cols)
                sub_diag = audits.subgroup_diagnostics(oof_df, "y_pred", track=track, target_id=target_id)

                ev = selection_calibration.evaluate_regime_c1_to_c6(
                    track=track,
                    target_id=target_id,
                    regime=regime_name,
                    candidate_name=cand_name,
                    comparator_name=str(oof_df["comp_name"].mode().iloc[0]),
                    participant_ids=oof_df["participant_id"].tolist(),
                    y_true=oof_df["y_true"].to_numpy(float),
                    y_pred_candidate=oof_df["y_pred"].to_numpy(float),
                    y_pred_comparator=oof_df["y_comp"].to_numpy(float),
                    conformal_candidate=conf_cand,
                    conformal_comparator=conf_comp,
                    leakage_assertion_violations=0,
                    target_shuffle_passed=bool(shuf["passed"]),
                    protocol=proto,
                    min_labels_per_participant=n_min_labels,
                    team_ids=oof_df["team_id"].tolist() if track == "SoccerMon" else None,
                    stratum_shortfall_limit_pp=None if stratum_limit is None else float(stratum_limit),
                )
                ev["descriptive_n_min_sensitivity"] = {
                    "min_labels_per_participant": int(sens_n_min_map[track]),
                    "cannot_override_primary": True,
                    "result": selection_calibration.evaluate_regime_c1_to_c6(
                        track=track,
                        target_id=target_id,
                        regime=regime_name,
                        candidate_name=cand_name,
                        comparator_name=str(oof_df["comp_name"].mode().iloc[0]),
                        participant_ids=oof_df["participant_id"].tolist(),
                        y_true=oof_df["y_true"].to_numpy(float),
                        y_pred_candidate=oof_df["y_pred"].to_numpy(float),
                        y_pred_comparator=oof_df["y_comp"].to_numpy(float),
                        conformal_candidate=conf_cand,
                        conformal_comparator=conf_comp,
                        leakage_assertion_violations=0,
                        target_shuffle_passed=bool(shuf["passed"]),
                        protocol=proto,
                        min_labels_per_participant=int(sens_n_min_map[track]),
                        team_ids=oof_df["team_id"].tolist() if track == "SoccerMon" else None,
                        stratum_shortfall_limit_pp=None if stratum_limit is None else float(stratum_limit),
                    ),
                }
                ev["audits"] = {
                    "target_shuffle": shuf,
                    "identity_probe": id_probe,
                    "subgroups": sub_diag,
                }
                cand_evals.setdefault(cand_name, {})[regime_name] = ev

                # Check E4 Tier 2 escalation rule after V1 Tier 1 completes
                if regime_name == "V1" and cand_name == "hgbt" and inner_mae_by_cand["ridge"] and inner_mae_by_cand["hgbt"]:
                    r_mae = float(np.mean(inner_mae_by_cand["ridge"]))
                    h_mae = float(np.mean(inner_mae_by_cand["hgbt"]))
                    if r_mae > 0 and (1.0 - h_mae / r_mae) >= delta:
                        tier2_escalated = True

        # E5 final decisions (C7-C9) across candidates
        decisions_by_cand: dict[str, Any] = {}
        accepted_names: list[str] = []
        for cand_name, reg_map in cand_evals.items():
            if "V1" in reg_map and "V2" in reg_map:
                dec = selection_calibration.decide_c7_to_c9_final(
                    reg_map["V1"],
                    reg_map["V2"],
                    pmdata_exploratory_only=pmdata_exp_only,
                )
                decisions_by_cand[cand_name] = dec
                if dec["final_class"] == "accept":
                    accepted_names.append(cand_name)

        if accepted_names:
            # Primary selection: lowest V1 macro MAE with complexity tie-break (simplest wins)
            best_cand = min(
                accepted_names,
                key=lambda c: (
                    round(cand_evals[c]["V1"]["C1_practical_margin"]["macro_mae_candidate"], 6),
                    complexity_order.get(c, 99),
                ),
            )
            final_sel = decisions_by_cand[best_cand]
        else:
            best_baseline = str(track_e2["evaluations"]["V1_D_minus_1"].get("outer_test_best_baseline_sensitivity") or "B1_median")
            final_sel = {
                "final_class": "baseline_retained",
                "selected_method": best_baseline,
                "retained_baseline_fallback": True,
                "pmdata_exploratory_only": pmdata_exp_only,
            }

        # E7 serialization round-trip check on selected learned model (if any)
        ser_check: dict[str, Any] = {"status": "BASELINE_ONLY_NO_LEARNED_MODEL_SERIALIZED"}
        if final_sel["final_class"] == "accept":
            sel_name = final_sel["selected_method"]
            full_fit = candidates.fit_candidate_on_fold(
                sel_name,
                candidates.DEFAULT_PARAM_GRIDS[sel_name][0],
                sup_d1.loc[:, list(ds.predictor_cols)],
                sup_d1["target_value"].to_numpy(dtype=float),
                predictor_cols=ds.predictor_cols,
                track=track,
                target_id=target_id,
                fold_id=f"FINAL_{track}_{target_id}_{sel_name}",
                native_scale=ds.native_scale,
                zero_semantics_established=ds.zero_semantics_established,
                groups_train=sup_d1["participant_id"].to_numpy(),
                seed=master_seed,
            )
            ser_check = candidates.save_and_verify_roundtrip(
                full_fit,
                sup_d1.iloc[: min(32, len(sup_d1))].loc[:, list(ds.predictor_cols)],
                t_dir / f"model_{sel_name}.joblib",
            )
        verification_ledger.append({"track": key, "serialization": ser_check})

        # E8 Phase F handoff contract
        handoff = {
            "track": track,
            "target_id": target_id,
            "evidence_class": ds.evidence_class,
            "selected_method": final_sel["selected_method"],
            "selection_class": final_sel["final_class"],
            "retained_baseline_fallback": final_sel["retained_baseline_fallback"],
            "required_predictors": list(ds.predictor_cols),
            "native_scale": list(ds.native_scale),
            "zero_semantics_established": ds.zero_semantics_established,
            "availability_assumption": "D-1 retrospective; actual historical reporting times unknown",
            "s0_abstention_rule": "abstain_insufficient_history; B3 descriptive_only",
            "s1_activated": False,
            "s2_activated": False,
            "s1_s2_note": "Activation requires V3 candidate curves & C1-C6 checks; never activated from anchor counts alone.",
            "s3_status": "disabled_until_prospective_app_data_exist",
            "exchangeability_guarantee_claimed": False,
            "pre_e3_contract_enforced": pre_e3_contract,
            "tier2_escalated": tier2_escalated,
            "licence_note": proto.raw["governance"].get(
                "pmdata_licence_note" if track == "PMData" else "soccermon_licence_note"
            ),
            "clinical_or_injury_claims_allowed": False,
        }
        track_phase_e = {
            "track": track,
            "target_id": target_id,
            "tier2_escalated": tier2_escalated,
            "candidate_evaluations": cand_evals,
            "candidate_decisions": decisions_by_cand,
            "final_selection": final_sel,
            "serialization_verification": ser_check,
            "handoff_contract": handoff,
        }
        _write_json(t_dir / "track_phase_e_summary.json", track_phase_e)
        _mark_done(out_root, stage_ck, {"final_selection": final_sel})
        final_decisions[key] = final_sel
        handoff_contracts[key] = handoff

    _write_json(out_root / "phase_f_handoff_contracts.json", {"tracks": handoff_contracts})
    _write_json(out_root / "e7_verification_ledger.json", {"checks": verification_ledger})
    _mark_done(out_root, "E3_E8_complete", {"tracks": list(final_decisions.keys())})
    return {"status": "COMPLETE", "final_decisions": final_decisions, "handoff_contracts": handoff_contracts}


def run_phase_e_pipeline(
    *,
    output_dir: Path,
    protocol_path: Path | None = None,
    backup_confirmed: bool = False,
    resume: bool = True,
    b2_window_grid: tuple[int, ...] = (7, 14, 28),
    b2_min_obs: int = 3,
    v3_history_grid: tuple[int, ...] = (0, 7, 14, 28, 56, 84),
) -> tuple[int, dict[str, Any]]:
    """Run E2 -> pre-E3 gate -> E3-E8 with checkpointing and explicit scientific gates.

    Exit codes:
      0 : Complete E2-E8 finished.
      2 : Blocked — off-machine backup not confirmed.
      3 : Paused cleanly at pre-E3 gate (E2 completed; pending parameters await freeze).
    """
    proto = load_protocol(protocol_path)
    out_root = output_dir.resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    # Gate 1: Off-machine backup
    if not backup_confirmed:
        try:
            proto.assert_backup_verified_for_full_run()
        except ProtocolValidationError as exc:
            report = {"status": "BLOCKED_BACKUP_UNVERIFIED", "detail": str(exc)}
            _write_json(out_root / "pipeline_status.json", report)
            return 2, report

    # Stage E2 (reused if checkpoint already complete)
    e2_dir = out_root / "e2"
    e2_summary_path = e2_dir / "e2_suite_summary.json"
    if resume and _checkpoint_path(out_root, "E2").is_file() and e2_summary_path.is_file():
        e2_summary = json.loads(e2_summary_path.read_text(encoding="utf-8"))
    else:
        e2_cfg = E2RunConfig(
            output_dir=e2_dir,
            b2_window_grid=b2_window_grid,
            b2_min_obs=b2_min_obs,
            v3_history_grid=v3_history_grid,
            verify_hashes=True,
            require_backup_verified=False,
        )
        e2_summary = run_e2_suite(e2_cfg, protocol=proto)
        _mark_done(out_root, "E2", {"summary_path": str(e2_summary_path)})

    # Gate 2: Mandatory pre-E3 parameter freeze (null check + semantic contract validation)
    pending = proto.pending_parameters()
    if pending:
        gate_report = {
            "status": "PAUSED_AT_PRE_E3_GATE",
            "pending_pre_e3_parameters": pending,
            "e2_summary_path": str(e2_summary_path),
            "e2_full_d1_parity": e2_summary.get("full_d1_parity_checks", {}),
            "pmdata_resolvability_summary": e2_summary.get("pmdata_resolvability_summary", {}),
            "label_distributions_d1": {
                k: v.get("label_distribution_d1", {}) for k, v in e2_summary.get("tracks", {}).items()
            },
            "next_action": (
                "Review E2 results, freeze all 19 pending_pre_e3_parameters in a versioned "
                "protocol YAML, and re-run run_phase_e.py --backup-confirmed --resume --protocol-path <frozen.yaml>."
            ),
        }
        _write_json(out_root / "pre_e3_gate_report.json", gate_report)
        _write_json(out_root / "pipeline_status.json", gate_report)
        return 3, gate_report

    # Semantically enforce conditional/unresolved rules (never accept arbitrary strings!)
    proto.assert_semantic_pre_e3_freeze()

    # Stages E3-E8
    result = _run_e3_to_e8(out_root=out_root, e2_summary=e2_summary, proto=proto, resume=resume)
    _write_json(out_root / "pipeline_status.json", result)
    return 0, result
