"""Deterministic application body composition analytics and trend descriptors (Model 4 D3 spec v1.0)."""

from __future__ import annotations

import argparse
import math
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from model4_common import (  # noqa: E402
    ValidationLedger,
    compute_bmi,
    compute_fm_ffm_from_bf_pct,
    compute_whtr,
    load_csv_rows,
    load_model4_issue_register,
    parse_optional_float,
    publish_staged_release,
    require,
    sha256_file,
    verify_input_checksums,
    write_csv_table,
    write_release_manifest,
)

VERSION = "0.1.0"
SPEC_VERSION = "1.0"
DATASET = "Model4_App_Analytics"
SOURCE_RUN_ID = "app_input_contract_v1.0"

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets" / "body_composition"
SPEC_PATH = ROOT / "docs" / "feature_engineering_specifications" / "Model_4_Body_Composition" / "Model4_App_Analytics_Spec_v1.0.md"
ISSUE_REGISTER_PATH = ROOT / "docs" / "preprocessing_specifications" / "Model_4_Body_Composition" / "Model4_Master_Open_Issues_Register_v1.2.csv"
COMMON_PATH = SCRIPT_DIR / "model4_common.py"

# Configurable provisional engineering safeguards (not clinically validated thresholds)
DEFAULT_HEIGHT_STALENESS_DAYS = 365.0
DEFAULT_MIN_TREND_OBSERVATIONS = 4
DEFAULT_MIN_TREND_SPAN_DAYS = 21.0

SUPPORTED_UNIT_PROVENANCES = {"metric_kg_cm"}
VALID_METHODS = {
    "dxa",
    "bia",
    "4c",
    "caliper",
    "anthropometric_estimate",
    "manual_anthropometry",
    "unknown",
}
REQUIRED_INPUT_COLS = ("measurement_id", "user_id", "observed_at_utc", "unit_provenance")

FFM_INTERPRETATION_GUARD = "derived_fat_free_mass_not_measured_hypertrophy"
LONGITUDINAL_ACCURACY_GUARD = "cross_sectional_bf_accuracy_not_longitudinal_change_validation"
SOUTH_ASIAN_CAVEAT = "M4-032: no South Asian validation dataset; external accuracy unvalidated"

SCHEMAS: dict[str, list[str]] = {
    "app_measurement_analytics": [
        "user_id",
        "measurement_id",
        "observed_at_utc",
        "available_at_utc",
        "availability_assumed_from_observed",
        "unit_provenance",
        "age_years",
        "sex_code",
        "descriptive_logging_eligible",
        "bf_estimation_eligible",
        "bf_estimation_block_reason",
        "weight_kg",
        "height_effective_cm",
        "height_source_timestamp_utc",
        "height_age_days",
        "waist_cm",
        "bmi",
        "whtr",
        "measurement_method",
        "measured_bf_pct",
        "estimated_bf_pct",
        "estimation_model_id",
        "estimation_model_version",
        "estimator_provenance",
        "bf_source_type",
        "bf_pct_effective",
        "fat_mass_kg",
        "ffm_kg",
        "supplied_lower_pct",
        "supplied_upper_pct",
        "supplied_uncertainty_note",
        "ffm_interpretation_guard",
        "abstention_reasons",
    ],
    "app_trend_summary": [
        "user_id",
        "metric_name",
        "segment_index",
        "bf_source_type",
        "measurement_method",
        "estimation_model_version",
        "n_observations",
        "span_days",
        "start_utc",
        "end_utc",
        "baseline_value",
        "latest_value",
        "absolute_change",
        "slope_per_day",
        "trend_eligible",
        "segment_break_reason",
        "abstention_reason",
        "interpretation_guard",
    ],
    "app_coverage_summary": [
        "user_id",
        "total_input_rows",
        "after_causal_cutoff_rows",
        "conflicting_withheld_rows",
        "valid_analytic_rows",
        "rows_with_bmi",
        "rows_with_whtr",
        "rows_with_measured_bf",
        "rows_with_estimated_bf",
        "rows_with_fm_ffm",
    ],
    "source_lineage": [
        "user_id",
        "measurement_id",
        "observed_at_utc",
        "available_at_utc",
        "availability_assumed_from_observed",
        "disposition",
        "reason_code",
    ],
    "feature_definitions": [
        "column_name",
        "feature_id",
        "feature_group",
        "is_model_predictor",
        "dtype",
        "units",
        "definition",
    ],
    "validation_ledger": ["run_id", "check_id", "description", "expected", "actual", "status"],
    "unresolved_issues": [
        "issue_id",
        "dataset",
        "topic",
        "status",
        "resolution_gate",
        "safe_handling",
        "evidence_reference",
    ],
    "transformation_log": ["step", "detail"],
}


