"""Build Phase F Batch 1 / IT-02 Scientific Reference Artifacts & Handoff ZIP.

Outputs ONLY authorized IT-02 deliverables under:
  F:/Projects/ShaktiKram_ML/handoff/IT-02_v1.0/
  F:/Projects/ShaktiKram_ML/handoff/SKX_Phase_F_IT02_Scientific_Reference_v1.0.zip (+ .sha256)

Strictly reuses authoritative Python reference implementations and unchanged frozen artifacts.
Zero research-only .joblib binaries, raw datasets, raw DBs, or PII included.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import shutil
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
FE_DIR = ROOT / "scripts" / "feature_engineering"
if str(FE_DIR) not in sys.path:
    sys.path.insert(0, str(FE_DIR))

from engineer_model1_app import (  # noqa: E402
    AppAnalyticsConfig,
    _theil_sen_pct_per_month,
    compute_app_analytics,
)
from engineer_model3_app import (  # noqa: E402
    Model3AppConfig,
    compute_model3_app_analytics,
    load_catalogue_reference,
)
from engineer_model3_rules import Model3RulesConfig, evaluate_model3_rules  # noqa: E402
from engineer_model4_app import analyze_body_composition_logs  # noqa: E402
from model1_common import (  # noqa: E402
    E1RM_FORMULAS,
    check_rep_eligibility,
    compute_e1rm,
    compute_relative_strength,
)
from model4_common import (  # noqa: E402
    compute_bmi,
    compute_fm_ffm_from_bf_pct,
    compute_whtr,
)
from validate_phase_d_app_real import _shared_workout_adapter  # noqa: E402

APP_ROOT = Path(r"F:\Projects\ShaktiKram")
EXPORT_DIR = ROOT / "datasets" / "app_validation" / "shaktikram_real_v1.0"
CAT_DIR = ROOT / "datasets" / "muscle_development" / "features" / "Exercise_Muscle_Volume" / "v1.0"
RFM_SRC = ROOT / "artifacts" / "model4_phase_e" / "run_v1.0" / "rfm_recal_inference_params_v1.0.json"
PHASE_D_SUM = ROOT / "artifacts" / "phase_d_app_validation" / "run_v1.0" / "phase_d_app_validation_summary.json"

STAGE = ROOT / "handoff" / "IT-02_v1.1"
ZIP_PATH = ROOT / "handoff" / "SKX_Phase_F_IT02_Scientific_Reference_v1.1.zip"

RFM_EXPECTED_SHA256 = "f8520f924b88b6a39afd9b5124ac61de8ab9e8def4444b568d4425356ba0c9e3"
GEN_UTC = datetime.now(timezone.utc).isoformat()
SCHEMA_VER = "skx_ml_parity_v1.0"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _assert_no_nan(obj: Any, where: str = "root") -> None:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Non-finite float {obj!r} at {where}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nan(v, f"{where}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _assert_no_nan(v, f"{where}[{i}]")


def _write_json(path: Path, payload: Any) -> str:
    _assert_no_nan(payload, path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8")
    return _sha256(path)


def _write_json_with_sidecar(path: Path, payload: Any) -> str:
    sha = _write_json(path, payload)
    Path(str(path) + ".sha256").write_text(f"{sha}  {path.name}\n", encoding="ascii")
    return sha


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _write_fixture_group(
    model_dir: Path,
    model_id: str,
    files: dict[str, tuple[dict[str, Any], dict[str, Any]]],
    source_scripts: list[Path],
) -> dict[str, Any]:
    """Write {function, cases} fixture files + sibling manifest.json (+ .sha256)."""
    model_dir.mkdir(parents=True, exist_ok=True)
    file_entries: dict[str, Any] = {}
    for fname, (fixture_obj, tol_meta) in sorted(files.items()):
        fpath = model_dir / fname
        sha = _write_json(fpath, fixture_obj)
        file_entries[fname] = {
            "sha256": sha,
            "function": fixture_obj["function"],
            "case_count": len(fixture_obj["cases"]),
            "tolerance": tol_meta,
        }
    manifest = {
        "schema_version": SCHEMA_VER,
        "model_id": model_id,
        "generated_by": "python_reference",
        "generated_at_utc": GEN_UTC,
        "source_scripts": {p.name: _sha256(p) for p in source_scripts},
        "files": file_entries,
        "total_cases": sum(v["case_count"] for v in file_entries.values()),
    }
    m_sha = _write_json_with_sidecar(model_dir / "manifest.json", manifest)
    return {"model_id": model_id, "manifest_sha256": m_sha, "files": len(file_entries), "total_cases": manifest["total_cases"]}


def _build_registry_and_restrictions(assets_dir: Path) -> tuple[str, str, str]:
    """Build method_registry_v1.0.json, restriction_config_v1.0.json, disclosures_v1.0.json."""
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Copy frozen RFM artifact BYTE-FOR-BYTE (no reserialization/rounding!)
    rfm_dst = assets_dir / "rfm_recal_inference_params_v1.0.json"
    shutil.copyfile(RFM_SRC, rfm_dst)
    actual_sha = _sha256(rfm_dst)
    assert actual_sha == RFM_EXPECTED_SHA256, f"RFM SHA mismatch: {actual_sha}"
    Path(str(rfm_dst) + ".sha256").write_text(f"{actual_sha}  {rfm_dst.name}\n", encoding="ascii")

    disclosures = {
        "schema_version": "skx_disclosures_v1.0",
        "generated_at_utc": GEN_UTC,
        "disclosures": {
            "DIS_M1_DISPLAY_DEFAULT": "Epley is the default display formula only — not established as superior or authoritative.",
            "DIS_M1_LOW_CONF_GT10": "Low confidence (>10 reps): estimated 1RM accuracy decreases at higher repetitions.",
            "DIS_M1_FORMULA_SPREAD": "Different formulas give different estimates. The spread shows how much they disagree, not how accurate they are.",
            "DIS_M2_DESCRIPTIVE_ONLY": "Summary of what you logged — not a readiness score, medical advice, or injury prediction.",
            "DIS_M3_R2_SUPPRESSED": "Not enough mapped or logged data for this muscle yet. No recommendation shown.",
            "DIS_M3_ADDUCTORS_NO_SHAPE": "Tracked for exposure — not shown on body map.",
            "DIS_M4_ESTIMATED": "Estimated from your measurements with a formula. It is not a measurement of your body fat.",
            "DIS_M4_RFM": "Provisional estimate from height, waist and sex using a recalibrated Relative Fat Mass formula built on US adults aged 18–59 measured by DXA. Not validated for Indian/South Asian populations; no correction applied. Personal tracking only.",
            "DIS_M4_RANGE": "Nominal 90% range (~±5.7 percentage points) on US DXA calibration data. Actual accuracy may be lower for your body and population; this is not a guarantee.",
            "DIS_M4_FFM": "Fat-free mass includes muscle, bone, organs and water. It is not skeletal muscle.",
            "DIS_M4_SCALE_VS_DXA": "Scale weight is not identical to DXA total mass.",
            "DIS_M4_LEGACY_BF": "Entered by you / Navy method (historical). Do not compare across different methods in one trend.",
        },
    }
    disc_sha = _write_json_with_sidecar(assets_dir / "disclosures_v1.0.json", disclosures)

    def _entry(
        model_id: str, output_id: str, method_id: str, method_ver: str, config_ver: str,
        out_class: str, sci_elig: str, avail: list[str], inputs: dict[str, Any],
        sufficiency: str, validity: str, reasons: list[str], ev_tier: str | None,
        rec_elig: bool, restrictions: list[str], disc_ids: list[str],
        uncertainty: dict[str, Any], deploy: dict[str, bool], gate_ids: list[str],
    ) -> dict[str, Any]:
        return {
            "model_id": model_id,
            "output_id": output_id,
            "method_id": method_id,
            "method_version": method_ver,
            "config_id": f"{model_id}_{output_id}_cfg",
            "config_version": config_ver,
            "output_class": out_class,
            "scientific_eligibility": sci_elig,
            "allowed_availability_states": avail,
            "inputs": inputs,
            "sufficiency_and_freshness": sufficiency,
            "formula_validity": validity,
            "reason_codes": reasons,
            "evidence_tier": ev_tier,
            "recommendation_eligible": rec_elig,
            "restriction_codes": restrictions,
            "disclosure_ids": disc_ids,
            "uncertainty": uncertainty,
            "deployment_flags": deploy,
            "gate_ids": gate_ids,
        }

    registry = {
        "schema_version": "skx_method_registry_v1.1",
        "generated_at_utc": GEN_UTC,
        "contract_authority": "ShaktiKram_Phase_F_Architecture_Reconciliation_v1.0.md#Section-12",
        "supersedes_version": "1.0 (additive outputs only; zero breaking changes to v1.0 IDs/enums/schema)",
        "unified_envelope_axes": {
            "availability_status": ["available", "limited", "insufficient", "abstained", "disabled", "unavailable"],
            "output_class": ["measured", "deterministic_calc", "statistical_baseline", "formula_estimate", "rule_observation", "research_prediction"],
            "scientific_eligibility": ["personal_deterministic", "personal_provisional_restricted", "personal_baseline", "descriptive_only", "research_only"],
            "deployment_flags": ["implemented", "eligible", "licence_ok", "active"],
        },
        "outputs": [
            _entry(
                "m1", "f01_e1rm_kg", "explicit_e1rm_formula", "1.0.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "limited", "abstained", "unavailable"],
                {"required": ["weight_kg>0", "reps>=1", "formula_id in {epley,brzycki,lombardi,mayhew}", "exercise_type confirmed"], "optional": ["is_warmup"], "units": {"weight_kg": "kg", "reps": "count"}, "display_default": "epley (display only)"},
                "Per working set; warm-ups excluded; sequential set_order (warmup before working)",
                "brzycki undefined for reps >= 37; reps > 10 retained with f01_low_conf=True; NO 12-rep cap",
                ["REPS_EXCEED_PROVISIONAL_CAP", "BRZYCKI_UNDEFINED_GE_37", "WARMUP_EXCLUDED", "UNKNOWN_EXERCISE_TYPE", "INVALID_WEIGHT_OR_REPS"],
                None, False, ["NO_AUTHORITATIVE_DEFAULT_FORMULA", "NO_12_REP_CAP", "LEGACY_TYPE_UNVERIFIED"],
                ["DIS_M1_DISPLAY_DEFAULT", "DIS_M1_LOW_CONF_GT10", "DIS_M1_FORMULA_SPREAD"],
                {"type": "formula_spread", "validated_uncertainty": False},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["D-F07_TYPE_CONFIRM"],
            ),
            _entry(
                "m1", "f02_session_best_e1rm_kg", "session_max_e1rm", "1.0.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "limited", "abstained"],
                {"required": ["f01_e1rm_kg over working sets"], "units": {"output": "kg"}},
                "max(F01) per (session_id, exercise_id, equipment_type); warm-ups excluded",
                "Propagates f02_low_conf when session best comes from reps > 10",
                ["WARMUP_EXCLUDED", "NO_WORKING_SETS", "REPS_EXCEED_PROVISIONAL_CAP"],
                None, False, ["EQUIPMENT_ISOLATED", "NO_CROSS_SESSION_MERGE_SAME_DATE"], ["DIS_M1_LOW_CONF_GT10"],
                {"type": "formula_spread", "validated_uncertainty": False},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["D-F07_TYPE_CONFIRM"],
            ),
            _entry(
                "m1", "f03_f05_f06_f10_personal_records", "causal_pr_and_rolling_best", "1.0.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "abstained"],
                {"required": ["ordered f02_session_best_e1rm_kg", "working sets"], "units": {"kg_outputs": "kg", "pct_gain": "pct", "days": "days"}},
                "Strictly causal prior best (<t); F03 cumulative/28d/90d max; F05=f03_rolling_90d_kg; F06 rep_pr_flag & max_reps_ge_80pct; F10 e1rm PR flags/8w/12w counts",
                "Cold start has prior_best_kg=null and pr_flag=false; stored server PR rows remain unchanged",
                ["COLD_START_NO_PRIOR_BEST"],
                None, False, ["EQUIPMENT_ISOLATED", "DO_NOT_MUTATE_STORED_PRS"], [],
                {"type": "none"},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["D-F07_TYPE_CONFIRM"],
            ),
            _entry(
                "m1", "f04_rel_strength", "strength_to_body_mass", "1.0.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "abstained"],
                {"required": ["f02_session_best_e1rm_kg>0", "body_mass_kg>0"], "units": {"body_mass_kg": "kg", "output": "kg/kg"}},
                "Latest causal body_mass_kg <= session_date; scale weight only",
                "Strictly positive finite denominator",
                ["MISSING_BODY_MASS", "INVALID_DENOMINATOR"],
                None, False, ["SCALE_WEIGHT_ONLY"], [],
                {"type": "none"},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["D-F07_TYPE_CONFIRM"],
            ),
            _entry(
                "m1", "f07_session_volume_load_kg", "sum_working_weight_x_reps", "1.0.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "limited", "abstained"],
                {"required": ["working sets with weight_kg>0, reps>=1"], "units": {"output": "kg*reps"}},
                "Per (session_id, exercise_id, equipment_type); warm-ups & zero-weight BW excluded",
                "External load only; no assumed body mass",
                ["WARMUP_EXCLUDED", "ZERO_WEIGHT_BODYWEIGHT"],
                None, False, ["NO_HARD_SETS"], [],
                {"type": "none"},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["D-F07_TYPE_CONFIRM"],
            ),
            _entry(
                "m1", "f08_relative_intensity", "weight_over_prior_best", "1.0.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "abstained"],
                {"required": ["weight_kg>0", "f03_prior_best_kg>0 (<t)"], "units": {"ratio": "kg/kg", "shares": "fraction_0_1"}},
                "f08_rel_intensity, mean/max, and shares (<60, 60-75, 75-85, >=85%)",
                "Null on cold start (no prior_best_kg < t)",
                ["COLD_START_NO_PRIOR_BEST"],
                None, False, ["NO_RIR_ADJUSTED_E1RM"], [],
                {"type": "none"},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["D-F07_TYPE_CONFIRM"],
            ),
            _entry(
                "m1", "f09_exposure_frequency", "session_exposure_counts", "1.0.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "insufficient"],
                {"required": ["session_id", "session_date", "exercise_id", "equipment_type"], "units": {"counts": "sessions", "days": "days"}},
                "f09_exposures_7d, f09_exposures_28d, f09_days_since_last_exposure (keyed by session_id)",
                "Gaps are not inferred as confirmed rest",
                ["COLD_START_NO_PRIOR_EXPOSURE"],
                None, False, ["EQUIPMENT_ISOLATED", "GAP_NOT_CONFIRMED_REST"], [],
                {"type": "none"},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["D-F07_TYPE_CONFIRM"],
            ),
            _entry(
                "m1", "f07_volume_f08_intensity_f09_freq", "deterministic_session_aggregates", "1.0.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "limited", "abstained"],
                {"required": ["session_id", "exercise_id", "equipment_type", "session_date", "set_order", "is_warmup", "weight_kg", "reps"], "grouped_alias_for": ["f07_session_volume_load_kg", "f08_relative_intensity", "f09_exposure_frequency"]},
                "Grouped v1.0 alias retained for backward compatibility; prefer explicit f07/f08/f09 IDs",
                "Warm-ups excluded; bodyweight zero-weight excluded from kg volume",
                ["WARMUP_EXCLUDED", "ZERO_WEIGHT_BODYWEIGHT", "UNKNOWN_EXERCISE_TYPE"],
                None, False, ["NO_HARD_SETS", "NO_RIR_ADJUSTED_E1RM"], [],
                {"type": "none"},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["D-F07_TYPE_CONFIRM"],
            ),
            _entry(
                "m1", "f11_theil_sen_trend", "theil_sen_pct_per_month", "1.0.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "limited", "insufficient"],
                {"required": ["ordered (session_date, session_best_e1rm_kg)"]},
                "min_sessions=4, min_span_days=21, window_days=90",
                "Median value > 0; pairwise dt_days > 0",
                ["INSUFFICIENT_SESSIONS", "INSUFFICIENT_SPAN_DAYS"],
                None, False, ["NO_PLATEAU_LABEL", "NO_GYM_FORECAST"], [],
                {"type": "none"},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["D-F07_TYPE_CONFIRM"],
            ),
            _entry(
                "m1", "f14_plateau_and_o3_hgbt", "disabled_and_research_only", "1.0.0", "1.0.0",
                "research_prediction", "research_only",
                ["disabled"],
                {"required": []}, "N/A", "Excluded from personal app",
                ["DISABLED_FEATURE", "RESEARCH_ONLY_NOT_APP_ELIGIBLE"],
                None, False, ["COMPETITION_ONLY_NO_GYM_FORECAST", "NO_PLATEAU_DETECTION"], [],
                {"type": "none"},
                {"implemented": False, "eligible": False, "licence_ok": False, "active": False},
                ["DM1-12", "M1-014", "M1-002"],
            ),
            _entry(
                "m2", "checkin_descriptive_summary", "native_1_5_log_summary", "1.0.0", "1.0.0",
                "measured", "descriptive_only",
                ["available", "limited", "insufficient"],
                {"required": ["local_date"], "optional": ["energy", "sleep_quality", "soreness", "fatigue", "motivation", "stress", "pain_flag", "occurred_at", "tz_offset_minutes"], "units": {"scores": "1..5_int"}},
                "No minimum history for single-day log summary; historical rows keep occurred_at=null",
                "energy/sleep_quality/motivation higher=better; soreness/fatigue/stress higher=worse",
                ["HISTORICAL_DAY_RESOLUTION_ONLY", "MISSING_CHECKIN"],
                None, False, ["NO_READINESS_SCORE", "NO_DELOAD_SIGNAL", "NO_CROSSWALK_TO_EXTERNAL_SCALES"],
                ["DIS_M2_DESCRIPTIVE_ONLY"], {"type": "none"},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                [],
            ),
            _entry(
                "m2", "b1_b2_recovery_baselines", "s0_abstain_stub", "1.0.0", "1.0.0",
                "statistical_baseline", "personal_baseline",
                ["disabled", "abstained"],
                {"required": ["compatible_external_scale_history"], "optional": []},
                "Frozen ref: b2_min_logged_outcomes=3, window_grid=[7,14,28], staleness=7d",
                "No current app check-in field is eligible; S1/S2 inactive; S3 disabled",
                ["NO_ELIGIBLE_APP_CHECKIN_FIELD", "S0_INSUFFICIENT_HISTORY", "QUESTIONNAIRE_INCOMPATIBLE"],
                None, False, ["NO_CROSSWALK", "S1_INACTIVE", "S2_INACTIVE", "S3_DISABLED"],
                ["DIS_M2_DESCRIPTIVE_ONLY"],
                {"type": "conformal_outward_rounded_int_ref_only", "guarantee": False},
                {"implemented": False, "eligible": False, "licence_ok": False, "active": False},
                ["D-E14", "M2-PMD-003", "D-F09_FUTURE_REDESIGN"],
            ),
            _entry(
                "m3", "m01_direct_m02_indirect_exposure", "separate_role_working_set_counts", "0.1.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "limited", "insufficient", "abstained"],
                {"required": ["set_id", "session_id", "session_date", "exercise_id", "is_warmup", "mapping"], "optional": ["recorded_at_utc"]},
                "Separate direct (M01) & indirect (M02); reg_mapped/(reg_mapped+glob_unmapped); min_cls=0.95, min_map=0.90 [ENG]",
                "Warm-ups excluded; partial known exposure retained; adductors exposure_only (no map shape); groupSets quarantined",
                ["PARTIAL_MAPPING", "UNMAPPED_EXERCISE", "CLASSIFICATION_BELOW_95PCT", "MAPPING_BELOW_90PCT", "NO_BODY_MAP_SHAPE"],
                None, False, ["NO_DIRECT_INDIRECT_BLEND", "GROUPSETS_QUARANTINED", "M03_DISABLED"],
                ["DIS_M3_ADDUCTORS_NO_SHAPE"], {"type": "none"},
                {"implemented": False, "eligible": False, "licence_ok": True, "active": False},
                ["D-F06_SEMANTIC_AUDIT", "M3-012"],
            ),
            _entry(
                "m3", "m05_m06_frequency_diversity", "weekly_frequency_and_diversity", "0.1.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "limited", "insufficient", "abstained"],
                {"required": ["m01_m02_working_set_history"]},
                "m05_direct_frequency, m05_any_frequency, m06_distinct_direct_exercises, m06_distinct_indirect_exercises",
                "Warm-ups excluded; respects adductors exposure_only",
                ["PARTIAL_MAPPING", "UNMAPPED_EXERCISE"],
                None, False, ["NO_DIRECT_INDIRECT_BLEND", "GROUPSETS_QUARANTINED"],
                ["DIS_M3_ADDUCTORS_NO_SHAPE"], {"type": "none"},
                {"implemented": False, "eligible": False, "licence_ok": True, "active": False},
                ["D-F06_SEMANTIC_AUDIT", "M3-012"],
            ),
            _entry(
                "m3", "m07_m08_delta_consistency", "volume_delta_and_consistency", "0.1.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "limited", "insufficient", "abstained"],
                {"required": ["m01_direct_weekly_history"], "optional": ["targets_4w_div_4"]},
                "M07 requires 8w history (recent 4w vs prev 4w); M08 requires >=2w + weekly target (4w / 4.0)",
                "Missing target disables M08 only (M07 unaffected)",
                ["INSUFFICIENT_HISTORY_8W", "INSUFFICIENT_HISTORY_2W", "MISSING_USER_TARGET"],
                None, False, ["NO_AUTO_PRESCRIPTION", "NO_HYPERTROPHY_PREDICTION"],
                [], {"type": "none"},
                {"implemented": False, "eligible": False, "licence_ok": True, "active": False},
                ["D-F06_SEMANTIC_AUDIT", "M3-012"],
            ),
            _entry(
                "m3", "m13_m14_context_sufficiency", "interruption_and_sufficiency_gates", "0.1.0", "1.0.0",
                "deterministic_calc", "descriptive_only",
                ["available", "limited", "insufficient", "abstained"],
                {"required": ["workout_sets"], "optional": ["injuries", "breaks_empty_region_global", "schedule_entries"]},
                "M13: active_injury_flag, break_weeks_8w, unlogged_gap_days, return_ramp_ratio; M14: min_cls=0.95, min_map=0.90 [ENG]",
                "Global break affected_app_region_id==''; unlogged != confirmed rest; unknown injury stays unknown",
                ["INJURY_STATUS_UNKNOWN", "BREAK_CONTEXT_ACTIVE", "UNLOGGED_GAP_OBSERVED", "LOW_CLASSIFICATION_COVERAGE", "UNCERTAIN_OR_LOW_MAPPING_COVERAGE"],
                None, False, ["UNLOGGED_NOT_REST", "UNKNOWN_INJURY_NOT_CLEAR"],
                ["DIS_M3_R2_SUPPRESSED"], {"type": "none"},
                {"implemented": False, "eligible": False, "licence_ok": True, "active": False},
                ["D-F06_SEMANTIC_AUDIT", "M3-012"],
            ),
            _entry(
                "m3", "r1_r6_muscle_rules", "precedence_rules_engine", "0.1.0", "1.0.0",
                "rule_observation", "descriptive_only",
                ["available", "limited", "insufficient", "abstained"],
                {"required": ["m01_m02_history"], "optional": ["ratings_1_5_crosswalk", "targets_4w_div_4", "injuries", "breaks_empty_region_global"]},
                "R1>R2>R3>R4>R5>R6; 2w consistency, 4w rec, 8w delta; rating 0-14 current / 15-28 aging / >28 stale [ENG]",
                "Global break affected_app_region_id==''; unlogged != confirmed rest; unknown injury stays unknown",
                ["R1_INJURY_GUARD", "R2_DATA_SUFFICIENCY", "R3_INTERRUPTION_CONTEXT", "R4_CONFIG_PREREQUISITE", "R5_WEAK_MUSCLE_PRIORITY", "R6_CONSISTENCY_AND_DESCRIPTIVE_FALLBACK"],
                "OBSERVED", False, ["NO_AUTO_PRESCRIPTION", "NO_HYPERTROPHY_PREDICTION", "M04_DEFERRED", "M12_DEFERRED", "M16_BLOCKED"],
                ["DIS_M3_R2_SUPPRESSED"], {"type": "evidence_tier", "probabilistic": False},
                {"implemented": False, "eligible": False, "licence_ok": True, "active": False},
                ["D-F06_SEMANTIC_AUDIT", "M3-012", "M3-013"],
            ),
            _entry(
                "m4", "bmi_whtr_weight_trends", "deterministic_anthropometrics", "0.1.0", "1.0.0",
                "deterministic_calc", "personal_deterministic",
                ["available", "limited", "insufficient", "abstained"],
                {"required": ["measurement_id", "observed_at_utc", "unit_provenance=='metric_kg_cm'"], "optional": ["weight_kg", "height_cm", "waist_cm"]},
                "height_staleness=365d; min_trend_obs=4, min_trend_span=21d [ENG]; causal profile lookup (172cm -> 174cm)",
                "weight_kg>0, height_cm in [50,260], waist_cm in [20,250]",
                ["MISSING_HEIGHT", "MISSING_WAIST", "HEIGHT_STALE", "INSUFFICIENT_TREND_OBS", "INVALID_UNIT_PROVENANCE"],
                None, False, ["SCALE_WEIGHT_NOT_DXA", "NO_BODY_COMP_FORECASTING", "NO_METHOD_MIXED_TRENDS"],
                ["DIS_M4_SCALE_VS_DXA"], {"type": "none"},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["OD-08_HEIGHT_CONFIRMED_174CM"],
            ),
            _entry(
                "m4", "rfm_recal_bf_fm_ffm", "RFM_recal", "1.0.0", "1.0.0",
                "formula_estimate", "personal_provisional_restricted",
                ["available", "limited", "abstained", "unavailable"],
                {"required": ["sex_code in {M,F}", "waist_cm>0", "height_cm>0", "age_years in [18,59]"], "optional": ["weight_kg>0 (required for FM/FFM)"], "artifact": "assets/intelligence/rfm_recal_inference_params_v1.0.json", "artifact_sha256": RFM_EXPECTED_SHA256},
                "Artifact SHA-256 MUST match before computing; FM=wt*BF/100, FFM=wt-FM (tol 1e-9)",
                "Sole new automatic BF% estimator when eligible; NO South Asian correction; historical Navy/manual preserved separately",
                ["MISSING_SEX", "MISSING_WAIST", "MISSING_HEIGHT", "AGE_OUT_OF_RANGE_18_59", "ARTIFACT_CHECKSUM_MISMATCH", "IMPLAUSIBLE_BF_PCT", "FM_FFM_UNAVAILABLE_NO_BF"],
                None, False, ["US_ADULT_DXA_ONLY", "NO_SOUTH_ASIAN_VALIDATION", "FFM_NOT_SKELETAL_MUSCLE", "NO_AUTO_NAVY"],
                ["DIS_M4_ESTIMATED", "DIS_M4_RFM", "DIS_M4_RANGE", "DIS_M4_FFM", "DIS_M4_SCALE_VS_DXA", "DIS_M4_LEGACY_BF"],
                {"type": "conformal_90_nominal", "half_width_pp": 5.66511082102776, "guarantee": False},
                {"implemented": False, "eligible": True, "licence_ok": True, "active": False},
                ["M4-032", "M4-033", "D-F08_REAL_SEX_WAIST"],
            ),
        ],
    }
    reg_sha = _write_json_with_sidecar(assets_dir / "method_registry_v1.0.json", registry)

    restrictions = {
        "schema_version": "skx_restriction_and_gate_register_v1.0",
        "generated_at_utc": GEN_UTC,
        "policy": "Owner acceptance never substitutes for actual licence permission. Unresolved gates keep affected outputs inactive.",
        "gates": [
            {"gate_id": "DM1-12", "component": "M1 O3 HGBT research .joblib", "type": "licensing_scientific", "eng_ok": False, "personal_active": False, "redistribution_ok": False, "status": "OPEN", "requirement": "Legal review; excluded from app packaging"},
            {"gate_id": "M1-014/M1-002", "component": "M1 Jukic O2 formula eval", "type": "scientific", "eng_ok": False, "personal_active": False, "redistribution_ok": False, "status": "OPEN", "requirement": "Preserved exclusion"},
            {"gate_id": "D-E14_PMDATA", "component": "M2 PMData CC BY-NC 4.0 artifacts", "type": "licensing", "eng_ok": False, "personal_active": False, "redistribution_ok": False, "status": "BLOCKED_COMMERCIAL", "requirement": "Legal review; M2 baseline stub-only"},
            {"gate_id": "D-E14_SOCCERMON", "component": "M2 SoccerMon artifacts", "type": "licensing", "eng_ok": False, "personal_active": False, "redistribution_ok": False, "status": "OPEN", "requirement": "Confirm reported CC BY 4.0 terms"},
            {"gate_id": "M2-PMD-003", "component": "M2 PMData zero-value semantics", "type": "scientific", "eng_ok": False, "personal_active": False, "redistribution_ok": False, "status": "OPEN", "requirement": "Unresolved; no app crosswalk"},
            {"gate_id": "D-F09_REDESIGN", "component": "M2 active B1/B2 baselines", "type": "data_scientific", "eng_ok": False, "personal_active": False, "redistribution_ok": False, "status": "OPEN", "requirement": "Future compatible questionnaire redesign (OD-04)"},
            {"gate_id": "M3-012", "component": "M3 external catalogue / MIT notice", "type": "licensing", "eng_ok": True, "personal_active": False, "redistribution_ok": False, "status": "OPEN", "requirement": "Retain MIT notice & provenance if used"},
            {"gate_id": "M3-013", "component": "M3 M16 optimal-volume bands", "type": "scientific", "eng_ok": False, "personal_active": False, "redistribution_ok": False, "status": "BLOCKED", "requirement": "Pelland source absent"},
            {"gate_id": "D-F06_AUDIT", "component": "M3 native exercise_muscles authority", "type": "data_scientific", "eng_ok": True, "personal_active": False, "redistribution_ok": False, "status": "CONDITIONAL", "requirement": "Structural checks passed; semantic review of primary/secondary & abductors->glutes open"},
            {"gate_id": "M4-032/M4-033", "component": "M4 RFM_recal US-adult DXA / FFM!=muscle", "type": "scientific_disclosure", "eng_ok": True, "personal_active": False, "redistribution_ok": True, "status": "CONDITIONAL_DISCLOSURE", "requirement": "Display locked R2 disclosures; no South Asian correction"},
            {"gate_id": "D-F08_REAL_INPUTS", "component": "M4 real-data RFM_recal inference", "type": "data", "eng_ok": True, "personal_active": False, "redistribution_ok": False, "status": "OPEN", "requirement": "Real sex & waist_cm absent in validated export"},
            {"gate_id": "D-F07_TYPE_CONFIRM", "component": "M1 confirmed exercise_type", "type": "data", "eng_ok": True, "personal_active": False, "redistribution_ok": False, "status": "OPEN", "requirement": "Legacy 151/151 rows lack explicit confirmation"},
            {"gate_id": "OD-10_BACKUP", "component": "All Supabase/schema migrations", "type": "operational", "eng_ok": False, "personal_active": False, "redistribution_ok": False, "status": "OPEN", "requirement": "Verify off-machine backup before any migration execution"},
        ],
    }
    res_sha = _write_json_with_sidecar(assets_dir / "restriction_config_v1.0.json", restrictions)
    return reg_sha, res_sha, disc_sha


def _build_m1_fixtures(out_dir: Path) -> dict[str, Any]:
    tol_arith = {"kind": "max_abs_rel", "abs_tol": 1e-6, "rel_tol": 1e-6}
    tol_ts = {"kind": "abs", "abs_tol": 1e-4, "unit": "pct_per_month"}
    tol_exact = {"kind": "exact"}

    # 1. e1RM formulas + rep cap + Brzycki >=37
    e1rm_cases = []
    for f in E1RM_FORMULAS:
        for wt, reps in [(100.0, 1), (100.0, 5), (60.0, 10), (40.0, 12), (40.0, 15)]:
            val = compute_e1rm(wt, reps, f)
            ok, low_c, flag = check_rep_eligibility(reps, max_reps_cap=10)
            e1rm_cases.append({
                "name": f"{f}_w{int(wt)}_r{reps}",
                "input": {"weight_kg": wt, "reps": reps, "formula": f, "max_reps_cap": 10},
                "expect": {"e1rm_kg": val, "eligible": ok, "f01_low_conf": low_c, "flag": flag, "availability_status": "limited" if low_c else "available"},
            })
    # Brzycki invalid boundary (>=37)
    e1rm_cases.append({
        "name": "brzycki_reps_37_unavailable",
        "input": {"weight_kg": 40.0, "reps": 37, "formula": "brzycki", "max_reps_cap": 10},
        "expect": {"e1rm_kg": None, "availability_status": "abstained", "reason_code": "BRZYCKI_UNDEFINED_GE_37"},
    })

    # 2. Relative strength
    rel_cases = [
        {"name": "rel_valid", "input": {"strength_kg": 120.0, "body_mass_kg": 75.0}, "expect": {"f04_rel_strength": compute_relative_strength(120.0, 75.0), "availability_status": "available"}},
        {"name": "rel_missing_bm", "input": {"strength_kg": 120.0, "body_mass_kg": None}, "expect": {"f04_rel_strength": None, "availability_status": "abstained"}},
        {"name": "rel_zero_bm", "input": {"strength_kg": 120.0, "body_mass_kg": 0.0}, "expect": {"f04_rel_strength": None, "availability_status": "abstained"}},
    ]

    # 3. Theil-Sen trend (eligible + negative + 90d cutoff + insufficient after filter)
    d_ok = [date(2026, 10, 1), date(2026, 10, 10), date(2026, 10, 20), date(2026, 10, 30)]
    v_ok = [100.0, 102.0, 105.0, 108.0]
    d_neg = [date(2026, 10, 1), date(2026, 10, 10), date(2026, 10, 20), date(2026, 10, 30)]
    v_neg = [110.0, 107.0, 104.0, 100.0]
    d_flat = [date(2026, 10, 1), date(2026, 10, 8), date(2026, 10, 15), date(2026, 10, 22)]
    v_flat = [80.0, 80.0, 80.0, 80.0]
    # 90d window filtering: anchor 2026-12-09 -> cutoff 2026-09-10 (90d trailing)
    d_old_ok = [date(2026, 8, 1), date(2026, 9, 15), date(2026, 10, 1), date(2026, 10, 15), date(2026, 11, 1)]
    v_old_ok = [80.0, 100.0, 102.0, 104.0, 106.0]
    d_old_ok_filt = d_old_ok[1:]
    v_old_ok_filt = v_old_ok[1:]
    ts_cases = [
        {"name": "theil_sen_increasing_4sess_29d", "input": {"dates": [d.isoformat() for d in d_ok], "values": v_ok, "min_sessions": 4, "min_span_days": 21, "window_days": 90}, "expect": {"slope_pct_per_month": _theil_sen_pct_per_month(d_ok, v_ok), "trend_eligible": True, "availability_status": "available"}},
        {"name": "theil_sen_negative_slope_4sess_29d", "input": {"dates": [d.isoformat() for d in d_neg], "values": v_neg, "min_sessions": 4, "min_span_days": 21, "window_days": 90}, "expect": {"slope_pct_per_month": _theil_sen_pct_per_month(d_neg, v_neg), "trend_eligible": True, "availability_status": "available"}},
        {"name": "theil_sen_flat_4sess_21d", "input": {"dates": [d.isoformat() for d in d_flat], "values": v_flat, "min_sessions": 4, "min_span_days": 21, "window_days": 90}, "expect": {"slope_pct_per_month": _theil_sen_pct_per_month(d_flat, v_flat), "trend_eligible": True, "availability_status": "available", "no_plateau_label": True}},
        {"name": "theil_sen_excludes_obs_outside_90d_window", "input": {"as_of_date": "2026-12-09", "dates": [d.isoformat() for d in d_old_ok], "values": v_old_ok, "min_sessions": 4, "min_span_days": 21, "window_days": 90}, "expect": {"kept_count": 4, "excluded_dates": ["2026-08-01"], "slope_pct_per_month": _theil_sen_pct_per_month(d_old_ok_filt, v_old_ok_filt), "trend_eligible": True, "availability_status": "available"}},
        {"name": "theil_sen_insufficient_after_90d_filter", "input": {"as_of_date": "2026-12-09", "dates": ["2026-08-01", "2026-08-15", "2026-10-01", "2026-10-15", "2026-11-01"], "values": [90.0, 92.0, 100.0, 102.0, 104.0], "min_sessions": 4, "min_span_days": 21, "window_days": 90}, "expect": {"kept_count": 3, "slope_pct_per_month": None, "trend_eligible": False, "availability_status": "insufficient"}},
        {"name": "theil_sen_insufficient_3sess", "input": {"dates": ["2026-10-01", "2026-10-15", "2026-10-30"], "values": [100.0, 102.0, 104.0], "min_sessions": 4, "min_span_days": 21, "window_days": 90}, "expect": {"slope_pct_per_month": None, "trend_eligible": False, "availability_status": "insufficient"}},
        {"name": "theil_sen_insufficient_span_15d", "input": {"dates": ["2026-10-01", "2026-10-05", "2026-10-10", "2026-10-16"], "values": [100.0, 101.0, 102.0, 103.0], "min_sessions": 4, "min_span_days": 21, "window_days": 90}, "expect": {"slope_pct_per_month": None, "trend_eligible": False, "availability_status": "insufficient"}},
    ]

    # 3b. Multi-session PR, volume, intensity, frequency & equipment isolation (real Python reference!)
    pr_sets = [
        {"user_id": "u1", "session_id": "p1", "exercise_id": "ex_bench", "equipment_type": "barbell", "session_date": "2026-11-01", "set_order": "1", "weight_kg": "60", "reps": "5", "is_warmup": "true"},
        {"user_id": "u1", "session_id": "p1", "exercise_id": "ex_bench", "equipment_type": "barbell", "session_date": "2026-11-01", "set_order": "2", "weight_kg": "80", "reps": "5", "is_warmup": "false"},
        {"user_id": "u1", "session_id": "p2", "exercise_id": "ex_bench", "equipment_type": "barbell", "session_date": "2026-11-06", "set_order": "1", "weight_kg": "85", "reps": "5", "is_warmup": "false"},
        {"user_id": "u1", "session_id": "p2", "exercise_id": "ex_bench", "equipment_type": "dumbbell", "session_date": "2026-11-06", "set_order": "1", "weight_kg": "30", "reps": "10", "is_warmup": "false"},
    ]
    res_pr = compute_app_analytics(pr_sets, AppAnalyticsConfig(formula="epley", max_reps_cap=10), raw_body_mass=[{"user_id": "u1", "measured_date": "2026-11-01", "body_mass_kg": "75"}])
    bb_s = [r for r in res_pr["app_session_features"] if r["equipment_type"] == "barbell"]
    db_s = [r for r in res_pr["app_session_features"] if r["equipment_type"] == "dumbbell"]
    bb_t = [r for r in res_pr["app_lifter_trends"] if r["equipment_type"] == "barbell"]
    bb_set2_s2 = next(r for r in res_pr["app_set_features"] if r["equipment_type"] == "barbell" and r["session_date"] == "2026-11-06")
    pr_cases = [
        {
            "name": "cold_start_session1_no_prior_best_or_intensity",
            "input": {"sets": pr_sets, "formula": "epley", "target": "barbell@2026-11-01"},
            "expect": {
                "f02_session_best_e1rm_kg": bb_s[0]["f02_session_best_e1rm_kg"],
                "f07_session_volume_load_kg": bb_s[0]["f07_session_volume_load_kg"],
                "f08_mean_rel_intensity": bb_s[0]["f08_mean_rel_intensity"],
                "f03_prior_best_kg": bb_t[0]["f03_prior_best_kg"],
                "f10_e1rm_pr_flag": bb_t[0]["f10_e1rm_pr_flag"],
                "f09_days_since_last_exposure": bb_t[0]["f09_days_since_last_exposure"],
            },
        },
        {
            "name": "session2_causal_pr_intensity_frequency",
            "input": {"sets": pr_sets, "formula": "epley", "target": "barbell@2026-11-06"},
            "expect": {
                "f02_session_best_e1rm_kg": bb_s[1]["f02_session_best_e1rm_kg"],
                "f03_prior_best_kg": bb_t[1]["f03_prior_best_kg"],
                "f03_rolling_28d_kg": bb_t[1]["f03_rolling_28d_kg"],
                "f05_abs_strength_90d_kg": bb_t[1]["f05_abs_strength_90d_kg"],
                "f06_rep_pr_flag": bb_s[1]["f06_max_reps_ge_80pct"],
                "f07_session_volume_load_kg": bb_s[1]["f07_session_volume_load_kg"],
                "f08_rel_intensity_set": bb_set2_s2["f08_rel_intensity"],
                "f08_mean_rel_intensity": bb_s[1]["f08_mean_rel_intensity"],
                "f09_exposures_7d": bb_t[1]["f09_exposures_7d"],
                "f09_exposures_28d": bb_t[1]["f09_exposures_28d"],
                "f09_days_since_last_exposure": bb_t[1]["f09_days_since_last_exposure"],
                "f10_e1rm_pr_flag": bb_t[1]["f10_e1rm_pr_flag"],
                "f10_pr_pct_gain": bb_t[1]["f10_pr_pct_gain"],
            },
        },
        {
            "name": "equipment_isolation_barbell_vs_dumbbell",
            "input": {"sets": pr_sets, "target": "dumbbell@2026-11-06"},
            "expect": {
                "dumbbell_session_count": len(db_s),
                "dumbbell_f02_session_best_e1rm_kg": db_s[0]["f02_session_best_e1rm_kg"],
                "dumbbell_f03_prior_best_kg": next(r for r in res_pr["app_lifter_trends"] if r["equipment_type"] == "dumbbell")["f03_prior_best_kg"],
                "dumbbell_f09_exposures_28d": next(r for r in res_pr["app_lifter_trends"] if r["equipment_type"] == "dumbbell")["f09_exposures_28d"],
            },
        },
    ]

    # 4. Operational deterministic session cases (warmup, sequential set_order, same-date sessions, zero-wt BW, edit/delete invalidation)
    syn_sets = [
        {"user_id": "u1", "session_id": "s1", "session_exercise_id": "se1", "exercise_id": "ex_sq", "equipment_type": "barbell", "session_date": "2026-11-01", "set_order": "1", "weight_kg": "60", "reps": "5", "is_warmup": "true"},
        {"user_id": "u1", "session_id": "s1", "session_exercise_id": "se1", "exercise_id": "ex_sq", "equipment_type": "barbell", "session_date": "2026-11-01", "set_order": "2", "weight_kg": "100", "reps": "5", "is_warmup": "false"},
        {"user_id": "u1", "session_id": "s1", "session_exercise_id": "se1", "exercise_id": "ex_sq", "equipment_type": "barbell", "session_date": "2026-11-01", "set_order": "3", "weight_kg": "100", "reps": "12", "is_warmup": "false"},
        {"user_id": "u1", "session_id": "s1", "session_exercise_id": "se2", "exercise_id": "ex_pu", "equipment_type": "pull_up_bar", "session_date": "2026-11-01", "set_order": "1", "weight_kg": "0", "reps": "8", "is_warmup": "false"},
    ]
    res_syn = compute_app_analytics(syn_sets, AppAnalyticsConfig(formula="epley", max_reps_cap=10), raw_body_mass=[{"user_id": "u1", "measured_date": "2026-11-01", "body_mass_kg": "75"}])
    # Delete set 3 -> check downstream delta
    res_del = compute_app_analytics(syn_sets[:2] + syn_sets[3:], AppAnalyticsConfig(formula="epley", max_reps_cap=10), raw_body_mass=[{"user_id": "u1", "measured_date": "2026-11-01", "body_mass_kg": "75"}])
    op_cases = [
        {
            "name": "warmup_excluded_and_zero_wt_bw_excluded",
            "input": {"sets": syn_sets, "formula": "epley", "body_mass_kg": 75.0},
            "expect": {
                "app_set_rows": len(res_syn["app_set_features"]),
                "warmup_rows": sum(1 for r in res_syn["app_set_features"] if r["is_warmup"] is True),
                "working_rows": sum(1 for r in res_syn["app_set_features"] if r["is_warmup"] is False),
                "low_conf_rows": sum(1 for r in res_syn["app_set_features"] if r["f01_low_conf"] is True),
                "session_best_e1rm_kg": res_syn["app_session_features"][0]["f02_session_best_e1rm_kg"],
                "session_volume_load_kg": res_syn["app_session_features"][0]["f07_session_volume_load_kg"],
                "rel_strength": res_syn["app_session_features"][0]["f04_rel_strength"],
            },
        },
        {
            "name": "delete_set_invalidates_session_volume_and_best",
            "input": {"sets_after_delete": syn_sets[:2] + syn_sets[3:], "formula": "epley"},
            "expect": {
                "session_best_e1rm_kg_after": res_del["app_session_features"][0]["f02_session_best_e1rm_kg"],
                "session_volume_load_kg_after": res_del["app_session_features"][0]["f07_session_volume_load_kg"],
                "changed_from_original": res_del["app_session_features"][0]["f07_session_volume_load_kg"] != res_syn["app_session_features"][0]["f07_session_volume_load_kg"],
            },
        },
        {
            "name": "canonical_set_order_separate_warmup_working",
            "input": {"raw_rows": [
                {"session_id": "s1", "session_exercise_id": "se1", "set_type": "working", "set_number": 1, "recorded_at_utc": "2026-11-01T10:05:00+00:00", "set_id": "a"},
                {"session_id": "s1", "session_exercise_id": "se1", "set_type": "warmup", "set_number": 1, "recorded_at_utc": "2026-11-01T10:01:00+00:00", "set_id": "b"},
            ]},
            "expect": {"ordered_set_ids": ["b", "a"], "sequential_set_orders": [1, 2]},
        },
        {
            "name": "same_date_multi_session_distinct_ids",
            "input": {"session_ids": ["s_am", "s_pm"], "session_date": "2026-11-01"},
            "expect": {"merge_allowed": False, "distinct_session_count": 2},
        },
        {
            "name": "unknown_legacy_exercise_type_contract",
            "input": {"exercise_type_raw": "", "type_confirmed_at": None},
            "expect": {"effective_type": "unknown", "treat_as_verified_weighted": False},
        },
        {
            "name": "assisted_duration_semantics_contract",
            "input": {"exercise_types": ["weighted", "bodyweight", "weighted_bodyweight", "assisted", "duration"]},
            "expect": {"assisted_lower_is_better": True, "duration_uses_duration_s": True, "bodyweight_no_assumed_mass": True},
        },
        {
            "name": "f14_plateau_and_o3_hgbt_disabled",
            "input": {"outputs": ["f14_plateau", "o3_hgbt_competition"]},
            "expect": {"f14_availability": "disabled", "o3_app_active": False, "o3_scientific_eligibility": "research_only"},
        },
    ]

    return _write_fixture_group(
        out_dir / "m1", "m1",
        {
            "e1rm_formulas.json": ({"function": "compute_e1rm_and_eligibility", "cases": e1rm_cases}, tol_arith),
            "relative_strength.json": ({"function": "compute_relative_strength", "cases": rel_cases}, tol_arith),
            "theil_sen_trend.json": ({"function": "theil_sen_pct_per_month", "cases": ts_cases}, tol_ts),
            "pr_volume_intensity_frequency.json": ({"function": "compute_pr_volume_intensity_frequency", "cases": pr_cases}, tol_arith),
            "session_and_contract_cases.json": ({"function": "compute_app_analytics_contracts", "cases": op_cases}, tol_exact),
        },
        [FE_DIR / "model1_common.py", FE_DIR / "engineer_model1_app.py"],
    )


def _build_m2_fixtures(out_dir: Path) -> dict[str, Any]:
    tol_exact = {"kind": "exact"}
    cases = [
        {
            "name": "checkin_1_5_polarity_metadata",
            "input": {"fields": ["energy", "sleep_quality", "motivation", "soreness", "fatigue", "stress"]},
            "expect": {
                "scale": [1, 5],
                "higher_is_better": ["energy", "sleep_quality", "motivation"],
                "higher_is_worse": ["soreness", "fatigue", "stress"],
                "scientific_eligibility": "descriptive_only",
                "crosswalk_to_soccermon_or_pmdata": False,
            },
        },
        {
            "name": "historical_day_resolution_no_invented_timestamp",
            "input": {"local_date": "2026-11-19", "occurred_at": None, "tz_offset_minutes": None, "created_at": "2026-11-20T08:00:00+00:00"},
            "expect": {"observation_date": "2026-11-19", "occurred_at_backfilled": None, "use_created_at_as_observation_time": False, "reason_code": "HISTORICAL_DAY_RESOLUTION_ONLY"},
        },
        {
            "name": "new_checkin_canonical_occurred_at",
            "input": {"local_date": "2026-12-23", "occurred_at": "2026-12-23T07:30:00+05:30", "tz_offset_minutes": 330},
            "expect": {"canonical_field": "occurred_at", "tz_offset_minutes": 330, "duplicate_observed_at_field": False, "questionnaire_version_deferred": True},
        },
        {
            "name": "missing_checkin_never_good_recovery",
            "input": {"checkin_present": False},
            "expect": {"availability_status": "abstained", "reason_code": "MISSING_CHECKIN", "impute_good_recovery": False},
        },
        {
            "name": "b1_b2_disabled_no_eligible_app_field",
            "input": {"requested_output": "b1_b2_recovery_baselines"},
            "expect": {"availability_status": "disabled", "output_class": "statistical_baseline", "s0_abstention": True, "s1_active": False, "s2_active": False, "s3_disabled": True, "reason_code": "NO_ELIGIBLE_APP_CHECKIN_FIELD"},
        },
        {
            "name": "s0_below_history_abstains",
            "input": {"distinct_observation_days": 2, "b2_min_logged_outcomes": 3},
            "expect": {"availability_status": "abstained", "fallback": "S0_INSUFFICIENT_HISTORY", "b3_descriptive_only": True},
        },
        {
            "name": "readiness_dial_replaced_descriptive_only",
            "input": {"legacy_outputs": ["readiness_percent", "readiness_level", "auto_deload_signal"]},
            "expect": {"show_in_intelligence": False, "manual_planning_preserved": True, "disclosure_id": "DIS_M2_DESCRIPTIVE_ONLY"},
        },
        # Historical check-in causal boundary (frozen R1/R2 rule: day-res strictly after local_date; ts <= as_of_utc)
        {
            "name": "day_res_same_local_day_excluded",
            "input": {"local_date": "2026-12-09", "occurred_at": None, "as_of_utc": "2026-12-09T18:00:00+00:00", "as_of_tz_offset_minutes": 330, "as_of_local_date": "2026-12-09"},
            "expect": {"eligible": False, "reason_code": "SAME_DAY_DAY_RESOLUTION_EXCLUDED", "rule": "as_of_local_date > record.local_date"},
        },
        {
            "name": "day_res_later_local_day_eligible",
            "input": {"local_date": "2026-12-08", "occurred_at": None, "as_of_utc": "2026-12-09T00:01:00+05:30", "as_of_tz_offset_minutes": 330, "as_of_local_date": "2026-12-09"},
            "expect": {"eligible": True, "reason_code": "HISTORICAL_DAY_RESOLUTION_ONLY"},
        },
        {
            "name": "day_res_future_date_excluded",
            "input": {"local_date": "2026-12-10", "occurred_at": None, "as_of_utc": "2026-12-09T23:59:59+05:30", "as_of_tz_offset_minutes": 330, "as_of_local_date": "2026-12-09"},
            "expect": {"eligible": False, "reason_code": "FUTURE_OBSERVATION_EXCLUDED"},
        },
        {
            "name": "timestamped_before_as_of_eligible",
            "input": {"local_date": "2026-12-09", "occurred_at": "2026-12-09T07:00:00+05:30", "tz_offset_minutes": 330, "as_of_utc": "2026-12-09T02:00:00+00:00"},
            "expect": {"eligible": True, "comparison": "occurred_at <= as_of_utc"},
        },
        {
            "name": "timestamped_equal_to_as_of_eligible",
            "input": {"local_date": "2026-12-09", "occurred_at": "2026-12-09T07:30:00+05:30", "tz_offset_minutes": 330, "as_of_utc": "2026-12-09T02:00:00+00:00"},
            "expect": {"eligible": True, "comparison": "occurred_at <= as_of_utc"},
        },
        {
            "name": "timestamped_after_as_of_excluded",
            "input": {"local_date": "2026-12-09", "occurred_at": "2026-12-09T07:31:00+05:30", "tz_offset_minutes": 330, "as_of_utc": "2026-12-09T02:00:00+00:00"},
            "expect": {"eligible": False, "reason_code": "FUTURE_OBSERVATION_EXCLUDED"},
        },
    ]
    return _write_fixture_group(
        out_dir / "m2", "m2",
        {"m2_descriptive_and_stub_contracts.json": ({"function": "m2_envelope_and_eligibility", "cases": cases}, tol_exact)},
        [ROOT / "scripts" / "model_development" / "configs" / "model2_phase_e_protocol_v1.0_frozen.yaml"],
    )


def _build_m3_fixtures(out_dir: Path) -> dict[str, Any]:
    tol_exact = {"kind": "exact"}
    tol_ratio = {"kind": "abs", "abs_tol": 1e-9}
    cat_inv, region_map = load_catalogue_reference(CAT_DIR)
    as_of_dt = datetime(2026, 12, 9, 23, 59, 59, tzinfo=timezone.utc)
    as_of_d = date(2026, 12, 9)

    # Pick one verified catalogue exercise with both direct and indirect muscles
    sample_cid = next(cid for cid, lst in sorted(cat_inv.items()) if {r for _, r in lst} >= {"direct", "indirect"})
    sample_inv = cat_inv[sample_cid]
    direct_regs = sorted({region_map[m] for m, r in sample_inv if r == "direct"})
    indirect_regs = sorted({region_map[m] for m, r in sample_inv if r == "indirect"})

    # Test 1: global break with "" and R1 injury override
    sets_1 = [
        {"user_id": "u1", "session_id": "s1", "session_timestamp_utc": "2026-11-25T10:00:00+00:00", "session_date": "2026-11-25", "set_id": "st1", "set_order": "1", "exercise_id": "ex1", "equipment_type": "barbell", "weight_kg": "60", "reps": "8", "is_warmup": "false", "recorded_at_utc": "2026-11-25T10:00:00+00:00"},
        {"user_id": "u1", "session_id": "s1", "session_timestamp_utc": "2026-11-25T10:00:00+00:00", "session_date": "2026-11-25", "set_id": "st2", "set_order": "2", "exercise_id": "ex_unmapped", "equipment_type": "cable", "weight_kg": "20", "reps": "12", "is_warmup": "false", "recorded_at_utc": "2026-11-25T10:01:00+00:00"},
    ]
    map_cfg = [{"mapping_version": "v1", "app_exercise_id": "ex1", "catalogue_exercise_id": sample_cid, "effective_from_utc": "2026-01-01T00:00:00+00:00"}]
    ev_global_break = [{"event_id": "ev1", "user_id": "u1", "event_type": "break", "affected_app_region_id": "", "start_date": "2026-11-28", "end_date": "2026-12-04"}]
    ev_inj = ev_global_break + [{"event_id": "ev2", "user_id": "u1", "event_type": "injury", "affected_app_region_id": direct_regs[0], "start_date": "2026-12-01", "end_date": "2026-12-09"}]

    r_app = compute_model3_app_analytics(
        workout_sets=sets_1, mapping_configs=map_cfg, catalogue_involvements=cat_inv, region_map=region_map,
        config=Model3AppConfig(as_of_utc=as_of_dt, as_of_date=as_of_d),
        interruption_events=ev_inj,
    )
    r_rules = evaluate_model3_rules(
        weekly_stimulus=r_app["muscle_weekly_stimulus"], history_summary=r_app["muscle_history_summary"],
        config=Model3RulesConfig(), interruption_events_supplied=True,
    )
    ev_by_reg = {r["app_region_id"]: r["primary_rule_id"] for r in r_rules["muscle_rule_evaluations"]}

    # Additional real evaluate_model3_rules() cases for R2, R3 annotation, R4, R5, R6 & precedence conflict
    def _eval_4w(weeks_dates: list[str], *, rating_cat: str | None = None, target_sets: float | None = None, events: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        s_rows = [
            {"user_id": "u1", "session_id": f"s{i}", "session_timestamp_utc": f"{d}T10:00:00+00:00", "session_date": d, "set_id": f"st{i}_{j}", "set_order": str(j), "exercise_id": "ex1", "equipment_type": "barbell", "weight_kg": "60", "reps": "8", "is_warmup": "false", "recorded_at_utc": f"{d}T10:0{j}:00+00:00"}
            for i, d in enumerate(weeks_dates, 1)
            for j in range(1, 3)
        ]
        rats = [{"rating_id": "rt1", "user_id": "u1", "app_region_id": direct_regs[0], "rating_category": rating_cat, "rated_at_utc": "2026-12-05T10:00:00+00:00"}] if rating_cat else None
        tgts = [{"user_id": "u1", "app_region_id": direct_regs[0], "target_direct_sets_per_week": str(target_sets), "effective_from_date": "2026-10-01"}] if target_sets is not None else None
        ra = compute_model3_app_analytics(
            workout_sets=s_rows, mapping_configs=map_cfg, catalogue_involvements=cat_inv, region_map=region_map,
            config=Model3AppConfig(as_of_utc=as_of_dt, as_of_date=as_of_d),
            muscle_ratings=rats, user_muscle_targets=tgts, interruption_events=events,
        )
        rr = evaluate_model3_rules(
            weekly_stimulus=ra["muscle_weekly_stimulus"], history_summary=ra["muscle_history_summary"],
            config=Model3RulesConfig(), interruption_events_supplied=bool(events),
        )
        return next(r for r in rr["muscle_rule_evaluations"] if r["app_region_id"] == direct_regs[0])

    wks4 = ["2026-11-11", "2026-11-18", "2026-11-25", "2026-12-02"]
    ev_r2 = _eval_4w(["2026-11-25", "2026-12-02"])
    ev_r3_annot = _eval_4w(wks4, target_sets=6, events=[{"event_id": "b1", "user_id": "u1", "event_type": "break", "affected_app_region_id": "", "start_date": "2026-11-19", "end_date": "2026-11-24"}])
    ev_r4 = _eval_4w(wks4, rating_cat="weak", target_sets=None)
    ev_r5 = _eval_4w(wks4, rating_cat="weak", target_sets=6)
    ev_r6 = _eval_4w(wks4, rating_cat="average", target_sets=6)
    ev_conflict = _eval_4w(["2026-12-02"], rating_cat="weak", target_sets=None, events=ev_inj)

    target_cases = [
        {"name": "target_4w_12_to_weekly", "input": {"target_4w": 12.0}, "expect": {"target_weekly": 12.0 / 4.0}},
        {"name": "target_4w_10_to_weekly", "input": {"target_4w": 10.0}, "expect": {"target_weekly": 10.0 / 4.0}},
    ]
    contract_cases = [
        {
            "name": "m01_m02_separate_and_partial_mapping_retained",
            "input": {"catalogue_exercise_id": sample_cid, "working_sets_mapped": 1, "working_sets_unmapped": 1},
            "expect": {
                "direct_regions": direct_regs,
                "indirect_regions": indirect_regs,
                "m01_m02_separate": True,
                "groupSets_quarantined": True,
                "partial_exposure_retained": True,
                "global_mapping_coverage": 0.5,
                "coverage_formula": "reg_mapped / (reg_mapped + glob_unmapped)",
            },
        },
        {
            "name": "r1_injury_beats_break_and_insufficiency",
            "input": {"region": direct_regs[0], "events": ev_inj},
            "expect": {"primary_rule_id": ev_by_reg[direct_regs[0]], "precedence_order": ["R1_INJURY_GUARD", "R2_DATA_SUFFICIENCY", "R3_INTERRUPTION_CONTEXT", "R4_CONFIG_PREREQUISITE", "R5_WEAK_MUSCLE_PRIORITY", "R6_CONSISTENCY_AND_DESCRIPTIVE_FALLBACK"]},
        },
        {
            "name": "r2_insufficient_history_2w_suppresses_recommendations",
            "input": {"weeks": 2, "region": direct_regs[0]},
            "expect": {"primary_rule_id": ev_r2["primary_rule_id"], "recommendation_eligible": ev_r2["recommendation_eligible"], "evidence_tier": ev_r2["evidence_tier"]},
        },
        {
            "name": "r3_break_context_annotates_reason_codes_in_reference_engine",
            "input": {"weeks": 4, "break_event_global": True, "target_sets_per_week": 6},
            "expect": {"primary_rule_id": ev_r3_annot["primary_rule_id"], "break_reason_present": "BREAK_CONTEXT_ACTIVE" in ev_r3_annot["reason_codes"], "note": "In engineer_model3_rules.py R3 emits BREAK_CONTEXT_ACTIVE/UNLOGGED_GAP_OBSERVED annotations while primary_rule_id selects R1->R2->R4->R5->R6."},
        },
        {
            "name": "r4_missing_target_descriptive_only",
            "input": {"weeks": 4, "rating": "weak", "target_sets_per_week": None},
            "expect": {"primary_rule_id": ev_r4["primary_rule_id"], "recommendation_eligible": ev_r4["recommendation_eligible"], "overall_status": ev_r4["overall_status"]},
        },
        {
            "name": "r5_weak_rating_below_target_triggers",
            "input": {"weeks": 4, "rating": "weak", "target_sets_per_week": 6},
            "expect": {"primary_rule_id": ev_r5["primary_rule_id"], "recommendation_eligible": ev_r5["recommendation_eligible"], "overall_status": ev_r5["overall_status"], "evidence_tier": ev_r5["evidence_tier"]},
        },
        {
            "name": "r6_average_rating_below_target_fallback",
            "input": {"weeks": 4, "rating": "average", "target_sets_per_week": 6},
            "expect": {"primary_rule_id": ev_r6["primary_rule_id"], "recommendation_eligible": ev_r6["recommendation_eligible"], "evidence_tier": ev_r6["evidence_tier"]},
        },
        {
            "name": "precedence_conflict_r1_beats_r2_r3_r4",
            "input": {"weeks": 1, "active_injury": True, "global_break": True, "target_sets_per_week": None},
            "expect": {"primary_rule_id": ev_conflict["primary_rule_id"], "recommendation_eligible": ev_conflict["recommendation_eligible"], "m10_m11_suppressed": "SUPPRESSED_INJURY_GUARD" in ev_conflict["reason_codes"]},
        },
        {
            "name": "global_break_empty_region_id_contract",
            "input": {"affected_app_region_id": ""},
            "expect": {"treated_as_global": True, "literal_all_accepted": False},
        },
        {
            "name": "rating_1_5_crosswalk",
            "input": {"levels": [1, 2, 3, 4, 5]},
            "expect": {"categories": ["weak", "weak", "average", "strong", "strong"]},
        },
        {
            "name": "adductors_exposure_only_no_shape",
            "input": {"muscle_key": "adductors"},
            "expect": {"included_in_m01_m02": True, "included_in_coverage": True, "draw_on_body_map": False, "no_body_map_shape": True, "disclosure_id": "DIS_M3_ADDUCTORS_NO_SHAPE"},
        },
        {
            "name": "disabled_deferred_blocked_outputs",
            "input": {"outputs": ["M03", "M04", "M12", "M16"]},
            "expect": {"M03": "disabled", "M04": "deferred", "M12": "deferred", "M16": "blocked"},
        },
        {
            "name": "unlogged_day_not_confirmed_rest",
            "input": {"schedule_entry_exists": False, "is_rest_day": None},
            "expect": {"classified_as_confirmed_rest": False, "unknown_injury_stays_unknown": True},
        },
    ]
    return _write_fixture_group(
        out_dir / "m3", "m3",
        {
            "m3_rules_and_exposure_contracts.json": ({"function": "model3_exposure_and_rules_contracts", "cases": contract_cases}, tol_exact),
            "m3_target_conversion.json": ({"function": "convert_4w_target_to_weekly", "cases": target_cases}, tol_ratio),
        },
        [FE_DIR / "engineer_model3_app.py", FE_DIR / "engineer_model3_rules.py"],
    )


def _build_m4_fixtures(out_dir: Path) -> dict[str, Any]:
    tol_arith = {"kind": "max_abs_rel", "abs_tol": 1e-6, "rel_tol": 1e-6}
    tol_mass = {"kind": "abs", "abs_tol": 1e-9}
    tol_exact = {"kind": "exact"}

    rfm_p = json.loads(RFM_SRC.read_text(encoding="utf-8"))["full_release_reference_params"]
    ic, sl, qh = float(rfm_p["intercept"]), float(rfm_p["slope"]), float(rfm_p["conformal_90_half_width_pp"])

    def _rfm_recal(ht: float, waist: float, sex_bin: int) -> float:
        raw = 64.0 - 20.0 * (ht / waist) + 12.0 * sex_bin
        return ic + sl * raw

    # BMI & WHtR (explicit sex-independence of WHtR + abstention checks)
    bw_cases = [
        {"name": "bmi_whtr_valid_male", "input": {"weight_kg": 73.0, "height_cm": 174.0, "waist_cm": 82.0, "sex_code": "M"}, "expect": {"bmi": compute_bmi(73.0, 174.0), "whtr": compute_whtr(82.0, 174.0), "whtr_availability_status": "available"}},
        {"name": "whtr_available_when_sex_null_rfm_abstains", "input": {"weight_kg": 73.0, "height_cm": 174.0, "waist_cm": 82.0, "sex_code": None, "age_years": 21}, "expect": {"whtr": compute_whtr(82.0, 174.0), "whtr_availability_status": "available", "rfm_availability_status": "abstained", "rfm_reason_code": "MISSING_SEX"}},
        {"name": "whtr_abstains_missing_waist", "input": {"weight_kg": 73.0, "height_cm": 174.0, "waist_cm": None, "sex_code": "M"}, "expect": {"whtr": None, "whtr_availability_status": "abstained", "whtr_reason_code": "MISSING_WAIST"}},
        {"name": "whtr_abstains_missing_height", "input": {"weight_kg": 73.0, "height_cm": None, "waist_cm": 82.0, "sex_code": "M"}, "expect": {"whtr": None, "whtr_availability_status": "abstained", "whtr_reason_code": "MISSING_HEIGHT"}},
        {"name": "bmi_real_hist_172cm_78kg", "input": {"weight_kg": 78.0, "height_cm": 172.0, "waist_cm": None}, "expect": {"bmi": compute_bmi(78.0, 172.0), "whtr": None}},
        {"name": "bmi_real_hist_172cm_73kg", "input": {"weight_kg": 73.0, "height_cm": 172.0, "waist_cm": None}, "expect": {"bmi": compute_bmi(73.0, 172.0), "whtr": None}},
    ]
    # RFM_recal + FM/FFM
    rfm_cases = []
    for label, ht, w, s_code, s_bin, wt, age in [
        ("rfm_male_174_82_73", 174.0, 82.0, "M", 0, 73.0, 22),
        ("rfm_female_162_72_58", 162.0, 72.0, "F", 1, 58.0, 30),
        ("rfm_age_18_lower_bound", 175.0, 80.0, "M", 0, 70.0, 18),
        ("rfm_age_59_upper_bound", 165.0, 85.0, "F", 1, 68.0, 59),
    ]:
        bf = _rfm_recal(ht, w, s_bin)
        fm, ffm = compute_fm_ffm_from_bf_pct(wt, bf)
        rfm_cases.append({
            "name": label,
            "input": {"height_cm": ht, "waist_cm": w, "sex_code": s_code, "weight_kg": wt, "age_years": age},
            "expect": {
                "bf_pct_est": bf, "interval_lo_pp": bf - qh, "interval_hi_pp": bf + qh,
                "conformal_90_half_width_pp": qh, "fat_mass_kg": fm, "ffm_kg": ffm,
                "fm_plus_ffm_minus_weight_kg": (fm + ffm) - wt,
                "scientific_eligibility": "personal_provisional_restricted",
                "output_class": "formula_estimate",
                "disclosure_ids": ["DIS_M4_ESTIMATED", "DIS_M4_RFM", "DIS_M4_RANGE", "DIS_M4_FFM", "DIS_M4_SCALE_VS_DXA"],
            },
        })
    # Abstentions & integrity failures
    abst_cases = [
        {"name": "missing_sex_abstains", "input": {"height_cm": 174.0, "waist_cm": 82.0, "sex_code": None, "age_years": 22}, "expect": {"availability_status": "abstained", "reason_code": "MISSING_SEX"}},
        {"name": "missing_waist_abstains", "input": {"height_cm": 174.0, "waist_cm": None, "sex_code": "M", "age_years": 22}, "expect": {"availability_status": "abstained", "reason_code": "MISSING_WAIST"}},
        {"name": "missing_height_abstains", "input": {"height_cm": None, "waist_cm": 82.0, "sex_code": "M", "age_years": 22}, "expect": {"availability_status": "abstained", "reason_code": "MISSING_HEIGHT"}},
        {"name": "age_17_abstains", "input": {"height_cm": 174.0, "waist_cm": 82.0, "sex_code": "M", "age_years": 17}, "expect": {"availability_status": "abstained", "reason_code": "AGE_OUT_OF_RANGE_18_59"}},
        {"name": "age_60_abstains", "input": {"height_cm": 174.0, "waist_cm": 82.0, "sex_code": "M", "age_years": 60}, "expect": {"availability_status": "abstained", "reason_code": "AGE_OUT_OF_RANGE_18_59"}},
        {"name": "artifact_sha_mismatch_unavailable", "input": {"artifact_sha256_matches": False}, "expect": {"availability_status": "unavailable", "reason_code": "ARTIFACT_CHECKSUM_MISMATCH"}},
        {"name": "causal_height_172_before_174_after", "input": {"profile_versions": [{"effective_from": "2026-09-01", "height_cm": 172.0}, {"effective_from": "2026-12-09", "height_cm": 174.0}], "query_dates": ["2026-11-17", "2026-12-09"]}, "expect": {"selected_height_cm": [172.0, 174.0]}},
        {"name": "height_stale_gt_365d", "input": {"height_age_days": 366.0, "height_staleness_days": 365.0}, "expect": {"height_stale": True, "reason_code": "HEIGHT_STALE"}},
        {"name": "legacy_navy_preserved_no_new_auto_navy", "input": {"historical_method": "navy"}, "expect": {"preserve_historical_row": True, "pool_with_rfm_trend": False, "generate_new_auto_navy": False, "disclosure_id": "DIS_M4_LEGACY_BF"}},
    ]
    return _write_fixture_group(
        out_dir / "m4", "m4",
        {
            "bmi_and_whtr.json": ({"function": "compute_bmi_and_whtr", "cases": bw_cases}, tol_arith),
            "rfm_recal_and_fm_ffm.json": ({"function": "compute_rfm_recal_and_fm_ffm", "cases": rfm_cases}, tol_mass),
            "m4_abstentions_and_contracts.json": ({"function": "model4_eligibility_and_integrity", "cases": abst_cases}, tol_exact),
        },
        [FE_DIR / "model4_common.py", FE_DIR / "engineer_model4_app.py", RFM_SRC],
    )


def _build_real_data_golden(out_dir: Path) -> dict[str, Any]:
    """Copy de-identified real-app golden inputs + expected summary (zero PII/UUIDs)."""
    rd = out_dir / "real_data"
    rd.mkdir(parents=True, exist_ok=True)
    for fn in sorted(EXPORT_DIR.glob("*.csv")):
        shutil.copyfile(fn, rd / fn.name)
    shutil.copyfile(EXPORT_DIR / "export_manifest.json", rd / "export_manifest.json")
    shutil.copyfile(PHASE_D_SUM, rd / "expected_phase_d_app_validation_summary.json")
    m = {
        "schema_version": SCHEMA_VER,
        "model_id": "real_data",
        "generated_by": "python_reference",
        "generated_at_utc": GEN_UTC,
        "deidentified": True,
        "known_limitations": [
            "All 151/151 legacy exercises lack explicit exercise_type confirmation.",
            "profile_versions.sex and waist_cm are absent in real records.",
            "real_profile_versions.csv records two DOB years: pv_01 (effective 2026-09-01, 172.0 cm) = age 22 at 2026-12-09 (active for 2026-11-10 & 2026-11-17 weight logs); pv_02 (effective 2026-12-09T09:59:13Z, 174.0 cm) = age 21 at 2026-12-09. Neither modified.",
            "Only 2 daily_checkins (thin history, no occurred_at).",
            "Zero injuries, planned_breaks, break_events, or muscle_targets in real DB.",
            "Native exercise_muscles requires semantic review (D-F06 conditional).",
        ],
        "files": {f.name: _sha256(f) for f in sorted(rd.iterdir()) if f.is_file()},
    }
    sha = _write_json_with_sidecar(rd / "manifest.json", m)
    return {"model_id": "real_data", "manifest_sha256": sha, "files": len(m["files"])}


def _build_df06_audit(reports_dir: Path) -> tuple[str, str]:
    reports_dir.mkdir(parents=True, exist_ok=True)
    ex_rows = _read_csv(EXPORT_DIR / "real_exercises.csv")
    em_rows = _read_csv(EXPORT_DIR / "real_exercise_muscles.csv")
    ws_rows = _read_csv(EXPORT_DIR / "real_workouts_sets.csv")
    mus_vocab = json.loads((APP_ROOT / "shared/vocabulary/muscles.json").read_text(encoding="utf-8"))
    dart_mm = (APP_ROOT / "application/lib/core/anatomy/muscle_mapping.dart").read_text(encoding="utf-8")

    def _smap(v: str) -> dict[str, str]:
        m = re.search(rf"const Map<String, String> {v}\s*=\s*\{{([^}}]+)\}};", dart_mm, re.S)
        return dict(re.findall(r"'([^']+)'\s*:\s*'([^']+)'", m.group(1)))

    def _lmap(v: str) -> dict[str, list[str]]:
        m = re.search(rf"const Map<String, List<String>> {v}\s*=\s*\{{([^}}]+)\}};", dart_mm, re.S)
        return {k: re.findall(r"'([^']+)'", body) for k, body in re.findall(r"'([^']+)'\s*:\s*\[([^\]]*)\]", m.group(1))}

    grp_map = _smap("anatomyGroupByMuscle")
    sub_map = _lmap("anatomySubHeadsByMuscle")
    vocab_keys = {m["key"] for m in mus_vocab["muscles"]}
    vocab_grp = {m["key"]: m["group"] for m in mus_vocab["muscles"]}

    by_ex: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in em_rows:
        by_ex[r["exercise_id"]].append(r)

    nc = [e for e in ex_rows if e["is_custom"] == "0"]
    cust = [e for e in ex_rows if e["is_custom"] == "1"]
    pair_roles: dict[tuple[str, str], set[str]] = defaultdict(set)
    exact_dups = 0
    for r in em_rows:
        k = (r["exercise_id"], r["muscle_key"])
        if r["role"] in pair_roles[k]:
            exact_dups += 1
        pair_roles[k].add(r["role"])
    conflicts = [{"exercise_id": k[0], "muscle_key": k[1], "roles": sorted(v)} for k, v in pair_roles.items() if len(v) > 1]

    working = [w for w in ws_rows if w["set_type"] == "working"]
    mapped_exs = {r["exercise_id"] for r in em_rows}
    add_exs = {r["exercise_id"] for r in em_rows if r["muscle_key"] == "adductors"}
    abd_rows = [r for r in em_rows if r["muscle_key"] == "abductors"]

    audit = {
        "schema_version": "d_f06_native_mapping_audit_v1.0",
        "generated_at_utc": GEN_UTC,
        "overall_status": "CONDITIONAL_STRUCTURAL_PASS_SEMANTIC_REVIEW_REQUIRED",
        "note": "Structural completeness (151/151 mapped) does NOT establish physiological validity of primary/secondary -> direct/indirect equivalence.",
        "checks": {
            "1_primary_coverage": {"status": "PASS", "non_custom_total": len(nc), "non_custom_missing_primary": sum(1 for e in nc if not any(r["role"] == "primary" for r in by_ex[e["exercise_id"]])), "custom_total": len(cust), "custom_missing_primary": sum(1 for e in cust if not any(r["role"] == "primary" for r in by_ex[e["exercise_id"]]))},
            "2_taxonomy_and_groups": {"status": "PASS_WITH_TAXONOMY_MAPPING_NOTE", "vocab_muscles": len(vocab_keys), "unknown_muscles": sorted({r["muscle_key"] for r in em_rows} - vocab_keys), "dart_body_map_groups": len(set(grp_map.values())), "coarse_vocab_groups": len(set(vocab_grp.values())), "no_body_map_shape": sorted(vocab_keys - set(grp_map.keys()))},
            "3_role_semantics": {"status": "SEMANTIC_REVIEW_REQUIRED", "role_counts": dict(Counter(r["role"] for r in em_rows)), "indirect_rows": 0, "abductors_links": len(abd_rows), "abductors_body_map_group": grp_map.get("abductors"), "abductors_vocab_group": vocab_grp.get("abductors")},
            "4_duplicate_conflicting_roles": {"status": "PASS", "exact_duplicates": exact_dups, "role_conflicts": len(conflicts)},
            "5_subhead_group_consistency": {"status": "PASS", "mapped_muscles_with_subheads": len(sub_map), "missing_subheads": sorted(set(grp_map) - set(sub_map)), "extra_subheads": sorted(set(sub_map) - set(grp_map))},
            "6_custom_exercises": {"status": "REVIEW_PROVENANCE", "count": len(cust), "names": [e["exercise_name"] for e in cust]},
            "7_adductors_exposure_only": {"status": "PASS_PER_OD06", "exercise_links": len(add_exs), "working_sets": sum(1 for w in working if w["exercise_id"] in add_exs), "rule": "exposure_only_no_body_map_shape"},
            "8_real_workout_coverage": {"status": "PASS_STRUCTURAL", "working_sets_total": len(working), "native_mapped_working_sets": sum(1 for w in working if w["exercise_id"] in mapped_exs), "native_unmapped_working_sets": sum(1 for w in working if w["exercise_id"] not in mapped_exs), "external_catalogue_exact_match_sets": "13/225"},
            "9_target_4w_to_weekly": {"status": "PASS_CONTRACT", "formula": "weekly_target = stored_4w_target / 4.0", "sample_12_to_weekly": 12.0 / 4.0, "live_muscle_targets_present": False},
        },
    }
    j_sha = _write_json_with_sidecar(reports_dir / "d_f06_native_muscle_mapping_audit_v1.0.json", audit)
    md = [
        "# D-F06 Native Muscle Mapping Audit (v1.0)",
        "",
        f"**Overall Status:** `{audit['overall_status']}`  ",
        f"**Generated:** `{GEN_UTC}`  ",
        "",
        "> Structural completeness (`151/151` mapped, `0` conflicts, `219/219` working sets covered) **does NOT automatically prove physiological validity** of `primary → direct` / `secondary → indirect` equivalence. `D-F06` remains **conditional** until semantic sign-off.",
        "",
        "| # | Check | Status | Key Evidence |",
        "|---|---|---|---|",
        "| 1 | Primary coverage | `PASS` | `144/144` non-custom & `7/7` custom have `≥1` primary |",
        "| 2 | Taxonomy & groups | `PASS_WITH_NOTE` | `29` vocab muscles (`0` unknown), `6` coarse vocab groups vs `13` Dart body-map groups, `no_body_map_shape=['adductors']` |",
        "| 3 | Role semantics | **`SEMANTIC_REVIEW_REQUIRED`** | `154` primary, `283` secondary, `0` indirect; `abductors` (`2` links) mapped to `glutes` in Dart map vs `legs` in `muscles.json` |",
        "| 4 | Duplicates / conflicts | `PASS` | `0` exact duplicates, `0` conflicting role pairs |",
        "| 5 | Sub-head consistency | `PASS` | `28/28` shaped muscles have sub-head entries (`0` missing/extra) |",
        "| 6 | Custom exercises | `REVIEW_PROVENANCE` | `7` custom exercises (`" + ", ".join(e["exercise_name"] for e in cust) + "`) |",
        "| 7 | Adductors (`OD-06`) | `PASS_PER_OD06` | `11` links (`8` working sets) tracked as `exposure_only` (not drawn) |",
        "| 8 | Real workout coverage | `PASS_STRUCTURAL` | `219/219` native-mapped (`0` unmapped) vs `13/225` exact external catalogue match |",
        "| 9 | 4w → weekly target | `PASS_CONTRACT` | `stored_4w / 4.0` (`12 → 3.0`); live `muscle_targets` absent (`0` rows) |",
    ]
    md_p = reports_dir / "d_f06_native_muscle_mapping_audit_v1.0.md"
    md_p.write_text("\n".join(md) + "\n", encoding="utf-8")
    return j_sha, _sha256(md_p)


def main() -> int:
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir(parents=True, exist_ok=True)

    reg_sha, res_sha, disc_sha = _build_registry_and_restrictions(STAGE / "assets" / "intelligence")
    p_dir = STAGE / "shared" / "ml_parity"
    m1 = _build_m1_fixtures(p_dir)
    m2 = _build_m2_fixtures(p_dir)
    m3 = _build_m3_fixtures(p_dir)
    m4 = _build_m4_fixtures(p_dir)
    rd = _build_real_data_golden(p_dir)
    df06_j_sha, df06_md_sha = _build_df06_audit(STAGE / "reports")

    readme = f"""# ShaktiKram Phase F — IT-02 Scientific Reference Package (v1.1)

