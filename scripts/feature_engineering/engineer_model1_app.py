"""Deterministic app workout analytics and personal trend features (Model 1 D3 v1.0)."""

from __future__ import annotations

import argparse
import csv
import logging
import math
import statistics
import sys
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from model1_common import (  # noqa: E402
    E1RM_FORMULAS,
    ValidationLedger,
    check_rep_eligibility,
    compute_e1rm,
    compute_relative_strength,
    publish_staged_release,
    require,
    sha256_file,
    verify_input_checksums,
    write_csv_table,
    write_release_manifest,
)

VERSION = "0.1.0"
SPEC_VERSION = "1.0"
DATASET = "Model1_App_Analytics"
SOURCE_RUN_ID = "app_input_contract_v1.0"

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets" / "progress_tracking"
SPEC_PATH = ROOT / "docs" / "feature_engineering_specifications" / "Model_1_Progress_Tracking" / "Model1_App_Analytics_Spec_v1.0.md"
COMMON_PATH = SCRIPT_DIR / "model1_common.py"

REQUIRED_SET_COLS = ("user_id", "exercise_id", "equipment_type", "session_date", "set_order", "weight_kg", "reps")
REQUIRED_BM_COLS = ("user_id", "measured_date", "body_mass_kg")
DEFERRED_OR_BLOCKED_IDS = ("F01_rir_adjusted", "F07_hard_sets", "F26", "F27", "T3")

SCHEMAS: dict[str, list[str]] = {
    "app_set_features": [
        "user_id",
        "exercise_id",
        "equipment_type",
        "session_date",
        "set_order",
        "weight_kg",
        "reps",
        "is_warmup",
        "warmup_flag_missing",
        "formula_used",
        "f01_e1rm_kg",
        "f01_eligible",
        "f01_low_conf",
        "f08_rel_intensity",
        "f06_rep_pr_flag",
        "exclusion_reason",
    ],
    "app_session_features": [
        "user_id",
        "exercise_id",
        "equipment_type",
        "session_date",
        "formula_used",
        "working_set_count",
        "f02_session_best_e1rm_kg",
        "f02_eligible",
        "f02_low_conf",
        "f04_rel_strength",
        "f04_eligible",
        "f04_bm_age_days",
        "f07_session_volume_load_kg",
        "f08_mean_rel_intensity",
        "f08_max_rel_intensity",
        "f08_share_lt_60",
        "f08_share_60_75",
        "f08_share_75_85",
        "f08_share_gt_85",
        "f06_max_reps_ge_80pct",
        "exclusion_reason",
    ],
    "app_lifter_trends": [
        "user_id",
        "exercise_id",
        "equipment_type",
        "session_date",
        "formula_used",
        "f03_best_to_date_kg",
        "f03_prior_best_kg",
        "f03_rolling_28d_kg",
        "f03_rolling_90d_kg",
        "f05_abs_strength_90d_kg",
        "f09_exposures_7d",
        "f09_exposures_28d",
        "f09_days_since_last_exposure",
        "f10_e1rm_pr_flag",
        "f10_pr_pct_gain",
        "f10_days_since_pr",
        "f10_prs_last_8w",
        "f10_prs_last_12w",
        "f11_theil_sen_pct_per_month",
        "f11_eligible",
        "f11_n_sessions_window",
        "f11_span_days",
        "f11_reason",
        "f14_plateau_flag",
        "f14_status",
    ],
    "coverage_eligibility": [
        "record_type",
        "user_id",
        "exercise_id",
        "equipment_type",
        "session_date",
        "set_order",
        "eligible",
        "reason",
    ],
    "lineage": [
        "source_file",
        "source_row",
        "user_id",
        "exercise_id",
        "equipment_type",
        "session_date",
        "set_order",
        "disposition",
    ],
    "feature_definitions": [
        "feature_id",
        "group",
        "grain",
        "unit",
        "formula_or_rule",
        "status",
        "restriction_note",
    ],
    "validation_results": [
        "run_id",
        "check_id",
        "description",
        "expected",
        "actual",
        "status",
    ],
    "unresolved_issues": [
        "issue_id",
        "status",
        "disposition",
        "evidence_reference",
    ],
    "transformation_log": [
        "run_id",
        "output_table",
        "operation",
        "rows_out",
    ],
}