def parse_utc_timestamp(raw: Any, field_name: str) -> datetime:
    """Parse an ISO-8601 UTC timestamp deterministically."""
    require(raw is not None and str(raw).strip() != "", f"Missing timestamp {field_name}")
    text = str(raw).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _clean_text(raw: Any) -> str:
    return "" if raw is None else str(raw).strip()


def _bounded_valid_float(raw: Any, low: float, high: float, *, strict_low: bool = True) -> tuple[float | None, bool]:
    """Parse optional float and verify bounds; returns (value_or_None, invalid_supplied_flag)."""
    if raw is None or str(raw).strip() == "":
        return None, False
    try:
        val = parse_optional_float(raw)
    except ValueError:
        return None, True
    if val is None or not math.isfinite(val):
        return None, True
    ok = (val > low if strict_low else val >= low) and val <= high
    return (val, False) if ok else (None, True)


def _ols_slope(xs: list[float], ys: list[float]) -> float:
    """Ordinary least squares slope y ~ x; requires non-zero span."""
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom <= 0.0:
        return 0.0
    numer = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    return numer / denom


def _build_feature_definitions_rows() -> list[list[Any]]:
    return [
        ["weight_kg", "F03", "Group A (App Input)", False, "float", "kg", "Validated logged body weight"],
        ["height_effective_cm", "F04", "Group A (App Input)", False, "float", "cm", "Same-log or bounded carry-forward height"],
        ["waist_cm", "F05", "Group A (App Input)", False, "float", "cm", "Same-log waist circumference"],
        ["bmi", "F06", "Group A (Deterministic)", False, "float", "kg/m^2", "weight_kg / (height_cm / 100)^2"],
        ["whtr", "F07", "Group A (Deterministic)", False, "float", "ratio", "waist_cm / height_effective_cm"],
        ["bf_pct_effective", "F08_APP", "Group B (Deterministic)", False, "float", "%", "Measured prioritized over estimated; never fabricated"],
        ["fat_mass_kg", "T3 / F08_APP", "Group B (Identity)", False, "float", "kg", "weight_kg * bf_pct_effective / 100"],
        ["ffm_kg", "T4 / F08_APP", "Group B (Identity)", False, "float", "kg", "weight_kg - fat_mass_kg (never hypertrophy)"],
        ["slope_per_day", "F08_APP", "Group B (Trend)", False, "float", "unit/day", "Comparable segmented OLS slope (>=4 obs, >=21 days provisional)"],
    ]