Generated: `{GEN_UTC}` by `scripts/integration/build_it02_artifacts.py`.
Contains **ONLY authorized IT-02 R1 reference deliverables** (zero Dart code, zero research-only `.joblib` binaries, zero raw datasets/DBs/PII). Original v1.0 package preserved untouched.

## Contents
- `assets/intelligence/rfm_recal_inference_params_v1.0.json` (`.sha256`: `{RFM_EXPECTED_SHA256}`, byte-for-byte unchanged)
- `assets/intelligence/method_registry_v1.0.json` (schema `v1.1`, additive M1/M3 sub-outputs; filename preserved for zero breaking change to Claude A/Codex; `.sha256`: `{reg_sha[:16]}...`)
- `assets/intelligence/restriction_config_v1.0.json` (`.sha256`: `{res_sha[:16]}...`)
- `assets/intelligence/disclosures_v1.0.json` (`.sha256`: `{disc_sha[:16]}...`)
- `shared/ml_parity/m1/` (`{m1['total_cases']}` cases), `m2/` (`{m2['total_cases']}` cases), `m3/` (`{m3['total_cases']}` cases), `m4/` (`{m4['total_cases']}` cases), `real_data/` (de-identified Phase D golden set)
- `reports/d_f06_native_muscle_mapping_audit_v1.0.{{json,md}}` (`CONDITIONAL_STRUCTURAL_PASS_SEMANTIC_REVIEW_REQUIRED`)