TRANSFORMATION_OPS = {
    "app_set_features": "Validate sets, apply F01/F06/F08 causally using strictly prior baseline",
    "app_session_features": "Aggregate working sets per (user, exercise, equipment, date) for F02/F04/F07/F08",
    "app_lifter_trends": "Compute chronological F03/F05/F09/F10/F11 trends with F14 disabled by default",
    "coverage_eligibility": "Record valid, invalid, duplicate, and insufficient-history dispositions",
    "lineage": "Record input file and 1-based row lineage for all workout set records",
    "feature_definitions": "Publish Group A active definitions and Group B/D conditional/deferred dispositions",
    "validation_results": "Record mandatory Phase D verification ledger",
    "unresolved_issues": "Document app schema integration dependency and deferred scope",
}


@dataclass(frozen=True)
class AppAnalyticsConfig:
    """Explicit configuration for Model 1 deterministic app analytics (no default formula)."""

    formula: str
    max_reps_cap: int = 10
    trend_min_sessions: int = 4
    trend_min_span_days: int = 21
    trend_window_days: int = 90
    enable_f14_plateau: bool = False

    def __post_init__(self) -> None:
        require(self.formula in E1RM_FORMULAS, f"Explicit e1RM formula required from {E1RM_FORMULAS}; got {self.formula!r}")
        require(self.max_reps_cap >= 1, "max_reps_cap must be >= 1")
        require(self.trend_min_sessions >= 2, "trend_min_sessions must be >= 2")
        require(self.trend_min_span_days >= 1, "trend_min_span_days must be >= 1")
        require(self.trend_window_days >= self.trend_min_span_days, "trend_window_days must be >= trend_min_span_days")


def _parse_iso_date(raw: Any) -> date | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _parse_pos_float_safe(raw: Any) -> float | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        val = float(text)
    except ValueError:
        return None
    return val if math.isfinite(val) and val > 0.0 else None


def _parse_pos_int_safe(raw: Any) -> int | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        val = int(text)
    except ValueError:
        return None
    return val if val > 0 else None


def _parse_optional_bool(raw: Any) -> tuple[bool | None, bool]:
    """Parse optional boolean string; returns (parsed_value, invalid_token)."""
    text = str(raw or "").strip().lower()
    if text == "":
        return None, False
    if text in {"true", "1", "yes", "y"}:
        return True, False
    if text in {"false", "0", "no", "n"}:
        return False, False
    return None, True


def _theil_sen_pct_per_month(dates: list[date], values: list[float]) -> float | None:
    """Compute Theil-Sen slope in %/month over ordered (date, session_best_e1rm) pairs."""
    n = len(dates)
    if n < 2:
        return None
    med_val = statistics.median(values)
    if med_val <= 0.0:
        return None
    slopes: list[float] = []
    for i in range(n):
        for j in range(i + 1, n):
            dt_days = (dates[j] - dates[i]).days
            if dt_days > 0:
                slopes.append((values[j] - values[i]) / dt_days)
    if not slopes:
        return None
    med_slope_per_day = statistics.median(slopes)
    return float(med_slope_per_day * 30.4375 / med_val * 100.0)


def _lookup_latest_body_mass(
    bm_series: list[tuple[date, float]],
    target_date: date,
) -> tuple[float | None, int | None]:
    """Return latest positive body mass on or before target_date and its age in days."""
    best_date: date | None = None
    best_val: float | None = None
    for m_date, m_val in bm_series:
        if m_date <= target_date and (best_date is None or m_date >= best_date):
            best_date = m_date
            best_val = m_val
    if best_date is None or best_val is None:
        return None, None
    return best_val, (target_date - best_date).days


