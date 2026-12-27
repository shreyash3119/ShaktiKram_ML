"""Configurable rules engine, eligibility, and explainability for Model 3 (D3 v1.0)."""

from __future__ import annotations

import argparse
import csv
import logging
import sys
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from engineer_model3_app import (  # noqa: E402
    Model3AppConfig,
    REQUIRED_EVENT_COLS,
    REQUIRED_MAPPING_COLS,
    REQUIRED_RATING_COLS,
    REQUIRED_TARGET_COLS,
    REQUIRED_WORKOUT_COLS,
    _parse_iso_date,
    _parse_iso_dt_utc,
    compute_model3_app_analytics,
    load_catalogue_reference,
)
from model3_common import (  # noqa: E402
    RATING_CATEGORIES,
    ValidationLedger,
    load_csv_rows,
    load_model3_issue_register,
    publish_staged_release,
    read_json,
    require,
    sha256_file,
    verify_input_checksums,
    write_csv_table,
    write_release_manifest,
)

VERSION = "0.1.0"
SPEC_VERSION = "1.0"
DATASET = "Model3_Rules_Engine"
SOURCE_CATALOGUE_RUN_ID = "aa93938d-ad2c-413d-a66b-6bc5732f28a2"

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets" / "muscle_development"
CATALOGUE_DIR_DEFAULT = BASE / "features" / "Exercise_Muscle_Volume" / "v1.0"
SPEC_PATH = ROOT / "docs" / "feature_engineering_specifications" / "Model_3_Muscle_Development" / "Model3_Rules_Engine_Spec_v1.0.md"
ISSUE_REGISTER_PATH = ROOT / "docs" / "preprocessing_specifications" / "Model_3_Muscle_Development" / "model3_open_issues_v1.1.csv"
COMMON_PATH = SCRIPT_DIR / "model3_common.py"
APP_SCRIPT_PATH = SCRIPT_DIR / "engineer_model3_app.py"

RULE_PRECEDENCE: tuple[str, ...] = (
    "R1_INJURY_GUARD",
    "R2_DATA_SUFFICIENCY",
    "R3_INTERRUPTION_CONTEXT",
    "R4_CONFIG_PREREQUISITE",
    "R5_WEAK_MUSCLE_PRIORITY",
    "R6_CONSISTENCY_AND_DESCRIPTIVE_FALLBACK",
)

PROHIBITED_PHRASES: tuple[str, ...] = (
    "predicted growth",
    "hypertrophy score",
    "muscle loss forecast",
    "prescribed sets",
    "medical diagnosis",
    "recovery timeline",
)

BLOCKED_OR_DEFERRED_IDS = (
    "M03_fractional_sets",
    "M04_rir_sets",
    "M12_model1_overload",
    "M16_optimal_volume_bands",
    "composite_confidence_pct",
    "hypertrophy_score",
    "activation_coeff",
)

