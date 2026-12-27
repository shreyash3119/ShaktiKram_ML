"""Build the 3-7RM Strength Test Phase D feature release (D3 specification v1.0)."""

from __future__ import annotations

import argparse
import csv
import logging
import math
import statistics
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from model1_common import (  # noqa: E402
    E1RM_FORMULAS,
    ValidationLedger,
    check_rep_eligibility,
    compute_all_candidate_e1rms,
    compute_relative_strength,
    load_issue_register_rows,
    parse_positive_float,
    parse_positive_int,
    publish_staged_release,
    read_json,
    require,
    sha256_file,
    verify_input_checksums,
    write_csv_table,
    write_release_manifest,
)

VERSION = "0.1.1"
SPEC_VERSION = "1.0"
DATASET = "3-7RM_Strength_Test"
SOURCE_RUN_ID = "43cddb99-6b04-4213-97d6-560f98130aa2"

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets" / "progress_tracking"
SPEC_PATH = ROOT / "docs" / "feature_engineering_specifications" / "Model_1_Progress_Tracking" / "3-7RM_Phase_D_v1.0.md"
ISSUE_REGISTER_PATH = ROOT / "docs" / "preprocessing_specifications" / "Model_1_Progress_Tracking" / "ShaktiKram_Model_1_Issue_Register_v1_2.csv"
COMMON_PATH = SCRIPT_DIR / "model1_common.py"

EXPECTED_PHASE_C_HASHES = {
    "exercise_performance.csv": "b980b0c312d4d85d3239ebed2f704e74191ee3b51a8f99274bf00a414e4b514a",
    "participant_profile.csv": "5e225a6895d24bc0ab88892439b86eb31f583dcf97eeba687b1a0e79546a9109",
    "anthropometric_profile.csv": "d47998dfb0ba02dc369f934faab66c5afca0322fdcce8e544e62ffae9c06b66f",
}

EXPECTED_PERF_COLS = ["subject_id", "exercise", "load_kg", "reps", "qa_flag"]
EXPECTED_PROF_COLS = [
    "subject_id",
    "sex_code",
    "sex",
    "age",
    "body_mass_kg",
    "height_m",
    "body_fat_pct",
    "training_experience_years",
]
BLOCKED_COLUMNS = {"body_fat_pct", "SUBJECT_NUMBER", "GENDER", "AGE-ANSUR88", "ACR_HT-SIT", "STATURE"}
BENCH_EXERCISE = "Bench press"

