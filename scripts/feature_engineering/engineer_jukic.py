"""Build the Jukic 2023 Phase D candidate feature release (D3 specification v1.0)."""

from __future__ import annotations

import argparse
import csv
import logging
import math
import statistics
import sys
import uuid
from collections import Counter, defaultdict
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

VERSION = "0.1.0"
SPEC_VERSION = "1.0"
DATASET = "Jukic_2023"
SOURCE_RUN_ID = "3a5c1ff8-b2d5-4add-a711-13e231f50afd"

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets" / "progress_tracking"
SPEC_PATH = ROOT / "docs" / "feature_engineering_specifications" / "Model_1_Progress_Tracking" / "Jukic_2023_Phase_D_v1.0.md"
ISSUE_REGISTER_PATH = ROOT / "docs" / "preprocessing_specifications" / "Model_1_Progress_Tracking" / "ShaktiKram_Model_1_Issue_Register_v1_2.csv"
COMMON_PATH = SCRIPT_DIR / "model1_common.py"

EXPECTED_PHASE_C_HASHES = {
    "jukic_repetition_data.csv": "8a81c88c4761ecb3eee5371223b3a87039b3b6e48a7cd43dae360d34158251b9",
    "jukic_velocity_loss_analysis.csv": "7feac4a4e2d65aabd27d901f09b1a62c5869a7d570a1b2ce06ff4b8defff219f",
}

EXPECTED_REP_COLS = [
    "ID",
    "Sex",
    "BM",
    "BH",
    "1RM/BM",
    "Day",
    "Protocol",
    "Set.Type",
    "Weight",
    "Set",
    "Trial",
    "Rep",
    "Day.1RM",
    "Day.Perc.1RM",
    "RIGHT.GYM.MV",
    "RIGHT.GYM.PV",
    "Conscientiousness",
    "Emotional Stability",
    "VL",
    "QRIR",
    "Qexp",
    "Qreps",
    "Qload",
]

BLOCKED_COLUMNS = {
    "QRIR",
    "Qexp",
    "Qreps",
    "Qload",
    "Conscientiousness",
    "Emotional Stability",
    "RIGHT.GYM.MV",
    "RIGHT.GYM.PV",
    "VL",
    "cand_e1rm_epley_kg",
    "cand_e1rm_brzycki_kg",
    "cand_e1rm_lombardi_kg",
    "cand_e1rm_mayhew_kg",
}