SCHEMAS: dict[str, list[str]] = {
    "muscle_rule_evaluations": [
        "user_id",
        "app_region_id",
        "as_of_date",
        "as_of_utc",
        "evaluation_window_weeks",
        "primary_rule_id",
        "rule_priority_rank",
        "overall_status",
        "evidence_tier",
        "data_quality_passed",
        "history_4w_passed",
        "recommendation_eligible",
        "m01_latest_direct_sets",
        "m02_latest_indirect_sets",
        "m01_4w_direct_mean",
        "m02_4w_indirect_mean",
        "m08_target_direct_sets",
        "m08_consistency_rate",
        "m10_status",
        "m10_shortfall_sets",
        "m11_status",
        "within_user_m01_rank",
        "within_user_rank_tied",
        "rating_category",
        "rating_status",
        "rating_age_days",
        "set_classification_coverage",
        "working_mapping_coverage_global",
        "region_worst_case_mapping_coverage",
        "region_coverage_status",
        "injury_context_status",
        "active_injury_flag",
        "break_weeks_8w",
        "unlogged_gap_days",
        "triggered_rules",
        "suppressed_rules",
        "reason_codes",
        "explanation_text",
        "descriptive_fallback_available",
        "prohibited_claim_check",
        "rules_engine_version",
        "parameter_version",
    ],
    "coverage_eligibility": [
        "user_id",
        "app_region_id",
        "data_quality_passed",
        "history_4w_passed",
        "recommendation_eligible",
        "m10_status",
        "m11_status",
        "reason_codes",
    ],
    "lineage": [
        "user_id",
        "app_region_id",
        "as_of_date",
        "source_catalogue_run_id",
        "app_analytics_version",
        "rules_engine_version",
        "parameter_version",
    ],
    "feature_definitions": [
        "feature_id",
        "group",
        "grain",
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
    "muscle_rule_evaluations": "Evaluate R1>R2>R3>R4>R5>R6 precedence, M10/M11 conditional logic, and descriptive fallbacks",
    "coverage_eligibility": "Record separate data-quality, history, and recommendation eligibility indicators",
    "lineage": "Record catalogue run, D4.2 analytics version, and D4.3 rules/parameter versions",
    "feature_definitions": "Publish M10/M11/R1-R6 definitions and disabled/deferred/blocked dispositions",
    "validation_results": "Record mandatory Phase D verification ledger",
    "unresolved_issues": "Document app schema verification dependency, M3-012/013, and deferred features",
}


@dataclass(frozen=True)
class Model3RulesConfig:
    """Provisional engineering parameters for Model 3 configurable rules engine."""

    parameter_version: str = "1.0"
    undertrained_min_consecutive_weeks: int = 2
    consistency_min_weeks: int = 2
    attention_min_weeks: int = 4
    volume_delta_min_weeks: int = 8
    min_classification_coverage: float = 0.95
    min_mapping_coverage: float = 0.90

    def __post_init__(self) -> None:
        require(self.undertrained_min_consecutive_weeks >= 1, "undertrained_min_consecutive_weeks >= 1")
        require(self.consistency_min_weeks >= 2, "consistency_min_weeks >= 2")
        require(self.attention_min_weeks >= 4, "attention_min_weeks >= 4")
        require(self.volume_delta_min_weeks >= 8, "volume_delta_min_weeks >= 8")


def _parse_bool_flag(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() == "true"


def _parse_opt_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    return float(val)


def _parse_opt_int(val: Any) -> int | None:
    if val is None or val == "":
        return None
    return int(val)


def evaluate_model3_rules(
    *,
    weekly_stimulus: list[dict[str, Any]],
    history_summary: list[dict[str, Any]],
    config: Model3RulesConfig,
    interruption_events_supplied: bool = False,
) -> dict[str, list[dict[str, Any]]]:
    """Evaluate Model 3 L2-L4 precedence rules over D4.2 deterministic outputs."""
    weekly_by_user_reg: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in weekly_stimulus:
        weekly_by_user_reg[(str(row["user_id"]), str(row["app_region_id"]))].append(row)
    for k in weekly_by_user_reg:
        weekly_by_user_reg[k].sort(key=lambda r: str(r["iso_week"]))

    # Pre-compute deterministic within-user M01 ranking (ascending: 1 = lowest volume).
    user_region_means: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    parsed_history: list[dict[str, Any]] = []

    for h in history_summary:
        uid = str(h["user_id"])
        reg = str(h["app_region_id"])
        wks = weekly_by_user_reg.get((uid, reg), [])
        non_break_wks = [w for w in wks if not _parse_bool_flag(w.get("break_overlap_flag"))]
        recent_4_wks = non_break_wks[-4:] if non_break_wks else []
        m01_4w_mean = (sum(int(w["m01_direct_working_sets"]) for w in recent_4_wks) / len(recent_4_wks)) if recent_4_wks else 0.0
        m02_4w_mean = (sum(int(w["m02_indirect_working_sets"]) for w in recent_4_wks) / len(recent_4_wks)) if recent_4_wks else 0.0
        latest_wk = non_break_wks[-1] if non_break_wks else (wks[-1] if wks else None)
        m01_latest = int(latest_wk["m01_direct_working_sets"]) if latest_wk else 0
        m02_latest = int(latest_wk["m02_indirect_working_sets"]) if latest_wk else 0

        enriched = {
            **h,
            "_non_break_wks": non_break_wks,
            "_m01_4w_mean": m01_4w_mean,
            "_m02_4w_mean": m02_4w_mean,
            "_m01_latest": m01_latest,
            "_m02_latest": m02_latest,
        }
        parsed_history.append(enriched)
        if _parse_opt_int(h.get("confirmed_qualifying_weeks")) is not None and int(h["confirmed_qualifying_weeks"]) >= config.attention_min_weeks:
            user_region_means[uid].append((m01_4w_mean, m02_4w_mean, reg))

    rank_lookup: dict[tuple[str, str], tuple[int, bool]] = {}
    for uid, items in user_region_means.items():
        # Deterministic sort: lowest direct 4w mean, then lowest indirect 4w mean, then app_region_id.
        items.sort(key=lambda t: (t[0], t[1], t[2]))
        m01_counts = defaultdict(int)
        for m01_v, _, _ in items:
            m01_counts[m01_v] += 1
        for idx_r, (m01_v, _, reg) in enumerate(items, start=1):
            rank_lookup[(uid, reg)] = (idx_r, m01_counts[m01_v] > 1)

    rule_rows: list[dict[str, Any]] = []
    coverage_rows: list[dict[str, Any]] = []
    lineage_rows: list[dict[str, Any]] = []

    for h in sorted(parsed_history, key=lambda r: (str(r["user_id"]), str(r["app_region_id"]))):
        uid = str(h["user_id"])
        reg = str(h["app_region_id"])
        as_of_date = str(h["as_of_date"])
        as_of_utc = str(h["as_of_utc"])
        qual_weeks = int(h["confirmed_qualifying_weeks"])
        cls_cov = _parse_opt_float(h.get("m14_set_classification_coverage"))
        glob_map_cov = _parse_opt_float(h.get("m14_working_mapping_coverage_global"))
        reg_worst_cov = _parse_opt_float(h.get("m14_region_worst_case_mapping_coverage"))
        reg_cov_status = str(h.get("m14_region_coverage_status", ""))
        cls_ok = _parse_bool_flag(h.get("m14_classification_gate_passed"))
        map_ok = _parse_bool_flag(h.get("m14_mapping_gate_passed")) and (reg_cov_status != "UNCERTAIN_UNMAPPED_EXERCISES")
        data_quality_passed = cls_ok and map_ok
        hist_4w_passed = qual_weeks >= config.attention_min_weeks
        hist_2w_passed = qual_weeks >= config.consistency_min_weeks

        active_injury = _parse_bool_flag(h.get("m13_active_injury_flag"))
        break_weeks = int(h.get("m13_break_weeks_8w") or 0)
        unlogged_gap = _parse_opt_int(h.get("m13_unlogged_gap_days"))
        target_sets = _parse_opt_int(h.get("m08_target_direct_sets"))
        cons_rate = _parse_opt_float(h.get("m08_consistency_rate"))
        rating_cat = str(h.get("m15_latest_rating") or "")
        if rating_cat:
            require(rating_cat in RATING_CATEGORIES, f"Unsupported rating_category {rating_cat!r}")
        rating_status = str(h.get("m15_rating_status") or "unknown")
        rating_age = _parse_opt_int(h.get("m15_rating_age_days"))

        injury_context_status = (
            "ACTIVE_INJURY_REPORTED"
            if active_injury
            else ("NO_ACTIVE_INJURY_IN_LOG" if interruption_events_supplied else "INJURY_STATUS_UNKNOWN_NO_LOG")
        )

        reasons: list[str] = []
        triggered: list[str] = []
        suppressed: list[str] = []

        # R1: Injury guard (highest priority)
        if active_injury:
            reasons.append("SUPPRESSED_INJURY_GUARD")
            suppressed.extend(["M10", "M11"])
        elif not interruption_events_supplied:
            reasons.append("INJURY_STATUS_UNKNOWN")

        # R2: Data sufficiency & coverage gates
        if not cls_ok:
            reasons.append("LOW_CLASSIFICATION_COVERAGE")
        if not map_ok:
            reasons.append("UNCERTAIN_OR_LOW_MAPPING_COVERAGE")
        if not hist_4w_passed:
            reasons.append("INSUFFICIENT_HISTORY_4W")
        if not (data_quality_passed and hist_4w_passed):
            if "M10" not in suppressed:
                suppressed.append("M10")
            if "M11" not in suppressed:
                suppressed.append("M11")

        # R3: Interruption / break context
        if break_weeks > 0:
            reasons.append("BREAK_CONTEXT_ACTIVE")
        if unlogged_gap is not None and unlogged_gap > 7:
            reasons.append("UNLOGGED_GAP_OBSERVED")

        # R4: User-configured target prerequisite
        if target_sets is None:
            reasons.append("MISSING_USER_TARGET")
            if "M10" not in suppressed:
                suppressed.append("M10")

        # Evaluate M10 (user-target attention gap)
        non_break_wks = h["_non_break_wks"]
        m10_shortfall: int | None = None
        if active_injury:
            m10_status = "SUPPRESSED"
        elif not (data_quality_passed and hist_4w_passed) or target_sets is None:
            m10_status = "UNAVAILABLE"
        else:
            n_req = config.undertrained_min_consecutive_weeks
            if len(non_break_wks) < n_req:
                m10_status = "UNAVAILABLE"
                reasons.append("INSUFFICIENT_NON_BREAK_WEEKS_M10")
            else:
                tail = non_break_wks[-n_req:]
                if all(int(w["m01_direct_working_sets"]) < target_sets for w in tail):
                    m10_status = "TRIGGERED"
                    m10_shortfall = target_sets - h["_m01_latest"]
                    triggered.append("M10")
                    reasons.append("OBSERVED_BELOW_USER_TARGET")
                else:
                    m10_status = "CLEAR"
                    reasons.append("USER_TARGET_SATISFIED")

        # Evaluate M11 (categorical weak-muscle priority)
        rank_val, rank_tied = rank_lookup.get((uid, reg), (None, False))
        if active_injury:
            m11_status = "SUPPRESSED"
        elif not (data_quality_passed and hist_4w_passed):
            m11_status = "ABSTAIN"
        elif rating_status in {"stale", "unknown"} or not rating_cat:
            m11_status = "ABSTAIN"
            reasons.append("RATING_STALE" if rating_status == "stale" else "RATING_MISSING")
        elif rating_cat == "strong":
            m11_status = "NOT_PRIORITY"
            reasons.append("STRONG_RATING_NO_VOLUME_REDUCTION")
        elif rating_cat == "average":
            m11_status = "NOT_PRIORITY"
            reasons.append("AVERAGE_RATING_NO_WEAK_PRIORITY")
        elif target_sets is None:
            m11_status = "ABSTAIN"
        elif m10_status == "TRIGGERED":
            m11_status = "TRIGGERED"
            triggered.append("M11")
            reasons.append("PRIORITY_ATTENTION_GAP")
            if rating_status == "aging":
                reasons.append("RATING_AGING_REMINDER")
        else:
            m11_status = "NOT_PRIORITY"
            reasons.append("WEAK_RATING_TARGET_SATISFIED")

        # Evaluate M08 consistency (2w gate) & R6 descriptive fallback
        if data_quality_passed and hist_2w_passed and target_sets is not None and cons_rate is not None:
            triggered.append("M08")
            if m11_status == "TRIGGERED" and cons_rate >= 0.5:
                reasons.append("CONFLICT_RESOLVED_BY_PRECEDENCE")

        rec_eligible = (not active_injury) and data_quality_passed and hist_4w_passed and (target_sets is not None)

        # Determine highest governing primary rule & overall status
        if active_injury:
            primary_rule = "R1_INJURY_GUARD"
            overall_status = "SUPPRESSED"
            evidence_tier = "OBSERVED"
            explanation = (
                f"Active injury recorded for {reg}; M10/M11 priority checks suppressed. "
                f"Observed recent 4w direct mean={h['_m01_4w_mean']:.2f} sets/wk (indirect={h['_m02_4w_mean']:.2f})."
            )
        elif not (data_quality_passed and hist_4w_passed):
            primary_rule = "R2_DATA_SUFFICIENCY"
            overall_status = "DESCRIPTIVE_ONLY" if (h["_m01_latest"] > 0 or h["_m02_latest"] > 0 or qual_weeks > 0) else "ABSTAIN"
            evidence_tier = "OBSERVED"
            explanation = (
                f"Descriptive fallback only for {reg} due to incomplete classification/mapping coverage or <{config.attention_min_weeks}w history. "
                f"Observed latest week direct={h['_m01_latest']}, indirect={h['_m02_latest']}."
            )
        elif target_sets is None:
            primary_rule = "R4_CONFIG_PREREQUISITE"
            overall_status = "DESCRIPTIVE_ONLY"
            evidence_tier = "OBSERVED"
            explanation = (
                f"No user-configured direct-set target for {reg}; target-based attention rules unavailable. "
                f"Observed 4w direct mean={h['_m01_4w_mean']:.2f}, indirect mean={h['_m02_4w_mean']:.2f}."
            )
        elif m11_status == "TRIGGERED":
            primary_rule = "R5_WEAK_MUSCLE_PRIORITY"
            overall_status = "TRIGGERED"
            evidence_tier = "SUBJECTIVE_RATING+USER_CONFIGURED+OBSERVED"
            explanation = (
                f"Review priority for {reg}: categorical rating is 'weak' ({rating_status}) and observed direct sets "
                f"({h['_m01_latest']} latest; 4w mean={h['_m01_4w_mean']:.2f}) are below user target ({target_sets})."
            )
        elif m10_status == "TRIGGERED":
            primary_rule = "R6_CONSISTENCY_AND_DESCRIPTIVE_FALLBACK"
            overall_status = "TRIGGERED"
            evidence_tier = "USER_CONFIGURED+OBSERVED"
            explanation = (
                f"Observed direct sets for {reg} ({h['_m01_latest']} latest) are below user-configured target ({target_sets}); "
                f"rating='{rating_cat or 'unknown'}' ({rating_status})."
            )
        else:
            primary_rule = "R6_CONSISTENCY_AND_DESCRIPTIVE_FALLBACK"
            overall_status = "DESCRIPTIVE_ONLY"
            evidence_tier = "OBSERVED+USER_CONFIGURED"
            explanation = (
                f"Descriptive summary for {reg}: user target ({target_sets}) satisfied or rating not priority "
                f"('{rating_cat or 'unknown'}', {rating_status}); 4w direct mean={h['_m01_4w_mean']:.2f}, indirect={h['_m02_4w_mean']:.2f}."
            )

        if break_weeks > 0 and primary_rule not in {"R1_INJURY_GUARD", "R2_DATA_SUFFICIENCY"}:
            explanation += f" Interruption context: {break_weeks} break week(s) excluded from trend denominators."

        low_text = explanation.lower()
        prohibited_ok = not any(phrase in low_text for phrase in PROHIBITED_PHRASES)
        require(prohibited_ok, f"Prohibited phrasing detected in explanation: {explanation}")

        reason_str = ";".join(dict.fromkeys(reasons))
        rule_rows.append(
            {
                "user_id": uid,
                "app_region_id": reg,
                "as_of_date": as_of_date,
                "as_of_utc": as_of_utc,
                "evaluation_window_weeks": config.attention_min_weeks,
                "primary_rule_id": primary_rule,
                "rule_priority_rank": RULE_PRECEDENCE.index(primary_rule) + 1,
                "overall_status": overall_status,
                "evidence_tier": evidence_tier,
                "data_quality_passed": data_quality_passed,
                "history_4w_passed": hist_4w_passed,
                "recommendation_eligible": rec_eligible,
                "m01_latest_direct_sets": h["_m01_latest"],
                "m02_latest_indirect_sets": h["_m02_latest"],
                "m01_4w_direct_mean": round(h["_m01_4w_mean"], 4),
                "m02_4w_indirect_mean": round(h["_m02_4w_mean"], 4),
                "m08_target_direct_sets": target_sets,
                "m08_consistency_rate": cons_rate,
                "m10_status": m10_status,
                "m10_shortfall_sets": m10_shortfall,
                "m11_status": m11_status,
                "within_user_m01_rank": rank_val,
                "within_user_rank_tied": rank_tied,
                "rating_category": rating_cat,
                "rating_status": rating_status,
                "rating_age_days": rating_age,
                "set_classification_coverage": cls_cov,
                "working_mapping_coverage_global": glob_map_cov,
                "region_worst_case_mapping_coverage": reg_worst_cov,
                "region_coverage_status": reg_cov_status,
                "injury_context_status": injury_context_status,
                "active_injury_flag": active_injury,
                "break_weeks_8w": break_weeks,
                "unlogged_gap_days": unlogged_gap,
                "triggered_rules": ";".join(triggered),
                "suppressed_rules": ";".join(suppressed),
                "reason_codes": reason_str,
                "explanation_text": explanation,
                "descriptive_fallback_available": True,
                "prohibited_claim_check": prohibited_ok,
                "rules_engine_version": VERSION,
                "parameter_version": config.parameter_version,
            }
        )
        coverage_rows.append(
            {
                "user_id": uid,
                "app_region_id": reg,
                "data_quality_passed": data_quality_passed,
                "history_4w_passed": hist_4w_passed,
                "recommendation_eligible": rec_eligible,
                "m10_status": m10_status,
                "m11_status": m11_status,
                "reason_codes": reason_str,
            }
        )
        lineage_rows.append(
            {
                "user_id": uid,
                "app_region_id": reg,
                "as_of_date": as_of_date,
                "source_catalogue_run_id": SOURCE_CATALOGUE_RUN_ID,
                "app_analytics_version": VERSION,
                "rules_engine_version": VERSION,
                "parameter_version": config.parameter_version,
            }
        )

    return {
        "muscle_rule_evaluations": rule_rows,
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
    app_config: Model3AppConfig,
    rules_config: Model3RulesConfig,
    overrides_csv: Path | None = None,
    ratings_csv: Path | None = None,
    targets_csv: Path | None = None,
    events_csv: Path | None = None,
) -> dict[str, Any]:
    """Run D4.2 analytics in-memory and stage D4.3 rules-engine release."""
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
    for extra in (SPEC_PATH, ISSUE_REGISTER_PATH, COMMON_PATH, APP_SCRIPT_PATH, Path(__file__).resolve()):
        require(extra.is_file(), f"Missing supporting file: {extra}")
        expected_hashes[extra] = sha256_file(extra)
    hashes_before = verify_input_checksums(expected_hashes)
    ledger.check_true("V01", "Input and catalogue SHA-256 digests verified", True, f"{len(expected_hashes)} files")

    cat_inv, region_map = load_catalogue_reference(catalogue_dir)
    _, raw_sets_in = load_csv_rows(workout_sets_csv, required_cols=REQUIRED_WORKOUT_COLS)
    raw_sets = [{**r, "_source_row": idx} for idx, r in enumerate(raw_sets_in, start=2)]
    _, raw_map = load_csv_rows(mapping_config_csv, required_cols=REQUIRED_MAPPING_COLS)
    raw_ov = load_csv_rows(overrides_csv)[1] if overrides_csv else None
    raw_rat = load_csv_rows(ratings_csv, required_cols=REQUIRED_RATING_COLS)[1] if ratings_csv else None
    raw_tgt = load_csv_rows(targets_csv, required_cols=REQUIRED_TARGET_COLS)[1] if targets_csv else None
    raw_evt = load_csv_rows(events_csv, required_cols=REQUIRED_EVENT_COLS)[1] if events_csv else None

    app_out = compute_model3_app_analytics(
        workout_sets=raw_sets,
        mapping_configs=raw_map,
        catalogue_involvements=cat_inv,
        region_map=region_map,
        config=app_config,
        mapping_overrides=raw_ov,
        muscle_ratings=raw_rat,
        user_muscle_targets=raw_tgt,
        interruption_events=raw_evt,
    )
    rules_out = evaluate_model3_rules(
        weekly_stimulus=app_out["muscle_weekly_stimulus"],
        history_summary=app_out["muscle_history_summary"],
        config=rules_config,
        interruption_events_supplied=(events_csv is not None),
    )

    ledger.check("V02", "Rule rows match history summary count", len(app_out["muscle_history_summary"]), len(rules_out["muscle_rule_evaluations"]))
    ledger.check_true("V03", "Zero prohibited claims or blocked columns", all(not (set(cols) & set(BLOCKED_OR_DEFERRED_IDS)) for cols in SCHEMAS.values()), "0 blocked columns")

    feature_def_rows = [
        ["M10_user_target_gap", "B", "user_region", "Compare non-break M01 against user_target_direct_sets_per_week (>=4w)", "active_conditional", "Requires explicit user target; no universal scientific threshold"],
        ["M11_weak_priority", "B", "user_region", "weak rating (0-28d) + M10 below user target + R1-R3 clear", "active_conditional", "Categorical weak/average/strong only; strong never reduces volume"],
        ["R1_to_R6_precedence", "A/B", "user_region", "R1_INJURY_GUARD > R2_DATA_SUFFICIENCY > R3_INTERRUPTION > R4_CONFIG > R5_WEAK > R6_FALLBACK", "active", "Preserves descriptive fallback when recommendations abstain"],
        ["M03/M04/M12/M16", "B/D", "-", "Fractional sets, RIR sets, Model 1 overload, optimal-volume bands", "disabled_deferred_blocked", "Excluded from D4.3 outputs"],
    ]

    reg_rows = load_model3_issue_register(ISSUE_REGISTER_PATH)
    issue_rows = [[r["issue_id"], r["status"], r["resolution"] or r["safe_handling"], r["evidence_reference"]] for r in reg_rows]
    issue_rows.append(["APP-SCHEMA-CONTRACT", "open", "Awaits verified Flutter/Supabase export and taxonomy.", SPEC_PATH.name])

    row_counts: dict[str, int] = {}
    for tbl in ("muscle_rule_evaluations", "coverage_eligibility", "lineage"):
        row_counts[tbl] = write_csv_table(stage / f"{tbl}.csv", SCHEMAS[tbl], _dict_rows_to_tuples(rules_out[tbl], SCHEMAS[tbl]))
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
        "specification": "Model3_Rules_Engine_Spec_v1.0.md",
        "specification_version": SPEC_VERSION,
        "utc": datetime.now(timezone.utc).isoformat(),
        "inputs_sha256_before_and_after": hashes_after,
        "counts": {"rule_evaluations": row_counts["muscle_rule_evaluations"]},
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
    app_config: Model3AppConfig,
    rules_config: Model3RulesConfig,
    overrides_csv: Path | None = None,
    ratings_csv: Path | None = None,
    targets_csv: Path | None = None,
    events_csv: Path | None = None,
    overwrite: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute staged Model 3 rules engine release against explicit real export CSVs."""
    require(workout_sets_csv.is_file(), f"Missing --workout-sets-csv: {workout_sets_csv}")
    require(mapping_config_csv.is_file(), f"Missing --mapping-config-csv: {mapping_config_csv}")
    require(catalogue_dir.is_dir(), f"Missing --catalogue-dir: {catalogue_dir}")
    protected = [workout_sets_csv.parent, catalogue_dir, BASE / "raw", BASE / "processed", ROOT / "docs", ROOT / "scripts"]
    owned = {f"{t}.csv" for t in SCHEMAS} | {"release_manifest.json", "release_manifest.sha256"}
    return publish_staged_release(
        output_dir,
        lambda stage: build_release(
            stage,
            workout_sets_csv=workout_sets_csv,
            mapping_config_csv=mapping_config_csv,
            catalogue_dir=catalogue_dir,
            app_config=app_config,
            rules_config=rules_config,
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
        lock_prefix="m3-rules-d4",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--workout-sets-csv", type=Path, required=True, help="Explicit path to workout_sets.csv")
    parser.add_argument("--mapping-config-csv", type=Path, required=True, help="Explicit path to exercise_mapping_config.csv")
    parser.add_argument("--catalogue-dir", type=Path, default=CATALOGUE_DIR_DEFAULT, help="Path to D4.1 catalogue directory")
    parser.add_argument("--output-dir", type=Path, default=BASE / "features" / "Model3_Rules_Engine" / "v1.0", help="Target output directory")
    parser.add_argument("--as-of-utc", required=True, help="Causal cutoff ISO-8601 UTC timestamp")
    parser.add_argument("--as-of-date", required=True, help="Causal local evaluation date YYYY-MM-DD")
    parser.add_argument("--overrides-csv", type=Path, default=None, help="Optional mapping overrides CSV")
    parser.add_argument("--ratings-csv", type=Path, default=None, help="Optional muscle_ratings.csv")
    parser.add_argument("--targets-csv", type=Path, default=None, help="Optional user_muscle_targets.csv")
    parser.add_argument("--events-csv", type=Path, default=None, help="Optional interruption_events.csv")
    parser.add_argument("--dry-run", action="store_true", help="Validate in temporary staging without publishing")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing Model3_Rules_Engine v1.0 release")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        as_of_utc = _parse_iso_dt_utc(args.as_of_utc)
        as_of_date = _parse_iso_date(args.as_of_date)
        require(as_of_utc is not None and as_of_date is not None, "Invalid --as-of-utc or --as-of-date")
        manifest = run(
            workout_sets_csv=args.workout_sets_csv,
            mapping_config_csv=args.mapping_config_csv,
            output_dir=args.output_dir,
            catalogue_dir=args.catalogue_dir,
            app_config=Model3AppConfig(as_of_utc=as_of_utc, as_of_date=as_of_date),
            rules_config=Model3RulesConfig(),
            overrides_csv=args.overrides_csv,
            ratings_csv=args.ratings_csv,
            targets_csv=args.targets_csv,
            events_csv=args.events_csv,
            overwrite=args.overwrite,
            dry_run=args.dry_run,
        )
        print(f"Published {manifest['run_id']} to {args.output_dir}: rules={manifest['counts']['rule_evaluations']}.")
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        logging.error("[FAIL] %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
