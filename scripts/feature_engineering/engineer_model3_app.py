"""Deterministic app training-stimulus analytics for Model 3 (D3 v1.0)."""

from __future__ import annotations

import argparse
import csv
import logging
import math
import sys
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from model3_common import (  # noqa: E402
    RATING_CATEGORIES,
    ValidationLedger,
    load_csv_rows,
    load_model3_issue_register,
    publish_staged_release,
    read_json,
    require,
    resolve_exercise_mapping,
    sha256_file,
    verify_input_checksums,
    write_csv_table,
    write_release_manifest,
)

VERSION = "0.1.0"
SPEC_VERSION = "1.0"
DATASET = "Model3_App_Analytics"
SOURCE_CATALOGUE_RUN_ID = "aa93938d-ad2c-413d-a66b-6bc5732f28a2"

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets" / "muscle_development"
CATALOGUE_DIR_DEFAULT = BASE / "features" / "Exercise_Muscle_Volume" / "v1.0"
SPEC_PATH = ROOT / "docs" / "feature_engineering_specifications" / "Model_3_Muscle_Development" / "Model3_App_Analytics_Spec_v1.0.md"
ISSUE_REGISTER_PATH = ROOT / "docs" / "preprocessing_specifications" / "Model_3_Muscle_Development" / "model3_open_issues_v1.1.csv"
COMMON_PATH = SCRIPT_DIR / "model3_common.py"

REQUIRED_WORKOUT_COLS = (
    "user_id",
    "session_id",
    "session_timestamp_utc",
    "session_date",
    "set_id",
    "set_order",
    "exercise_id",
    "equipment_type",
    "recorded_at_utc",
)
REQUIRED_MAPPING_COLS = ("mapping_version", "app_exercise_id", "catalogue_exercise_id", "effective_from_utc")
REQUIRED_RATING_COLS = ("rating_id", "user_id", "app_region_id", "rating_category", "rated_at_utc")
REQUIRED_TARGET_COLS = ("user_id", "app_region_id", "target_direct_sets_per_week", "effective_from_date")
REQUIRED_EVENT_COLS = ("event_id", "user_id", "event_type", "affected_app_region_id", "start_date", "end_date")

BLOCKED_OR_DEFERRED_IDS = (
    "M03_fractional_sets",
    "M04_rir_sets",
    "M12_model1_overload",
    "M16_optimal_volume_bands",
    "hypertrophy_score",
    "activation_coeff",
    "predicted_muscle_growth",
)