SCHEMAS: dict[str, list[str]] = {
    "jukic_candidate_sets": [
        "ID",
        "Day",
        "Set.Type",
        "Set",
        "Trial",
        "Sex",
        "Protocol",
        "Weight",
        "Day.1RM",
        "Day.Perc.1RM",
        "max_rep",
        "rep_cap_10_flag",
        *[f"cand_ratio_{f}" for f in E1RM_FORMULAS],
        *[f"cand_rel_err_{f}" for f in E1RM_FORMULAS],
        "set_structural_valid",
        "reference_semantics_verified",
        "rtf_failure_verified",
        "formula_eval_eligible",
        "exclusion_reason",
        "participant_fold_group",
        "exercise_scope",
        "unit_status",
    ],
    "jukic_rtf_summary_by_day_load": [
        "Set.Type",
        "Day",
        "n_sets",
        "n_participants",
        "median_max_rep",
        "q25_max_rep",
        "q75_max_rep",
        "iqr_max_rep",
        "min_max_rep",
        "max_max_rep",
        "n_gt_10_reps",
        "eval_status",
        "blocked_eval_notice",
    ],
    "coverage_eligibility": [
        "ID",
        "Day",
        "Set.Type",
        "Set",
        "Trial",
        "rep_rows_in_set",
        "set_structural_valid",
        "reference_semantics_verified",
        "rtf_failure_verified",
        "formula_eval_eligible",
        "exclusion_reason",
    ],
    "lineage": [
        "ID",
        "Day",
        "Set.Type",
        "Set",
        "Trial",
        "source_run_id",
        "source_file",
        "rep_csv_rows",
        "source_excel_rows",
        "rep_count",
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
    "jukic_candidate_sets": "Aggregate 2,601 repetition rows into 276 Day-separated candidate sets with dimensionless F01 ratios (eval blocked)",
    "jukic_rtf_summary_by_day_load": "Summarize candidate max_rep distributions by (Set.Type, Day) with M1-014 eval block notice",
    "coverage_eligibility": "Record structural validity and M1-014 semantic block flags for all 276 candidate sets",
    "lineage": "Map all 276 candidate sets back to jukic_repetition_data.csv rows and source Dataset.xlsx rows",
    "feature_definitions": "Publish candidate Group A/B definitions, Group C research-only, and Group D blocked entries",
    "validation_results": "Record mandatory Phase D verification ledger",
    "unresolved_issues": "Carry forward Jukic M1-002/003/013/014/015 restrictions and squat-only scope",
}


def _quantile_linear(sorted_vals: list[float], q: float) -> float:
    """Compute linear-interpolated quantile on a sorted float list."""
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


def _format_row_span(indices: list[int]) -> str:
    """Format sorted 1-based row numbers concisely (e.g., '2-5' if contiguous)."""
    if not indices:
        return ""
    if indices == list(range(indices[0], indices[-1] + 1)):
        return f"{indices[0]}-{indices[-1]}"
    return ";".join(str(i) for i in indices)


def _load_repetitions(path: Path, excel_rows_map: list[int]) -> list[dict[str, Any]]:
    """Read all 2,601 repetition rows from jukic_repetition_data.csv."""
    rows_out: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        require(reader.fieldnames == EXPECTED_REP_COLS, f"Unexpected repetition header: {reader.fieldnames}")
        for idx, row in enumerate(reader):
            csv_row = idx + 2
            pid = row["ID"].strip()
            day = row["Day"].strip()
            protocol = row["Protocol"].strip()
            set_type = row["Set.Type"].strip()
            sex = row["Sex"].strip()
            require(pid != "" and day in {"Day 1", "Day 2"}, f"Invalid ID/Day at CSV row {csv_row}: {pid!r}/{day!r}")
            require(protocol == "RTF", f"Unexpected Protocol {protocol!r} at CSV row {csv_row}")
            require(set_type in {"RTF70", "RTF80", "RTF90"}, f"Unexpected Set.Type {set_type!r} at CSV row {csv_row}")
            require(sex in {"male", "female"}, f"Unexpected Sex {sex!r} at CSV row {csv_row}")
            rows_out.append(
                {
                    "ID": pid,
                    "Sex": sex,
                    "Day": day,
                    "Protocol": protocol,
                    "Set.Type": set_type,
                    "Set": parse_positive_int(row["Set"], f"CSV {csv_row} Set"),
                    "Trial": parse_positive_int(row["Trial"], f"CSV {csv_row} Trial"),
                    "Rep": parse_positive_int(row["Rep"], f"CSV {csv_row} Rep"),
                    "Weight": parse_positive_float(row["Weight"], f"CSV {csv_row} Weight"),
                    "Day.1RM": parse_positive_float(row["Day.1RM"], f"CSV {csv_row} Day.1RM"),
                    "Day.Perc.1RM": parse_positive_float(row["Day.Perc.1RM"], f"CSV {csv_row} Day.Perc.1RM"),
                    "csv_row": csv_row,
                    "excel_row": int(excel_rows_map[idx]),
                }
            )
    return rows_out


def _audit_staged_outputs(stage: Path, expected_counts: dict[str, int]) -> None:
    """Re-read staged CSVs to verify schemas, row counts, and blocked-field exclusion."""
    for table, cols in SCHEMAS.items():
        fpath = stage / f"{table}.csv"
        require(fpath.is_file(), f"Missing staged artifact: {fpath.name}")
        require(not (set(cols) & BLOCKED_COLUMNS), f"Blocked column detected in {table}")
        with fpath.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader)
            require(header == cols, f"{fpath.name} header mismatch")
            count = sum(1 for _ in reader)
            require(count == expected_counts[table], f"{fpath.name} row count {count} != {expected_counts[table]}")

    with (stage / "jukic_candidate_sets.csv").open("r", encoding="utf-8", newline="") as handle:
        csets = list(csv.DictReader(handle))
    require(len(csets) == 276, f"Expected 276 candidate sets, got {len(csets)}")
    require(all(r["formula_eval_eligible"] == "false" for r in csets), "All candidate sets must have formula_eval_eligible=false")