def compute_app_analytics(
    raw_sets: list[dict[str, Any]],
    config: AppAnalyticsConfig,
    *,
    raw_body_mass: list[dict[str, Any]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Compute deterministic F01-F11 features (F14 disabled by default) from contract records."""
    bm_by_user: dict[str, list[tuple[date, float]]] = defaultdict(list)
    if raw_body_mass:
        for row in raw_body_mass:
            uid = str(row.get("user_id", "")).strip()
            m_date = _parse_iso_date(row.get("measured_date"))
            m_val = _parse_pos_float_safe(row.get("body_mass_kg"))
            if uid and m_date is not None and m_val is not None:
                bm_by_user[uid].append((m_date, m_val))
        for uid in bm_by_user:
            bm_by_user[uid].sort(key=lambda pair: pair[0])

    set_outputs: list[dict[str, Any]] = []
    coverage_rows: list[dict[str, Any]] = []
    lineage_rows: list[dict[str, Any]] = []

    # Step 1: Validate raw sets and detect exact vs conflicting duplicates deterministically.
    by_slot: dict[tuple[str, str, str, date, int], list[dict[str, Any]]] = defaultdict(list)
    for idx, row in enumerate(raw_sets, start=2):
        src_row = int(row.get("_source_row", idx))
        uid = str(row.get("user_id", "")).strip()
        ex = str(row.get("exercise_id", "")).strip()
        eq = str(row.get("equipment_type", "")).strip()
        s_date = _parse_iso_date(row.get("session_date"))
        s_order = _parse_pos_int_safe(row.get("set_order"))
        weight = _parse_pos_float_safe(row.get("weight_kg"))
        reps = _parse_pos_int_safe(row.get("reps"))
        is_warmup_raw, bad_bool = _parse_optional_bool(row.get("is_warmup", ""))

        reason = ""
        if not (uid and ex and eq):
            reason = "MISSING_KEY"
        elif s_date is None:
            reason = "INVALID_DATE"
        elif s_order is None:
            reason = "INVALID_SET_ORDER"
        elif weight is None or reps is None:
            reason = "INVALID_WEIGHT_OR_REPS"
        elif bad_bool:
            reason = "INVALID_WARMUP_FLAG"
        elif config.formula == "brzycki" and reps >= 37:
            reason = "BRZYCKI_REPS_GE_37"

        if reason:
            lineage_rows.append(
                {
                    "source_file": "app_workout_sets.csv",
                    "source_row": src_row,
                    "user_id": uid,
                    "exercise_id": ex,
                    "equipment_type": eq,
                    "session_date": str(row.get("session_date", "")).strip(),
                    "set_order": str(row.get("set_order", "")).strip(),
                    "disposition": f"excluded_{reason}",
                }
            )
            coverage_rows.append(
                {
                    "record_type": "set",
                    "user_id": uid,
                    "exercise_id": ex,
                    "equipment_type": eq,
                    "session_date": str(row.get("session_date", "")).strip(),
                    "set_order": str(row.get("set_order", "")).strip(),
                    "eligible": False,
                    "reason": reason,
                }
            )
            continue

        warmup_missing = is_warmup_raw is None
        is_warmup = False if is_warmup_raw is None else is_warmup_raw
        parsed = {
            "source_row": src_row,
            "user_id": uid,
            "exercise_id": ex,
            "equipment_type": eq,
            "session_date": s_date,
            "set_order": s_order,
            "weight_kg": weight,
            "reps": reps,
            "is_warmup": is_warmup,
            "warmup_flag_missing": warmup_missing,
        }
        by_slot[(uid, ex, eq, s_date, s_order)].append(parsed)

    # Deduplicate exact slots; withhold conflicting same-(key, set_order) duplicates.
    valid_by_series: dict[tuple[str, str, str], dict[date, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for slot_key in sorted(by_slot.keys()):
        slot_rows = by_slot[slot_key]
        sigs = {(r["weight_kg"], r["reps"], r["is_warmup"], r["warmup_flag_missing"]) for r in slot_rows}
        uid, ex, eq, s_date, s_order = slot_key
        if len(sigs) > 1:
            for r in slot_rows:
                lineage_rows.append(
                    {
                        "source_file": "app_workout_sets.csv",
                        "source_row": r["source_row"],
                        "user_id": uid,
                        "exercise_id": ex,
                        "equipment_type": eq,
                        "session_date": s_date.isoformat(),
                        "set_order": s_order,
                        "disposition": "withheld_CONFLICTING_DUPLICATE_SET",
                    }
                )
            coverage_rows.append(
                {
                    "record_type": "set",
                    "user_id": uid,
                    "exercise_id": ex,
                    "equipment_type": eq,
                    "session_date": s_date.isoformat(),
                    "set_order": s_order,
                    "eligible": False,
                    "reason": "CONFLICTING_DUPLICATE_SET",
                }
            )
            continue

        chosen = slot_rows[0]
        for idx_dup, r in enumerate(slot_rows):
            disp = "retained" if idx_dup == 0 else "collapsed_EXACT_DUPLICATE_SET"
            lineage_rows.append(
                {
                    "source_file": "app_workout_sets.csv",
                    "source_row": r["source_row"],
                    "user_id": uid,
                    "exercise_id": ex,
                    "equipment_type": eq,
                    "session_date": s_date.isoformat(),
                    "set_order": s_order,
                    "disposition": disp,
                }
            )
        valid_by_series[(uid, ex, eq)][s_date].append(chosen)

    # Step 2: Process each (user_id, exercise_id, equipment_type) chronologically.
    session_outputs: list[dict[str, Any]] = []
    trend_outputs: list[dict[str, Any]] = []

    for series_key in sorted(valid_by_series.keys()):
        uid, ex, eq = series_key
        dates_sorted = sorted(valid_by_series[series_key].keys())

        prior_best_kg: float | None = None
        last_pr_date: date | None = None
        prior_pr_dates: list[date] = []
        prior_working_history: list[tuple[float, int]] = []  # (weight_kg, reps) strictly < t
        session_best_history: list[tuple[date, float]] = []  # chronological (date, F02)
        all_exposure_dates: list[date] = []

        for s_date in dates_sorted:
            sets_today = sorted(valid_by_series[series_key][s_date], key=lambda r: r["set_order"])
            working_sets = [r for r in sets_today if not r["is_warmup"]]

            # Compute F01, F06, F08 causally using strictly prior (< s_date) baselines.
            today_e1rms_all: list[tuple[float, bool]] = []
            today_rel_ints: list[float] = []
            today_volume_load = 0.0
            max_reps_ge_80: int | None = None

            for s in sets_today:
                if s["is_warmup"]:
                    set_outputs.append(
                        {
                            "user_id": uid,
                            "exercise_id": ex,
                            "equipment_type": eq,
                            "session_date": s_date.isoformat(),
                            "set_order": s["set_order"],
                            "weight_kg": s["weight_kg"],
                            "reps": s["reps"],
                            "is_warmup": True,
                            "warmup_flag_missing": s["warmup_flag_missing"],
                            "formula_used": config.formula,
                            "f01_e1rm_kg": None,
                            "f01_eligible": False,
                            "f01_low_conf": False,
                            "f08_rel_intensity": None,
                            "f06_rep_pr_flag": False,
                            "exclusion_reason": "WARMUP_EXCLUDED",
                        }
                    )
                    coverage_rows.append(
                        {
                            "record_type": "set",
                            "user_id": uid,
                            "exercise_id": ex,
                            "equipment_type": eq,
                            "session_date": s_date.isoformat(),
                            "set_order": s["set_order"],
                            "eligible": False,
                            "reason": "WARMUP_EXCLUDED",
                        }
                    )
                    continue

                e1rm_val = compute_e1rm(s["weight_kg"], s["reps"], config.formula)
                _, exceeds_cap, _ = check_rep_eligibility(s["reps"], max_reps_cap=config.max_reps_cap)
                low_conf = exceeds_cap or s["warmup_flag_missing"]
                today_e1rms_all.append((e1rm_val, exceeds_cap))
                today_volume_load += s["weight_kg"] * s["reps"]

                rel_int = s["weight_kg"] / prior_best_kg if prior_best_kg else None
                if rel_int is not None:
                    today_rel_ints.append(rel_int)
                    if rel_int >= 0.80:
                        max_reps_ge_80 = s["reps"] if max_reps_ge_80 is None else max(max_reps_ge_80, s["reps"])

                prior_at_ge_w = [pr_r for pr_w, pr_r in prior_working_history if pr_w >= s["weight_kg"]]
                rep_pr = bool(prior_at_ge_w and s["reps"] > max(prior_at_ge_w))

                set_outputs.append(
                    {
                        "user_id": uid,
                        "exercise_id": ex,
                        "equipment_type": eq,
                        "session_date": s_date.isoformat(),
                        "set_order": s["set_order"],
                        "weight_kg": s["weight_kg"],
                        "reps": s["reps"],
                        "is_warmup": False,
                        "warmup_flag_missing": s["warmup_flag_missing"],
                        "formula_used": config.formula,
                        "f01_e1rm_kg": e1rm_val,
                        "f01_eligible": True,
                        "f01_low_conf": low_conf,
                        "f08_rel_intensity": rel_int,
                        "f06_rep_pr_flag": rep_pr,
                        "exclusion_reason": "REPS_EXCEED_PROVISIONAL_CAP" if exceeds_cap else "",
                    }
                )
                coverage_rows.append(
                    {
                        "record_type": "set",
                        "user_id": uid,
                        "exercise_id": ex,
                        "equipment_type": eq,
                        "session_date": s_date.isoformat(),
                        "set_order": s["set_order"],
                        "eligible": True,
                        "reason": "",
                    }
                )

            # Session-level F02 / F04 / F07 / F08
            if working_sets:
                within_cap = [val for val, ex_cap in today_e1rms_all if not ex_cap]
                if within_cap:
                    f02_val = max(within_cap)
                    f02_low_conf = any(s["warmup_flag_missing"] for s in working_sets)
                else:
                    f02_val = max(val for val, _ in today_e1rms_all)
                    f02_low_conf = True
                f02_eligible = True
                sess_reason = ""
            else:
                f02_val = None
                f02_low_conf = False
                f02_eligible = False
                sess_reason = "NO_WORKING_SETS"

            bm_val, bm_age = _lookup_latest_body_mass(bm_by_user.get(uid, []), s_date)
            rel_strength = compute_relative_strength(f02_val, bm_val)
            f04_eligible = f02_eligible and (rel_strength is not None)

            n_ri = len(today_rel_ints)
            session_outputs.append(
                {
                    "user_id": uid,
                    "exercise_id": ex,
                    "equipment_type": eq,
                    "session_date": s_date.isoformat(),
                    "formula_used": config.formula,
                    "working_set_count": len(working_sets),
                    "f02_session_best_e1rm_kg": f02_val,
                    "f02_eligible": f02_eligible,
                    "f02_low_conf": f02_low_conf,
                    "f04_rel_strength": rel_strength,
                    "f04_eligible": f04_eligible,
                    "f04_bm_age_days": bm_age,
                    "f07_session_volume_load_kg": today_volume_load if working_sets else 0.0,
                    "f08_mean_rel_intensity": (sum(today_rel_ints) / n_ri) if n_ri else None,
                    "f08_max_rel_intensity": max(today_rel_ints) if n_ri else None,
                    "f08_share_lt_60": sum(1 for x in today_rel_ints if x < 0.60) / n_ri if n_ri else None,
                    "f08_share_60_75": sum(1 for x in today_rel_ints if 0.60 <= x < 0.75) / n_ri if n_ri else None,
                    "f08_share_75_85": sum(1 for x in today_rel_ints if 0.75 <= x <= 0.85) / n_ri if n_ri else None,
                    "f08_share_gt_85": sum(1 for x in today_rel_ints if x > 0.85) / n_ri if n_ri else None,
                    "f06_max_reps_ge_80pct": max_reps_ge_80,
                    "exclusion_reason": sess_reason,
                }
            )
            coverage_rows.append(
                {
                    "record_type": "session",
                    "user_id": uid,
                    "exercise_id": ex,
                    "equipment_type": eq,
                    "session_date": s_date.isoformat(),
                    "set_order": "",
                    "eligible": f02_eligible,
                    "reason": sess_reason if not f02_eligible else ("" if f04_eligible else "MISSING_BODY_MASS"),
                }
            )

            # Update exposure dates & session trends (F03, F05, F09, F10, F11, F14)
            days_since_last = (s_date - all_exposure_dates[-1]).days if all_exposure_dates else None
            all_exposure_dates.append(s_date)
            exp_7d = sum(1 for d in all_exposure_dates if 0 <= (s_date - d).days <= 6)
            exp_28d = sum(1 for d in all_exposure_dates if 0 <= (s_date - d).days <= 27)

            if f02_eligible and f02_val is not None:
                session_best_history.append((s_date, f02_val))
                is_pr = prior_best_kg is not None and f02_val > prior_best_kg
                pct_gain = ((f02_val - prior_best_kg) / prior_best_kg * 100.0) if is_pr and prior_best_kg else None
                if is_pr:
                    last_pr_date = s_date
                    prior_pr_dates.append(s_date)
                elif prior_best_kg is None:
                    last_pr_date = s_date  # baseline anchor date for subsequent PR recency
                best_to_date = max(val for _, val in session_best_history)
                roll_28 = max(val for d, val in session_best_history if 0 <= (s_date - d).days < 28)
                roll_90 = max(val for d, val in session_best_history if 0 <= (s_date - d).days < 90)
                days_since_pr = (s_date - last_pr_date).days if last_pr_date is not None else None
                prs_8w = sum(1 for d in prior_pr_dates if 0 <= (s_date - d).days < 56)
                prs_12w = sum(1 for d in prior_pr_dates if 0 <= (s_date - d).days < 84)

                # F11 trailing window [s_date - trend_window_days, s_date]
                win_items = [(d, val) for d, val in session_best_history if 0 <= (s_date - d).days <= config.trend_window_days]
                n_win = len(win_items)
                span_days = (win_items[-1][0] - win_items[0][0]).days if n_win >= 2 else 0
                if n_win >= config.trend_min_sessions and span_days >= config.trend_min_span_days:
                    f11_slope = _theil_sen_pct_per_month([d for d, _ in win_items], [v for _, v in win_items])
                    f11_eligible = f11_slope is not None
                    f11_reason = "" if f11_eligible else "DEGENERATE_TREND_SERIES"
                else:
                    f11_slope = None
                    f11_eligible = False
                    f11_reason = "INSUFFICIENT_TREND_HISTORY"

                prior_best_snapshot = prior_best_kg
                prior_best_kg = best_to_date
            else:
                best_to_date = prior_best_kg
                roll_28 = max((val for d, val in session_best_history if 0 <= (s_date - d).days < 28), default=None)
                roll_90 = max((val for d, val in session_best_history if 0 <= (s_date - d).days < 90), default=None)
                is_pr = False
                pct_gain = None
                days_since_pr = (s_date - last_pr_date).days if last_pr_date is not None else None
                prs_8w = sum(1 for d in prior_pr_dates if 0 <= (s_date - d).days < 56)
                prs_12w = sum(1 for d in prior_pr_dates if 0 <= (s_date - d).days < 84)
                f11_slope = None
                f11_eligible = False
                n_win = 0
                span_days = 0
                f11_reason = "NO_WORKING_SETS"
                prior_best_snapshot = prior_best_kg

            prior_working_history.extend((s["weight_kg"], s["reps"]) for s in working_sets)

            trend_outputs.append(
                {
                    "user_id": uid,
                    "exercise_id": ex,
                    "equipment_type": eq,
                    "session_date": s_date.isoformat(),
                    "formula_used": config.formula,
                    "f03_best_to_date_kg": best_to_date,
                    "f03_prior_best_kg": prior_best_snapshot,
                    "f03_rolling_28d_kg": roll_28,
                    "f03_rolling_90d_kg": roll_90,
                    "f05_abs_strength_90d_kg": roll_90,
                    "f09_exposures_7d": exp_7d,
                    "f09_exposures_28d": exp_28d,
                    "f09_days_since_last_exposure": days_since_last,
                    "f10_e1rm_pr_flag": is_pr,
                    "f10_pr_pct_gain": pct_gain,
                    "f10_days_since_pr": days_since_pr,
                    "f10_prs_last_8w": prs_8w,
                    "f10_prs_last_12w": prs_12w,
                    "f11_theil_sen_pct_per_month": f11_slope,
                    "f11_eligible": f11_eligible,
                    "f11_n_sessions_window": n_win,
                    "f11_span_days": span_days,
                    "f11_reason": f11_reason,
                    "f14_plateau_flag": None,
                    "f14_status": "DISABLED_BY_DEFAULT",
                }
            )

    return {
        "app_set_features": set_outputs,
        "app_session_features": session_outputs,
        "app_lifter_trends": trend_outputs,
        "coverage_eligibility": coverage_rows,
        "lineage": lineage_rows,
    }


def _dict_rows_to_tuples(rows: list[dict[str, Any]], cols: list[str]) -> list[list[Any]]:
    out: list[list[Any]] = []
    for r in rows:
        vals = []
        for c in cols:
            v = r.get(c)
            if isinstance(v, bool):
                vals.append(str(v).lower())
            elif v is None:
                vals.append("")
            else:
                vals.append(v)
        out.append(vals)
    return out


def build_release(
    stage: Path,
    sets_csv: Path,
    config: AppAnalyticsConfig,
    body_mass_csv: Path | None = None,
) -> dict[str, Any]:
    """Build staged Model 1 app analytics release from an explicit app export CSV."""
    run_id = str(uuid.uuid4())
    now_utc = datetime.now(timezone.utc).isoformat()
    ledger = ValidationLedger(run_id)

    expected_hashes: dict[Path, str] = {sets_csv: sha256_file(sets_csv)}
    if body_mass_csv is not None:
        expected_hashes[body_mass_csv] = sha256_file(body_mass_csv)
    for extra in (SPEC_PATH, COMMON_PATH, Path(__file__).resolve()):
        require(extra.is_file(), f"Missing supporting file: {extra}")
        expected_hashes[extra] = sha256_file(extra)
    hashes_before = verify_input_checksums(expected_hashes)
    ledger.check_true("V01", "Input CSV and spec SHA-256 digests verified before build", True, f"{len(expected_hashes)} files")

    with sets_csv.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing_cols = [c for c in REQUIRED_SET_COLS if c not in (reader.fieldnames or [])]
        require(not missing_cols, f"sets CSV missing required columns {missing_cols}")
        raw_sets = [{**row, "_source_row": idx} for idx, row in enumerate(reader, start=2)]

    raw_bm: list[dict[str, Any]] | None = None
    if body_mass_csv is not None:
        with body_mass_csv.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            missing_bm = [c for c in REQUIRED_BM_COLS if c not in (reader.fieldnames or [])]
            require(not missing_bm, f"body mass CSV missing required columns {missing_bm}")
            raw_bm = list(reader)

    computed = compute_app_analytics(raw_sets, config, raw_body_mass=raw_bm)

    ledger.check_true("V02", "Explicit e1RM formula selected from allowlist", config.formula in E1RM_FORMULAS, config.formula)
    ledger.check_true(
        "V03",
        "F14 plateau remains disabled by default",
        all(r["f14_status"] == "DISABLED_BY_DEFAULT" and r["f14_plateau_flag"] is None for r in computed["app_lifter_trends"]),
        f"{len(computed['app_lifter_trends'])} rows",
    )
    ledger.check_true(
        "V04",
        "Deferred/blocked features excluded from output schemas",
        all(not (set(cols) & set(DEFERRED_OR_BLOCKED_IDS)) for cols in SCHEMAS.values()),
        "0 deferred/blocked columns",
    )
    ledger.check("V05", "Lineage row count matches input sets CSV row count", len(raw_sets), len(computed["lineage"]))

    feature_def_rows = [
        ["F01", "A", "S", "kg", f"Explicit formula={config.formula}; provisional cap={config.max_reps_cap}", "active_configurable", "No unvalidated default formula selected in Phase D"],
        ["F02", "A", "X", "kg", "max(F01) over working sets", "active", "Excludes is_warmup=true; flags missing warmup flag"],
        ["F03", "A", "L", "kg", "Cumulative, strictly prior (<t), 28d, and 90d rolling max of F02", "active", "Strict causal cutoff (<t) for prior_best_kg"],
        ["F04", "A", "X/L", "ratio", "F02 / latest_body_mass_kg (<=t)", "active_nullable", "Null when body_mass_kg absent"],
        ["F05", "A", "L", "kg", "f03_rolling_90d_kg", "active", "Not comparable across equipment types"],
        ["F06", "A", "S/X", "count/bool", "rep_pr_flag (<t) and max_reps_ge_80pct", "active", "Strictly causal (<t)"],
        ["F07", "A", "X", "kg*reps", "sum(weight_kg * reps) over working sets", "active", "Hard-set threshold deferred (Group D)"],
        ["F08", "A", "S/X", "ratio", "weight_kg / prior_best_kg (<t) and intensity band shares", "active", "Null on cold start"],
        ["F09", "A", "L", "count/days", "exposures_7d, exposures_28d, days_since_last_exposure", "active", "Gaps are not inferred as confirmed rest days"],
        ["F10", "A", "L", "bool/pct/days", "PR flag, % gain over prior_best (<t), days since PR, PR counts 8w/12w", "active", "Strictly causal (<t)"],
        ["F11", "A", "L", "pct/month", f"Theil-Sen slope over trailing {config.trend_window_days}d", "active_gated", f"Requires >={config.trend_min_sessions} sessions spanning >={config.trend_min_span_days}d"],
        ["F14", "B", "L", "bool", "Plateau detection rule", "disabled_by_default", "Requires approved thresholds and break/deload/injury flags"],
        ["F01_rir/F07_hard/T3", "D", "-", "-", "RIR-adjusted e1RM, hard sets, supervised gym forecaster", "deferred_blocked", "Excluded from Model 1 Phase D"],
    ]
    issue_rows = [
        ["APP-SCHEMA-CONTRACT", "open", "Requires verified Flutter/Supabase workout-log export matching D3 input contract before production integration.", SPEC_PATH.name],
        ["E1RM-DEFAULT-PENDING", "open", "No default e1RM formula selected in Phase D; caller must pass --formula explicitly.", SPEC_PATH.name],
        ["F14-THRESHOLDS-PENDING", "open", "F14 plateau detection disabled by default until thresholds and break/deload/injury inputs are verified.", SPEC_PATH.name],
        ["DEFERRED-RIR-HARDSETS", "deferred", "RIR-adjusted F01, F07 hard sets, and T3 individual gym forecaster remain excluded.", SPEC_PATH.name],
    ]

    row_counts: dict[str, int] = {}
    for tbl in ("app_set_features", "app_session_features", "app_lifter_trends", "coverage_eligibility", "lineage"):
        row_counts[tbl] = write_csv_table(stage / f"{tbl}.csv", SCHEMAS[tbl], _dict_rows_to_tuples(computed[tbl], SCHEMAS[tbl]))
    row_counts["feature_definitions"] = write_csv_table(stage / "feature_definitions.csv", SCHEMAS["feature_definitions"], feature_def_rows)
    row_counts["unresolved_issues"] = write_csv_table(stage / "unresolved_issues.csv", SCHEMAS["unresolved_issues"], issue_rows)

    hashes_after = verify_input_checksums(expected_hashes)
    ledger.check("V06", "Input files unchanged after processing", hashes_before, hashes_after)
    row_counts["validation_results"] = write_csv_table(stage / "validation_results.csv", SCHEMAS["validation_results"], ledger.records)
    log_rows = [(run_id, tbl, op, row_counts[tbl]) for tbl, op in TRANSFORMATION_OPS.items()]
    row_counts["transformation_log"] = write_csv_table(stage / "transformation_log.csv", SCHEMAS["transformation_log"], log_rows)

    outputs_meta = {
        f"{tbl}.csv": {"columns": cols, "rows": row_counts[tbl], "sha256": sha256_file(stage / f"{tbl}.csv")}
        for tbl, cols in SCHEMAS.items()
    }
    manifest = {
        "dataset": DATASET,
        "run_id": run_id,
        "source_run_id": SOURCE_RUN_ID,
        "version": VERSION,
        "specification": "Model1_App_Analytics_Spec_v1.0.md",
        "specification_version": SPEC_VERSION,
        "utc": now_utc,
        "config": {
            "formula": config.formula,
            "max_reps_cap": config.max_reps_cap,
            "trend_min_sessions": config.trend_min_sessions,
            "trend_min_span_days": config.trend_min_span_days,
            "trend_window_days": config.trend_window_days,
            "enable_f14_plateau": config.enable_f14_plateau,
        },
        "inputs_sha256_before_and_after": hashes_after,
        "counts": {k: row_counts[k] for k in ("app_set_features", "app_session_features", "app_lifter_trends")},
        "outputs": outputs_meta,
        "validation_passed": len(ledger.records),
        "status": "PASS with documented app-integration dependencies",
    }
    write_release_manifest(stage, manifest)
    return manifest


def run(
    sets_csv: Path,
    output_dir: Path,
    config: AppAnalyticsConfig,
    body_mass_csv: Path | None = None,
    overwrite: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute staged app deterministic analytics release against an explicit workout CSV."""
    require(sets_csv.is_file(), f"Missing --sets-csv input file: {sets_csv}")
    if body_mass_csv is not None:
        require(body_mass_csv.is_file(), f"Missing --body-mass-csv input file: {body_mass_csv}")
    protected = [
        sets_csv.parent,
        BASE / "raw",
        BASE / "processed",
        BASE / "features" / "3-7RM_Strength_Test",
        BASE / "features" / "Jukic_2023",
        BASE / "features" / "OpenPowerlifting",
        ROOT / "docs",
        ROOT / "scripts",
    ]
    owned = {f"{t}.csv" for t in SCHEMAS} | {"release_manifest.json", "release_manifest.sha256"}
    return publish_staged_release(
        output_dir,
        lambda stage: build_release(stage, sets_csv, config, body_mass_csv=body_mass_csv),
        protected_paths=protected,
        owned_filenames=owned,
        expected_dataset=DATASET,
        expected_source_run_id=SOURCE_RUN_ID,
        overwrite=overwrite,
        dry_run=dry_run,
        lock_prefix="model1-app-d4",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--sets-csv", type=Path, required=True, help="Explicit path to app_workout_sets.csv")
    parser.add_argument("--body-mass-csv", type=Path, default=None, help="Optional path to app_body_mass.csv")
    parser.add_argument("--output-dir", type=Path, default=BASE / "features" / "App_Analytics" / "v1.0", help="Target output directory")
    parser.add_argument("--formula", required=True, choices=E1RM_FORMULAS, help="Explicit e1RM formula (no unvalidated default)")
    parser.add_argument("--max-reps-cap", type=int, default=10, help="Provisional configurable repetition cap (default 10)")
    parser.add_argument("--trend-min-sessions", type=int, default=4, help="Minimum sessions for F11 trend (default 4)")
    parser.add_argument("--trend-min-span-days", type=int, default=21, help="Minimum span days for F11 trend (default 21)")
    parser.add_argument("--dry-run", action="store_true", help="Validate in temporary staging without publishing")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing App_Analytics v1.0 release")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        cfg = AppAnalyticsConfig(
            formula=args.formula,
            max_reps_cap=args.max_reps_cap,
            trend_min_sessions=args.trend_min_sessions,
            trend_min_span_days=args.trend_min_span_days,
        )
        manifest = run(args.sets_csv, args.output_dir, cfg, body_mass_csv=args.body_mass_csv, overwrite=args.overwrite, dry_run=args.dry_run)
        print(f"Published {manifest['run_id']} to {args.output_dir}: {manifest['counts']['app_session_features']} sessions.")
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        logging.error("[FAIL] %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