SCHEMAS: dict[str, list[str]] = {
    "muscle_weekly_stimulus": [
        "user_id",
        "app_region_id",
        "iso_week",
        "week_start_date",
        "week_end_date",
        "partial_week_flag",
        "break_overlap_flag",
        "m01_direct_working_sets",
        "m02_indirect_working_sets",
        "m05_direct_frequency",
        "m05_any_frequency",
        "m06_distinct_direct_exercises",
        "m06_distinct_indirect_exercises",
        "unmapped_working_sets_user_week",
        "unmapped_distinct_exercises_user_week",
        "unclassified_sets_user_week",
        "mapping_version",
    ],
    "muscle_history_summary": [
        "user_id",
        "app_region_id",
        "as_of_date",
        "as_of_utc",
        "calendar_span_weeks",
        "logged_session_weeks",
        "confirmed_qualifying_weeks",
        "m07_recent_4w_direct",
        "m07_prev_4w_direct",
        "m07_delta_4w",
        "m07_pct_change_4w",
        "m07_eligible",
        "m07_reason",
        "m08_target_direct_sets",
        "m08_consistency_rate",
        "m08_qualifying_weeks",
        "m08_eligible",
        "m08_reason",
        "m13_unlogged_gap_days",
        "m13_active_injury_flag",
        "m13_break_weeks_8w",
        "m13_return_ramp_ratio",
        "m14_set_classification_coverage",
        "m14_working_mapping_coverage_global",
        "m14_region_mapped_working_sets",
        "m14_global_unmapped_working_sets",
        "m14_region_worst_case_mapping_coverage",
        "m14_region_coverage_status",
        "m14_classification_gate_passed",
        "m14_mapping_gate_passed",
        "m14_eligible_1session",
        "m14_eligible_2w_consistency",
        "m14_eligible_4w_attention",
        "m14_eligible_8w_volume_delta",
        "m15_latest_rating",
        "m15_rating_status",
        "m15_rating_age_days",
    ],
    "muscle_balance_descriptive": [
        "user_id",
        "pair_label",
        "region_a",
        "region_b",
        "as_of_date",
        "region_a_4w_direct",
        "region_b_4w_direct",
        "m09_balance_ratio",
        "eligible",
        "reason",
        "scope_note",
    ],
    "muscle_rating_history": [
        "user_id",
        "app_region_id",
        "as_of_date",
        "latest_rating_id",
        "latest_rating_category",
        "latest_rated_at_utc",
        "rating_status",
        "rating_age_days",
        "prev_rating_category",
        "prev_rated_at_utc",
        "m15_rating_change_direction",
        "m15_m01_4w_latest",
        "m15_m01_4w_prev",
        "m15_m01_4w_delta",
        "m15_eligible",
        "m15_reason",
    ],
    "coverage_eligibility": [
        "record_type",
        "user_id",
        "app_region_id",
        "session_id",
        "set_id",
        "eligible",
        "reason",
    ],
    "lineage": [
        "source_file",
        "source_row",
        "user_id",
        "session_id",
        "set_id",
        "exercise_id",
        "set_classification",
        "mapping_status",
        "mapping_version",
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
    "muscle_weekly_stimulus": "Classify sets, apply causal mappings with direct>indirect dedupe, and aggregate M01/M02/M05/M06",
    "muscle_history_summary": "Compute causal M07/M08/M13/M14 summaries without inferring rest days or complete history from span alone",
    "muscle_balance_descriptive": "Compute descriptive M09 balance ratios over >=4 qualifying weeks (no universal ideals)",
    "muscle_rating_history": "Evaluate causal weak/average/strong rating staleness and target-independent M15 changes",
    "coverage_eligibility": "Record set classification, duplicate, mapping, and region uncertainty dispositions",
    "lineage": "Record input file, 1-based row, set classification, and mapping provenance for every workout set",
    "feature_definitions": "Publish active Group A/B definitions and disabled/deferred/blocked dispositions",
    "validation_results": "Record mandatory Phase D verification ledger",
    "unresolved_issues": "Document app schema verification dependency, M3-012/013, and deferred features",
}


@dataclass(frozen=True)
class Model3AppConfig:
    """Provisional configurable engineering parameters for Model 3 app analytics."""

    as_of_utc: datetime
    as_of_date: date
    min_classification_coverage: float = 0.95
    min_mapping_coverage: float = 0.90
    consistency_min_weeks: int = 2
    attention_min_weeks: int = 4
    volume_delta_min_weeks: int = 8
    rating_current_days: int = 14
    rating_aging_days: int = 28
    balance_pairs: tuple[tuple[str, str, str], ...] = (
        ("upper_chest_vs_lats", "chest", "lats"),
        ("lower_quads_vs_hamstrings", "quads", "hamstrings"),
    )

    def __post_init__(self) -> None:
        require(self.as_of_utc.tzinfo is not None, "as_of_utc must be timezone-aware UTC")
        require(0.0 < self.min_classification_coverage <= 1.0, "min_classification_coverage in (0, 1]")
        require(0.0 < self.min_mapping_coverage <= 1.0, "min_mapping_coverage in (0, 1]")
        require(self.consistency_min_weeks >= 2, "consistency_min_weeks >= 2")
        require(self.attention_min_weeks >= 4, "attention_min_weeks >= 4")
        require(self.volume_delta_min_weeks >= 8, "volume_delta_min_weeks >= 8")
        require(0 <= self.rating_current_days < self.rating_aging_days, "0 <= current_days < aging_days")


def _parse_iso_dt_utc(raw: Any) -> datetime | None:
    text = str(raw or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc)


def _parse_iso_date(raw: Any) -> date | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _parse_pos_int_opt(raw: Any) -> int | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        v = int(text)
    except ValueError:
        return None
    return v if v > 0 else None


def _parse_pos_float_opt(raw: Any) -> float | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        v = float(text)
    except ValueError:
        return None
    return v if math.isfinite(v) and v > 0.0 else None


def _classify_set_flag(raw: Any) -> tuple[str, bool]:
    """Classify set into confirmed_working, confirmed_warmup, or unclassified (never guess)."""
    text = str(raw or "").strip().lower()
    if text == "":
        return "unclassified", False
    if text in {"false", "0", "no", "n", "working"}:
        return "confirmed_working", False
    if text in {"true", "1", "yes", "y", "warmup"}:
        return "confirmed_warmup", False
    return "unclassified", True


def _iso_week_bounds(d: date) -> tuple[str, date, date]:
    iso_year, iso_week, _ = d.isocalendar()
    week_start = date.fromisocalendar(iso_year, iso_week, 1)
    week_end = week_start + timedelta(days=6)
    return f"{iso_year}-W{iso_week:02d}", week_start, week_end


def _evaluate_rating_status(
    rated_dt: datetime | None,
    as_of_date: date,
    current_days: int,
    aging_days: int,
) -> tuple[str, int | None]:
    if rated_dt is None:
        return "unknown", None
    age_days = (as_of_date - rated_dt.date()).days
    if age_days <= current_days:
        return "current", age_days
    if age_days <= aging_days:
        return "aging", age_days
    return "stale", age_days


def load_catalogue_reference(catalogue_dir: Path) -> tuple[dict[str, list[tuple[str, str]]], dict[str, str]]:
    """Load D4.1 catalogue involvement lookup and provisional region taxonomy."""
    manifest = read_json(catalogue_dir / "release_manifest.json")
    require(manifest.get("source_run_id") is not None, "Missing source_run_id in catalogue manifest")

    _, tax_rows = load_csv_rows(
        catalogue_dir / "provisional_region_taxonomy.csv",
        required_cols=("source_muscle", "provisional_app_region_id"),
    )
    region_map = {r["source_muscle"].strip(): r["provisional_app_region_id"].strip() for r in tax_rows}

    _, inv_rows = load_csv_rows(
        catalogue_dir / "catalogue_muscle_involvement.csv",
        required_cols=("catalogue_exercise_id", "source_muscle", "involvement_role"),
    )
    cat_inv: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for r in inv_rows:
        cat_inv[r["catalogue_exercise_id"].strip()].append((r["source_muscle"].strip(), r["involvement_role"].strip()))
    return dict(cat_inv), region_map


def compute_model3_app_analytics(
    *,
    workout_sets: list[dict[str, Any]],
    mapping_configs: list[dict[str, Any]],
    catalogue_involvements: dict[str, list[tuple[str, str]]],
    region_map: dict[str, str],
    config: Model3AppConfig,
    mapping_overrides: list[dict[str, Any]] | None = None,
    muscle_ratings: list[dict[str, Any]] | None = None,
    user_muscle_targets: list[dict[str, Any]] | None = None,
    interruption_events: list[dict[str, Any]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Compute Model 3 Group A + descriptive M09/M15 features with strict causal cutoffs."""
    # 1. Resolve causal mapping config & overrides available by config.as_of_utc.
    active_map_by_ex: dict[str, tuple[datetime, str, str | None]] = {}
    for row in mapping_configs:
        eff_dt = _parse_iso_dt_utc(row.get("effective_from_utc"))
        app_ex = str(row.get("app_exercise_id", "")).strip()
        m_ver = str(row.get("mapping_version", "")).strip() or "v1.0"
        cat_ex = str(row.get("catalogue_exercise_id", "")).strip() or None
        if not app_ex or eff_dt is None or eff_dt > config.as_of_utc:
            continue
        prev = active_map_by_ex.get(app_ex)
        if prev is None or eff_dt >= prev[0]:
            active_map_by_ex[app_ex] = (eff_dt, m_ver, cat_ex)

    mapping_config = {ex: val[2] for ex, val in active_map_by_ex.items()}
    mapping_ver_by_ex = {ex: val[1] for ex, val in active_map_by_ex.items()}

    overrides_by_ex: dict[str, list[tuple[str, str]]] = defaultdict(list)
    if mapping_overrides:
        latest_ov_dt: dict[str, datetime] = {}
        ov_rows_valid: list[tuple[datetime, str, str, str]] = []
        for row in mapping_overrides:
            eff_dt = _parse_iso_dt_utc(row.get("effective_from_utc"))
            app_ex = str(row.get("app_exercise_id", "")).strip()
            reg = str(row.get("app_region_id", "")).strip()
            role = str(row.get("involvement_role", "")).strip()
            if app_ex and reg and role in {"direct", "indirect"} and eff_dt is not None and eff_dt <= config.as_of_utc:
                ov_rows_valid.append((eff_dt, app_ex, reg, role))
                if app_ex not in latest_ov_dt or eff_dt > latest_ov_dt[app_ex]:
                    latest_ov_dt[app_ex] = eff_dt
        for eff_dt, app_ex, reg, role in ov_rows_valid:
            if eff_dt == latest_ov_dt[app_ex]:
                overrides_by_ex[app_ex].append((reg, role))

    all_regions = sorted(set(region_map.values()))
    coverage_rows: list[dict[str, Any]] = []
    lineage_rows: list[dict[str, Any]] = []

    # 2. Validate, causally filter, and deduplicate workout sets.
    by_slot: dict[tuple[str, str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for idx, row in enumerate(workout_sets, start=2):
        src_row = int(row.get("_source_row", idx))
        uid = str(row.get("user_id", "")).strip()
        sid = str(row.get("session_id", "")).strip()
        set_id = str(row.get("set_id", "")).strip()
        ex_id = str(row.get("exercise_id", "")).strip()
        eq_type = str(row.get("equipment_type", "")).strip()
        s_ts = _parse_iso_dt_utc(row.get("session_timestamp_utc"))
        rec_ts = _parse_iso_dt_utc(row.get("recorded_at_utc"))
        s_date = _parse_iso_date(row.get("session_date"))
        s_order = _parse_pos_int_opt(row.get("set_order"))
        set_class, bad_bool = _classify_set_flag(row.get("is_warmup", ""))
        w_raw = str(row.get("weight_kg", "")).strip()
        r_raw = str(row.get("reps", "")).strip()
        w_val = _parse_pos_float_opt(w_raw) if w_raw else None
        r_val = _parse_pos_int_opt(r_raw) if r_raw else None

        reason = ""
        if not (uid and sid and set_id and ex_id and eq_type):
            reason = "MISSING_REQUIRED_KEY"
        elif s_ts is None or rec_ts is None or s_date is None:
            reason = "INVALID_TIMESTAMP_OR_DATE"
        elif rec_ts > config.as_of_utc or s_ts > config.as_of_utc or s_date > config.as_of_date:
            reason = "FUTURE_RECORD_EXCLUDED"
        elif s_order is None:
            reason = "INVALID_SET_ORDER"
        elif bad_bool:
            reason = "INVALID_WARMUP_FLAG"
        elif (w_raw and w_val is None) or (r_raw and r_val is None):
            reason = "INVALID_OPTIONAL_WEIGHT_OR_REPS"

        if reason:
            lineage_rows.append(
                {
                    "source_file": "workout_sets.csv",
                    "source_row": src_row,
                    "user_id": uid,
                    "session_id": sid,
                    "set_id": set_id,
                    "exercise_id": ex_id,
                    "set_classification": set_class,
                    "mapping_status": "NOT_EVALUATED",
                    "mapping_version": "",
                    "disposition": f"excluded_{reason}",
                }
            )
            coverage_rows.append(
                {
                    "record_type": "set",
                    "user_id": uid,
                    "app_region_id": "",
                    "session_id": sid,
                    "set_id": set_id,
                    "eligible": False,
                    "reason": reason,
                }
            )
            continue

        by_slot[(uid, sid, set_id, s_order)].append(
            {
                "source_row": src_row,
                "user_id": uid,
                "session_id": sid,
                "session_date": s_date,
                "set_id": set_id,
                "set_order": s_order,
                "exercise_id": ex_id,
                "equipment_type": eq_type,
                "set_class": set_class,
                "weight_kg": w_val,
                "reps": r_val,
            }
        )

    valid_sets_by_user: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for slot_key in sorted(by_slot.keys()):
        slot_rows = by_slot[slot_key]
        sigs = {
            (r["session_date"], r["exercise_id"], r["equipment_type"], r["set_class"], r["weight_kg"], r["reps"])
            for r in slot_rows
        }
        uid, sid, set_id, _ = slot_key
        if len(sigs) > 1:
            for r in slot_rows:
                lineage_rows.append(
                    {
                        "source_file": "workout_sets.csv",
                        "source_row": r["source_row"],
                        "user_id": uid,
                        "session_id": sid,
                        "set_id": set_id,
                        "exercise_id": r["exercise_id"],
                        "set_classification": r["set_class"],
                        "mapping_status": "NOT_EVALUATED",
                        "mapping_version": "",
                        "disposition": "withheld_CONFLICTING_DUPLICATE_SET",
                    }
                )
            coverage_rows.append(
                {
                    "record_type": "set",
                    "user_id": uid,
                    "app_region_id": "",
                    "session_id": sid,
                    "set_id": set_id,
                    "eligible": False,
                    "reason": "CONFLICTING_DUPLICATE_SET",
                }
            )
            continue

        chosen = slot_rows[0]
        region_roles, map_status = resolve_exercise_mapping(
            chosen["exercise_id"],
            mapping_config=mapping_config,
            catalogue_involvements=catalogue_involvements,
            region_map=region_map,
            overrides=overrides_by_ex,
        )
        m_ver = mapping_ver_by_ex.get(chosen["exercise_id"], "override" if map_status == "MAPPED_OVERRIDE" else "")
        chosen["region_roles"] = region_roles
        chosen["map_status"] = map_status
        chosen["mapping_version"] = m_ver

        for i_dup, r in enumerate(slot_rows):
            if i_dup > 0:
                disp = "collapsed_EXACT_DUPLICATE_SET"
            elif chosen["set_class"] == "confirmed_working":
                disp = f"retained_{map_status}"
            else:
                disp = f"excluded_{chosen['set_class']}"
            lineage_rows.append(
                {
                    "source_file": "workout_sets.csv",
                    "source_row": r["source_row"],
                    "user_id": uid,
                    "session_id": sid,
                    "set_id": set_id,
                    "exercise_id": chosen["exercise_id"],
                    "set_classification": chosen["set_class"],
                    "mapping_status": map_status,
                    "mapping_version": m_ver,
                    "disposition": disp,
                }
            )
        valid_sets_by_user[uid].append(chosen)

    # 3. Parse causal ratings, user targets, and interruption events.
    ratings_by_user_region: dict[tuple[str, str], list[tuple[datetime, str, str]]] = defaultdict(list)
    if muscle_ratings:
        for row in muscle_ratings:
            uid = str(row.get("user_id", "")).strip()
            reg = str(row.get("app_region_id", "")).strip()
            cat = str(row.get("rating_category", "")).strip()
            rid = str(row.get("rating_id", "")).strip()
            r_ts = _parse_iso_dt_utc(row.get("rated_at_utc"))
            require(cat in RATING_CATEGORIES, f"Unsupported rating_category {cat!r}; expected one of {RATING_CATEGORIES}")
            if uid and reg and rid and r_ts is not None and r_ts <= config.as_of_utc:
                ratings_by_user_region[(uid, reg)].append((r_ts, cat, rid))
        for k in ratings_by_user_region:
            ratings_by_user_region[k].sort(key=lambda item: item[0])

    targets_by_user_region: dict[tuple[str, str], int] = {}
    if user_muscle_targets:
        latest_t_dt: dict[tuple[str, str], date] = {}
        for row in user_muscle_targets:
            uid = str(row.get("user_id", "")).strip()
            reg = str(row.get("app_region_id", "")).strip()
            eff_d = _parse_iso_date(row.get("effective_from_date"))
            tgt = _parse_pos_int_opt(row.get("target_direct_sets_per_week"))
            if uid and reg and eff_d is not None and eff_d <= config.as_of_date and tgt is not None:
                k = (uid, reg)
                if k not in latest_t_dt or eff_d >= latest_t_dt[k]:
                    latest_t_dt[k] = eff_d
                    targets_by_user_region[k] = tgt

    events_by_user: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if interruption_events:
        for row in interruption_events:
            uid = str(row.get("user_id", "")).strip()
            etype = str(row.get("event_type", "")).strip()
            reg = str(row.get("affected_app_region_id", "")).strip() or None
            sd = _parse_iso_date(row.get("start_date"))
            ed = _parse_iso_date(row.get("end_date"))
            if uid and etype in {"injury", "break", "deload"} and sd is not None and sd <= config.as_of_date:
                events_by_user[uid].append({"type": etype, "region": reg, "start": sd, "end": ed})

    # 4. Aggregate weekly stimulus & history summaries per user.
    all_users = sorted(
        set(valid_sets_by_user.keys())
        | {u for u, _ in ratings_by_user_region}
        | {u for u, _ in targets_by_user_region}
    )
    as_of_iso_week, _, _ = _iso_week_bounds(config.as_of_date)

    weekly_outputs: list[dict[str, Any]] = []
    history_outputs: list[dict[str, Any]] = []
    balance_outputs: list[dict[str, Any]] = []
    rating_outputs: list[dict[str, Any]] = []

    for uid in all_users:
        user_sets = valid_sets_by_user.get(uid, [])
        user_events = events_by_user.get(uid, [])
        all_dates = [s["session_date"] for s in user_sets]
        first_log_date = min(all_dates) if all_dates else None

        # User-level quality counts
        total_valid_sets = len(user_sets)
        classified_sets = sum(1 for s in user_sets if s["set_class"] != "unclassified")
        confirmed_working_sets = [s for s in user_sets if s["set_class"] == "confirmed_working"]
        mapped_working_sets = [s for s in confirmed_working_sets if s["map_status"] in {"MAPPED_VOLUME", "MAPPED_OVERRIDE"}]
        unmapped_working_sets = [s for s in confirmed_working_sets if s["map_status"] in {"UNMAPPED_NO_VOLUME", "UNMAPPED_UNKNOWN_EXERCISE"}]

        global_cls_cov = (classified_sets / total_valid_sets) if total_valid_sets > 0 else None
        global_map_cov = (len(mapped_working_sets) / len(confirmed_working_sets)) if confirmed_working_sets else None

        # Distinct ISO weeks where user logged any set
        logged_weeks_set = {_iso_week_bounds(s["session_date"])[0] for s in user_sets}
        cal_span_weeks = ((config.as_of_date - first_log_date).days // 7 + 1) if first_log_date else 0

        # Per-week unmapped & unclassified counts
        week_bounds_map: dict[str, tuple[date, date]] = {}
        week_unmapped_cnt: dict[str, int] = defaultdict(int)
        week_unmapped_exs: dict[str, set[str]] = defaultdict(set)
        week_unclassified_cnt: dict[str, int] = defaultdict(int)
        week_versions: dict[str, set[str]] = defaultdict(set)

        # Per-(region, week) accumulators
        reg_wk_direct: dict[tuple[str, str], int] = defaultdict(int)
        reg_wk_indirect: dict[tuple[str, str], int] = defaultdict(int)
        reg_wk_direct_dates: dict[tuple[str, str], set[date]] = defaultdict(set)
        reg_wk_any_dates: dict[tuple[str, str], set[date]] = defaultdict(set)
        reg_wk_direct_exs: dict[tuple[str, str], set[str]] = defaultdict(set)
        reg_wk_indirect_exs: dict[tuple[str, str], set[str]] = defaultdict(set)
        reg_mapped_working_total: dict[str, int] = defaultdict(int)
        reg_last_direct_date: dict[str, date] = {}

        for s in user_sets:
            wk, ws, we = _iso_week_bounds(s["session_date"])
            week_bounds_map[wk] = (ws, we)
            if s["set_class"] == "unclassified":
                week_unclassified_cnt[wk] += 1
                continue
            if s["set_class"] != "confirmed_working":
                continue
            if s["map_status"] in {"UNMAPPED_NO_VOLUME", "UNMAPPED_UNKNOWN_EXERCISE"}:
                week_unmapped_cnt[wk] += 1
                week_unmapped_exs[wk].add(s["exercise_id"])
                continue
            if s["mapping_version"]:
                week_versions[wk].add(s["mapping_version"])
            for reg, role in s["region_roles"].items():
                reg_mapped_working_total[reg] += 1
                reg_wk_any_dates[(reg, wk)].add(s["session_date"])
                if role == "direct":
                    reg_wk_direct[(reg, wk)] += 1
                    reg_wk_direct_dates[(reg, wk)].add(s["session_date"])
                    reg_wk_direct_exs[(reg, wk)].add(s["exercise_id"])
                    if reg not in reg_last_direct_date or s["session_date"] > reg_last_direct_date[reg]:
                        reg_last_direct_date[reg] = s["session_date"]
                else:
                    reg_wk_indirect[(reg, wk)] += 1
                    reg_wk_indirect_exs[(reg, wk)].add(s["exercise_id"])

        # Build trailing 8-week grid ending at as_of_iso_week for M07/M08/M13
        _, as_of_ws, _ = _iso_week_bounds(config.as_of_date)
        trailing_8_weeks: list[tuple[str, date, date]] = []
        for offset in range(7, -1, -1):
            w_start = as_of_ws - timedelta(days=7 * offset)
            wk_id, ws, we = _iso_week_bounds(w_start)
            trailing_8_weeks.append((wk_id, ws, we))

        def _is_break_week(ws: date, we: date, reg: str) -> bool:
            for ev in user_events:
                if ev["type"] in {"break", "deload"} and (ev["region"] is None or ev["region"] == reg):
                    ev_end = ev["end"] or config.as_of_date
                    if ev["start"] <= we and ev_end >= ws:
                        return True
            return False

        def _has_active_injury(reg: str) -> bool:
            for ev in user_events:
                if ev["type"] == "injury" and (ev["region"] is None or ev["region"] == reg):
                    ev_end = ev["end"]
                    if ev["start"] <= config.as_of_date and (ev_end is None or ev_end >= config.as_of_date):
                        return True
            return False

        # Emit weekly rows for every region observed or configured/rated by the user.
        user_regions = sorted(
            set(reg_mapped_working_total.keys())
            | {r for u, r in ratings_by_user_region if u == uid}
            | {r for u, r in targets_by_user_region if u == uid}
            | {r for _, r1, r2 in config.balance_pairs for r in (r1, r2) if (reg_mapped_working_total.get(r1, 0) > 0 or reg_mapped_working_total.get(r2, 0) > 0)}
        )
        if not user_regions and user_sets:
            user_regions = all_regions[:0]  # keep empty if no regions mapped, unmapped tracked in coverage

        all_weeks_sorted = sorted(week_bounds_map.keys())
        for reg in user_regions:
            for wk in all_weeks_sorted:
                ws, we = week_bounds_map[wk]
                partial_wk = (first_log_date is not None and first_log_date > ws) or (config.as_of_date < we)
                brk = _is_break_week(ws, we, reg)
                d_sets = reg_wk_direct.get((reg, wk), 0)
                i_sets = reg_wk_indirect.get((reg, wk), 0)
                if d_sets == 0 and i_sets == 0 and week_unmapped_cnt[wk] == 0 and week_unclassified_cnt[wk] == 0:
                    continue
                weekly_outputs.append(
                    {
                        "user_id": uid,
                        "app_region_id": reg,
                        "iso_week": wk,
                        "week_start_date": ws.isoformat(),
                        "week_end_date": we.isoformat(),
                        "partial_week_flag": partial_wk,
                        "break_overlap_flag": brk,
                        "m01_direct_working_sets": d_sets,
                        "m02_indirect_working_sets": i_sets,
                        "m05_direct_frequency": len(reg_wk_direct_dates.get((reg, wk), set())),
                        "m05_any_frequency": len(reg_wk_any_dates.get((reg, wk), set())),
                        "m06_distinct_direct_exercises": len(reg_wk_direct_exs.get((reg, wk), set())),
                        "m06_distinct_indirect_exercises": len(reg_wk_indirect_exs.get((reg, wk), set())),
                        "unmapped_working_sets_user_week": week_unmapped_cnt[wk],
                        "unmapped_distinct_exercises_user_week": len(week_unmapped_exs[wk]),
                        "unclassified_sets_user_week": week_unclassified_cnt[wk],
                        "mapping_version": ";".join(sorted(week_versions[wk])),
                    }
                )

        # Compute per-region M07, M08, M13, M14, M15 summaries
        recent_4w_by_reg: dict[str, int] = {}
        qualifying_weeks_by_reg: dict[str, int] = {}

        for reg in user_regions:
            # Qualifying non-break logged weeks for this user & region history
            qual_weeks_8w = [
                (wk, ws, we)
                for wk, ws, we in trailing_8_weeks
                if (wk in logged_weeks_set) and not _is_break_week(ws, we, reg)
            ]
            # Total confirmed qualifying non-break logged weeks observed for user
            all_qual_weeks = [
                wk
                for wk in all_weeks_sorted
                if not _is_break_week(week_bounds_map[wk][0], week_bounds_map[wk][1], reg)
                and (week_unclassified_cnt[wk] == 0 or global_cls_cov is not None and global_cls_cov >= config.min_classification_coverage)
            ]
            n_qual_total = len(all_qual_weeks)
            qualifying_weeks_by_reg[reg] = n_qual_total

            recent_4 = sum(reg_wk_direct.get((reg, wk), 0) for wk, _, _ in trailing_8_weeks[4:8])
            prev_4 = sum(reg_wk_direct.get((reg, wk), 0) for wk, _, _ in trailing_8_weeks[0:4])
            recent_4w_by_reg[reg] = recent_4

            # Check 8 consecutive trailing qualifying non-break logged weeks
            m07_elig = len(qual_weeks_8w) >= config.volume_delta_min_weeks
            if m07_elig:
                m07_delta = recent_4 - prev_4
                m07_pct = (m07_delta / prev_4 * 100.0) if prev_4 > 0 else None
                m07_reason = ""
            else:
                m07_delta = None
                m07_pct = None
                m07_reason = "INSUFFICIENT_HISTORY"

            user_target = targets_by_user_region.get((uid, reg))
            cons_qual = [wk for wk in all_qual_weeks[-config.consistency_min_weeks:]] if all_qual_weeks else []
            if user_target is None:
                m08_elig = False
                m08_rate = None
                m08_reason = "MISSING_USER_TARGET"
            elif n_qual_total < config.consistency_min_weeks:
                m08_elig = False
                m08_rate = None
                m08_reason = "INSUFFICIENT_HISTORY"
            else:
                eval_wks = [wk for wk in all_qual_weeks]
                met = sum(1 for wk in eval_wks if reg_wk_direct.get((reg, wk), 0) >= user_target)
                m08_rate = met / len(eval_wks)
                m08_elig = True
                m08_reason = ""

            # M13 Interruption context
            last_dir_d = reg_last_direct_date.get(reg)
            gap_days = (config.as_of_date - last_dir_d).days if last_dir_d is not None else None
            active_inj = _has_active_injury(reg)
            brk_wks_8w = sum(1 for _, ws, we in trailing_8_weeks if _is_break_week(ws, we, reg))
            if brk_wks_8w > 0:
                pre_brk_vals = [
                    reg_wk_direct.get((reg, wk), 0)
                    for wk, ws, we in trailing_8_weeks
                    if not _is_break_week(ws, we, reg) and wk != as_of_iso_week
                ]
                pre_mean = (sum(pre_brk_vals) / len(pre_brk_vals)) if pre_brk_vals else 0.0
                ramp_ratio = (reg_wk_direct.get((reg, as_of_iso_week), 0) / pre_mean) if pre_mean > 0 else None
            else:
                ramp_ratio = None

            # M14 Region-specific coverage & uncertainty without false precision
            reg_mapped = reg_mapped_working_total.get(reg, 0)
            glob_unmapped = len(unmapped_working_sets)
            denom_worst = reg_mapped + glob_unmapped
            worst_case_cov = (reg_mapped / denom_worst) if denom_worst > 0 else None
            if glob_unmapped == 0 and reg_mapped > 0:
                reg_cov_status = "EXACT_100_PCT"
            elif glob_unmapped == 0 and reg_mapped == 0:
                reg_cov_status = "NO_MAPPED_SETS_FOR_REGION"
            elif worst_case_cov is not None and worst_case_cov >= config.min_mapping_coverage:
                reg_cov_status = "BOUNDED_PASS"
            else:
                reg_cov_status = "UNCERTAIN_UNMAPPED_EXERCISES"

            cls_gate = (global_cls_cov is not None) and (global_cls_cov >= config.min_classification_coverage)
            map_gate = (
                (global_map_cov is not None)
                and (global_map_cov >= config.min_mapping_coverage)
                and (worst_case_cov is not None)
                and (worst_case_cov >= config.min_mapping_coverage)
            )

            # M15 Causal rating history (target-independent!)
            r_hist = ratings_by_user_region.get((uid, reg), [])
            latest_r = r_hist[-1] if r_hist else None
            prev_r = r_hist[-2] if len(r_hist) >= 2 else None
            r_status, r_age = _evaluate_rating_status(
                latest_r[0] if latest_r else None,
                config.as_of_date,
                config.rating_current_days,
                config.rating_aging_days,
            )

            history_outputs.append(
                {
                    "user_id": uid,
                    "app_region_id": reg,
                    "as_of_date": config.as_of_date.isoformat(),
                    "as_of_utc": config.as_of_utc.isoformat(),
                    "calendar_span_weeks": cal_span_weeks,
                    "logged_session_weeks": len(logged_weeks_set),
                    "confirmed_qualifying_weeks": n_qual_total,
                    "m07_recent_4w_direct": recent_4,
                    "m07_prev_4w_direct": prev_4,
                    "m07_delta_4w": m07_delta,
                    "m07_pct_change_4w": m07_pct,
                    "m07_eligible": m07_elig,
                    "m07_reason": m07_reason,
                    "m08_target_direct_sets": user_target,
                    "m08_consistency_rate": m08_rate,
                    "m08_qualifying_weeks": n_qual_total,
                    "m08_eligible": m08_elig,
                    "m08_reason": m08_reason,
                    "m13_unlogged_gap_days": gap_days,
                    "m13_active_injury_flag": active_inj,
                    "m13_break_weeks_8w": brk_wks_8w,
                    "m13_return_ramp_ratio": ramp_ratio,
                    "m14_set_classification_coverage": global_cls_cov,
                    "m14_working_mapping_coverage_global": global_map_cov,
                    "m14_region_mapped_working_sets": reg_mapped,
                    "m14_global_unmapped_working_sets": glob_unmapped,
                    "m14_region_worst_case_mapping_coverage": worst_case_cov,
                    "m14_region_coverage_status": reg_cov_status,
                    "m14_classification_gate_passed": cls_gate,
                    "m14_mapping_gate_passed": map_gate,
                    "m14_eligible_1session": (reg_mapped > 0 or len(unmapped_working_sets) > 0),
                    "m14_eligible_2w_consistency": m08_elig and cls_gate and map_gate,
                    "m14_eligible_4w_attention": (n_qual_total >= config.attention_min_weeks) and cls_gate and map_gate,
                    "m14_eligible_8w_volume_delta": m07_elig and cls_gate and map_gate,
                    "m15_latest_rating": latest_r[1] if latest_r else None,
                    "m15_rating_status": r_status,
                    "m15_rating_age_days": r_age,
                }
            )

            # Emit M15 descriptive rating-history record independent of user_muscle_targets.
            if latest_r is not None:
                if prev_r is not None:
                    rank = {"weak": 0, "average": 1, "strong": 2}
                    diff = rank[latest_r[1]] - rank[prev_r[1]]
                    direction = "improved" if diff > 0 else ("declined" if diff < 0 else "unchanged")

                    def _four_wk_direct_at(ref_d: date) -> int:
                        _, r_ws, _ = _iso_week_bounds(ref_d)
                        wks = {_iso_week_bounds(r_ws - timedelta(days=7 * k))[0] for k in range(4)}
                        return sum(reg_wk_direct.get((reg, w), 0) for w in wks)

                    m01_latest = _four_wk_direct_at(latest_r[0].date())
                    m01_prev = _four_wk_direct_at(prev_r[0].date())
                    m15_elig = True
                    m15_reason = ""
                else:
                    direction = "single_rating_only"
                    m01_latest = recent_4
                    m01_prev = None
                    m15_elig = False
                    m15_reason = "NEED_TWO_CAUSAL_RATINGS"

                rating_outputs.append(
                    {
                        "user_id": uid,
                        "app_region_id": reg,
                        "as_of_date": config.as_of_date.isoformat(),
                        "latest_rating_id": latest_r[2],
                        "latest_rating_category": latest_r[1],
                        "latest_rated_at_utc": latest_r[0].isoformat(),
                        "rating_status": r_status,
                        "rating_age_days": r_age,
                        "prev_rating_category": prev_r[1] if prev_r else None,
                        "prev_rated_at_utc": prev_r[0].isoformat() if prev_r else None,
                        "m15_rating_change_direction": direction,
                        "m15_m01_4w_latest": m01_latest,
                        "m15_m01_4w_prev": m01_prev,
                        "m15_m01_4w_delta": (m01_latest - m01_prev) if m01_prev is not None else None,
                        "m15_eligible": m15_elig,
                        "m15_reason": m15_reason,
                    }
                )

        # M09 Descriptive balance ratios (no universal ideal ratios)
        for pair_label, reg_a, reg_b in config.balance_pairs:
            val_a = recent_4w_by_reg.get(reg_a, 0)
            val_b = recent_4w_by_reg.get(reg_b, 0)
            qa = qualifying_weeks_by_reg.get(reg_a, 0)
            qb = qualifying_weeks_by_reg.get(reg_b, 0)
            elig = min(qa, qb) >= config.attention_min_weeks and val_b > 0
            ratio = (val_a / val_b) if elig else None
            reason = "" if elig else ("INSUFFICIENT_HISTORY" if min(qa, qb) < config.attention_min_weeks else "ZERO_DENOMINATOR_REGION_B")
            balance_outputs.append(
                {
                    "user_id": uid,
                    "pair_label": pair_label,
                    "region_a": reg_a,
                    "region_b": reg_b,
                    "as_of_date": config.as_of_date.isoformat(),
                    "region_a_4w_direct": val_a,
                    "region_b_4w_direct": val_b,
                    "m09_balance_ratio": ratio,
                    "eligible": elig,
                    "reason": reason,
                    "scope_note": "Descriptive ratio only; no universal ideal distribution.",
                }
            )

    return {
        "muscle_weekly_stimulus": weekly_outputs,
        "muscle_history_summary": history_outputs,
        "muscle_balance_descriptive": balance_outputs,
        "muscle_rating_history": rating_outputs,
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
    *,
    workout_sets_csv: Path,
    mapping_config_csv: Path,
    catalogue_dir: Path,
    config: Model3AppConfig,
    overrides_csv: Path | None = None,
    ratings_csv: Path | None = None,
    targets_csv: Path | None = None,
    events_csv: Path | None = None,
) -> dict[str, Any]:
    """Build staged Model 3 app analytics release from an explicit real workout export."""
    run_id = str(uuid.uuid4())
    ledger = ValidationLedger(run_id)

    expected_hashes: dict[Path, str] = {
        workout_sets_csv: sha256_file(workout_sets_csv),
        mapping_config_csv: sha256_file(mapping_config_csv),
        catalogue_dir / "release_manifest.json": sha256_file(catalogue_dir / "release_manifest.json"),
        catalogue_dir / "catalogue_muscle_involvement.csv": sha256_file(catalogue_dir / "catalogue_muscle_involvement.csv"),
        catalogue_dir / "provisional_region_taxonomy.csv": sha256_file(catalogue_dir / "provisional_region_taxonomy.csv"),
    }
    for opt in (overrides_csv, ratings_csv, targets_csv, events_csv):
        if opt is not None:
            expected_hashes[opt] = sha256_file(opt)
    for extra in (SPEC_PATH, ISSUE_REGISTER_PATH, COMMON_PATH, Path(__file__).resolve()):
        require(extra.is_file(), f"Missing supporting file: {extra}")
        expected_hashes[extra] = sha256_file(extra)
    hashes_before = verify_input_checksums(expected_hashes)
    ledger.check_true("V01", "Input and catalogue SHA-256 digests verified before build", True, f"{len(expected_hashes)} files")

    cat_inv, region_map = load_catalogue_reference(catalogue_dir)
    _, raw_sets_in = load_csv_rows(workout_sets_csv, required_cols=REQUIRED_WORKOUT_COLS)
    raw_sets = [{**r, "_source_row": idx} for idx, r in enumerate(raw_sets_in, start=2)]
    _, raw_map = load_csv_rows(mapping_config_csv, required_cols=REQUIRED_MAPPING_COLS)
    raw_ov = load_csv_rows(overrides_csv)[1] if overrides_csv else None
    raw_rat = load_csv_rows(ratings_csv, required_cols=REQUIRED_RATING_COLS)[1] if ratings_csv else None
    raw_tgt = load_csv_rows(targets_csv, required_cols=REQUIRED_TARGET_COLS)[1] if targets_csv else None
    raw_evt = load_csv_rows(events_csv, required_cols=REQUIRED_EVENT_COLS)[1] if events_csv else None

    computed = compute_model3_app_analytics(
        workout_sets=raw_sets,
        mapping_configs=raw_map,
        catalogue_involvements=cat_inv,
        region_map=region_map,
        config=config,
        mapping_overrides=raw_ov,
        muscle_ratings=raw_rat,
        user_muscle_targets=raw_tgt,
        interruption_events=raw_evt,
    )

    ledger.check("V02", "Lineage reconciles all input workout_sets rows", len(raw_sets), len(computed["lineage"]))
    ledger.check_true(
        "V03",
        "Zero deferred/blocked columns present in output schemas",
        all(not (set(cols) & set(BLOCKED_OR_DEFERRED_IDS)) for cols in SCHEMAS.values()),
        "0 blocked/deferred columns",
    )

    feature_def_rows = [
        ["M01", "A", "W", "sets", "Sum of confirmed_working sets mapped direct (direct>indirect dedupe)", "active", "Excludes confirmed_warmup and unclassified sets"],
        ["M02", "A", "W", "sets", "Sum of confirmed_working sets mapped indirect (strictly separate)", "active", "Never summed into M01; 0.5 weight metadata only"],
        ["M05", "A", "W", "sessions", "Distinct session dates with >=1 direct confirmed_working set", "active", "Partial weeks flagged; missing logs not inferred as rest"],
        ["M06", "A", "W", "exercises", "Distinct mapped exercises per region and week", "active", "Unmapped distinct exercises counted separately"],
        ["M07", "A", "L", "sets", "Recent 4w direct minus previous 4w direct over 8 non-break weeks", "active_gated", "Break weeks excluded; withheld below 8 weeks"],
        ["M08", "A", "L", "ratio", "Share of qualifying non-break weeks meeting user target (>=2 weeks)", "active_gated", "Withheld if user_target_direct_sets missing"],
        ["M09", "B", "L", "ratio", "Descriptive region_a_4w / region_b_4w (>=4 weeks)", "descriptive_only", "No universal ideal ratios"],
        ["M13", "A", "L", "mixed", "Unlogged gap days, active injury flag, break weeks, return ramp ratio", "active", "No medical claims or recovery timelines"],
        ["M14", "A", "L", "coverage", "Separate set classification (>=95%) and mapping (>=90%) quality gates", "active", "Global coverage never overrides region-level unmapped uncertainty"],
        ["M15", "B", "L", "categorical", "Causal weak/average/strong rating delta beside M01 4w change", "descriptive_only", "Independent of user_muscle_targets; 0-14/15-28/>28d staleness"],
        ["M03/M04/M12/M16", "B/D", "-", "-", "Fractional sets, RIR sets, Model 1 overload, optimal-volume bands", "disabled_deferred_blocked", "Excluded from D4.2 outputs"],
    ]

    reg_rows = load_model3_issue_register(ISSUE_REGISTER_PATH)
    issue_rows = [[r["issue_id"], r["status"], r["resolution"] or r["safe_handling"], r["evidence_reference"]] for r in reg_rows]
    issue_rows.append(
        ["APP-SCHEMA-CONTRACT", "open", "Awaits verified Flutter/Supabase workout-log export and app_region_id taxonomy.", SPEC_PATH.name]
    )

    row_counts: dict[str, int] = {}
    for tbl in ("muscle_weekly_stimulus", "muscle_history_summary", "muscle_balance_descriptive", "muscle_rating_history", "coverage_eligibility", "lineage"):
        row_counts[tbl] = write_csv_table(stage / f"{tbl}.csv", SCHEMAS[tbl], _dict_rows_to_tuples(computed[tbl], SCHEMAS[tbl]))
    row_counts["feature_definitions"] = write_csv_table(stage / "feature_definitions.csv", SCHEMAS["feature_definitions"], feature_def_rows)
    row_counts["unresolved_issues"] = write_csv_table(stage / "unresolved_issues.csv", SCHEMAS["unresolved_issues"], issue_rows)

    hashes_after = verify_input_checksums(expected_hashes)
    ledger.check("V04", "Inputs unchanged after processing", hashes_before, hashes_after)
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
        "source_run_id": SOURCE_CATALOGUE_RUN_ID,
        "version": VERSION,
        "specification": "Model3_App_Analytics_Spec_v1.0.md",
        "specification_version": SPEC_VERSION,
        "utc": datetime.now(timezone.utc).isoformat(),
        "as_of_utc": config.as_of_utc.isoformat(),
        "as_of_date": config.as_of_date.isoformat(),
        "inputs_sha256_before_and_after": hashes_after,
        "counts": {k: row_counts[k] for k in ("muscle_weekly_stimulus", "muscle_history_summary", "muscle_balance_descriptive", "muscle_rating_history")},
        "outputs": outputs_meta,
        "validation_passed": len(ledger.records),
        "status": "PASS with documented integration & scientific restrictions",
    }
    write_release_manifest(stage, manifest)
    return manifest


def run(
    *,
    workout_sets_csv: Path,
    mapping_config_csv: Path,
    output_dir: Path,
    catalogue_dir: Path,
    config: Model3AppConfig,
    overrides_csv: Path | None = None,
    ratings_csv: Path | None = None,
    targets_csv: Path | None = None,
    events_csv: Path | None = None,
    overwrite: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute staged Model 3 app analytics release against explicit real export CSVs."""
    require(workout_sets_csv.is_file(), f"Missing --workout-sets-csv: {workout_sets_csv}")
    require(mapping_config_csv.is_file(), f"Missing --mapping-config-csv: {mapping_config_csv}")
    require(catalogue_dir.is_dir(), f"Missing --catalogue-dir: {catalogue_dir}")
    protected = [
        workout_sets_csv.parent,
        catalogue_dir,
        BASE / "raw",
        BASE / "processed",
        ROOT / "docs",
        ROOT / "scripts",
    ]
    owned = {f"{t}.csv" for t in SCHEMAS} | {"release_manifest.json", "release_manifest.sha256"}
    return publish_staged_release(
        output_dir,
        lambda stage: build_release(
            stage,
            workout_sets_csv=workout_sets_csv,
            mapping_config_csv=mapping_config_csv,
            catalogue_dir=catalogue_dir,
            config=config,
            overrides_csv=overrides_csv,
            ratings_csv=ratings_csv,
            targets_csv=targets_csv,
            events_csv=events_csv,
        ),
        protected_paths=protected,
        owned_filenames=owned,
        expected_dataset=DATASET,
        expected_source_run_id=SOURCE_CATALOGUE_RUN_ID,
        overwrite=overwrite,
        dry_run=dry_run,
        lock_prefix="m3-app-d4",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--workout-sets-csv", type=Path, required=True, help="Explicit path to workout_sets.csv")
    parser.add_argument("--mapping-config-csv", type=Path, required=True, help="Explicit path to exercise_mapping_config.csv")
    parser.add_argument("--catalogue-dir", type=Path, default=CATALOGUE_DIR_DEFAULT, help="Path to D4.1 Exercise_Muscle_Volume v1.0 directory")
    parser.add_argument("--output-dir", type=Path, default=BASE / "features" / "Model3_App_Analytics" / "v1.0", help="Target output directory")
    parser.add_argument("--as-of-utc", required=True, help="Causal cutoff ISO-8601 UTC timestamp")
    parser.add_argument("--as-of-date", required=True, help="Causal local evaluation date YYYY-MM-DD")
    parser.add_argument("--overrides-csv", type=Path, default=None, help="Optional mapping overrides CSV")
    parser.add_argument("--ratings-csv", type=Path, default=None, help="Optional muscle_ratings.csv")
    parser.add_argument("--targets-csv", type=Path, default=None, help="Optional user_muscle_targets.csv")
    parser.add_argument("--events-csv", type=Path, default=None, help="Optional interruption_events.csv")
    parser.add_argument("--dry-run", action="store_true", help="Validate in temporary staging without publishing")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing Model3_App_Analytics v1.0 release")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        as_of_utc = _parse_iso_dt_utc(args.as_of_utc)
        as_of_date = _parse_iso_date(args.as_of_date)
        require(as_of_utc is not None and as_of_date is not None, "Invalid --as-of-utc or --as-of-date")
        cfg = Model3AppConfig(as_of_utc=as_of_utc, as_of_date=as_of_date)
        manifest = run(
            workout_sets_csv=args.workout_sets_csv,
            mapping_config_csv=args.mapping_config_csv,
            output_dir=args.output_dir,
            catalogue_dir=args.catalogue_dir,
            config=cfg,
            overrides_csv=args.overrides_csv,
            ratings_csv=args.ratings_csv,
            targets_csv=args.targets_csv,
            events_csv=args.events_csv,
            overwrite=args.overwrite,
            dry_run=args.dry_run,
        )
        print(f"Published {manifest['run_id']} to {args.output_dir}: weekly={manifest['counts']['muscle_weekly_stimulus']}.")
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        logging.error("[FAIL] %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