def build_release(stage: Path, processed_dir: Path) -> dict[str, Any]:
    """Validate Phase C inputs, build Jukic Phase D candidate tables, and stage manifest."""
    run_id = str(uuid.uuid4())
    now_utc = datetime.now(timezone.utc).isoformat()
    ledger = ValidationLedger(run_id)

    manifest_c_path = processed_dir / "release_manifest.json"
    require(manifest_c_path.is_file(), f"Missing Phase C manifest: {manifest_c_path}")
    manifest_c = read_json(manifest_c_path)
    ledger.check("V01a", "Phase C source run_id matches specification", SOURCE_RUN_ID, manifest_c.get("run_id"))
    ledger.check("V01b", "Phase C script version matches v0.1.1", "0.1.1", manifest_c.get("script_version"))

    expected_hashes = {processed_dir / name: digest for name, digest in EXPECTED_PHASE_C_HASHES.items()}
    for extra in (SPEC_PATH, ISSUE_REGISTER_PATH, COMMON_PATH, Path(__file__).resolve()):
        require(extra.is_file(), f"Missing supporting file: {extra}")
        expected_hashes[extra] = sha256_file(extra)
    hashes_before = verify_input_checksums(expected_hashes)
    ledger.check_true("V01c", "All Phase C input SHA-256 digests verified before build", True, "2 Phase C CSVs matched")

    excel_rows_map = manifest_c.get("lineage", {}).get("jukic_repetition_data.csv", {}).get("excel_rows", [])
    require(len(excel_rows_map) == 2601, f"Expected 2601 lineage entries in Phase C manifest, got {len(excel_rows_map)}")

    rep_rows = _load_repetitions(processed_dir / "jukic_repetition_data.csv", excel_rows_map)
    ledger.check("V02a", "Authoritative repetition row count equals 2601", 2601, len(rep_rows))
    participants = {r["ID"] for r in rep_rows}
    ledger.check("V02b", "Unique participant count equals 46", 46, len(participants))

    sets_grouped: dict[tuple[str, str, str, int, int], list[dict[str, Any]]] = defaultdict(list)
    for row in rep_rows:
        key = (row["ID"], row["Day"], row["Set.Type"], row["Set"], row["Trial"])
        sets_grouped[key].append(row)

    ledger.check("V03a", "Total candidate RTF sets equals 276", 276, len(sets_grouped))
    day_counts = Counter(k[1] for k in sets_grouped)
    set_type_counts = Counter(k[2] for k in sets_grouped)
    ledger.check("V03b", "Day 1 and Day 2 preserved equally (138 each)", {"Day 1": 138, "Day 2": 138}, dict(day_counts))
    ledger.check("V03c", "Set.Type counts preserved (92 each)", {"RTF70": 92, "RTF80": 92, "RTF90": 92}, dict(set_type_counts))

    # Deterministic set sort: numeric ID where possible, then Day, Set, Set.Type, Trial.
    sorted_keys = sorted(
        sets_grouped.keys(),
        key=lambda k: (int(k[0]) if k[0].isdigit() else 999999, k[0], k[1], k[3], k[2], k[4]),
    )

    candidate_rows: list[list[Any]] = []
    coverage_rows: list[list[Any]] = []
    lineage_rows: list[list[Any]] = []
    summary_buckets: dict[tuple[str, str], list[tuple[str, int]]] = defaultdict(list)

    all_contiguous = True
    total_reps_accounted = 0
    first_sample: dict[str, Any] | None = None

    for key in sorted_keys:
        pid, day, set_type, set_num, trial = key
        srows = sorted(sets_grouped[key], key=lambda r: r["Rep"])
        reps_seq = [r["Rep"] for r in srows]
        n_rows = len(srows)
        total_reps_accounted += n_rows
        structural_valid = reps_seq == list(range(1, n_rows + 1))
        if not structural_valid:
            all_contiguous = False

        for field in ("Sex", "Protocol", "Weight", "Day.1RM", "Day.Perc.1RM"):
            distinct = {r[field] for r in srows}
            require(len(distinct) == 1, f"Inconsistent {field} within set {key}: {distinct}")

        sex = srows[0]["Sex"]
        protocol = srows[0]["Protocol"]
        weight = srows[0]["Weight"]
        day_1rm = srows[0]["Day.1RM"]
        day_perc = srows[0]["Day.Perc.1RM"]
        max_rep = reps_seq[-1]
        _, exceeds_cap, _ = check_rep_eligibility(max_rep, max_reps_cap=10)

        cand_e1rms = compute_all_candidate_e1rms(weight, max_rep)
        cand_ratios = {f: cand_e1rms[f] / day_1rm for f in E1RM_FORMULAS}
        cand_rel_errs = {f: (cand_e1rms[f] - day_1rm) / day_1rm for f in E1RM_FORMULAS}

        if first_sample is None:
            first_sample = {
                "ID": pid,
                "Weight": weight,
                "max_rep": max_rep,
                "Day.1RM": day_1rm,
                "ratio_epley": cand_ratios["epley"],
                "rel_err_epley": cand_rel_errs["epley"],
            }

        exclusion_reason = "M1-014_DAY_1RM_AND_RTF_UNVERIFIED"
        candidate_rows.append(
            [
                pid,
                day,
                set_type,
                set_num,
                trial,
                sex,
                protocol,
                weight,
                day_1rm,
                day_perc,
                max_rep,
                str(exceeds_cap).lower(),
                *[cand_ratios[f] for f in E1RM_FORMULAS],
                *[cand_rel_errs[f] for f in E1RM_FORMULAS],
                str(structural_valid).lower(),
                "false",
                "false",
                "false",
                exclusion_reason,
                pid,
                "Back squat only",
                "unknown_unit_dimensionless_only",
            ]
        )
        coverage_rows.append(
            [
                pid,
                day,
                set_type,
                set_num,
                trial,
                n_rows,
                str(structural_valid).lower(),
                "false",
                "false",
                "false",
                exclusion_reason,
            ]
        )
        lineage_rows.append(
            [
                pid,
                day,
                set_type,
                set_num,
                trial,
                SOURCE_RUN_ID,
                "jukic_repetition_data.csv",
                _format_row_span([r["csv_row"] for r in srows]),
                _format_row_span([r["excel_row"] for r in srows]),
                n_rows,
                "candidate_retained_eval_blocked",
            ]
        )
        summary_buckets[(set_type, day)].append((pid, max_rep))

    ledger.check("V04", "All 276 sets have contiguous reps 1..max_rep", True, all_contiguous)
    ledger.check("V05", "formula_eval_eligible is false on all 276 candidate sets", True, all(r[23] == "false" for r in candidate_rows))
    ledger.check_true(
        "V06",
        "No blocked F24/F19/F20 or kg-unit columns present in output schemas",
        all(not (set(cols) & BLOCKED_COLUMNS) for cols in SCHEMAS.values()),
        "0 blocked columns",
    )
    require(first_sample is not None, "Missing sample row")
    expected_epley = (
        first_sample["Weight"] if first_sample["max_rep"] == 1
        else first_sample["Weight"] * (1.0 + first_sample["max_rep"] / 30.0)
    )
    ledger.check_true(
        "V07",
        "Dimensionless ratio and relative error match Epley spot check",
        abs(first_sample["ratio_epley"] - expected_epley / first_sample["Day.1RM"]) < 1e-12
        and abs(first_sample["rel_err_epley"] - (expected_epley - first_sample["Day.1RM"]) / first_sample["Day.1RM"]) < 1e-12,
        f"ID={first_sample['ID']}",
    )

    summary_rows: list[list[Any]] = []
    notice = (
        "Squat RTF research only (n=46); Day.1RM and failure semantics unverified (M1-014); "
        "dimensionless only (M1-002); no formula selected."
    )
    for set_type in ("RTF70", "RTF80", "RTF90"):
        for day in ("Day 1", "Day 2"):
            items = summary_buckets[(set_type, day)]
            vals = sorted(float(v) for _, v in items)
            q25 = _quantile_linear(vals, 0.25)
            q75 = _quantile_linear(vals, 0.75)
            summary_rows.append(
                [
                    set_type,
                    day,
                    len(vals),
                    len({p for p, _ in items}),
                    statistics.median(vals),
                    q25,
                    q75,
                    q75 - q25,
                    int(vals[0]),
                    int(vals[-1]),
                    sum(1 for v in vals if v > 10.0),
                    "candidate_blocked_M1_014",
                    notice,
                ]
            )

    feature_def_rows = [
        ["F01_cand_ratios", "A_cand", "S", "dimensionless", "cand_e1rm_{epley,brzycki,lombardi,mayhew}(Weight, max_rep) / Day.1RM", "candidate_eval_blocked", "M1-014 Day.1RM/RTF unverified; M1-002 units unknown; no default selected"],
        ["F18_T6_rtf_summary", "B_cand", "Set.Type x Day", "reps", "Quantiles of max_rep per (Set.Type, Day)", "candidate_eval_blocked", "Squat only (n=46); Day 1/Day 2 separated; M1-014 pending"],
        ["F19_F20_T9_velocity", "C", "rep/set", "unknown", "RIGHT.GYM.MV/PV and VL", "research_only_excluded", "Excluded from candidate app-oriented tables"],
        ["F24_questionnaires", "D", "participant", "opaque_code", "QRIR, Qexp, Qreps, Qload, Conscientiousness, Emotional Stability", "blocked", "M1-003/M1-013 unknown codebooks"],
    ]

    reg_rows = load_issue_register_rows(ISSUE_REGISTER_PATH, dataset="Jukic 2023")
    issue_rows = [
        [r["issue_id"], r["status"], r["resolution"] or r["safe_handling"], r["evidence_reference"]]
        for r in reg_rows
    ]
    issue_rows.append(
        [
            "D3-SQUAT-ONLY",
            "active_restriction",
            "Back squat laboratory protocol only (n=46); do not generalize to other exercises or select default e1RM formula.",
            SPEC_PATH.name,
        ]
    )

    row_counts: dict[str, int] = {}
    row_counts["jukic_candidate_sets"] = write_csv_table(stage / "jukic_candidate_sets.csv", SCHEMAS["jukic_candidate_sets"], candidate_rows)
    row_counts["jukic_rtf_summary_by_day_load"] = write_csv_table(stage / "jukic_rtf_summary_by_day_load.csv", SCHEMAS["jukic_rtf_summary_by_day_load"], summary_rows)
    row_counts["coverage_eligibility"] = write_csv_table(stage / "coverage_eligibility.csv", SCHEMAS["coverage_eligibility"], coverage_rows)
    row_counts["lineage"] = write_csv_table(stage / "lineage.csv", SCHEMAS["lineage"], lineage_rows)
    row_counts["feature_definitions"] = write_csv_table(stage / "feature_definitions.csv", SCHEMAS["feature_definitions"], feature_def_rows)
    row_counts["unresolved_issues"] = write_csv_table(stage / "unresolved_issues.csv", SCHEMAS["unresolved_issues"], issue_rows)

    ledger.check("V08", "All 276 sets and 2601 repetition rows reconciled in lineage", True, row_counts["lineage"] == 276 and total_reps_accounted == 2601)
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
        "specification": "Jukic_2023_Phase_D_v1.0.md",
        "specification_version": SPEC_VERSION,
        "utc": now_utc,
        "processed_dir": str(processed_dir),
        "inputs_sha256_before_and_after": hashes_after,
        "counts": {
            "participants": len(participants),
            "source_repetition_rows": len(rep_rows),
            "candidate_sets": len(candidate_rows),
            "day_1_sets": day_counts["Day 1"],
            "day_2_sets": day_counts["Day 2"],
            "formula_eval_eligible_sets": 0,
            "formula_eval_blocked_sets": len(candidate_rows),
            "day_load_summary_rows": row_counts["jukic_rtf_summary_by_day_load"],
        },
        "outputs": outputs_meta,
        "validation_passed": len(ledger.records),
        "status": "PASS with documented restrictions (candidate sets only; formula evaluation blocked)",
        "restrictions": [
            "M1-014: Day.1RM reference semantics and RTF failure conditions unverified; formula_eval_eligible=false for all 276 sets.",
            "M1-002: Weight/Day.1RM units undocumented; dimensionless candidate ratios/relative errors only.",
            "No default e1RM formula selected in Phase D.",
            "Back squat only (n=46); Day 1 and Day 2 preserved separately; use participant_fold_group=ID.",
            "M1-003/013 questionnaires (F24) blocked; F19/F20 research-only excluded; M1-015 OSF licence unverified.",
        ],
    }
    write_release_manifest(stage, manifest)
    return manifest


def run(processed_dir: Path, output_dir: Path, overwrite: bool = False, dry_run: bool = False) -> dict[str, Any]:
    """Execute staged Jukic Phase D candidate feature engineering with protected-path checks."""
    require(processed_dir.is_dir(), f"Missing processed directory: {processed_dir}")
    protected = [
        processed_dir,
        BASE / "raw",
        BASE / "processed",
        BASE / "features" / "3-7RM_Strength_Test",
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
        lock_prefix="jukic-d4",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=BASE / "processed" / "Jukic_2023",
        help="Path to Phase C processed Jukic_2023 directory",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=BASE / "features" / "Jukic_2023" / "v1.0",
        help="Target Phase D v1.0 feature output directory",
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate in temporary staging without publishing")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing Jukic v1.0 feature release")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        manifest = run(args.processed_dir, args.output_dir, overwrite=args.overwrite, dry_run=args.dry_run)
        mode = "Dry run passed" if args.dry_run else f"Published {manifest['run_id']} to {args.output_dir}"
        print(f"{mode}: {manifest['counts']['candidate_sets']} candidate sets (eval blocked={manifest['counts']['formula_eval_blocked_sets']}).")
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        logging.error("[FAIL] %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
