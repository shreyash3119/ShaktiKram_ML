"""Consolidated Model 3 Phase E2-E7 scenario, boundary, sensitivity & reproducibility runner.

Reuses verified `engineer_model3_app.py`, `engineer_model3_rules.py`, and
`Exercise_Muscle_Volume/v1.0` without rebuilding the rules engine or creating
large synthetic datasets.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
FE_DIR = REPO_ROOT / "scripts/feature_engineering"
if str(FE_DIR) not in sys.path:
    sys.path.insert(0, str(FE_DIR))

from engineer_model3_app import (  # noqa: E402
    Model3AppConfig,
    compute_model3_app_analytics,
    load_catalogue_reference,
)
from engineer_model3_rules import (  # noqa: E402
    BLOCKED_OR_DEFERRED_IDS,
    PROHIBITED_PHRASES,
    Model3RulesConfig,
    evaluate_model3_rules,
)

PROTOCOL_PATH = REPO_ROOT / "scripts/model_development/configs/model3_phase_e_protocol_v1.0.yaml"
CAT_DIR = REPO_ROOT / "datasets/muscle_development/features/Exercise_Muscle_Volume/v1.0"
OUT_ROOT = REPO_ROOT / "artifacts/model3_phase_e/run_v1.0"

AS_OF_DATE = date(2026, 3, 15)  # Sunday (complete ISO week W11)
AS_OF_UTC = datetime(2026, 3, 15, 23, 59, 0, tzinfo=timezone.utc)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def derive_confidence_state(rule_row: dict[str, Any]) -> str:
    """Weakest-component non-probabilistic data-sufficiency confidence label."""
    if not rule_row["data_quality_passed"] or not rule_row["history_4w_passed"] or rule_row["active_injury_flag"]:
        return "insufficient"
    if rule_row["rating_status"] in {"stale", "unknown"}:
        return "insufficient"
    if (
        rule_row["rating_status"] == "aging"
        or rule_row["break_weeks_8w"] > 0
        or rule_row["injury_context_status"] == "INJURY_STATUS_UNKNOWN_NO_LOG"
        or rule_row["region_coverage_status"] == "UNCERTAIN_UNMAPPED_EXERCISES"
    ):
        return "limited"
    return "sufficient"


def _make_sets(
    exercise_id: str,
    weeks: list[date],
    *,
    sets_per_week: int = 3,
    is_warmup_first: bool = False,
    unclassified_count: int = 0,
    extra_unmapped_exercise: str | None = None,
    extra_unmapped_sets: int = 0,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    idx = 1
    for wk_monday in weeks:
        sess_id = f"s_{wk_monday.isoformat()}"
        s_ts = f"{wk_monday.isoformat()}T18:00:00Z"
        rec_ts = f"{wk_monday.isoformat()}T19:00:00Z"
        for k in range(sets_per_week):
            wu = "true" if (is_warmup_first and k == 0) else "false"
            rows.append({
                "_source_row": idx + 1,
                "user_id": "u1",
                "session_id": sess_id,
                "session_timestamp_utc": s_ts,
                "session_date": wk_monday.isoformat(),
                "set_id": f"set_{idx}",
                "set_order": k + 1,
                "exercise_id": exercise_id,
                "equipment_type": "barbell",
                "is_warmup": wu,
                "recorded_at_utc": rec_ts,
            })
            idx += 1
        if extra_unmapped_exercise and extra_unmapped_sets > 0:
            for k in range(extra_unmapped_sets):
                rows.append({
                    "_source_row": idx + 1,
                    "user_id": "u1",
                    "session_id": sess_id,
                    "session_timestamp_utc": s_ts,
                    "session_date": wk_monday.isoformat(),
                    "set_id": f"set_{idx}",
                    "set_order": 100 + k,
                    "exercise_id": extra_unmapped_exercise,
                    "equipment_type": "other",
                    "is_warmup": "false",
                    "recorded_at_utc": rec_ts,
                })
                idx += 1
    for u in range(unclassified_count):
        wk_d = weeks[-1].isoformat()
        rows.append({
            "_source_row": idx + 1,
            "user_id": "u1",
            "session_id": f"s_{wk_d}",
            "session_timestamp_utc": f"{wk_d}T18:00:00Z",
            "session_date": wk_d,
            "set_id": f"uncls_{u}",
            "set_order": 500 + u,
            "exercise_id": exercise_id,
            "equipment_type": "barbell",
            "is_warmup": "",  # missing warmup classification -> unclassified
            "recorded_at_utc": f"{wk_d}T19:00:00Z",
        })
        idx += 1
    return rows


def _pick_exercises(cat_inv: dict[str, list[tuple[str, str]]], region_map: dict[str, str]) -> tuple[str, str, str]:
    """Pick a real mapped direct+indirect exercise (chest) and an unmapped ID from catalogue v1.0."""
    for ex_id, links in sorted(cat_inv.items()):
        direct_regs = {region_map[m] for m, inv in links if inv == "direct" and m in region_map}
        indirect_regs = {region_map[m] for m, inv in links if inv == "indirect" and m in region_map}
        if "chest" in direct_regs and (indirect_regs - direct_regs):
            return ex_id, sorted(indirect_regs - direct_regs)[0], "unmapped_custom_exercise_xyz"
    raise AssertionError("Expected a dual direct+indirect chest exercise in catalogue v1.0.")


def _run_case(
    cat_inv: list[dict[str, Any]],
    region_map: dict[str, str],
    workout_sets: list[dict[str, Any]],
    mapping_configs: list[dict[str, Any]],
    *,
    app_cfg: Model3AppConfig | None = None,
    rules_cfg: Model3RulesConfig | None = None,
    ratings: list[dict[str, Any]] | None = None,
    targets: list[dict[str, Any]] | None = None,
    events: list[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    ac = app_cfg or Model3AppConfig(as_of_utc=AS_OF_UTC, as_of_date=AS_OF_DATE)
    rc = rules_cfg or Model3RulesConfig()
    app_out = compute_model3_app_analytics(
        workout_sets=workout_sets,
        mapping_configs=mapping_configs,
        catalogue_involvements=cat_inv,
        region_map=region_map,
        config=ac,
        muscle_ratings=ratings,
        user_muscle_targets=targets,
        interruption_events=events,
    )
    rules_out = evaluate_model3_rules(
        weekly_stimulus=app_out["muscle_weekly_stimulus"],
        history_summary=app_out["muscle_history_summary"],
        config=rc,
        interruption_events_supplied=(events is not None),
    )
    # Check zero prohibited phrases in EVERY explanation
    for r in rules_out["muscle_rule_evaluations"]:
        low = r["explanation_text"].lower()
        assert not any(p in low for p in PROHIBITED_PHRASES), f"Prohibited phrase in {r['explanation_text']}"
        r["confidence_state"] = derive_confidence_state(r)
    return {r["app_region_id"]: r for r in rules_out["muscle_rule_evaluations"]}


def main() -> int:
    t0 = time.perf_counter()
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    proto = yaml.safe_load(PROTOCOL_PATH.read_text(encoding="utf-8"))

    # Verify catalogue manifest SHA-256
    mp, sp = CAT_DIR / "release_manifest.json", CAT_DIR / "release_manifest.sha256"
    exp_sha = sp.read_text(encoding="ascii").strip().split()[0]
    assert _sha256(mp) == exp_sha, "Exercise_Muscle_Volume manifest SHA-256 mismatch."
    cat_inv, region_map = load_catalogue_reference(CAT_DIR)
    dual_ex, indirect_reg, unmapped_ex = _pick_exercises(cat_inv, region_map)

    # 6 complete Monday anchors ending 2026-03-09 (as_of 2026-03-15)
    wks_6 = [date(2026, 2, 2) + timedelta(days=7 * i) for i in range(6)]
    wks_2 = wks_6[-2:]

    map_cfg = [{
        "mapping_version": "v1",
        "app_exercise_id": dual_ex,
        "catalogue_exercise_id": dual_ex,
        "effective_from_utc": "2025-01-01T00:00:00Z",
    }]
    tgt_chest = [{"user_id": "u1", "app_region_id": "chest", "target_direct_sets_per_week": 10, "effective_from_date": "2026-01-01"}]
    rat_weak_cur = [{"rating_id": "r1", "user_id": "u1", "app_region_id": "chest", "rating_category": "weak", "rated_at_utc": "2026-03-10T12:00:00Z"}]
    rat_weak_aging = [{"rating_id": "r1", "user_id": "u1", "app_region_id": "chest", "rating_category": "weak", "rated_at_utc": "2026-02-23T12:00:00Z"}]  # 20d
    rat_weak_stale = [{"rating_id": "r1", "user_id": "u1", "app_region_id": "chest", "rating_category": "weak", "rated_at_utc": "2026-02-10T12:00:00Z"}]  # 33d
    rat_avg = [{"rating_id": "r1", "user_id": "u1", "app_region_id": "chest", "rating_category": "average", "rated_at_utc": "2026-03-10T12:00:00Z"}]
    rat_strong = [{"rating_id": "r1", "user_id": "u1", "app_region_id": "chest", "rating_category": "strong", "rated_at_utc": "2026-03-10T12:00:00Z"}]
    inj_chest = [{"event_id": "e1", "user_id": "u1", "event_type": "injury", "affected_app_region_id": "chest", "start_date": "2026-03-01", "end_date": ""}]
    brk_wk = [{"event_id": "e2", "user_id": "u1", "event_type": "break", "affected_app_region_id": "", "start_date": "2026-02-23", "end_date": "2026-03-01"}]

    scenarios: dict[str, dict[str, Any]] = {}

    # 1. Sufficient history + weak rating + below target -> R5 triggered (confidence=limited because no injury log)
    r1 = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3, is_warmup_first=True), map_cfg, ratings=rat_weak_cur, targets=tgt_chest)
    assert r1["chest"]["primary_rule_id"] == "R5_WEAK_MUSCLE_PRIORITY"
    assert r1["chest"]["m01_latest_direct_sets"] == 2  # warm-up excluded!
    assert r1["chest"]["injury_context_status"] == "INJURY_STATUS_UNKNOWN_NO_LOG"
    assert r1["chest"]["confidence_state"] == "limited"
    # Direct/indirect strictly separate
    assert r1[indirect_reg]["m01_latest_direct_sets"] == 0 and r1[indirect_reg]["m02_latest_indirect_sets"] == 2
    scenarios["S01_sufficient_weak_and_direct_indirect_sep"] = {"status": "PASS", "primary_rule": r1["chest"]["primary_rule_id"], "chest_direct": r1["chest"]["m01_latest_direct_sets"], "indirect_reg": indirect_reg, "indirect_sets": r1[indirect_reg]["m02_latest_indirect_sets"], "confidence": r1["chest"]["confidence_state"]}

    # 2. Clean injury log (no active injury) -> confidence sufficient
    r2 = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, ratings=rat_weak_cur, targets=tgt_chest, events=[])
    assert r2["chest"]["confidence_state"] == "sufficient" and r2["chest"]["injury_context_status"] == "NO_ACTIVE_INJURY_IN_LOG"
    scenarios["S02_sufficient_with_clean_injury_log"] = {"status": "PASS", "confidence": r2["chest"]["confidence_state"]}

    # 3. Insufficient history (<4w) -> R2 descriptive fallback
    r3 = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_2, sets_per_week=3), map_cfg, ratings=rat_weak_cur, targets=tgt_chest)
    assert r3["chest"]["primary_rule_id"] == "R2_DATA_SUFFICIENCY" and r3["chest"]["overall_status"] == "DESCRIPTIVE_ONLY"
    assert r3["chest"]["confidence_state"] == "insufficient"
    scenarios["S03_insufficient_history_2w"] = {"status": "PASS", "primary_rule": r3["chest"]["primary_rule_id"], "overall_status": r3["chest"]["overall_status"]}

    # 4. Unmapped exercise degrades regional mapping coverage -> known direct sets RETAINED, R2 suppresses rec
    r4 = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3, extra_unmapped_exercise=unmapped_ex, extra_unmapped_sets=2), map_cfg, ratings=rat_weak_cur, targets=tgt_chest)
    assert r4["chest"]["m01_latest_direct_sets"] == 3  # known partial exposure retained!
    assert r4["chest"]["primary_rule_id"] == "R2_DATA_SUFFICIENCY" and r4["chest"]["region_coverage_status"] == "UNCERTAIN_UNMAPPED_EXERCISES"
    scenarios["S04_partial_unmapped_retains_known_exposure"] = {"status": "PASS", "retained_direct": r4["chest"]["m01_latest_direct_sets"], "worst_case_cov": r4["chest"]["region_worst_case_mapping_coverage"]}

    # 5. Classification coverage boundary (1 unclassified out of 19 -> 94.7% < 95% fails; 1/20 -> 95.0% passes)
    r5_fail = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3, unclassified_count=1), map_cfg, ratings=rat_weak_cur, targets=tgt_chest)
    assert r5_fail["chest"]["primary_rule_id"] == "R2_DATA_SUFFICIENCY" and "LOW_CLASSIFICATION_COVERAGE" in r5_fail["chest"]["reason_codes"]
    sets_20 = _make_sets(dual_ex, wks_6, sets_per_week=3, unclassified_count=1) + [{
        "_source_row": 999, "user_id": "u1", "session_id": f"s_{wks_6[-1].isoformat()}",
        "session_timestamp_utc": f"{wks_6[-1].isoformat()}T18:00:00Z", "session_date": wks_6[-1].isoformat(),
        "set_id": "extra_1", "set_order": 99, "exercise_id": dual_ex, "equipment_type": "barbell",
        "is_warmup": "false", "recorded_at_utc": f"{wks_6[-1].isoformat()}T19:00:00Z",
    }]
    r5_pass = _run_case(cat_inv, region_map, sets_20, map_cfg, ratings=rat_weak_cur, targets=tgt_chest)
    assert r5_pass["chest"]["data_quality_passed"] is True and r5_pass["chest"]["primary_rule_id"] == "R5_WEAK_MUSCLE_PRIORITY"
    scenarios["S05_classification_boundary_94_7_vs_95_0"] = {"status": "PASS", "cov_fail": r5_fail["chest"]["set_classification_coverage"], "cov_pass": r5_pass["chest"]["set_classification_coverage"]}

    # 6. Rating freshness (aging -> R5 limited w/ reminder; stale -> M11 abstains)
    r6_ag = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, ratings=rat_weak_aging, targets=tgt_chest, events=[])
    r6_st = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, ratings=rat_weak_stale, targets=tgt_chest, events=[])
    assert r6_ag["chest"]["m11_status"] == "TRIGGERED" and "RATING_AGING_REMINDER" in r6_ag["chest"]["reason_codes"] and r6_ag["chest"]["confidence_state"] == "limited"
    assert r6_st["chest"]["m11_status"] == "ABSTAIN" and "RATING_STALE" in r6_st["chest"]["reason_codes"]
    scenarios["S06_rating_freshness_aging_and_stale"] = {"status": "PASS", "aging_conf": r6_ag["chest"]["confidence_state"], "stale_m11": r6_st["chest"]["m11_status"]}

    # 7. Average & strong ratings never trigger R5 or volume reduction
    r7_av = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, ratings=rat_avg, targets=tgt_chest)
    r7_sr = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, ratings=rat_strong, targets=tgt_chest)
    assert r7_av["chest"]["m11_status"] == "NOT_PRIORITY" and "STRONG_RATING_NO_VOLUME_REDUCTION" in r7_sr["chest"]["reason_codes"]
    scenarios["S07_average_and_strong_rating_guards"] = {"status": "PASS", "avg_m11": r7_av["chest"]["m11_status"], "strong_m11": r7_sr["chest"]["m11_status"]}

    # 8. Missing user target -> R4 neutral descriptive fallback (still reports exposure!)
    r8 = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, ratings=rat_weak_cur, targets=None)
    assert r8["chest"]["primary_rule_id"] == "R4_CONFIG_PREREQUISITE" and r8["chest"]["overall_status"] == "DESCRIPTIVE_ONLY"
    assert r8["chest"]["m01_latest_direct_sets"] == 3 and r8["chest"]["m11_status"] == "ABSTAIN"
    scenarios["S08_missing_target_descriptive_fallback"] = {"status": "PASS", "primary_rule": r8["chest"]["primary_rule_id"], "direct_still_reported": r8["chest"]["m01_latest_direct_sets"]}

    # 9. Injury guard (R1) + conflicting conditions (injury + stale + break + missing target) -> R1 wins
    r9 = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, ratings=rat_weak_stale, targets=None, events=inj_chest + brk_wk)
    assert r9["chest"]["primary_rule_id"] == "R1_INJURY_GUARD" and r9["chest"]["overall_status"] == "SUPPRESSED"
    assert r9["chest"]["m10_status"] == "SUPPRESSED" and r9["chest"]["m11_status"] == "SUPPRESSED"
    scenarios["S09_conflicting_rules_injury_wins"] = {"status": "PASS", "primary_rule": r9["chest"]["primary_rule_id"], "suppressed": r9["chest"]["suppressed_rules"]}

    # 10. Interruption context (R3): break week annotated & excluded from trend denominators
    r10 = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, ratings=rat_weak_cur, targets=tgt_chest, events=brk_wk)
    assert r10["chest"]["break_weeks_8w"] == 1 and "BREAK_CONTEXT_ACTIVE" in r10["chest"]["reason_codes"]
    scenarios["S10_break_context_excluded"] = {"status": "PASS", "break_weeks_8w": r10["chest"]["break_weeks_8w"], "confidence": r10["chest"]["confidence_state"]}

    # 11. Determinism / payload reproducibility (two independent runs match identically)
    r1_b = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3, is_warmup_first=True), map_cfg, ratings=rat_weak_cur, targets=tgt_chest)
    assert r1 == r1_b
    scenarios["S11_deterministic_reproducibility"] = {"status": "PASS", "payload_identical": True}

    # 12. Threshold sensitivity (small targeted grid on partial-unmapped & rating-age scenarios)
    sens: dict[str, Any] = {"classification_coverage": {}, "mapping_coverage": {}, "rating_freshness": {}, "history_min_weeks": {}}
    s_cls = _make_sets(dual_ex, wks_6, sets_per_week=3, unclassified_count=1)  # 94.7%
    for thr in (0.90, 0.95, 0.98):
        out = _run_case(cat_inv, region_map, s_cls, map_cfg, app_cfg=Model3AppConfig(as_of_utc=AS_OF_UTC, as_of_date=AS_OF_DATE, min_classification_coverage=thr), rules_cfg=Model3RulesConfig(min_classification_coverage=thr), ratings=rat_weak_cur, targets=tgt_chest)
        sens["classification_coverage"][str(thr)] = out["chest"]["primary_rule_id"]
    s_map = _make_sets(dual_ex, wks_6, sets_per_week=3, extra_unmapped_exercise=unmapped_ex, extra_unmapped_sets=1)  # 75% mapped
    for thr in (0.80, 0.90, 0.95):
        out = _run_case(cat_inv, region_map, s_map, map_cfg, app_cfg=Model3AppConfig(as_of_utc=AS_OF_UTC, as_of_date=AS_OF_DATE, min_mapping_coverage=thr), rules_cfg=Model3RulesConfig(min_mapping_coverage=thr), ratings=rat_weak_cur, targets=tgt_chest)
        sens["mapping_coverage"][str(thr)] = out["chest"]["primary_rule_id"]
    for cur_d, ag_d in ((7, 14), (14, 28), (21, 42)):
        out = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, app_cfg=Model3AppConfig(as_of_utc=AS_OF_UTC, as_of_date=AS_OF_DATE, rating_current_days=cur_d, rating_aging_days=ag_d), ratings=rat_weak_aging, targets=tgt_chest)
        sens["rating_freshness"][f"{cur_d}/{ag_d}"] = out["chest"]["rating_status"] + ":" + out["chest"]["m11_status"]
    for h_req in (4, 8):
        out = _run_case(cat_inv, region_map, _make_sets(dual_ex, wks_6, sets_per_week=3), map_cfg, app_cfg=Model3AppConfig(as_of_utc=AS_OF_UTC, as_of_date=AS_OF_DATE, attention_min_weeks=h_req), rules_cfg=Model3RulesConfig(attention_min_weeks=h_req), ratings=rat_weak_cur, targets=tgt_chest)
        sens["history_min_weeks"][str(h_req)] = out["chest"]["primary_rule_id"]

    summary = {
        "schema_version": "model3_phase_e_summary_v1.0",
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.perf_counter() - t0, 3),
        "protocol_sha256": _sha256(PROTOCOL_PATH),
        "catalogue_manifest_sha256": exp_sha,
        "catalogue_exercise_used": dual_ex,
        "indirect_region_verified": indirect_reg,
        "scenarios_passed": len(scenarios),
        "scenarios": scenarios,
        "sensitivity": sens,
        "blocked_or_deferred_excluded": list(BLOCKED_OR_DEFERRED_IDS),
        "real_app_export_status": "pending_APP-SCHEMA-CONTRACT",
    }
    out_file = OUT_ROOT / "model3_phase_e_summary.json"
    out_file.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (OUT_ROOT / "model3_phase_e_summary.json.sha256").write_text(f"{_sha256(out_file)}  {out_file.name}\n", encoding="ascii")
    print(f"Model 3 Phase E verified: {len(scenarios)}/11 scenarios PASS in {summary['elapsed_seconds']}s -> {out_file}")
    print("Sensitivity:", json.dumps(sens, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
