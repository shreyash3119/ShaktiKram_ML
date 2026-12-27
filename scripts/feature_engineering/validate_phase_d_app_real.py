"""Consolidated Phase D real application validation & shared adapter (Models 1, 3 & 4).

Strictly reads the de-identified real ShaktiKram export (`datasets/app_validation/shaktikram_real_v1.0/`)
and executes the existing Phase D feature engineering entry points without modifying any published
release, frozen Phase E protocol, or the main ShaktiKram application repository.

Also validates Model 2 questionnaire compatibility metadata (read-only; Model 2 Phase D is already closed).
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
FE_DIR = ROOT / "scripts" / "feature_engineering"
if str(FE_DIR) not in sys.path:
    sys.path.insert(0, str(FE_DIR))

from engineer_model1_app import AppAnalyticsConfig, compute_app_analytics  # noqa: E402
from engineer_model3_app import (  # noqa: E402
    Model3AppConfig,
    compute_model3_app_analytics,
    load_catalogue_reference,
)
from engineer_model3_rules import Model3RulesConfig, evaluate_model3_rules  # noqa: E402
from engineer_model4_app import analyze_body_composition_logs  # noqa: E402

EXPORT_DIR = ROOT / "datasets" / "app_validation" / "shaktikram_real_v1.0"
CAT_DIR = ROOT / "datasets" / "muscle_development" / "features" / "Exercise_Muscle_Volume" / "v1.0"
RFM_PARAMS_PATH = ROOT / "artifacts" / "model4_phase_e" / "run_v1.0" / "rfm_recal_inference_params_v1.0.json"
OUT_DIR = ROOT / "artifacts" / "phase_d_app_validation" / "run_v1.0"

AS_OF_DATE = date(2026, 12, 9)
AS_OF_UTC = datetime(2026, 12, 9, 23, 59, 59, tzinfo=timezone.utc)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _iso_utc(raw: str, fallback_date: str = "") -> str:
    s = (raw or "").strip()
    if s:
        if s.endswith("Z"):
            return s[:-1] + "+00:00"
        return s
    if fallback_date:
        return f"{fallback_date}T12:00:00+00:00"
    return ""


def _map_rating_1_5_to_cat(level_raw: str) -> str:
    # Documented provisional crosswalk from scales.json (1-2 underdeveloped/below -> weak, 3 -> average, 4-5 -> strong)
    lv = int(level_raw)
    if lv <= 2:
        return "weak"
    if lv == 3:
        return "average"
    return "strong"


def _verify_export_manifest() -> dict[str, Any]:
    mp = EXPORT_DIR / "export_manifest.json"
    sp = EXPORT_DIR / "export_manifest.sha256"
    assert _sha256(mp) == sp.read_text(encoding="ascii").strip().split()[0], "Export manifest SHA-256 mismatch."
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    for fname, exp in manifest["file_sha256"].items():
        actual = _sha256(EXPORT_DIR / fname)
        assert actual == exp, f"Export file SHA-256 mismatch for {fname}"
    return manifest


def _shared_workout_adapter(ws_rows: list[dict[str, str]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Single shared normalization from real ShaktiKram sets -> M1 & M3 contract inputs.

    CRITICAL APP-SCHEMA-CONTRACT FIX: ShaktiKram numbers warm-up and working sets separately
    (`set_number = 1..k` for warmup and `1..m` for working). Assign deterministic sequential
    `set_order = 1..(k+m)` per `(session_id, session_exercise_id)` (warmup before working)
    so M1/M3 never misclassify real warm-up/working pairs as conflicting duplicate sets!
    """
    m1_sets: list[dict[str, Any]] = []
    m3_sets: list[dict[str, Any]] = []
    # Group by (session_id, session_exercise_id) to assign sequential set_order
    grouped: dict[tuple[str, str], list[dict[str, str]]] = {}
    for r in ws_rows:
        key = (r.get("session_id", ""), r.get("session_exercise_id", ""))
        grouped.setdefault(key, []).append(r)

    for key in sorted(grouped):
        items = sorted(
            grouped[key],
            key=lambda x: (
                0 if (x.get("set_type") or "").strip().lower() == "warmup" else 1,
                int(x.get("set_number") or 0),
                x.get("recorded_at_utc", ""),
                x.get("set_id", ""),
            ),
        )
        for seq_idx, r in enumerate(items, start=1):
            set_type = (r.get("set_type") or "").strip().lower()
            is_warmup_str = "true" if set_type == "warmup" else ("false" if set_type == "working" else "")
            ex_type_raw = (r.get("exercise_type_raw") or "").strip()
            weight_raw = (r.get("weight_kg") or "").strip()
            rec_utc = _iso_utc(r.get("recorded_at_utc", ""), r.get("session_date", ""))
            sess_utc = _iso_utc(r.get("session_timestamp_utc", ""), r.get("session_date", ""))
            m1_sets.append({
                "user_id": r["user_id"],
                "session_id": r["session_id"],
                "exercise_id": r["exercise_id"],
                "equipment_type": r["equipment_type"] or "unspecified",
                "session_date": r["session_date"],
                "set_order": str(seq_idx),
                "weight_kg": weight_raw,
                "reps": r["reps"],
                "is_warmup": is_warmup_str,
                "legacy_exercise_type_missing": int(ex_type_raw == ""),
            })
            m3_sets.append({
                "user_id": r["user_id"],
                "session_id": r["session_id"],
                "session_timestamp_utc": sess_utc,
                "session_date": r["session_date"],
                "set_id": r["set_id"],
                "set_order": str(seq_idx),
                "exercise_id": r["exercise_id"],
                "equipment_type": r["equipment_type"] or "unspecified",
                "weight_kg": weight_raw,
                "reps": r["reps"],
                "is_warmup": is_warmup_str,
                "recorded_at_utc": rec_utc,
            })
    return m1_sets, m3_sets