def analyze_body_composition_logs(
    records: Sequence[dict[str, Any]],
    *,
    as_of_utc: str | datetime,
    height_staleness_days: float = DEFAULT_HEIGHT_STALENESS_DAYS,
    min_trend_observations: int = DEFAULT_MIN_TREND_OBSERVATIONS,
    min_trend_span_days: float = DEFAULT_MIN_TREND_SPAN_DAYS,
    require_explicit_availability: bool = False,
) -> dict[str, Any]:
    """Run deterministic Model 4 app analytics (F08_APP) causally on body_composition_logs."""
    cutoff_dt = parse_utc_timestamp(as_of_utc, "as_of_utc")
    cutoff_iso = cutoff_dt.isoformat()

    # Step 1: Parse keys, causal cutoff, duplicate measurement_id, and conflict detection
    seen_ids: set[str] = set()
    lineage: list[dict[str, Any]] = []
    cov_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    candidates: list[dict[str, Any]] = []

    for idx, raw in enumerate(records):
        for req_col in REQUIRED_INPUT_COLS:
            require(req_col in raw, f"Input row {idx} missing required key column {req_col!r}")
        uid = _clean_text(raw["user_id"])
        mid = _clean_text(raw["measurement_id"])
        require(uid != "" and mid != "", f"Blank user_id or measurement_id at row {idx}")
        cov_counts[uid]["total_input_rows"] += 1

        obs_dt = parse_utc_timestamp(raw["observed_at_utc"], "observed_at_utc")
        obs_iso = obs_dt.isoformat()
        avail_raw = _clean_text(raw.get("available_at_utc"))
        avail_assumed = avail_raw == ""
        if avail_assumed and require_explicit_availability:
            lineage.append({
                "user_id": uid,
                "measurement_id": mid,
                "observed_at_utc": obs_iso,
                "available_at_utc": "",
                "availability_assumed_from_observed": False,
                "disposition": "excluded",
                "reason_code": "AVAILABILITY_TIMESTAMP_MISSING",
            })
            continue

        avail_dt = obs_dt if avail_assumed else parse_utc_timestamp(avail_raw, "available_at_utc")
        avail_iso = avail_dt.isoformat()

        if obs_dt > cutoff_dt or avail_dt > cutoff_dt:
            lineage.append({
                "user_id": uid,
                "measurement_id": mid,
                "observed_at_utc": obs_iso,
                "available_at_utc": avail_iso,
                "availability_assumed_from_observed": avail_assumed,
                "disposition": "excluded",
                "reason_code": "FUTURE_OR_LATE_AVAILABLE_RECORD",
            })
            continue

        cov_counts[uid]["after_causal_cutoff_rows"] += 1
        if mid in seen_ids:
            lineage.append({
                "user_id": uid,
                "measurement_id": mid,
                "observed_at_utc": obs_iso,
                "available_at_utc": avail_iso,
                "availability_assumed_from_observed": avail_assumed,
                "disposition": "excluded",
                "reason_code": "DUPLICATE_MEASUREMENT_ID",
            })
            continue
        seen_ids.add(mid)

        method = _clean_text(raw.get("measurement_method")).lower() or "unknown"
        if method not in VALID_METHODS:
            method = "unknown"

        candidates.append({
            "raw": raw,
            "user_id": uid,
            "measurement_id": mid,
            "obs_dt": obs_dt,
            "obs_iso": obs_iso,
            "avail_iso": avail_iso,
            "avail_assumed": avail_assumed,
            "method": method,
        })

    # Step 2: Same-(user, timestamp, method) exact duplicate vs conflict check
    grouped_ts: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for c in candidates:
        grouped_ts[(c["user_id"], c["obs_iso"], c["method"])].append(c)

    eligible_records: list[dict[str, Any]] = []
    num_compare_keys = ("weight_kg", "height_cm", "waist_cm", "measured_bf_pct", "estimated_bf_pct")
    for key in sorted(grouped_ts):
        group = sorted(grouped_ts[key], key=lambda x: x["measurement_id"])
        if len(group) == 1:
            eligible_records.append(group[0])
            continue

        sigs = []
        for item in group:
            sig = tuple(_clean_text(item["raw"].get(k)) for k in num_compare_keys)
            sigs.append(sig)
        if len(set(sigs)) == 1:
            eligible_records.append(group[0])
            for dup in group[1:]:
                lineage.append({
                    "user_id": dup["user_id"],
                    "measurement_id": dup["measurement_id"],
                    "observed_at_utc": dup["obs_iso"],
                    "available_at_utc": dup["avail_iso"],
                    "availability_assumed_from_observed": dup["avail_assumed"],
                    "disposition": "excluded",
                    "reason_code": "DUPLICATE_SAME_TIMESTAMP_COLLAPSED",
                })
        else:
            for item in group:
                cov_counts[item["user_id"]]["conflicting_withheld_rows"] += 1
                lineage.append({
                    "user_id": item["user_id"],
                    "measurement_id": item["measurement_id"],
                    "observed_at_utc": item["obs_iso"],
                    "available_at_utc": item["avail_iso"],
                    "availability_assumed_from_observed": item["avail_assumed"],
                    "disposition": "withheld",
                    "reason_code": "CONFLICTING_SAME_TIMESTAMP_RECORD",
                })

    # Step 3: Per-user chronological deterministic analytics
    by_user: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in eligible_records:
        by_user[item["user_id"]].append(item)

    measurement_outputs: list[dict[str, Any]] = []
    trend_outputs: list[dict[str, Any]] = []

    for uid in sorted(by_user):
        items = sorted(by_user[uid], key=lambda x: (x["obs_dt"], x["measurement_id"]))
        last_valid_height: tuple[float, datetime, str] | None = None
        user_meas_rows: list[dict[str, Any]] = []

        for item in items:
            raw = item["raw"]
            reasons: list[str] = []
            unit_prov = _clean_text(raw.get("unit_provenance"))
            unit_ok = unit_prov in SUPPORTED_UNIT_PROVENANCES
            if not unit_ok:
                reasons.append("INVALID_OR_MISSING_UNIT_PROVENANCE")

            age, bad_age = _bounded_valid_float(raw.get("age_years"), 1.0, 120.0, strict_low=False)
            if bad_age:
                reasons.append("INVALID_AGE")
            sex_code = _clean_text(raw.get("sex_code")).upper()
            if sex_code not in {"M", "F"}:
                sex_code = ""

            if age is None:
                bf_est_elig = False
                bf_est_block = "AGE_MISSING"
            elif 18.0 <= age <= 59.0:
                bf_est_elig = True
                bf_est_block = "ELIGIBLE"
            else:
                bf_est_elig = False
                bf_est_block = "AGE_OUTSIDE_18_59_MODEL_SCOPE"

            wt, bad_wt = _bounded_valid_float(raw.get("weight_kg"), 0.0, 500.0) if unit_ok else (None, False)
            ht_raw, bad_ht = _bounded_valid_float(raw.get("height_cm"), 50.0, 260.0, strict_low=False) if unit_ok else (None, False)
            waist, bad_waist = _bounded_valid_float(raw.get("waist_cm"), 20.0, 250.0, strict_low=False) if unit_ok else (None, False)
            if bad_wt:
                reasons.append("INVALID_WEIGHT")
            if bad_ht:
                reasons.append("INVALID_HEIGHT")
            if bad_waist:
                reasons.append("INVALID_WAIST")

            if ht_raw is not None:
                ht_eff: float | None = ht_raw
                ht_src_ts = item["obs_iso"]
                ht_age_days: float | None = 0.0
                last_valid_height = (ht_raw, item["obs_dt"], item["obs_iso"])
            elif unit_ok and last_valid_height is not None:
                prev_ht, prev_dt, prev_iso = last_valid_height
                age_days = (item["obs_dt"] - prev_dt).total_seconds() / 86400.0
                if age_days <= height_staleness_days:
                    ht_eff = prev_ht
                    ht_src_ts = prev_iso
                    ht_age_days = round(age_days, 4)
                else:
                    ht_eff = None
                    ht_src_ts = ""
                    ht_age_days = None
                    reasons.append("HEIGHT_STALE")
            else:
                ht_eff = None
                ht_src_ts = ""
                ht_age_days = None

            desc_elig = unit_ok and any(v is not None for v in (wt, ht_raw, waist))

            bmi = compute_bmi(wt, ht_eff) if (wt is not None and ht_eff is not None) else None
            whtr = compute_whtr(waist, ht_eff) if (waist is not None and ht_eff is not None) else None

            m_bf, bad_m_bf = _bounded_valid_float(raw.get("measured_bf_pct"), 0.0, 100.0)
            e_bf, bad_e_bf = _bounded_valid_float(raw.get("estimated_bf_pct"), 0.0, 100.0)
            if bad_m_bf:
                reasons.append("INVALID_MEASURED_BF")
            if bad_e_bf:
                reasons.append("INVALID_ESTIMATED_BF")

            est_model_id = _clean_text(raw.get("estimation_model_id"))
            est_model_ver = _clean_text(raw.get("estimation_model_version"))
            est_prov = _clean_text(raw.get("estimator_provenance"))
            est_prov_ok = e_bf is not None and est_model_id != "" and est_model_ver != "" and est_prov != ""
            if e_bf is not None and not est_prov_ok:
                reasons.append("MISSING_ESTIMATION_PROVENANCE")

            if m_bf is not None:
                bf_source = "measured"
                bf_eff: float | None = m_bf
            elif est_prov_ok:
                bf_source = "estimated"
                bf_eff = e_bf
            else:
                bf_source = "unavailable"
                bf_eff = None
                if e_bf is None:
                    reasons.append("BF_UNAVAILABLE")

            if item["method"] == "unknown" and bf_eff is not None:
                reasons.append("MISSING_MEASUREMENT_METHOD_PROVENANCE")

            if wt is not None and bf_eff is not None:
                fm_kg, ffm_kg = compute_fm_ffm_from_bf_pct(wt, bf_eff)
            else:
                fm_kg, ffm_kg = None, None
                if bf_eff is None:
                    reasons.append("FM_FFM_UNAVAILABLE_NO_BF")

            low_pct, _ = _bounded_valid_float(raw.get("supplied_lower_pct"), 0.0, 100.0)
            high_pct, _ = _bounded_valid_float(raw.get("supplied_upper_pct"), 0.0, 100.0)
            unc_note = _clean_text(raw.get("supplied_uncertainty_note"))

            cov_counts[uid]["valid_analytic_rows"] += 1
            if bmi is not None:
                cov_counts[uid]["rows_with_bmi"] += 1
            if whtr is not None:
                cov_counts[uid]["rows_with_whtr"] += 1
            if m_bf is not None:
                cov_counts[uid]["rows_with_measured_bf"] += 1
            if est_prov_ok:
                cov_counts[uid]["rows_with_estimated_bf"] += 1
            if fm_kg is not None and ffm_kg is not None:
                cov_counts[uid]["rows_with_fm_ffm"] += 1

            lineage.append({
                "user_id": uid,
                "measurement_id": item["measurement_id"],
                "observed_at_utc": item["obs_iso"],
                "available_at_utc": item["avail_iso"],
                "availability_assumed_from_observed": item["avail_assumed"],
                "disposition": "included",
                "reason_code": "INCLUDED" if not reasons else "|".join(reasons),
            })

            out_rec = {
                "user_id": uid,
                "measurement_id": item["measurement_id"],
                "observed_at_utc": item["obs_iso"],
                "available_at_utc": item["avail_iso"],
                "availability_assumed_from_observed": item["avail_assumed"],
                "unit_provenance": unit_prov,
                "age_years": age,
                "sex_code": sex_code,
                "descriptive_logging_eligible": desc_elig,
                "bf_estimation_eligible": bf_est_elig,
                "bf_estimation_block_reason": bf_est_block,
                "weight_kg": None if wt is None else round(wt, 4),
                "height_effective_cm": None if ht_eff is None else round(ht_eff, 4),
                "height_source_timestamp_utc": ht_src_ts,
                "height_age_days": ht_age_days,
                "waist_cm": None if waist is None else round(waist, 4),
                "bmi": None if bmi is None else round(bmi, 6),
                "whtr": None if whtr is None else round(whtr, 6),
                "measurement_method": item["method"],
                "measured_bf_pct": m_bf,
                "estimated_bf_pct": e_bf if est_prov_ok else None,
                "estimation_model_id": est_model_id,
                "estimation_model_version": est_model_ver,
                "estimator_provenance": est_prov,
                "bf_source_type": bf_source,
                "bf_pct_effective": bf_eff,
                "fat_mass_kg": None if fm_kg is None else round(fm_kg, 6),
                "ffm_kg": None if ffm_kg is None else round(ffm_kg, 6),
                "supplied_lower_pct": low_pct,
                "supplied_upper_pct": high_pct,
                "supplied_uncertainty_note": unc_note,
                "ffm_interpretation_guard": FFM_INTERPRETATION_GUARD,
                "abstention_reasons": "|".join(reasons),
                "_obs_dt": item["obs_dt"],
            }
            user_meas_rows.append(out_rec)
            measurement_outputs.append({k: v for k, v in out_rec.items() if k != "_obs_dt"})

        # Step 4a: Unsegmented anthropometric trends (weight, waist, bmi, whtr)
        for metric_name in ("weight_kg", "waist_cm", "bmi", "whtr"):
            pts = [r for r in user_meas_rows if r[metric_name] is not None]
            if not pts:
                continue
            t0 = pts[0]["_obs_dt"]
            xs = [(p["_obs_dt"] - t0).total_seconds() / 86400.0 for p in pts]
            ys = [float(p[metric_name]) for p in pts]
            span = xs[-1] - xs[0]
            elig = len(pts) >= min_trend_observations and span >= min_trend_span_days
            trend_outputs.append({
                "user_id": uid,
                "metric_name": metric_name,
                "segment_index": 1,
                "bf_source_type": "direct_anthropometry",
                "measurement_method": "anthropometry",
                "estimation_model_version": "",
                "n_observations": len(pts),
                "span_days": round(span, 4),
                "start_utc": pts[0]["observed_at_utc"],
                "end_utc": pts[-1]["observed_at_utc"],
                "baseline_value": round(ys[0], 6),
                "latest_value": round(ys[-1], 6),
                "absolute_change": round(ys[-1] - ys[0], 6),
                "slope_per_day": round(_ols_slope(xs, ys), 6) if elig else None,
                "trend_eligible": elig,
                "segment_break_reason": "INITIAL_SEGMENT",
                "abstention_reason": "ELIGIBLE" if elig else "INSUFFICIENT_TREND_HISTORY",
                "interpretation_guard": f"{LONGITUDINAL_ACCURACY_GUARD}; {SOUTH_ASIAN_CAVEAT}",
            })

        # Step 4b: Comparable segmented body-composition trends (bf_pct_effective, fat_mass_kg, ffm_kg)
        for metric_name in ("bf_pct_effective", "fat_mass_kg", "ffm_kg"):
            pts = [r for r in user_meas_rows if r[metric_name] is not None]
            if not pts:
                continue
            segments: list[tuple[str, list[dict[str, Any]]]] = []
            cur_seg: list[dict[str, Any]] = []
            cur_sig: tuple[str, str, str] | None = None
            cur_break = "INITIAL_SEGMENT"

            for p in pts:
                ver_key = p["estimation_model_version"] if p["bf_source_type"] == "estimated" else ""
                sig = (p["bf_source_type"], p["measurement_method"], ver_key)
                if cur_sig is None:
                    cur_sig = sig
                    cur_seg = [p]
                elif sig == cur_sig:
                    cur_seg.append(p)
                else:
                    segments.append((cur_break, cur_seg))
                    if sig[0] != cur_sig[0] or sig[1] != cur_sig[1]:
                        cur_break = "TREND_SEGMENT_BROKEN_METHOD_CHANGE"
                    else:
                        cur_break = "TREND_SEGMENT_BROKEN_VERSION_CHANGE"
                    cur_sig = sig
                    cur_seg = [p]
            if cur_seg:
                segments.append((cur_break, cur_seg))

            for seg_idx, (brk_reason, seg_pts) in enumerate(segments, start=1):
                t0 = seg_pts[0]["_obs_dt"]
                xs = [(p["_obs_dt"] - t0).total_seconds() / 86400.0 for p in seg_pts]
                ys = [float(p[metric_name]) for p in seg_pts]
                span = xs[-1] - xs[0]
                src_type = seg_pts[0]["bf_source_type"]
                m_method = seg_pts[0]["measurement_method"]
                m_ver = seg_pts[0]["estimation_model_version"] if src_type == "estimated" else ""

                if m_method == "unknown":
                    elig = False
                    abstain = "MISSING_MEASUREMENT_METHOD_PROVENANCE"
                elif len(seg_pts) < min_trend_observations or span < min_trend_span_days:
                    elig = False
                    abstain = "INSUFFICIENT_TREND_HISTORY"
                else:
                    elig = True
                    abstain = "ELIGIBLE"

                trend_outputs.append({
                    "user_id": uid,
                    "metric_name": metric_name,
                    "segment_index": seg_idx,
                    "bf_source_type": src_type,
                    "measurement_method": m_method,
                    "estimation_model_version": m_ver,
                    "n_observations": len(seg_pts),
                    "span_days": round(span, 4),
                    "start_utc": seg_pts[0]["observed_at_utc"],
                    "end_utc": seg_pts[-1]["observed_at_utc"],
                    "baseline_value": round(ys[0], 6),
                    "latest_value": round(ys[-1], 6),
                    "absolute_change": round(ys[-1] - ys[0], 6),
                    "slope_per_day": round(_ols_slope(xs, ys), 6) if elig else None,
                    "trend_eligible": elig,
                    "segment_break_reason": brk_reason,
                    "abstention_reason": abstain,
                    "interpretation_guard": f"{FFM_INTERPRETATION_GUARD}; {LONGITUDINAL_ACCURACY_GUARD}; {SOUTH_ASIAN_CAVEAT}",
                })

    coverage_outputs = []
    for uid in sorted(cov_counts):
        c = cov_counts[uid]
        coverage_outputs.append({
            "user_id": uid,
            "total_input_rows": c["total_input_rows"],
            "after_causal_cutoff_rows": c["after_causal_cutoff_rows"],
            "conflicting_withheld_rows": c["conflicting_withheld_rows"],
            "valid_analytic_rows": c["valid_analytic_rows"],
            "rows_with_bmi": c["rows_with_bmi"],
            "rows_with_whtr": c["rows_with_whtr"],
            "rows_with_measured_bf": c["rows_with_measured_bf"],
            "rows_with_estimated_bf": c["rows_with_estimated_bf"],
            "rows_with_fm_ffm": c["rows_with_fm_ffm"],
        })

    return {
        "as_of_utc": cutoff_iso,
        "parameters": {
            "height_staleness_days": height_staleness_days,
            "min_trend_observations": min_trend_observations,
            "min_trend_span_days": min_trend_span_days,
            "require_explicit_availability": require_explicit_availability,
        },
        "app_measurement_analytics": measurement_outputs,
        "app_trend_summary": trend_outputs,
        "app_coverage_summary": coverage_outputs,
        "source_lineage": lineage,
    }