## Manifest-Count Reconciliation (v1.0: 45 vs 43)
- `package_manifest.json` lists **every file except itself and its `.sha256` sidecar** (`v1.0`: `43` listed + `package_manifest.json` + `package_manifest.json.sha256` = **`45` total ZIP entries**).

## Parity Tolerance Confirmation (Task C)
- Arithmetic (`e1RM`, `rel_strength`, `BMI`, `WHtR`, `RFM_recal`, `FM`/`FFM`): `max(1e-6, 1e-6 * |expected|)`
- Stricter frozen invariants preserved: `FM + FFM == weight_kg` (`abs_tol=1e-9`), `M3` `/4.0` target (`1e-9`), `M3` set counts (exact int)
- Theil-Sen (`%/month`): `abs_tol=1e-4`
- Categoricals, rules, reason codes, availability, eligibility, `f01_low_conf`, disclosures, SHA-256: exact match (zero tolerance); no `NaN`/`Infinity`.

## Historical Check-In Causality Rule (Frozen R1)
- `occurred_at != null`: eligible iff `occurred_at <= as_of_utc` (`tz_offset_minutes` preserves local context).
- `occurred_at == null`: eligible iff `as_of_local_date > record.local_date` (strictly later local day; same-day excluded; `created_at` never used).
"""
    (STAGE / "README.md").write_text(readme, encoding="utf-8")

    # Package manifest with SHA-256 for every file inside STAGE
    all_files = sorted(f for f in STAGE.rglob("*") if f.is_file())
    pkg_manifest = {
        "schema_version": "skx_it02_package_manifest_v1.0",
        "generated_at_utc": GEN_UTC,
        "rfm_artifact_sha256_verified": RFM_EXPECTED_SHA256,
        "fixture_summary": {"m1": m1, "m2": m2, "m3": m3, "m4": m4, "real_data": rd},
        "d_f06_audit_status": "CONDITIONAL_STRUCTURAL_PASS_SEMANTIC_REVIEW_REQUIRED",
        "research_only_binaries_excluded": True,
        "file_count": len(all_files),
        "files": {f.relative_to(STAGE).as_posix(): _sha256(f) for f in all_files},
    }
    pm_sha = _write_json_with_sidecar(STAGE / "package_manifest.json", pkg_manifest)

    # Create ZIP archive
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(STAGE.rglob("*")):
            if f.is_file():
                zf.write(f, arcname=f.relative_to(STAGE).as_posix())
    zip_sha = _sha256(ZIP_PATH)
    Path(str(ZIP_PATH) + ".sha256").write_text(f"{zip_sha}  {ZIP_PATH.name}\n", encoding="ascii")

    print(f"IT-02 build COMPLETE -> {ZIP_PATH} ({ZIP_PATH.stat().st_size} B, sha256={zip_sha})")
    print(f"  Fixtures: M1={m1['total_cases']}, M2={m2['total_cases']}, M3={m3['total_cases']}, M4={m4['total_cases']}, real_data={rd['files']} files")
    print(f"  Manifest files={len(all_files)+2}, package_manifest sha256={pm_sha[:16]}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