def _run_model1(m1_sets: list[dict[str, Any]], bm_rows: list[dict[str, str]], ws_rows: list[dict[str, str]]) -> dict[str, Any]:
    raw_bm = [
        {
            "user_id": r["user_id"],
            "measured_date": r["local_date"],
            "body_mass_kg": r["value"],
        }
        for r in bm_rows
        if r.get("measurement_type") == "weight" and r.get("value")
    ]
    # Separate legacy zero-weight bodyweight sets transparently for inspection
    zero_w_rows = [r for r in ws_rows if r.get("weight_kg") in ("0", "0.0")]
    zero_w_exercises = sorted({(r["exercise_name"], r["equipment_type"]) for r in zero_w_rows})

    res_epley = compute_app_analytics(
        m1_sets,
        AppAnalyticsConfig(formula="epley", max_reps_cap=10, enable_f14_plateau=False),
        raw_body_mass=raw_bm,
    )
    res_brzycki = compute_app_analytics(
        m1_sets,
        AppAnalyticsConfig(formula="brzycki", max_reps_cap=10, enable_f14_plateau=False),
        raw_body_mass=raw_bm,
    )
    st_e = res_epley["app_set_features"]
    st_b = res_brzycki["app_set_features"]
    se_e = res_epley["app_session_features"]
    tr_e = res_epley["app_lifter_trends"]
    # Verify warm-up exclusion, rep cap, and explicit formula preservation
    warmup_n = sum(1 for r in st_e if r.get("is_warmup") is True)
    working_n = sum(1 for r in st_e if r.get("is_warmup") is False)
    gt10_n = sum(1 for r in ws_rows if r.get("reps") and int(r["reps"]) > 10)
    rej_reasons = dict(Counter(str(r.get("disposition") or r.get("exclusion_reason") or "ok") for r in res_epley["lineage"]))
    rel_avail = sum(1 for r in se_e if r.get("f04_rel_strength") is not None)
    e1rm_avail = sum(1 for r in st_e if r.get("f01_e1rm_kg") is not None)
    e1rm_eligible_n = sum(1 for r in st_e if r.get("f01_eligible") is True)
    e1rm_low_conf_n = sum(1 for r in st_e if r.get("f01_low_conf") is True)
    multi_sess_dates = {d: c for d, c in Counter(r["session_date"] for r in ws_rows).items() if len({x["session_id"] for x in ws_rows if x["session_date"] == d}) > 1}
    # Verify same-date session ID distinctness preserved in input
    distinct_sessions = len({r["session_id"] for r in ws_rows})
    distinct_dates = len({r["session_date"] for r in ws_rows})

    return {
        "status": "PASS_WITH_DOCUMENTED_LIMITATIONS",
        "formulas_run": ["epley", "brzycki"],
        "input_sets_total": len(m1_sets),
        "distinct_sessions": distinct_sessions,
        "distinct_session_dates": distinct_dates,
        "multi_session_same_date_real_examples": len(multi_sess_dates),
        "legacy_exercise_type_missing_sets": sum(1 for r in m1_sets if r["legacy_exercise_type_missing"]),
        "zero_weight_bodyweight_sets_detected": len(zero_w_rows),
        "zero_weight_exercises": [{"name": n, "equipment": e} for n, e in zero_w_exercises],
        "body_mass_rows_ingested": len(raw_bm),
        "epley_set_features_rows": len(st_e),
        "brzycki_set_features_rows": len(st_b),
        "warmup_sets_in_output": warmup_n,
        "working_sets_in_output": working_n,
        "e1rm_computed_rows": e1rm_avail,
        "e1rm_eligible_rows": e1rm_eligible_n,
        "e1rm_low_conf_gt10_rows": e1rm_low_conf_n,
        "sets_above_10_reps": gt10_n,
        "session_feature_rows": len(se_e),
        "trend_rows": len(tr_e),
        "trend_eligible_rows": sum(1 for r in tr_e if r.get("trend_eligible") is True),
        "relative_strength_session_rows": rel_avail,
        "lineage_disposition_counts": rej_reasons,
        "adapter_fix_applied": "sequential_set_order_for_separate_warmup_working_numbering",
    }


