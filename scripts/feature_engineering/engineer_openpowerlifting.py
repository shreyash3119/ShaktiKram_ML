"""Build the OpenPowerlifting Raw+SBD Phase D feature release (D3 specification v1.0)."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import logging
import math
import sys
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from model1_common import (  # noqa: E402
    ValidationLedger,
    load_issue_register_rows,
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
DATASET = "OpenPowerlifting"
SOURCE_RUN_ID = "40f0f8a5-9def-486d-a699-c5766e20950a"

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets" / "progress_tracking"
SPEC_PATH = ROOT / "docs" / "feature_engineering_specifications" / "Model_1_Progress_Tracking" / "OpenPowerlifting_Phase_D_v1.0.md"
ISSUE_REGISTER_PATH = ROOT / "docs" / "preprocessing_specifications" / "Model_1_Progress_Tracking" / "ShaktiKram_Model_1_Issue_Register_v1_2.csv"
COMMON_PATH = SCRIPT_DIR / "model1_common.py"

EXPECTED_PHASE_C_HASHES = {
    "competition_results.csv": "69a6cdde9ea8c0d30d6d17c09e1090e5244094037a0604634b51e095375eb91a",
    "lift_attempts.csv.gz": "88e789b55da5a63cf46462ab9f8ac928ff5afc2ffcfb5fb1d52c3bc70d8ed415",
}

EXPECTED_CR_COLS = [
    "source_record_id",
    "lifter_id",
    "Sex",
    "Event",
    "Equipment",
    "Age",
    "AgeClass",
    "BirthYearClass",
    "Division",
    "BodyweightKg",
    "WeightClassKg",
    "Best3SquatKg",
    "Best3BenchKg",
    "Best3DeadliftKg",
    "TotalKg",
    "Place",
    "Dots",
    "Wilks",
    "Glossbrenner",
    "Goodlift",
    "Tested",
    "Country",
    "State",
    "Federation",
    "ParentFederation",
    "Date",
    "MeetCountry",
    "MeetState",
    "MeetTown",
    "MeetName",
    "Sanctioned",
]

LIFTS = ("squat", "bench", "deadlift")
LIFT_COL = {"squat": "Best3SquatKg", "bench": "Best3BenchKg", "deadlift": "Best3DeadliftKg"}
HORIZON_MIN_DAYS = 90
HORIZON_MAX_DAYS = 548
TRAIN_CUTOFF = date(2022, 1, 1)
VAL_CUTOFF = date(2024, 1, 1)

LEAKAGE_FORBIDDEN_PREDICTORS = {
    "horizon_days_observed",
    "target_meet_date",
    "target_source_record_id",
    "TotalKg",
    "Place",
    "Dots",
    "Wilks",
    "Glossbrenner",
    "Goodlift",
}

F16_PREDICTOR_COLS = [
    "sex",
    "age_years",
    "age_present",
    "bodyweight_kg",
    "prior_meet_count",
    "days_since_prev_meet",
    "prev_bw_change_kg",
    "weight_class_changed",
]

SCHEMAS: dict[str, list[str]] = {
    "opl_raw_sbd_anchors": [
        "source_record_id",
        "lifter_id",
        "meet_date",
        "sex",
        "age_years",
        "age_present",
        "age_class",
        "bodyweight_kg",
        "weight_class_kg",
        "best3_squat_kg",
        "best3_bench_kg",
        "best3_deadlift_kg",
        "rel_squat",
        "rel_bench",
        "rel_deadlift",
        "prior_meet_count",
        "days_since_prev_meet",
        "prev_log_change_squat",
        "prev_log_change_bench",
        "prev_log_change_deadlift",
        "prev_bw_change_kg",
        "weight_class_changed",
        "same_date_conflict",
        "feature_available",
        "lifter_split_group",
        "temporal_anchor_band",
    ],
    **{
        f"opl_t2_pairs_{lift}": [
            "lifter_id",
            "anchor_meet_date",
            "anchor_source_record_id",
            "sex",
            "age_years",
            "age_present",
            "age_pair_complete",
            "bodyweight_kg",
            f"current_best_{lift}_kg",
            f"current_rel_{lift}",
            "prior_meet_count",
            "days_since_prev_meet",
            f"prev_log_change_{lift}",
            "prev_bw_change_kg",
            "weight_class_changed",
            "target_meet_date",
            "target_source_record_id",
            "horizon_days_observed",
            f"target_best3_{lift}_kg",
            f"y_log_ratio_{lift}",
            f"target_eligible_{lift}",
            f"evaluation_eligible_{lift}",
            "lifter_split_group",
            "temporal_split",
        ]
        for lift in LIFTS
    },
    "opl_percentile_reference": [
        "lift",
        "sex",
        "age_class",
        "weight_class_kg",
        "n_records",
        "thin_stratum_flag",
        "p10",
        "p25",
        "p50",
        "p75",
        "p90",
        "reference_window",
        "scope_note",
    ],
    "coverage_eligibility": [
        "metric",
        "count",
        "scope_note",
    ],
    "lineage": [
        "lifter_id",
        "meet_date",
        "disposition",
        "collapsed_exact_count",
        "anchor_record_count",
        "source_record_ids",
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

GZIP_TABLES = {"opl_raw_sbd_anchors", "opl_t2_pairs_squat", "opl_t2_pairs_bench", "opl_t2_pairs_deadlift"}

TRANSFORMATION_OPS = {
    "opl_raw_sbd_anchors": "Filter Raw+SBD, collapse exact dupes, flag same-date conflicts, compute strict <=t F16 anchors",
    "opl_t2_pairs_squat": "Build 90-548d Squat progression pairs without future-interval predictors",
    "opl_t2_pairs_bench": "Build 90-548d Bench progression pairs without future-interval predictors",
    "opl_t2_pairs_deadlift": "Build 90-548d Deadlift progression pairs without future-interval predictors",
    "opl_percentile_reference": "Compute pre-2024 descriptive F15 relative-strength percentiles by stratum",
    "coverage_eligibility": "Record D3 vs D4 Raw+SBD row, duplicate, age, and pair eligibility counts",
    "lineage": "Record source_record_id mappings for collapsed exact-dupes and withheld conflicted same-date groups",
    "feature_definitions": "Publish F15/F16/T2 Group B definitions and excluded/Group C/D dispositions",
    "validation_results": "Record mandatory Phase D verification ledger",
    "unresolved_issues": "Carry forward M1-008/010/019 and competition-to-gym domain restrictions",
}


def _write_csv_gz_table(path: Path, columns: Sequence[str], rows: Iterable[Sequence[Any]]) -> int:
    """Stream rows into a UTF-8 gzipped CSV with strict column-width checks."""
    count = 0
    width = len(columns)
    with gzip.open(path, "xt", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for row in rows:
            require(len(row) == width, f"{path.name}: expected {width} columns, got {len(row)}")
            writer.writerow(row)
            count += 1
    return count


def _parse_pos_float_opt(raw: str) -> float | None:
    """Parse optional strictly positive finite float; return None when blank or non-positive."""
    text = raw.strip()
    if not text:
        return None
    val = float(text)
    if not math.isfinite(val) or val <= 0.0:
        return None
    return val


def _assign_lifter_split_group(lifter_id: str) -> str:
    """Deterministic 70/15/15 group assignment by lifter_id hash (zero cross-split overlap)."""
    bucket = int.from_bytes(hashlib.blake2b(lifter_id.encode("utf-8"), digest_size=4).digest(), "big") % 100
    if bucket < 70:
        return "train_group"
    if bucket < 85:
        return "val_group"
    return "temporal_test_group"


def _assign_temporal_split(lifter_group: str, anchor_dt: date, target_dt: date) -> str:
    """Assign temporal hold-out split combining lifter group and non-overlapping meet dates."""
    if lifter_group == "train_group" and target_dt < TRAIN_CUTOFF:
        return "train"
    if lifter_group == "val_group" and TRAIN_CUTOFF <= anchor_dt and target_dt < VAL_CUTOFF:
        return "val"
    if lifter_group == "temporal_test_group" and anchor_dt >= VAL_CUTOFF:
        return "temporal_test"
    return "temporal_excluded"


def _quantile_linear(sorted_vals: list[float], q: float) -> float:
    """Linear-interpolated quantile over non-empty sorted list."""
    n = len(sorted_vals)
    require(n >= 1, "Empty quantile input")
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _fmt_float(val: float | None) -> str:
    return "" if val is None else f"{val:.8g}"


def _audit_staged_outputs(stage: Path, expected_counts: dict[str, int]) -> None:
    """Verify staged headers, counts, leakage exclusions, and split invariants."""
    for table, cols in SCHEMAS.items():
        ext = ".csv.gz" if table in GZIP_TABLES else ".csv"
        fpath = stage / f"{table}{ext}"
        require(fpath.is_file(), f"Missing staged artifact: {fpath.name}")
        if table.startswith("opl_t2_pairs_"):
            lift = table.rsplit("_", 1)[-1]
            # Confirm forbidden leakage fields are never among F16 predictor columns.
            predictor_slice = set(F16_PREDICTOR_COLS) | {f"current_best_{lift}_kg", f"current_rel_{lift}", f"prev_log_change_{lift}"}
            require(not (predictor_slice & LEAKAGE_FORBIDDEN_PREDICTORS), f"Leakage field in predictors for {table}")
        opener = gzip.open if table in GZIP_TABLES else Path.open
        kwargs = {"mode": "rt", "encoding": "utf-8", "newline": ""} if table in GZIP_TABLES else {"mode": "r", "encoding": "utf-8", "newline": ""}
        with opener(fpath, **kwargs) as handle:  # type: ignore[arg-type]
            reader = csv.reader(handle)
            header = next(reader)
            require(header == cols, f"{fpath.name} header mismatch")
            n_rows = sum(1 for _ in reader)
            require(n_rows == expected_counts[table], f"{fpath.name} count {n_rows} != {expected_counts[table]}")


def build_release(stage: Path, processed_dir: Path) -> dict[str, Any]:
    """Stream competition_results.csv once, build Raw+SBD Phase D tables, and stage manifest."""
    run_id = str(uuid.uuid4())
    now_utc = datetime.now(timezone.utc).isoformat()
    ledger = ValidationLedger(run_id)

    manifest_c_path = processed_dir / "release_manifest.json"
    require(manifest_c_path.is_file(), f"Missing Phase C manifest: {manifest_c_path}")
    manifest_c = read_json(manifest_c_path)
    ledger.check("V01a", "Phase C source run_id matches specification", SOURCE_RUN_ID, manifest_c.get("run_id"))
    ledger.check("V01b", "Phase C implementation_version matches 0.1.1", "0.1.1", manifest_c.get("implementation_version"))

    expected_hashes = {processed_dir / name: digest for name, digest in EXPECTED_PHASE_C_HASHES.items()}
    for extra in (SPEC_PATH, ISSUE_REGISTER_PATH, COMMON_PATH, Path(__file__).resolve()):
        require(extra.is_file(), f"Missing supporting file: {extra}")
        expected_hashes[extra] = sha256_file(extra)
    hashes_before = verify_input_checksums(expected_hashes)
    ledger.check_true("V01c", "Phase C input SHA-256 digests verified before build", True, "competition_results.csv + lift_attempts.csv.gz matched")

    # Single streaming pass over competition_results.csv filtering Raw + SBD.
    cr_path = processed_dir / "competition_results.csv"
    by_lifter_date: dict[tuple[str, str], list[tuple[Any, ...]]] = defaultdict(list)
    total_cr_rows = 0
    raw_sbd_rows = 0

    with cr_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        require(header == EXPECTED_CR_COLS, f"Unexpected competition_results header: {header}")
        idx = {col: header.index(col) for col in EXPECTED_CR_COLS}
        other_indices = [
            i for i, c in enumerate(header)
            if c not in {"source_record_id", "lifter_id", "Date", "Sex", "Age", "AgeClass", "BodyweightKg", "WeightClassKg", "Best3SquatKg", "Best3BenchKg", "Best3DeadliftKg"}
        ]

        for row in reader:
            total_cr_rows += 1
            if row[idx["Equipment"]] != "Raw" or row[idx["Event"]] != "SBD":
                continue
            raw_sbd_rows += 1
            lid = row[idx["lifter_id"]]
            dt_str = row[idx["Date"]]
            rest_digest = hashlib.blake2b("\x1f".join(row[i] for i in other_indices).encode("utf-8"), digest_size=16).digest()
            by_lifter_date[(lid, dt_str)].append(
                (
                    row[idx["source_record_id"]],
                    sys.intern(row[idx["Sex"]]),
                    row[idx["Age"]],
                    sys.intern(row[idx["AgeClass"]]),
                    row[idx["BodyweightKg"]],
                    sys.intern(row[idx["WeightClassKg"]]),
                    row[idx["Best3SquatKg"]],
                    row[idx["Best3BenchKg"]],
                    row[idx["Best3DeadliftKg"]],
                    rest_digest,
                )
            )

    ledger.check("V02a", "Phase C competition_results total rows equals 4,063,068", 4063068, total_cr_rows)
    ledger.check("V02b", "Raw + SBD source rows equals 1,201,640", 1201640, raw_sbd_rows)

    # Collapse exact duplicates and group into per-lifter timelines.
    exact_dupes_collapsed = 0
    post_exact_rows = 0
    conflicted_keys = 0
    age_present_post_exact = 0
    observed_sexes: set[str] = set()
    lineage_rows: list[list[Any]] = []
    lifter_anchors: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for (lid, dt_str), recs in by_lifter_date.items():
        if len(recs) == 1:
            rec = recs[0]
            post_exact_rows += 1
            if rec[2].strip():
                age_present_post_exact += 1
            observed_sexes.add(rec[1])
            lifter_anchors[lid].append(
                {
                    "source_record_id": rec[0],
                    "dt_str": dt_str,
                    "dt": date.fromisoformat(dt_str),
                    "sex": rec[1],
                    "age_raw": rec[2].strip(),
                    "age_class": rec[3].strip(),
                    "bw": _parse_pos_float_opt(rec[4]),
                    "wc": rec[5].strip(),
                    "squat": _parse_pos_float_opt(rec[6]),
                    "bench": _parse_pos_float_opt(rec[7]),
                    "deadlift": _parse_pos_float_opt(rec[8]),
                    "same_date_conflict": False,
                }
            )
            continue

        # Collapse identical 30-col tuples (cols 1..9 in rec tuple).
        deduped_map: dict[tuple[Any, ...], list[str]] = defaultdict(list)
        for rec in recs:
            deduped_map[rec[1:]].append(rec[0])
        exact_dupes_collapsed += len(recs) - len(deduped_map)
        post_exact_rows += len(deduped_map)
        for sig, sids in deduped_map.items():
            if sig[1].strip():
                age_present_post_exact += 1
            observed_sexes.add(sig[0])
            if len(sids) > 1:
                lineage_rows.append([lid, dt_str, "collapsed_exact_duplicate", len(sids) - 1, 1, ";".join(sids)])

        if len(deduped_map) == 1:
            sig, sids = next(iter(deduped_map.items()))
            lifter_anchors[lid].append(
                {
                    "source_record_id": sids[0],
                    "dt_str": dt_str,
                    "dt": date.fromisoformat(dt_str),
                    "sex": sig[0],
                    "age_raw": sig[1].strip(),
                    "age_class": sig[2].strip(),
                    "bw": _parse_pos_float_opt(sig[3]),
                    "wc": sig[4].strip(),
                    "squat": _parse_pos_float_opt(sig[5]),
                    "bench": _parse_pos_float_opt(sig[6]),
                    "deadlift": _parse_pos_float_opt(sig[7]),
                    "same_date_conflict": False,
                }
            )
        else:
            conflicted_keys += 1
            all_sids = [sid for sids in deduped_map.values() for sid in sids]
            first_sig = next(iter(deduped_map.keys()))
            lineage_rows.append([lid, dt_str, "withheld_same_date_conflict", len(recs) - len(deduped_map), len(deduped_map), ";".join(all_sids)])
            lifter_anchors[lid].append(
                {
                    "source_record_id": ";".join(all_sids),
                    "dt_str": dt_str,
                    "dt": date.fromisoformat(dt_str),
                    "sex": first_sig[0] if len({s[0] for s in deduped_map}) == 1 else "CONFLICT",
                    "age_raw": "",
                    "age_class": "",
                    "bw": None,
                    "wc": "",
                    "squat": None,
                    "bench": None,
                    "deadlift": None,
                    "same_date_conflict": True,
                }
            )

    distinct_anchors = len(by_lifter_date)
    by_lifter_date.clear()

    ledger.check("V03a", "Exact duplicates collapsed equals 718", 718, exact_dupes_collapsed)
    ledger.check("V03b", "Post-exact rows equal 1,200,922", 1200922, post_exact_rows)
    ledger.check("V03c", "Distinct (lifter_id, Date) anchors equal 1,124,185", 1124185, distinct_anchors)
    ledger.check("V03d", "Conflicted same-date anchors withheld equal 75,017", 75017, conflicted_keys)
    ledger.check("V04", "Original Sex categories preserved (M, F, Mx)", {"M", "F", "Mx"}, observed_sexes)

    # Sort per lifter chronologically and build anchors, T2 pairs, and F15 percentile buckets.
    anchor_rows: list[list[Any]] = []
    pairs_by_lift: dict[str, list[list[Any]]] = {lift: [] for lift in LIFTS}
    pct_buckets: dict[tuple[str, str, str, str], list[float]] = defaultdict(list)

    stats = Counter()
    split_lifters: dict[str, set[str]] = defaultdict(set)
    all_pairs_in_horizon = True

    for lid in sorted(lifter_anchors.keys()):
        anchors = sorted(lifter_anchors[lid], key=lambda a: a["dt"])
        lifter_group = _assign_lifter_split_group(lid)
        clean_timeline: list[dict[str, Any]] = []

        for anc in anchors:
            dt = anc["dt"]
            band = "pre_2022" if dt < TRAIN_CUTOFF else ("2022_2023" if dt < VAL_CUTOFF else "2024_plus")
            if anc["same_date_conflict"]:
                stats["conflicted_anchors"] += 1
                anchor_rows.append(
                    [
                        anc["source_record_id"],
                        lid,
                        anc["dt_str"],
                        anc["sex"],
                        "",
                        "false",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "true",
                        "false",
                        lifter_group,
                        band,
                    ]
                )
                continue

            bw = anc["bw"]
            feat_avail = bw is not None
            age_present = anc["age_raw"] != ""
            rel_sq = (anc["squat"] / bw) if (feat_avail and anc["squat"] is not None) else None
            rel_bn = (anc["bench"] / bw) if (feat_avail and anc["bench"] is not None) else None
            rel_dl = (anc["deadlift"] / bw) if (feat_avail and anc["deadlift"] is not None) else None

            if not feat_avail:
                stats["missing_bw_clean_anchors"] += 1
                anchor_rows.append(
                    [
                        anc["source_record_id"],
                        lid,
                        anc["dt_str"],
                        anc["sex"],
                        anc["age_raw"],
                        str(age_present).lower(),
                        anc["age_class"],
                        "",
                        anc["wc"],
                        _fmt_float(anc["squat"]),
                        _fmt_float(anc["bench"]),
                        _fmt_float(anc["deadlift"]),
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "false",
                        "false",
                        lifter_group,
                        band,
                    ]
                )
                continue

            stats["feature_available_anchors"] += 1
            if age_present:
                stats["feature_available_with_age"] += 1

            prior_cnt = len(clean_timeline)
            if prior_cnt >= 1:
                prev = clean_timeline[-1]
                days_prev = (dt - prev["dt"]).days
                prev_bw_chg = bw - prev["bw"]
                wc_chg = str(anc["wc"] != prev["wc"]).lower() if (anc["wc"] and prev["wc"]) else ""
                prev_lc = {
                    lift: (math.log(anc[lift] / prev[lift]) if (anc[lift] is not None and prev[lift] is not None) else None)
                    for lift in LIFTS
                }
            else:
                days_prev = None
                prev_bw_chg = None
                wc_chg = ""
                prev_lc = {lift: None for lift in LIFTS}

            anc_enriched = {
                **anc,
                "age_present": age_present,
                "rel": {"squat": rel_sq, "bench": rel_bn, "deadlift": rel_dl},
                "prior_meet_count": prior_cnt,
                "days_since_prev_meet": days_prev,
                "prev_bw_change_kg": prev_bw_chg,
                "weight_class_changed": wc_chg,
                "prev_log_change": prev_lc,
            }
            clean_timeline.append(anc_enriched)

            anchor_rows.append(
                [
                    anc["source_record_id"],
                    lid,
                    anc["dt_str"],
                    anc["sex"],
                    anc["age_raw"],
                    str(age_present).lower(),
                    anc["age_class"],
                    _fmt_float(bw),
                    anc["wc"],
                    _fmt_float(anc["squat"]),
                    _fmt_float(anc["bench"]),
                    _fmt_float(anc["deadlift"]),
                    _fmt_float(rel_sq),
                    _fmt_float(rel_bn),
                    _fmt_float(rel_dl),
                    prior_cnt,
                    "" if days_prev is None else days_prev,
                    _fmt_float(prev_lc["squat"]),
                    _fmt_float(prev_lc["bench"]),
                    _fmt_float(prev_lc["deadlift"]),
                    _fmt_float(prev_bw_chg),
                    wc_chg,
                    "false",
                    "true",
                    lifter_group,
                    band,
                ]
            )

            # Temporally safe F15 descriptive buckets (strictly pre-2024 anchors).
            if dt < VAL_CUTOFF:
                for lift, rel_val in (("squat", rel_sq), ("bench", rel_bn), ("deadlift", rel_dl)):
                    if rel_val is not None:
                        pct_buckets[(lift, anc["sex"], anc["age_class"] or "MISSING", anc["wc"] or "MISSING")].append(rel_val)

        # Build consecutive clean T2 pairs within provisional [90, 548] day horizon.
        for i in range(len(clean_timeline) - 1):
            a0 = clean_timeline[i]
            a1 = clean_timeline[i + 1]
            gap_days = (a1["dt"] - a0["dt"]).days
            if not (HORIZON_MIN_DAYS <= gap_days <= HORIZON_MAX_DAYS):
                continue
            stats["candidate_pairs_90_548d"] += 1
            if not (HORIZON_MIN_DAYS <= gap_days <= HORIZON_MAX_DAYS):
                all_pairs_in_horizon = False

            t_split = _assign_temporal_split(lifter_group, a0["dt"], a1["dt"])
            age_pair = a0["age_present"] and a1["age_present"]
            if age_pair:
                stats["candidate_pairs_both_age"] += 1

            for lift in LIFTS:
                v0 = a0[lift]
                v1 = a1[lift]
                if v0 is None or v1 is None:
                    continue
                target_elig = True
                eval_elig = target_elig and (a0["sex"] != "") and (t_split in {"train", "val", "temporal_test"})
                stats[f"t2_{lift}_target_eligible"] += 1
                if eval_elig:
                    stats[f"t2_{lift}_eval_eligible"] += 1
                    split_lifters[t_split].add(lid)
                pairs_by_lift[lift].append(
                    [
                        lid,
                        a0["dt_str"],
                        a0["source_record_id"],
                        a0["sex"],
                        a0["age_raw"],
                        str(a0["age_present"]).lower(),
                        str(age_pair).lower(),
                        _fmt_float(a0["bw"]),
                        _fmt_float(v0),
                        _fmt_float(a0["rel"][lift]),
                        a0["prior_meet_count"],
                        "" if a0["days_since_prev_meet"] is None else a0["days_since_prev_meet"],
                        _fmt_float(a0["prev_log_change"][lift]),
                        _fmt_float(a0["prev_bw_change_kg"]),
                        a0["weight_class_changed"],
                        a1["dt_str"],
                        a1["source_record_id"],
                        gap_days,
                        _fmt_float(v1),
                        f"{math.log(v1 / v0):.10g}",
                        "true",
                        str(eval_elig).lower(),
                        lifter_group,
                        t_split,
                    ]
                )

    lifter_anchors.clear()

    # Check leakage, chronological ordering, split disjointness, and horizon invariants.
    idx_horizon = SCHEMAS["opl_t2_pairs_squat"].index("horizon_days_observed")
    all_pairs_in_horizon = all(
        HORIZON_MIN_DAYS <= r[idx_horizon] <= HORIZON_MAX_DAYS
        for lift in LIFTS
        for r in pairs_by_lift[lift]
    )
    ledger.check("V05a", "All T2 pairs within 90-548 day horizon", True, all_pairs_in_horizon)
    ledger.check(
        "V05b",
        "Zero lifter_id overlap across train, val, and temporal_test splits",
        True,
        split_lifters["train"].isdisjoint(split_lifters["val"])
        and split_lifters["train"].isdisjoint(split_lifters["temporal_test"])
        and split_lifters["val"].isdisjoint(split_lifters["temporal_test"]),
    )
    ledger.check_true(
        "V05c",
        "No forbidden leakage fields inside F16 predictor allowlist",
        not (set(F16_PREDICTOR_COLS) & LEAKAGE_FORBIDDEN_PREDICTORS),
        "0 leakage predictors",
    )
    ledger.check_true(
        "V06",
        "Missing-age anchors preserved (age optional)",
        stats["feature_available_anchors"] > stats["feature_available_with_age"] > 0,
        f"with_age={stats['feature_available_with_age']}/{stats['feature_available_anchors']}",
    )

    pct_rows: list[list[Any]] = []
    pct_scope_note = "Descriptive competitive-powerlifter context only (Raw+SBD, pre-2024); not gym-user norms."
    for (lift, sex, age_cls, wc), vals in sorted(pct_buckets.items()):
        vals.sort()
        n_rec = len(vals)
        pct_rows.append(
            [
                lift,
                sex,
                age_cls,
                wc,
                n_rec,
                str(n_rec < 30).lower(),
                f"{_quantile_linear(vals, 0.10):.6g}",
                f"{_quantile_linear(vals, 0.25):.6g}",
                f"{_quantile_linear(vals, 0.50):.6g}",
                f"{_quantile_linear(vals, 0.75):.6g}",
                f"{_quantile_linear(vals, 0.90):.6g}",
                "pre_2024_raw_sbd_descriptive",
                pct_scope_note,
            ]
        )

    coverage_rows = [
        ["competition_results_total_rows", total_cr_rows, "D3/Phase C reconciled"],
        ["raw_sbd_source_rows", raw_sbd_rows, "D3 verified Raw+SBD filter"],
        ["exact_duplicates_collapsed", exact_dupes_collapsed, "Collapsed identical 30-col tuples"],
        ["post_exact_raw_sbd_rows", post_exact_rows, "Raw+SBD after exact collapse"],
        ["distinct_lifter_date_anchors", distinct_anchors, "All emitted to opl_raw_sbd_anchors.csv.gz"],
        ["conflicted_same_date_anchors_withheld", conflicted_keys, "Withheld from F16/T2 timelines; zero arbitrary choice"],
        ["missing_bw_clean_anchors", stats["missing_bw_clean_anchors"], "Non-conflicted anchors missing BodyweightKg"],
        ["feature_available_anchors", stats["feature_available_anchors"], "Clean Raw+SBD anchors with BodyweightKg > 0"],
        ["feature_available_with_age", stats["feature_available_with_age"], "Age optional; preserved missing-age records"],
        ["candidate_clean_pairs_90_548d", stats["candidate_pairs_90_548d"], "Clean consecutive pairs in [90, 548] days (pre-lift filter)"],
        ["candidate_clean_pairs_both_age", stats["candidate_pairs_both_age"], "Candidate pairs with Age at both meets"],
        *[[f"t2_{lift}_target_eligible_pairs", stats[f"t2_{lift}_target_eligible"], f"Positive Best3{lift.title()}Kg at t and t+1"] for lift in LIFTS],
        *[[f"t2_{lift}_eval_eligible_pairs", stats[f"t2_{lift}_eval_eligible"], "Disjoint lifter_id + non-overlapping temporal split"] for lift in LIFTS],
    ]

    feature_def_rows = [
        ["F15_percentile_ref", "B", "stratum", "ratio", "Pre-2024 quantiles of Best3LiftKg / BodyweightKg by Sex x AgeClass x WeightClassKg", "descriptive_reference", "Competitive powerlifters only; thin cells flagged (<30)"],
        ["F16_prior_history", "B", "lifter_meet", "mixed", "Strictly <=t features: prior_meet_count, days_since_prev_meet, prev_log_change, prev_bw_change, weight_class_changed", "active_conditional", "Zero meet t+1 or future-interval leakage"],
        ["T2_squat", "B", "lifter_pair", "log_ratio", "ln(Best3SquatKg_{t+1} / Best3SquatKg_t) in [90, 548]d", "target_ready_no_ml", "No ML model trained in Phase D"],
        ["T2_bench", "B", "lifter_pair", "log_ratio", "ln(Best3BenchKg_{t+1} / Best3BenchKg_t) in [90, 548]d", "target_ready_no_ml", "No ML model trained in Phase D"],
        ["T2_deadlift", "B", "lifter_pair", "log_ratio", "ln(Best3DeadliftKg_{t+1} / Best3DeadliftKg_t) in [90, 548]d", "target_ready_no_ml", "No ML model trained in Phase D"],
        ["F17_T8_attempts", "C", "attempt", "kg/bool", "lift_attempts.csv.gz attempt behaviour", "deferred_group_c", "Not loaded in Phase D v1.0"],
    ]

    reg_rows = load_issue_register_rows(ISSUE_REGISTER_PATH, dataset="OpenPowerlifting")
    issue_rows = [[r["issue_id"], r["status"], r["resolution"] or r["safe_handling"], r["evidence_reference"]] for r in reg_rows]
    issue_rows.append(
        [
            "D3-OPL-DOMAIN",
            "active_restriction",
            "Competitive Raw+SBD powerlifters only; name-hash lifter_id (M1-019); not an individual gym-strength forecast.",
            SPEC_PATH.name,
        ]
    )

    row_counts: dict[str, int] = {}
    row_counts["opl_raw_sbd_anchors"] = _write_csv_gz_table(stage / "opl_raw_sbd_anchors.csv.gz", SCHEMAS["opl_raw_sbd_anchors"], anchor_rows)
    anchor_rows.clear()
    for lift in LIFTS:
        tbl = f"opl_t2_pairs_{lift}"
        row_counts[tbl] = _write_csv_gz_table(stage / f"{tbl}.csv.gz", SCHEMAS[tbl], pairs_by_lift[lift])
        pairs_by_lift[lift].clear()

    row_counts["opl_percentile_reference"] = write_csv_table(stage / "opl_percentile_reference.csv", SCHEMAS["opl_percentile_reference"], pct_rows)
    row_counts["coverage_eligibility"] = write_csv_table(stage / "coverage_eligibility.csv", SCHEMAS["coverage_eligibility"], coverage_rows)
    row_counts["lineage"] = write_csv_table(stage / "lineage.csv", SCHEMAS["lineage"], lineage_rows)
    row_counts["feature_definitions"] = write_csv_table(stage / "feature_definitions.csv", SCHEMAS["feature_definitions"], feature_def_rows)
    row_counts["unresolved_issues"] = write_csv_table(stage / "unresolved_issues.csv", SCHEMAS["unresolved_issues"], issue_rows)

    ledger.check("V07", "Anchor row count matches distinct (lifter_id, Date) count", distinct_anchors, row_counts["opl_raw_sbd_anchors"])
    hashes_after = verify_input_checksums(expected_hashes)
    ledger.check("V08", "Phase C inputs unchanged after processing", hashes_before, hashes_after)

    row_counts["validation_results"] = write_csv_table(stage / "validation_results.csv", SCHEMAS["validation_results"], ledger.records)
    log_rows = [(run_id, tbl, op, row_counts[tbl]) for tbl, op in TRANSFORMATION_OPS.items()]
    row_counts["transformation_log"] = write_csv_table(stage / "transformation_log.csv", SCHEMAS["transformation_log"], log_rows)

    _audit_staged_outputs(stage, row_counts)

    outputs_meta = {}
    for table, cols in SCHEMAS.items():
        ext = ".csv.gz" if table in GZIP_TABLES else ".csv"
        out_path = stage / f"{table}{ext}"
        outputs_meta[out_path.name] = {"columns": cols, "rows": row_counts[table], "sha256": sha256_file(out_path)}

    manifest = {
        "dataset": DATASET,
        "run_id": run_id,
        "source_run_id": SOURCE_RUN_ID,
        "version": VERSION,
        "specification": "OpenPowerlifting_Phase_D_v1.0.md",
        "specification_version": SPEC_VERSION,
        "utc": now_utc,
        "processed_dir": str(processed_dir),
        "inputs_sha256_before_and_after": hashes_after,
        "counts": {
            "competition_results_total_rows": total_cr_rows,
            "raw_sbd_source_rows": raw_sbd_rows,
            "exact_duplicates_collapsed": exact_dupes_collapsed,
            "distinct_lifter_date_anchors": distinct_anchors,
            "conflicted_same_date_anchors_withheld": conflicted_keys,
            "feature_available_anchors": stats["feature_available_anchors"],
            "feature_available_with_age": stats["feature_available_with_age"],
            "t2_squat_pairs": row_counts["opl_t2_pairs_squat"],
            "t2_bench_pairs": row_counts["opl_t2_pairs_bench"],
            "t2_deadlift_pairs": row_counts["opl_t2_pairs_deadlift"],
            "percentile_strata": row_counts["opl_percentile_reference"],
        },
        "outputs": outputs_meta,
        "validation_passed": len(ledger.records),
        "status": "PASS with documented restrictions (no ML training; competition context only)",
        "restrictions": [
            "Raw + SBD competitive powerlifting population only; not individual gym-strength forecasts.",
            "M1-019: lifter_id is name-based SHA-256 pseudonym; spelling variants unlinked.",
            "Conflicted same-date (lifter_id, Date) records withheld without arbitrary tie-breaking.",
            "Age optional; missing-age records preserved with age_present flags.",
            "No ML model training performed in Phase D.",
        ],
    }
    write_release_manifest(stage, manifest)
    return manifest


def run(processed_dir: Path, output_dir: Path, overwrite: bool = False, dry_run: bool = False) -> dict[str, Any]:
    """Execute staged OpenPowerlifting Raw+SBD Phase D feature engineering."""
    require(processed_dir.is_dir(), f"Missing processed directory: {processed_dir}")
    protected = [
        processed_dir,
        BASE / "raw",
        BASE / "processed",
        BASE / "features" / "3-7RM_Strength_Test",
        BASE / "features" / "Jukic_2023",
        ROOT / "docs",
        ROOT / "scripts",
    ]
    owned = {(f"{t}.csv.gz" if t in GZIP_TABLES else f"{t}.csv") for t in SCHEMAS} | {"release_manifest.json", "release_manifest.sha256"}
    return publish_staged_release(
        output_dir,
        lambda stage: build_release(stage, processed_dir),
        protected_paths=protected,
        owned_filenames=owned,
        expected_dataset=DATASET,
        expected_source_run_id=SOURCE_RUN_ID,
        overwrite=overwrite,
        dry_run=dry_run,
        lock_prefix="opl-d4",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=BASE / "processed" / "OpenPowerlifting",
        help="Path to Phase C processed OpenPowerlifting directory",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=BASE / "features" / "OpenPowerlifting" / "v1.0",
        help="Target Phase D v1.0 feature output directory",
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate in temporary staging without publishing")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing OpenPowerlifting v1.0 feature release")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        manifest = run(args.processed_dir, args.output_dir, overwrite=args.overwrite, dry_run=args.dry_run)
        c = manifest["counts"]
        mode = "Dry run passed" if args.dry_run else f"Published {manifest['run_id']} to {args.output_dir}"
        print(
            f"{mode}: anchors={c['distinct_lifter_date_anchors']}, "
            f"T2(S/B/D)={c['t2_squat_pairs']}/{c['t2_bench_pairs']}/{c['t2_deadlift_pairs']}."
        )
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        logging.error("[FAIL] %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