SCHEMAS: dict[str, list[str]] = {
    "strength_3_7rm_features": [
        "subject_id",
        "exercise",
        "sex_code",
        "sex",
        "age",
        "body_mass_kg",
        "height_m",
        "training_experience_years",
        "load_kg",
        "reps",
        "qa_flag",
        "primary_norm_eligible",
        "exclusion_reason",
        *[f"cand_e1rm_{f}_kg" for f in E1RM_FORMULAS],
        *[f"cand_rel_strength_{f}" for f in E1RM_FORMULAS],
    ],
    "descriptive_norms_primary": [
        "exercise",
        "sex_code",
        "sex",
        "metric",
        "unit",
        "n_records",
        "n_participants",
        "median",
        "q25",
        "q75",
        "iqr",
        "min",
        "max",
        "sample_scope_note",
    ],
    "flagged_reps_separate_summary": [
        "subject_id",
        "exercise",
        "sex_code",
        "sex",
        "body_mass_kg",
        "load_kg",
        "reps",
        "qa_flag",
        "exclusion_reason",
        *[f"cand_e1rm_{f}_kg" for f in E1RM_FORMULAS],
        *[f"cand_rel_strength_{f}" for f in E1RM_FORMULAS],
    ],
    "cross_exercise_ratios_group_c": [
        "subject_id",
        "exercise",
        "reference_exercise",
        "sex_code",
        "sex",
        "primary_norm_eligible",
        *[f"ratio_{f}_vs_bench" for f in E1RM_FORMULAS],
        "group_classification",
        "scope_note",
    ],
    "coverage_eligibility": [
        "subject_id",
        "exercise",
        "qa_flag",
        "reps",
        "body_mass_valid",
        "primary_norm_eligible",
        "exclusion_reason",
    ],
    "lineage": [
        "subject_id",
        "exercise",
        "source_run_id",
        "performance_file",
        "performance_row",
        "profile_file",
        "profile_row",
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
    "strength_3_7rm_features": "Join performance with profile (excluding body_fat_pct) and compute candidate F01/F04",
    "descriptive_norms_primary": "Aggregate primary T7 descriptive statistics over 411 eligible records only",
    "flagged_reps_separate_summary": "Isolate and report the 9 REPS_OUTSIDE_3_7 (reps=8) records separately",
    "cross_exercise_ratios_group_c": "Compute Group C descriptive cross-exercise ratios relative to Bench press",
    "coverage_eligibility": "Record per-(subject_id, exercise) eligibility and exclusion reasons",
    "lineage": "Record Phase C source file and 1-based CSV row lineage for all 420 records",
    "feature_definitions": "Publish Group A/C definitions and explicit Group D exclusions",
    "validation_results": "Record mandatory Phase D verification ledger",
    "unresolved_issues": "Carry forward open 3-7RM register issues and downstream restrictions",
}


def _quantile_linear(sorted_vals: list[float], q: float) -> float:
    """Compute linear-interpolated quantile on non-empty sorted float list."""
    n = len(sorted_vals)
    require(n >= 1, "Empty values for quantile")
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _load_profiles(path: Path) -> dict[str, dict[str, Any]]:
    """Read and validate the 28 participant profiles without reading body_fat_pct as a feature."""
    profiles: dict[str, dict[str, Any]] = {}
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        require(reader.fieldnames == EXPECTED_PROF_COLS, f"Unexpected profile header: {reader.fieldnames}")
        for row_num, row in enumerate(reader, start=2):
            sid = row["subject_id"].strip()
            require(sid != "" and sid not in profiles, f"Duplicate or blank subject_id in profile: {sid!r}")
            sex_code = row["sex_code"].strip()
            sex = row["sex"].strip()
            require(
                (sex_code == "1" and sex == "Male") or (sex_code == "2" and sex == "Female"),
                f"Unexpected sex_code/sex pair for {sid}: {sex_code!r}/{sex!r}",
            )
            age = parse_positive_int(row["age"], f"{sid}.age")
            body_mass_kg = parse_positive_float(row["body_mass_kg"], f"{sid}.body_mass_kg")
            height_m = parse_positive_float(row["height_m"], f"{sid}.height_m")
            exp_text = row["training_experience_years"].strip()
            exp_years = int(exp_text)
            require(0 <= exp_years <= 5, f"Unexpected training_experience_years for {sid}: {exp_years}")
            # Intentionally ignore row["body_fat_pct"] (M1-021 / F25 Group D).
            profiles[sid] = {
                "subject_id": sid,
                "sex_code": sex_code,
                "sex": sex,
                "age": age,
                "body_mass_kg": body_mass_kg,
                "height_m": height_m,
                "training_experience_years": exp_years,
                "profile_row": row_num,
            }
    return profiles


def _load_performance(path: Path) -> list[dict[str, Any]]:
    """Read and validate all 420 3-7RM performance rows."""
    records: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        require(reader.fieldnames == EXPECTED_PERF_COLS, f"Unexpected performance header: {reader.fieldnames}")
        for row_num, row in enumerate(reader, start=2):
            sid = row["subject_id"].strip()
            exercise = row["exercise"].strip()
            require(sid != "" and exercise != "", f"Blank key at row {row_num}")
            key = (sid, exercise)
            require(key not in seen_keys, f"Duplicate (subject_id, exercise) key: {key}")
            seen_keys.add(key)
            load_kg = parse_positive_float(row["load_kg"], f"{sid}.{exercise}.load_kg")
            reps = parse_positive_int(row["reps"], f"{sid}.{exercise}.reps")
            qa_flag = row["qa_flag"].strip()
            require(qa_flag in {"", "REPS_OUTSIDE_3_7"}, f"Unexpected qa_flag {qa_flag!r} at row {row_num}")
            records.append(
                {
                    "subject_id": sid,
                    "exercise": exercise,
                    "load_kg": load_kg,
                    "reps": reps,
                    "qa_flag": qa_flag,
                    "performance_row": row_num,
                }
            )
    return records


def _audit_staged_outputs(stage: Path, expected_counts: dict[str, int]) -> None:
    """Re-read staged CSVs to verify schemas, row counts, and zero blocked-column leakage."""
    for table, cols in SCHEMAS.items():
        fpath = stage / f"{table}.csv"
        require(fpath.is_file(), f"Missing staged artifact: {fpath.name}")
        require(not any(c in BLOCKED_COLUMNS for c in cols), f"Blocked column found in schema {table}")
        with fpath.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader)
            require(header == cols, f"{fpath.name} header mismatch")
            row_count = sum(1 for _ in reader)
            require(row_count == expected_counts[table], f"{fpath.name} count {row_count} != {expected_counts[table]}")

    # Confirm zero flagged reps=8 rows entered primary descriptive norms.
    with (stage / "descriptive_norms_primary.csv").open("r", encoding="utf-8", newline="") as handle:
        norms = list(csv.DictReader(handle))
    all_load_rows = [r for r in norms if r["sex_code"] == "ALL" and r["metric"] == "load_kg"]
    require(sum(int(r["n_records"]) for r in all_load_rows) == 411, "Primary descriptive norms must sum to 411")

    with (stage / "flagged_reps_separate_summary.csv").open("r", encoding="utf-8", newline="") as handle:
        flagged = list(csv.DictReader(handle))
    require(len(flagged) == 9 and all(int(r["reps"]) == 8 for r in flagged), "Flagged summary must contain 9 reps=8 rows")