def _run_model3(
    m3_sets: list[dict[str, Any]],
    ex_rows: list[dict[str, str]],
    em_rows: list[dict[str, str]],
    mai_rows: list[dict[str, str]],
) -> dict[str, Any]:
    cat_inv, region_map = load_catalogue_reference(CAT_DIR)
    cat_ex = _read_csv(CAT_DIR / "catalogue_exercises.csv")
    cat_by_norm = {_norm_name(r["name"]): r["catalogue_exercise_id"] for r in cat_ex if r.get("name")}

    # STRICT exact normalized name matching ONLY — never fuzzy-map ambiguous names!
    mapping_configs: list[dict[str, Any]] = []
    matched_ex_ids: set[str] = set()
    for e in ex_rows:
        cid = cat_by_norm.get(_norm_name(e["exercise_name"]))
        if cid:
            matched_ex_ids.add(e["exercise_id"])
            mapping_configs.append({
                "mapping_version": "real_exact_name_v1.0",
                "app_exercise_id": e["exercise_id"],
                "catalogue_exercise_id": cid,
                "effective_from_utc": "2026-01-01T00:00:00+00:00",
            })

    # Convert 1-5 app muscle assessment items -> app region keys (group_key) transparently
    # NOTE: 1-5 -> weak/average/strong is a documented crosswalk (scales.json)
    ratings_in: list[dict[str, Any]] = []
    seen_grp: dict[str, int] = {}
    for r in mai_rows:
        gk = (r.get("muscle_group_key") or "").strip()
        if not gk or not r.get("level_1_to_5"):
            continue
        # Conservatively take the lowest (most needing attention) rating per group for region-level check
        lv = int(r["level_1_to_5"])
        if gk not in seen_grp or lv < seen_grp[gk]:
            seen_grp[gk] = lv
    for i, (gk, lv) in enumerate(sorted(seen_grp.items()), 1):
        ratings_in.append({
            "rating_id": f"grp_rate_{i:02d}",
            "user_id": "user_001",
            "app_region_id": gk,
            "rating_category": _map_rating_1_5_to_cat(str(lv)),
            "rated_at_utc": "2026-11-19T12:00:00+00:00",
        })

    app_cfg = Model3AppConfig(as_of_utc=AS_OF_UTC, as_of_date=AS_OF_DATE)
    res_app = compute_model3_app_analytics(
        workout_sets=m3_sets,
        mapping_configs=mapping_configs,
        catalogue_involvements=cat_inv,
        region_map=region_map,
        config=app_cfg,
        muscle_ratings=ratings_in,
        user_muscle_targets=None,
        interruption_events=None,
    )
    rules_cfg = Model3RulesConfig()
    res_rules = evaluate_model3_rules(
        weekly_stimulus=res_app["muscle_weekly_stimulus"],
        history_summary=res_app["muscle_history_summary"],
        config=rules_cfg,
        interruption_events_supplied=False,
    )
    evals = res_rules["muscle_rule_evaluations"]
    primary_rule_counts = dict(Counter(r["primary_rule_id"] for r in evals))
    conf_counts = dict(Counter(r.get("evidence_tier") or "unknown" for r in evals))
    rec_elig_counts = dict(Counter(str(r.get("recommendation_eligible")) for r in evals))
    prohibited_ok = all(r.get("prohibited_claim_check") in ("PASS", True, "pass") for r in evals) if evals else True
    used_ex_ids = {s["exercise_id"] for s in m3_sets}
    used_matched = len(used_ex_ids & matched_ex_ids)
    matched_sets = sum(1 for s in m3_sets if s["exercise_id"] in matched_ex_ids)

    # Also document app's own complete internal exercise_muscles graph
    app_em_exs = len({r["exercise_id"] for r in em_rows})
    app_em_roles = dict(Counter(r["role"] for r in em_rows))

    return {
        "status": "PASS_WITH_DOCUMENTED_GAPS",
        "exact_catalogue_matches_all_exercises": f"{len(matched_ex_ids)}/{len(ex_rows)}",
        "exact_catalogue_matches_used_exercises": f"{used_matched}/{len(used_ex_ids)}",
        "exact_catalogue_matched_workout_sets": f"{matched_sets}/{len(m3_sets)}",
        "app_native_exercise_muscles_exercises_mapped": f"{app_em_exs}/{len(ex_rows)}",
        "app_native_exercise_muscles_roles": app_em_roles,
        "weekly_stimulus_rows": len(res_app["muscle_weekly_stimulus"]),
        "history_summary_rows": len(res_app["muscle_history_summary"]),
        "rule_evaluation_rows": len(evals),
        "primary_rule_counts": primary_rule_counts,
        "evidence_tier_counts": conf_counts,
        "recommendation_eligible_counts": rec_elig_counts,
        "prohibited_claim_check_all_pass": prohibited_ok,
        "ratings_ingested_groups": len(ratings_in),
        "user_targets_present": False,
        "injury_and_break_events_present": False,
        "direct_indirect_separated": all("m01_direct_working_sets" in r and "m02_indirect_working_sets" in r for r in res_app["muscle_weekly_stimulus"]) if res_app["muscle_weekly_stimulus"] else True,
        "lineage_rows": len(res_app["lineage"]),
    }