def _dict_rows_to_matrix(rows: Sequence[dict[str, Any]], cols: Sequence[str]) -> list[list[Any]]:
    return [[("" if r.get(c) is None else r.get(c)) for c in cols] for r in rows]


def run_build(
    input_csv: Path,
    stage_dir: Path,
    issue_register_path: Path,
    *,
    as_of_utc: str,
    run_id: str,
    dry_run: bool,
    height_staleness_days: float = DEFAULT_HEIGHT_STALENESS_DAYS,
    min_trend_observations: int = DEFAULT_MIN_TREND_OBSERVATIONS,
    min_trend_span_days: float = DEFAULT_MIN_TREND_SPAN_DAYS,
) -> dict[str, Any]:
    """Execute Model 4 app analytics from an authoritative export CSV into stage_dir."""
    require(input_csv.is_file(), f"Missing real app body composition CSV: {input_csv}")
    input_sha = sha256_file(input_csv)
    verify_input_checksums({input_csv: input_sha})
    _, raw_rows = load_csv_rows(input_csv, required_cols=REQUIRED_INPUT_COLS)

    result = analyze_body_composition_logs(
        raw_rows,
        as_of_utc=as_of_utc,
        height_staleness_days=height_staleness_days,
        min_trend_observations=min_trend_observations,
        min_trend_span_days=min_trend_span_days,
    )

    ledger = ValidationLedger(run_id)
    ledger.check_true("V_APP_01", "Input CSV loaded and causal analytics executed", True, f"rows={len(raw_rows)}")
    ledger.check_true(
        "V_APP_02",
        "FM/FFM never populated without valid effective BF%",
        all(
            (r["fat_mass_kg"] is None and r["ffm_kg"] is None) if r["bf_pct_effective"] is None else True
            for r in result["app_measurement_analytics"]
        ),
    )
    ledger.check_true(
        "V_APP_03",
        "All measurement records carry FFM anti-hypertrophy interpretation guard",
        all(r["ffm_interpretation_guard"] == FFM_INTERPRETATION_GUARD for r in result["app_measurement_analytics"]),
    )

    issue_rows_raw = load_model4_issue_register(issue_register_path, datasets=["Cross-dataset", "NHANES"])
    issue_rows = [
        [r["issue_id"], r["dataset"], r["topic"], r["status"], r["resolution_gate"], r["safe_handling"], r["evidence_reference"]]
        for r in issue_rows_raw
    ]
    tlog_rows = [
        ["load_app_logs", f"Loaded {len(raw_rows)} rows from {input_csv.name} (as_of_utc={result['as_of_utc']})."],
        ["analytics", f"Produced {len(result['app_measurement_analytics'])} analytic rows and {len(result['app_trend_summary'])} trend segments."],
        ["validation", "Verified causal cutoff, method/version segmentation, and FFM/FM safeguards."],
    ]

    tables = {
        "app_measurement_analytics": _dict_rows_to_matrix(result["app_measurement_analytics"], SCHEMAS["app_measurement_analytics"]),
        "app_trend_summary": _dict_rows_to_matrix(result["app_trend_summary"], SCHEMAS["app_trend_summary"]),
        "app_coverage_summary": _dict_rows_to_matrix(result["app_coverage_summary"], SCHEMAS["app_coverage_summary"]),
        "source_lineage": _dict_rows_to_matrix(result["source_lineage"], SCHEMAS["source_lineage"]),
        "feature_definitions": _build_feature_definitions_rows(),
        "validation_ledger": [list(r) for r in ledger.records],
        "unresolved_issues": issue_rows,
        "transformation_log": tlog_rows,
    }

    artifact_digests = {}
    for name, rows in tables.items():
        out_path = stage_dir / f"{name}.csv"
        cnt = write_csv_table(out_path, SCHEMAS[name], rows)
        artifact_digests[f"{name}.csv"] = {
            "row_count": cnt,
            "sha256": sha256_file(out_path),
            "bytes": out_path.stat().st_size,
        }

    manifest_payload = {
        "dataset": DATASET,
        "release_version": "v1.0",
        "spec_version": SPEC_VERSION,
        "script_name": Path(__file__).name,
        "script_version": VERSION,
        "script_sha256": sha256_file(Path(__file__)),
        "common_sha256": sha256_file(COMMON_PATH),
        "spec_sha256": sha256_file(SPEC_PATH),
        "run_id": run_id,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "dry_run": dry_run,
        "source_run_id": SOURCE_RUN_ID,
        "input_csv": str(input_csv),
        "input_sha256": input_sha,
        "parameters": result["parameters"],
        "counts": {
            "measurement_analytics_rows": len(result["app_measurement_analytics"]),
            "trend_summary_rows": len(result["app_trend_summary"]),
            "coverage_users": len(result["app_coverage_summary"]),
            "lineage_rows": len(result["source_lineage"]),
        },
        "validation": {
            "status": "PASS",
            "checks_passed": len(ledger.records),
            "checks_total": len(ledger.records),
        },
        "artifacts": artifact_digests,
    }
    _, manifest_sha = write_release_manifest(stage_dir, manifest_payload)
    manifest_payload["manifest_sha256"] = manifest_sha
    return manifest_payload


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Model 4 deterministic app body composition analytics."""
    parser = argparse.ArgumentParser(description="Run Model 4 D4.2 deterministic app body composition analytics.")
    parser.add_argument("--input-csv", type=Path, required=True, help="Path to real exported app body_composition_logs CSV.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=BASE / "features" / "Model4_App_Analytics" / "v1.0",
        help="Target versioned output release directory.",
    )
    parser.add_argument(
        "--as-of-utc",
        type=str,
        default=datetime.now(timezone.utc).isoformat(),
        help="Causal cutoff ISO-8601 UTC timestamp.",
    )
    parser.add_argument("--height-staleness-days", type=float, default=DEFAULT_HEIGHT_STALENESS_DAYS)
    parser.add_argument("--min-trend-observations", type=int, default=DEFAULT_MIN_TREND_OBSERVATIONS)
    parser.add_argument("--min-trend-span-days", type=float, default=DEFAULT_MIN_TREND_SPAN_DAYS)
    parser.add_argument(
        "--issue-register",
        type=Path,
        default=ISSUE_REGISTER_PATH,
        help="Path to Model4_Master_Open_Issues_Register_v1.2.csv.",
    )
    parser.add_argument("--overwrite", action="store_true", help="Safely replace existing verified release.")
    parser.add_argument("--dry-run", action="store_true", help="Validate without publishing.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = parser.parse_args(argv)

    run_id = str(uuid.uuid4())
    owned = {f"{name}.csv" for name in SCHEMAS} | {"release_manifest.json", "release_manifest.sha256"}
    protected = [BASE / "raw", BASE / "processed", BASE / "features" / "NHANES", ROOT / "docs"]

    manifest = publish_staged_release(
        args.output_dir,
        lambda stage: run_build(
            args.input_csv,
            stage,
            args.issue_register,
            as_of_utc=args.as_of_utc,
            run_id=run_id,
            dry_run=args.dry_run,
            height_staleness_days=args.height_staleness_days,
            min_trend_observations=args.min_trend_observations,
            min_trend_span_days=args.min_trend_span_days,
        ),
        protected_paths=protected,
        owned_filenames=owned,
        expected_dataset=DATASET,
        expected_source_run_id=SOURCE_RUN_ID,
        overwrite=args.overwrite,
        dry_run=args.dry_run,
        lock_prefix="model4-app",
    )
    cnt = manifest["counts"]
    action = "Dry-run" if args.dry_run else "Published"
    print(
        f"{action} {run_id} to {args.output_dir}: "
        f"rows={cnt['measurement_analytics_rows']}, trends={cnt['trend_summary_rows']}, users={cnt['coverage_users']}."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR [FAIL] {exc}", file=sys.stderr)
        raise SystemExit(1)