def build_release(stage: Path, processed_dir: Path) -> dict[str, Any]:
    """Validate Phase C inputs, compute 3-7RM Phase D tables, and stage manifest."""
    run_id = str(uuid.uuid4())
    now_utc = datetime.now(timezone.utc).isoformat()
    ledger = ValidationLedger(run_id)

    manifest_c_path = processed_dir / "release_manifest.json"
    require(manifest_c_path.is_file(), f"Missing Phase C manifest: {manifest_c_path}")
    manifest_c = read_json(manifest_c_path)
    ledger.check("V01a", "Phase C source run_id matches specification", SOURCE_RUN_ID, manifest_c.get("run_id"))
    ledger.check("V01b", "Phase C script version matches v0.2.1", "0.2.1", manifest_c.get("script_version"))

    expected_hashes = {processed_dir / name: digest for name, digest in EXPECTED_PHASE_C_HASHES.items()}
    for extra in (SPEC_PATH, ISSUE_REGISTER_PATH, COMMON_PATH, Path(__file__).resolve()):
        require(extra.is_file(), f"Missing supporting file: {extra}")
        expected_hashes[extra] = sha256_file(extra)
    hashes_before = verify_input_checksums(expected_hashes)
    ledger.check_true("V01c", "All Phase C input SHA-256 digests verified before build", True, "3 Phase C CSVs matched")

    profiles = _load_profiles(processed_dir / "participant_profile.csv")
    perf_rows = _load_performance(processed_dir / "exercise_performance.csv")

    perf_ids = {r["subject_id"] for r in perf_rows}
    prof_ids = set(profiles.keys())
    ledger.check("V02a", "Participant profile count equals 28", 28, len(profiles))
    ledger.check("V02b", "1:1 participant ID match between performance and profile", prof_ids, perf_ids)
    ledger.check("V03", "Source performance record count equals 420", 420, len(perf_rows))

    feature_rows: list[list[Any]] = []
    flagged_rows: list[list[Any]] = []
    coverage_rows: list[list[Any]] = []
    lineage_rows: list[list[Any]] = []
    eligible_lookup: dict[tuple[str, str], tuple[bool, dict[str, float]]] = {}
    primary_records: list[dict[str, Any]] = []

    for rec in perf_rows:
        sid = rec["subject_id"]
        exercise = rec["exercise"]
        prof = profiles[sid]
        reps = rec["reps"]
        load_kg = rec["load_kg"]
        qa_flag = rec["qa_flag"]

        in_range, _, rep_flag = check_rep_eligibility(reps, max_reps_cap=10, exact_range=(3, 7))
        primary_eligible = (qa_flag == "") and in_range
        if primary_eligible:
            exclusion_reason = ""
        elif qa_flag:
            exclusion_reason = qa_flag
        else:
            exclusion_reason = rep_flag

        require(
            (qa_flag == "REPS_OUTSIDE_3_7") == (not in_range),
            f"QA flag mismatch for {sid}/{exercise}: qa_flag={qa_flag!r}, reps={reps}",
        )

        e1rms = compute_all_candidate_e1rms(load_kg, reps)
        rels = {f: compute_relative_strength(e1rms[f], prof["body_mass_kg"]) for f in E1RM_FORMULAS}
        eligible_lookup[(sid, exercise)] = (primary_eligible, e1rms)

        e1rm_vals = [e1rms[f] for f in E1RM_FORMULAS]
        rel_vals = [rels[f] for f in E1RM_FORMULAS]

        feature_rows.append(
            [
                sid,
                exercise,
                prof["sex_code"],
                prof["sex"],
                prof["age"],
                prof["body_mass_kg"],
                prof["height_m"],
                prof["training_experience_years"],
                load_kg,
                reps,
                qa_flag,
                str(primary_eligible).lower(),
                exclusion_reason,
                *e1rm_vals,
                *rel_vals,
            ]
        )

        if primary_eligible:
            primary_records.append(
                {
                    "subject_id": sid,
                    "exercise": exercise,
                    "sex_code": prof["sex_code"],
                    "sex": prof["sex"],
                    "load_kg": load_kg,
                    "reps": float(reps),
                    **{f"cand_e1rm_{f}_kg": e1rms[f] for f in E1RM_FORMULAS},
                    **{f"cand_rel_strength_{f}": rels[f] for f in E1RM_FORMULAS},
                }
            )
        else:
            flagged_rows.append(
                [
                    sid,
                    exercise,
                    prof["sex_code"],
                    prof["sex"],
                    prof["body_mass_kg"],
                    load_kg,
                    reps,
                    qa_flag,
                    exclusion_reason,
                    *e1rm_vals,
                    *rel_vals,
                ]
            )

        coverage_rows.append(
            [
                sid,
                exercise,
                qa_flag,
                reps,
                "true",
                str(primary_eligible).lower(),
                exclusion_reason,
            ]
        )
        lineage_rows.append(
            [
                sid,
                exercise,
                SOURCE_RUN_ID,
                "exercise_performance.csv",
                rec["performance_row"],
                "participant_profile.csv",
                prof["profile_row"],
                "primary_eligible" if primary_eligible else "excluded_flagged_reps_outside_3_7",
            ]
        )

    ledger.check("V04a", "Primary eligible record count equals 411", 411, len(primary_records))
    ledger.check("V04b", "Flagged reps=8 record count equals 9", 9, len(flagged_rows))
    ledger.check("V04c", "Flagged records all have reps == 8", True, all(r[6] == 8 for r in flagged_rows))

    # Build primary descriptive norms (T7) strictly over the 411 primary eligible rows.
    metrics_meta: list[tuple[str, str]] = [
        ("load_kg", "kg"),
        ("reps", "reps"),
        *[(f"cand_e1rm_{f}_kg", "kg") for f in E1RM_FORMULAS],
        *[(f"cand_rel_strength_{f}", "ratio") for f in E1RM_FORMULAS],
    ]
    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for rec in primary_records:
        grouped[(rec["exercise"], "ALL", "All")].append(rec)
        grouped[(rec["exercise"], rec["sex_code"], rec["sex"])].append(rec)

    scope_note = "Supplementary descriptive reference only (n<=28); not population-wide norms; no default e1RM formula selected."
    norm_rows: list[list[Any]] = []
    for ex, sex_code, sex in sorted(grouped.keys(), key=lambda k: (k[0], k[1])):
        grp = grouped[(ex, sex_code, sex)]
        n_part = len({r["subject_id"] for r in grp})
        for metric, unit in metrics_meta:
            vals = sorted(float(r[metric]) for r in grp)
            q25 = _quantile_linear(vals, 0.25)
            q75 = _quantile_linear(vals, 0.75)
            med = statistics.median(vals)
            norm_rows.append(
                [
                    ex,
                    sex_code,
                    sex,
                    metric,
                    unit,
                    len(vals),
                    n_part,
                    med,
                    q25,
                    q75,
                    q75 - q25,
                    vals[0],
                    vals[-1],
                    scope_note,
                ]
            )

    # Group C: cross-exercise ratios relative to Bench press (primary eligible pairs only).
    ratio_rows: list[list[Any]] = []
    for rec in primary_records:
        sid = rec["subject_id"]
        ex = rec["exercise"]
        if ex == BENCH_EXERCISE:
            continue
        bench_eligible, bench_e1rms = eligible_lookup[(sid, BENCH_EXERCISE)]
        if not bench_eligible:
            continue
        ratios = [rec[f"cand_e1rm_{f}_kg"] / bench_e1rms[f] for f in E1RM_FORMULAS]
        ratio_rows.append(
            [
                sid,
                ex,
                BENCH_EXERCISE,
                rec["sex_code"],
                rec["sex"],
                "true",
                *ratios,
                "C",
                "Group C descriptive cross-exercise ratio only; n<=28.",
            ]
        )

    # Sanity-check candidate formula values against direct calculation on first row.
    sample = primary_records[0]
    ledger.check_true(
        "V05",
        "Candidate F01 Epley and Brzycki formula correctness spot check",
        abs(sample["cand_e1rm_epley_kg"] - sample["load_kg"] * (1.0 + sample["reps"] / 30.0)) < 1e-12
        and abs(sample["cand_e1rm_brzycki_kg"] - sample["load_kg"] * 36.0 / (37.0 - sample["reps"])) < 1e-12,
        f"{sample['subject_id']}/{sample['exercise']}",
    )
    ledger.check(
        "V06",
        "Sex coding preserved with 21 Male (1) and 7 Female (2)",
        {"1": 21, "2": 7},
        {
            "1": sum(1 for p in profiles.values() if p["sex_code"] == "1"),
            "2": sum(1 for p in profiles.values() if p["sex_code"] == "2"),
        },
    )
    ledger.check_true(
        "V07",
        "Blocked fields (body_fat_pct, Scal_dat) excluded from all feature schemas",
        all(not (set(cols) & BLOCKED_COLUMNS) for cols in SCHEMAS.values()),
        "0 blocked columns",
    )

    feature_def_rows = [
        ["F01_epley", "A", "S", "kg", "w*(1+r/30)", "candidate_no_default", "Provisional cap 10; formula selection deferred to Phase E"],
        ["F01_brzycki", "A", "S", "kg", "w*36/(37-r)", "candidate_no_default", "Provisional cap 10; formula selection deferred to Phase E"],
        ["F01_lombardi", "A", "S", "kg", "w*(r^0.10)", "candidate_no_default", "Provisional cap 10; formula selection deferred to Phase E"],
        ["F01_mayhew", "A", "S", "kg", "100*w/(52.2+41.9*exp(-0.055*r))", "candidate_no_default", "Provisional cap 10; formula selection deferred to Phase E"],
        ["F04_ratio", "A", "participant_exercise", "ratio", "cand_e1rm_{formula}_kg / body_mass_kg", "candidate_descriptive", "n=28 supplementary sample; no population-wide claims"],
        ["T7_primary_norms", "A", "exercise_x_sex", "mixed", "Descriptive quantiles over 411 primary rows (3..7 reps)", "descriptive_only", "Excludes 9 REPS_OUTSIDE_3_7 rows; no supervised ML target"],
        ["F21_ratios", "C", "participant_exercise", "ratio", "cand_e1rm(exercise) / cand_e1rm(Bench press)", "research_only", "Group C descriptive reference only"],
        ["F23_scal_dat", "D", "participant", "unknown", "37 Scal_dat anthropometric measurements", "blocked", "M1-005 undocumented anthropometric units"],
        ["F25_body_fat_pct", "D", "participant", "pct", "Workbook BMI formula output", "blocked", "M1-021 circular formula-derived value; excluded"],
    ]

    reg_rows = load_issue_register_rows(ISSUE_REGISTER_PATH, dataset="3-7RM Strength Test")
    issue_rows = [
        [r["issue_id"], r["status"], r["resolution"] or r["safe_handling"], r["evidence_reference"]]
        for r in reg_rows
    ]
    issue_rows.append(
        [
            "D3-SMALL-SAMPLE",
            "active_restriction",
            "n=28 cross-sectional supplementary sample; do not treat as population norms or train supervised targets.",
            SPEC_PATH.name,
        ]
    )

    row_counts: dict[str, int] = {}
    row_counts["strength_3_7rm_features"] = write_csv_table(stage / "strength_3_7rm_features.csv", SCHEMAS["strength_3_7rm_features"], feature_rows)
    row_counts["descriptive_norms_primary"] = write_csv_table(stage / "descriptive_norms_primary.csv", SCHEMAS["descriptive_norms_primary"], norm_rows)
    row_counts["flagged_reps_separate_summary"] = write_csv_table(stage / "flagged_reps_separate_summary.csv", SCHEMAS["flagged_reps_separate_summary"], flagged_rows)
    row_counts["cross_exercise_ratios_group_c"] = write_csv_table(stage / "cross_exercise_ratios_group_c.csv", SCHEMAS["cross_exercise_ratios_group_c"], ratio_rows)
    row_counts["coverage_eligibility"] = write_csv_table(stage / "coverage_eligibility.csv", SCHEMAS["coverage_eligibility"], coverage_rows)
    row_counts["lineage"] = write_csv_table(stage / "lineage.csv", SCHEMAS["lineage"], lineage_rows)
    row_counts["feature_definitions"] = write_csv_table(stage / "feature_definitions.csv", SCHEMAS["feature_definitions"], feature_def_rows)
    row_counts["unresolved_issues"] = write_csv_table(stage / "unresolved_issues.csv", SCHEMAS["unresolved_issues"], issue_rows)

    ledger.check("V08", "All 420 records accounted in coverage and lineage", True, row_counts["coverage_eligibility"] == row_counts["lineage"] == 420)
    hashes_after = verify_input_checksums(expected_hashes)
    ledger.check("V09", "Phase C inputs unchanged after processing", hashes_before, hashes_after)

    row_counts["validation_results"] = write_csv_table(stage / "validation_results.csv", SCHEMAS["validation_results"], ledger.records)
    log_rows = [(run_id, tbl, op, row_counts[tbl]) for tbl, op in TRANSFORMATION_OPS.items()]
    row_counts["transformation_log"] = write_csv_table(stage / "transformation_log.csv", SCHEMAS["transformation_log"], log_rows)

    _audit_staged_outputs(stage, row_counts)

    outputs_meta = {}
    for table, cols in SCHEMAS.items():
        out_path = stage / f"{table}.csv"
        outputs_meta[out_path.name] = {
            "columns": cols,
            "rows": row_counts[table],
            "sha256": sha256_file(out_path),
        }

    manifest = {
        "dataset": DATASET,
        "run_id": run_id,
        "source_run_id": SOURCE_RUN_ID,
        "version": VERSION,
        "specification": "3-7RM_Phase_D_v1.0.md",
        "specification_version": SPEC_VERSION,
        "utc": now_utc,
        "processed_dir": str(processed_dir),
        "inputs_sha256_before_and_after": hashes_after,
        "counts": {
            "participants": len(profiles),
            "source_performance_rows": len(perf_rows),
            "primary_norm_eligible": len(primary_records),
            "flagged_reps_outside_3_7": len(flagged_rows),
            "group_c_ratio_rows": row_counts["cross_exercise_ratios_group_c"],
            "primary_descriptive_stat_rows": row_counts["descriptive_norms_primary"],
        },
        "outputs": outputs_meta,
        "validation_passed": len(ledger.records),
        "status": "PASS with documented restrictions",
        "restrictions": [
            "Supplementary descriptive reference only (n=28); no population-wide norms or supervised ML targets.",
            "No default e1RM formula selected in Phase D (all four candidate formulas preserved).",
            "M1-005 anthropometric units and M1-021 body_fat_pct blocked (Group D).",
            "M1-016 licence/DOI unverified; do not redistribute outputs.",
        ],
    }
    write_release_manifest(stage, manifest)
    return manifest