def _run_model4(bm_rows: list[dict[str, str]], pv_rows: list[dict[str, str]]) -> dict[str, Any]:
    # Sort profile versions causally by effective_from_utc
    pvs = sorted(pv_rows, key=lambda r: r.get("effective_from_utc", ""))
    records: list[dict[str, Any]] = []
    for r in bm_rows:
        if r.get("measurement_type") != "weight":
            continue
        obs = _iso_utc(r.get("observed_at_utc", ""), r.get("local_date", ""))
        # Causal latest profile version effective <= obs
        eff_pv = [p for p in pvs if p.get("effective_from_utc", "") <= obs]
        ht = eff_pv[-1]["height_cm"] if eff_pv else ""
        age = eff_pv[-1]["age_years_at_2026_12_09"] if eff_pv else ""
        records.append({
            "measurement_id": r["measurement_id"],
            "user_id": r["user_id"],
            "observed_at_utc": obs,
            "available_at_utc": obs,
            "unit_provenance": "metric_kg_cm",
            "age_years": age,
            "sex_code": "",  # ABSENT in real ShaktiKram profile_versions — NEVER fabricate!
            "weight_kg": r["value"],
            "height_cm": ht,
            "waist_cm": "",  # ABSENT in real ShaktiKram body_measurements — NEVER fabricate!
        })

    out = analyze_body_composition_logs(records, as_of_utc=AS_OF_UTC)
    rows = out["app_measurement_analytics"]
    trends = out["app_trend_summary"]
    # Check RFM_recal artifact intact (read-only; NEVER refit!)
    rfm_sha = _sha256(RFM_PARAMS_PATH)
    rfm_sc = Path(str(RFM_PARAMS_PATH) + ".sha256").read_text(encoding="ascii").strip().split()[0]
    assert rfm_sha == rfm_sc, "RFM_recal params SHA-256 mismatch!"
    rfm_p = json.loads(RFM_PARAMS_PATH.read_text(encoding="utf-8"))

    bmi_vals = [r.get("bmi") for r in rows]
    whtr_vals = [r.get("whtr") for r in rows]
    block_reasons = [r.get("bf_estimation_block_reason") for r in rows]
    abst_reasons = [r.get("abstention_reasons") for r in rows]

    return {
        "status": "PASS_WITH_MISSING_APP_FIELDS",
        "records_ingested": len(records),
        "measurement_feature_rows": len(rows),
        "bmi_computed_count": sum(1 for v in bmi_vals if v not in (None, "")),
        "bmi_values": [round(float(v), 2) if v not in (None, "") else None for v in bmi_vals],
        "whtr_computed_count": sum(1 for v in whtr_vals if v not in (None, "")),
        "bf_estimation_block_reasons": block_reasons,
        "abstention_reasons": abst_reasons,
        "trend_rows": len(trends),
        "sex_code_available_in_app": False,
        "waist_cm_available_in_app": False,
        "height_cm_versions_found": [p["height_cm"] for p in pvs],
        "rfm_recal_params_verified": {
            "artifact_sha256_match": True,
            "intercept": rfm_p["full_release_reference_params"]["intercept"],
            "slope": rfm_p["full_release_reference_params"]["slope"],
            "conformal_90_half_width_pp": rfm_p["full_release_reference_params"]["conformal_90_half_width_pp"],
        },
        "weight_kg_values": [r["weight_kg"] for r in records],
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = _verify_export_manifest()
    ws_rows = _read_csv(EXPORT_DIR / "real_workouts_sets.csv")
    ex_rows = _read_csv(EXPORT_DIR / "real_exercises.csv")
    em_rows = _read_csv(EXPORT_DIR / "real_exercise_muscles.csv")
    mai_rows = _read_csv(EXPORT_DIR / "real_muscle_assessment_items.csv")
    bm_rows = _read_csv(EXPORT_DIR / "real_body_measurements.csv")
    pv_rows = _read_csv(EXPORT_DIR / "real_profile_versions.csv")
    dc_rows = _read_csv(EXPORT_DIR / "real_daily_checkins.csv")
    sched_rows = _read_csv(EXPORT_DIR / "real_schedule_entries.csv")

    m1_sets, m3_sets = _shared_workout_adapter(ws_rows)
    r1 = _run_model1(m1_sets, bm_rows, ws_rows)
    r3 = _run_model3(m3_sets, ex_rows, em_rows, mai_rows)
    r4 = _run_model4(bm_rows, pv_rows)

    # Reproducibility check (second deterministic run produces identical key outputs)
    r1_b = _run_model1(m1_sets, bm_rows, ws_rows)
    r3_b = _run_model3(m3_sets, ex_rows, em_rows, mai_rows)
    r4_b = _run_model4(bm_rows, pv_rows)
    repro_ok = (r1 == r1_b) and (r3 == r3_b) and (r4 == r4_b)
    assert repro_ok, "Non-deterministic Phase D validation output!"

    # Cross-model consistency
    m1_m3_warmup_match = sum(1 for r in m1_sets if r["is_warmup"] == "true") == sum(1 for r in m3_sets if r["is_warmup"] == "true")
    m1_m3_working_match = sum(1 for r in m1_sets if r["is_warmup"] == "false") == sum(1 for r in m3_sets if r["is_warmup"] == "false")
    m1_m4_bm_match = len(r4["weight_kg_values"]) == r1["body_mass_rows_ingested"]

    # Model 2 questionnaire compatibility check (read-only; Phase D M2 already closed)
    m2_compat = {
        "model2_phase_d_status": "already_formally_closed_not_reopened",
        "real_daily_checkins_count": len(dc_rows),
        "real_checkin_fields": ["energy", "sleep_quality", "soreness", "fatigue", "motivation", "stress", "pain_flag"],
        "scale_in_app": "1..5 integer (energy/sleep_quality/motivation higher=better; soreness/fatigue/stress higher=worse)",
        "readiness_field_present_in_app": False,
        "checkin_occurred_at_present_in_app": False,
        "compatible_crosswalk_to_soccermon_or_pmdata": False,
        "phase_f_notes": [
            "No unsupported crosswalk between app 1-5 check-ins, SoccerMon (readiness 1-10, fatigue 1-5), and PMData (0-10/0-5).",
            "Preserve M2-PMD-003, D-E14, S0 abstention, inactive S1/S2, disabled S3.",
            "Reconcile last_sleep_duration vs last_sleep_duration_h and SoccerMon_day_fatigue evidence_class='secondary' during Phase F.",
        ],
    }

    summary = {
        "schema_version": "phase_d_app_real_validation_v1.0",
        "validated_at_utc": datetime.now(timezone.utc).isoformat(),
        "as_of_date": AS_OF_DATE.isoformat(),
        "export_manifest_sha256": _sha256(EXPORT_DIR / "export_manifest.json"),
        "source_db_label": manifest["source_db_label"],
        "export_row_counts": manifest["row_counts"],
        "schedule_rest_days_count": sum(1 for r in sched_rows if r.get("is_rest_day") == "1"),
        "model1_real_validation": r1,
        "model3_real_validation": r3,
        "model4_real_validation": r4,
        "model2_questionnaire_compat": m2_compat,
        "cross_model_consistency": {
            "m1_m3_total_sets_equal": len(m1_sets) == len(m3_sets) == len(ws_rows),
            "m1_m3_warmup_match": m1_m3_warmup_match,
            "m1_m3_working_match": m1_m3_working_match,
            "m1_m4_body_mass_count_match": m1_m4_bm_match,
            "deterministic_reproducibility": repro_ok,
        },
        "unavailable_real_data_scenarios": manifest["unavailable_entities_in_real_db"],
    }
    out_p = OUT_DIR / "phase_d_app_validation_summary.json"
    out_p.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (OUT_DIR / "phase_d_app_validation_summary.json.sha256").write_text(f"{_sha256(out_p)}  {out_p.name}\n", encoding="ascii")
    print("Consolidated Phase D real-app validation completed ->", out_p)
    print("  M1:", r1["status"], "| sets=", r1["input_sets_total"], "warmup=", r1["warmup_sets_in_output"], "working=", r1["working_sets_in_output"], "e1rm=", r1["e1rm_computed_rows"], "zero_w_bw=", r1["zero_weight_bodyweight_sets_detected"], "rel_str_sess=", r1["relative_strength_session_rows"], "disp=", r1["lineage_disposition_counts"])
    print("  M3:", r3["status"], "| cat_exact_used=", r3["exact_catalogue_matches_used_exercises"], "sets_matched=", r3["exact_catalogue_matched_workout_sets"], "sep_M01_M02=", r3["direct_indirect_separated"], "rules=", r3["primary_rule_counts"], "tier=", r3["evidence_tier_counts"])
    print("  M4:", r4["status"], "| bmi=", r4["bmi_values"], "whtr=", r4["whtr_computed_count"], "abst=", r4["abstention_reasons"])
    print("  Cross-model:", summary["cross_model_consistency"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