def run(processed_dir: Path, output_dir: Path, overwrite: bool = False, dry_run: bool = False) -> dict[str, Any]:
    """Execute staged 3-7RM Phase D feature engineering with protected-path checks."""
    require(processed_dir.is_dir(), f"Missing processed directory: {processed_dir}")
    protected = [
        processed_dir,
        BASE / "raw",
        BASE / "processed",
        BASE / "features" / "Jukic_2023",
        BASE / "features" / "OpenPowerlifting",
        ROOT / "docs",
        ROOT / "scripts",
    ]
    owned = {f"{t}.csv" for t in SCHEMAS} | {"release_manifest.json", "release_manifest.sha256"}
    return publish_staged_release(
        output_dir,
        lambda stage: build_release(stage, processed_dir),
        protected_paths=protected,
        owned_filenames=owned,
        expected_dataset=DATASET,
        expected_source_run_id=SOURCE_RUN_ID,
        overwrite=overwrite,
        dry_run=dry_run,
        lock_prefix="3-7rm-d4",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=BASE / "processed" / "3-7RM_Strength_Test",
        help="Path to Phase C processed 3-7RM_Strength_Test directory",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=BASE / "features" / "3-7RM_Strength_Test" / "v1.0",
        help="Target Phase D v1.0 feature output directory",
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate in temporary staging without publishing")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing 3-7RM v1.0 feature release")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        manifest = run(args.processed_dir, args.output_dir, overwrite=args.overwrite, dry_run=args.dry_run)
        mode = "Dry run passed" if args.dry_run else f"Published {manifest['run_id']} to {args.output_dir}"
        print(f"{mode}: {manifest['counts']['primary_norm_eligible']} primary, {manifest['counts']['flagged_reps_outside_3_7']} flagged.")
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        logging.error("[FAIL] %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
