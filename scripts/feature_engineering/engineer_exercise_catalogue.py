"""Build the Exercise Muscle Volume L0 catalogue release (Model 3 D3 v1.0)."""

from __future__ import annotations

import argparse
import csv
import logging
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from model3_common import (  # noqa: E402
    ValidationLedger,
    canonical_app_region_id,
    classify_involvement_weight,
    load_csv_rows,
    load_model3_issue_register,
    publish_staged_release,
    read_json,
    require,
    resolve_exercise_mapping,
    resolve_set_region_involvement,
    sha256_file,
    verify_input_checksums,
    write_csv_table,
    write_release_manifest,
)

VERSION = "0.1.1"
SPEC_VERSION = "1.0"
DATASET = "Exercise_Muscle_Volume"
SOURCE_RUN_ID = "14f63d17-5b9c-448a-b1d5-7d447444b324"

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets" / "muscle_development"
SPEC_PATH = ROOT / "docs" / "feature_engineering_specifications" / "Model_3_Muscle_Development" / "Model3_Exercise_Catalogue_Phase_D_v1.0.md"
ISSUE_REGISTER_PATH = ROOT / "docs" / "preprocessing_specifications" / "Model_3_Muscle_Development" / "model3_open_issues_v1.1.csv"
COMMON_PATH = SCRIPT_DIR / "model3_common.py"

EXPECTED_PHASE_C_HASHES = {
    "exercise_master.csv": "0aab3352e61500e77093d84a8fb8c76a29bd6f579df2ea352cc09baeebef2945",
    "exercise_classification.csv": "9d8d175eaab071a83ce219de9c2bbadb97a02abaab5c60804e8ea174150063c4",
    "exercise_volume_mapping.csv": "d19e9f8dfad937f594477a10a665d64596f0ea7edcb6a2dbae761dee1133e36d",
    "volume_profile_registry.csv": "fd1b89d90e7b0ba2daa800b0909b293a36aa163988bc6e7ab1c14bb809a7e1ab",
    "muscle_taxonomy.csv": "418d1384b14f765ddfac6693ed59af628d9b7b5661ea702cf68cae46327a2b77",
    "LICENSE": "306eeb6a3b1c1aedb94ea628eb0c4b4d4f312cddfab134df33debbe61cd833f2",
}

BLOCKED_COLUMNS = {
    "hypertrophy_score",
    "activation_coeff",
    "muscle_growth_score",
    "optimal_volume_band",
    "fractional_coefficient",
}

SCHEMAS: dict[str, list[str]] = {
    "catalogue_exercises": [
        "catalogue_exercise_id",
        "source_index",
        "name",
        "equipment",
        "category",
        "body_region",
        "movement_group",
        "volume_profile",
        "has_volume_mapping",
        "direct_muscle_count",
        "indirect_muscle_count",
        "unmapped_volume_reason",
    ],
    "catalogue_muscle_involvement": [
        "catalogue_exercise_id",
        "source_index",
        "source_muscle_id",
        "source_muscle",
        "involvement_role",
        "source_weight",
        "weight_provenance",
        "volume_profile",
    ],
    "provisional_region_taxonomy": [
        "source_muscle_id",
        "source_muscle",
        "provisional_app_region_id",
        "used_in_volume_profiles",
        "contract_status",
    ],
    "mapping_override_schema": [
        "override_id",
        "mapping_version",
        "app_exercise_id",
        "catalogue_exercise_id",
        "app_region_id",
        "involvement_role",
        "override_source",
        "author",
        "effective_from_utc",
        "reason",
    ],
    "coverage_eligibility": [
        "metric",
        "count",
        "scope_note",
    ],
    "lineage": [
        "catalogue_exercise_id",
        "source_run_id",
        "master_file",
        "master_row",
        "volume_link_count",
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
    "catalogue_exercises": "Preserve all 1,324 exercises with explicit mapped (1,115) vs unmapped (209) status",
    "catalogue_muscle_involvement": "Preserve 3,247 source-declared direct (1.0) and indirect (0.5) muscle links as metadata",
    "provisional_region_taxonomy": "Publish 22 canonical source muscles with provisional app_region_id contract",
    "mapping_override_schema": "Publish empty versioned override template schema",
    "coverage_eligibility": "Reconcile catalogue exercise, profile, taxonomy, and link counts",
    "lineage": "Map all 1,324 catalogue exercises back to Phase C exercise_master.csv rows",
    "feature_definitions": "Document L0 lookup definitions and M03/M16 blocked/disabled restrictions",
    "validation_results": "Record mandatory V01-V08 Phase D verification ledger",
    "unresolved_issues": "Carry forward M3-011/012/013, MIT attribution, and provisional taxonomy status",
}


def _audit_staged_outputs(stage: Path, expected_counts: dict[str, int]) -> None:
    """Re-read staged CSVs to verify exact schemas, counts, and zero blocked columns."""
    for table, cols in SCHEMAS.items():
        fpath = stage / f"{table}.csv"
        require(fpath.is_file(), f"Missing staged artifact: {fpath.name}")
        require(not (set(cols) & BLOCKED_COLUMNS), f"Blocked column found in {table}")
        with fpath.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader)
            require(header == cols, f"{fpath.name} header mismatch")
            n_rows = sum(1 for _ in reader)
            require(n_rows == expected_counts[table], f"{fpath.name} count {n_rows} != {expected_counts[table]}")


def build_release(stage: Path, processed_dir: Path) -> dict[str, Any]:
    """Validate Phase C Exercise_Muscle_Volume inputs, build L0 tables, and stage manifest."""
    run_id = str(uuid.uuid4())
    now_utc = datetime.now(timezone.utc).isoformat()
    ledger = ValidationLedger(run_id)

    report_path = processed_dir / "preprocessing_report.json"
    require(report_path.is_file(), f"Missing Phase C report: {report_path}")
    report_c = read_json(report_path)
    ledger.check("V01a", "Phase C source run_id matches specification", SOURCE_RUN_ID, report_c.get("run_id"))
    ledger.check("V01b", "Phase C validation status is PASS", "PASS", report_c.get("validation", {}).get("status"))

    expected_hashes = {processed_dir / name: digest for name, digest in EXPECTED_PHASE_C_HASHES.items()}
    for extra in (SPEC_PATH, ISSUE_REGISTER_PATH, COMMON_PATH, Path(__file__).resolve()):
        require(extra.is_file(), f"Missing supporting file: {extra}")
        expected_hashes[extra] = sha256_file(extra)
    hashes_before = verify_input_checksums(expected_hashes)
    ledger.check_true("V01c", "All Phase C input SHA-256 digests verified before build", True, "6 Phase C files matched")

    _, master_rows = load_csv_rows(
        processed_dir / "exercise_master.csv",
        required_cols=("source_index", "id", "name", "equipment", "category"),
    )
    _, class_rows = load_csv_rows(
        processed_dir / "exercise_classification.csv",
        required_cols=("source_index", "id", "body_region", "movement_group", "volume_profile"),
    )
    _, vol_rows = load_csv_rows(
        processed_dir / "exercise_volume_mapping.csv",
        required_cols=("source_index", "id", "volume_profile", "muscle", "weight"),
    )
    _, profile_rows = load_csv_rows(
        processed_dir / "volume_profile_registry.csv",
        required_cols=("source_index", "id", "body_region", "movement_group", "volume_profile"),
    )
    _, tax_rows = load_csv_rows(
        processed_dir / "muscle_taxonomy.csv",
        required_cols=("source_index", "muscle"),
    )

    # Canonical muscle taxonomy lookup.
    muscle_id_by_name: dict[str, int] = {}
    for row in tax_rows:
        m_name = row["muscle"].strip()
        m_idx = int(row["source_index"].strip())
        require(m_name != "" and m_name not in muscle_id_by_name, f"Duplicate/blank muscle in taxonomy: {m_name!r}")
        muscle_id_by_name[m_name] = m_idx

    ledger.check("V04a", "Canonical source muscle count equals 22", 22, len(muscle_id_by_name))
    ledger.check("V04b", "Unique volume profile registry count equals 37", 37, len({r["volume_profile"].strip() for r in profile_rows}))

    class_by_id = {r["id"].strip(): r for r in class_rows}
    require(len(class_by_id) == len(class_rows), "Duplicate ID in exercise_classification.csv")

    vol_by_id: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in vol_rows:
        ex_id = row["id"].strip()
        vol_by_id[ex_id].append(row)

    # Build involvement table and validate unique (exercise_id, source_muscle_id) links.
    involvement_out: list[list[Any]] = []
    seen_ex_muscle: set[tuple[str, int]] = set()
    used_muscles: set[str] = set()
    used_profiles: set[str] = set()
    direct_counts: dict[str, int] = defaultdict(int)
    indirect_counts: dict[str, int] = defaultdict(int)
    catalogue_inv_lookup: dict[str, list[tuple[str, str]]] = defaultdict(list)

    master_by_id = {r["id"].strip(): (idx + 2, r) for idx, r in enumerate(master_rows)}
    require(len(master_by_id) == len(master_rows), "Duplicate ID in exercise_master.csv")

    for ex_id in sorted(vol_by_id.keys()):
        require(ex_id in master_by_id, f"Volume mapping references unknown exercise_id {ex_id!r}")
        for row in vol_by_id[ex_id]:
            m_name = row["muscle"].strip()
            require(m_name in muscle_id_by_name, f"Unknown source muscle {m_name!r} for exercise {ex_id}")
            m_id = muscle_id_by_name[m_name]
            pair = (ex_id, m_id)
            require(pair not in seen_ex_muscle, f"Duplicate (exercise_id, source_muscle_id) pair: {pair}")
            seen_ex_muscle.add(pair)

            role, weight_val = classify_involvement_weight(row["weight"])
            prof = row["volume_profile"].strip()
            used_muscles.add(m_name)
            used_profiles.add(prof)
            if role == "direct":
                direct_counts[ex_id] += 1
            else:
                indirect_counts[ex_id] += 1
            catalogue_inv_lookup[ex_id].append((m_name, role))

            involvement_out.append(
                [
                    ex_id,
                    int(row["source_index"].strip()),
                    m_id,
                    m_name,
                    role,
                    weight_val,
                    "source_declared_metadata_only",
                    prof,
                ]
            )

    ledger.check("V03", "Volume involvement rows equal 3,247 with direct/indirect only", 3247, len(involvement_out))
    ledger.check("V05", "Zero duplicate (catalogue_exercise_id, source_muscle_id) links", len(involvement_out), len(seen_ex_muscle))
    ledger.check("V04c", "Used volume profiles across mappings equal 37", 37, len(used_profiles))

    exercises_out: list[list[Any]] = []
    lineage_out: list[list[Any]] = []
    mapped_count = 0
    unmapped_count = 0

    for row_num, row in sorted(master_by_id.values(), key=lambda item: int(item[1]["source_index"])):
        ex_id = row["id"].strip()
        cls_row = class_by_id.get(ex_id)
        links = vol_by_id.get(ex_id, [])
        has_vol = len(links) > 0
        if has_vol:
            require(cls_row is not None, f"Mapped exercise {ex_id} missing from exercise_classification.csv")
            body_region = cls_row["body_region"].strip()
            mov_group = cls_row["movement_group"].strip()
            vol_prof = cls_row["volume_profile"].strip()
            reason = ""
            mapped_count += 1
            disp = "mapped_volume_retained"
        else:
            body_region = ""
            mov_group = ""
            vol_prof = ""
            reason = "NO_SOURCE_VOLUME_DATA"
            unmapped_count += 1
            disp = "unmapped_volume_retained"

        exercises_out.append(
            [
                ex_id,
                int(row["source_index"].strip()),
                row["name"].strip(),
                row["equipment"].strip(),
                row["category"].strip(),
                body_region,
                mov_group,
                vol_prof,
                str(has_vol).lower(),
                direct_counts[ex_id],
                indirect_counts[ex_id],
                reason,
            ]
        )
        lineage_out.append(
            [
                ex_id,
                SOURCE_RUN_ID,
                "exercise_master.csv",
                row_num,
                len(links),
                disp,
            ]
        )

    ledger.check("V02a", "Total catalogue exercises equal 1,324", 1324, len(exercises_out))
    ledger.check("V02b", "Mapped + unmapped exercises equal 1,115 + 209", (1115, 209), (mapped_count, unmapped_count))

    # Build provisional 22-muscle-to-app-region taxonomy contract.
    provisional_region_map = {m_name: canonical_app_region_id(m_name) for m_name in muscle_id_by_name}
    taxonomy_out = [
        [
            m_id,
            m_name,
            provisional_region_map[m_name],
            str(m_name in used_muscles).lower(),
            "provisional_unverified",
        ]
        for m_name, m_id in sorted(muscle_id_by_name.items(), key=lambda item: item[1])
    ]

    # V06: Verify set-level direct > indirect anti-double-counting, unknown/unmapped guards, and overrides.
    coarser_map = {"Front Delts": "shoulders", "Side Delts": "shoulders", "Chest": "chest"}
    deduped_delts = resolve_set_region_involvement([("Front Delts", "indirect"), ("Side Delts", "direct"), ("Chest", "direct")], coarser_map)
    ledger.check("V06a", "Set-level direct > indirect deduplication", {"shoulders": "direct", "chest": "direct"}, deduped_delts)

    unknown_res = resolve_exercise_mapping(
        "UNKNOWN_APP_EX",
        mapping_config={"0001": "0001"},
        catalogue_involvements=catalogue_inv_lookup,
        region_map=provisional_region_map,
    )
    ledger.check("V06b", "Unknown app exercise returns UNMAPPED_UNKNOWN_EXERCISE", ({}, "UNMAPPED_UNKNOWN_EXERCISE"), unknown_res)

    unmapped_ids = sorted(set(master_by_id.keys()) - set(catalogue_inv_lookup.keys()))
    require(len(unmapped_ids) == 209, f"Expected 209 unmapped exercises, got {len(unmapped_ids)}")
    sample_unmapped_id = unmapped_ids[0]
    unmapped_res = resolve_exercise_mapping(
        sample_unmapped_id,
        mapping_config={sample_unmapped_id: sample_unmapped_id},
        catalogue_involvements=catalogue_inv_lookup,
        region_map=provisional_region_map,
    )
    ledger.check("V06c", f"Known unmapped catalogue exercise ({sample_unmapped_id}) returns UNMAPPED_NO_VOLUME", ({}, "UNMAPPED_NO_VOLUME"), unmapped_res)

    override_res = resolve_exercise_mapping(
        "APP_OVERRIDE_TEST",
        mapping_config={},
        catalogue_involvements=catalogue_inv_lookup,
        region_map=provisional_region_map,
        overrides={"APP_OVERRIDE_TEST": [("lats", "indirect"), ("lats", "direct")]},
    )
    ledger.check("V06d", "Versioned mapping override uses direct > indirect precedence", ({"lats": "direct"}, "MAPPED_OVERRIDE"), override_res)

    coverage_out = [
        ["catalogue_total_exercises", len(exercises_out), "All exercises preserved from Phase C exercise_master.csv"],
        ["catalogue_mapped_volume_exercises", mapped_count, "Exercises with source-declared direct/indirect volume profiles"],
        ["catalogue_unmapped_volume_exercises", unmapped_count, "Retained with has_volume_mapping=false"],
        ["catalogue_volume_profiles", len(used_profiles), "Distinct volume profiles reconciled"],
        ["canonical_source_muscles", len(muscle_id_by_name), "22 canonical categories (Neck & Tibialis unused in volume profiles)"],
        ["catalogue_muscle_involvement_links", len(involvement_out), "1.0=direct, 0.5=indirect metadata only"],
    ]

    feature_def_out = [
        ["L0_catalogue_lookup", "A", "catalogue_exercise", "metadata", "Exact ID mapping to source direct (1.0) and indirect (0.5) muscles", "active_reference", "Source weights are metadata only; provisional app_region_id pending app schema"],
        ["L0_region_dedupe", "A", "set x app_region", "role", "Per-(set, app_region_id) resolution with direct > indirect precedence", "active_rule", "Prevents double-counting when multiple source muscles map to one region"],
        ["M03_fractional_coeff", "B", "muscle_week", "sets", "Weighted fractional indirect sets", "disabled_by_default", "0.5 is unvalidated; blocked pending Pelland M3-013 or owner decision"],
        ["M16_optimal_volume", "D", "muscle_week", "band", "Universal optimal-volume bands", "blocked", "Blocked pending Pelland M3-013; zero invented thresholds"],
    ]

    reg_rows = load_model3_issue_register(ISSUE_REGISTER_PATH, datasets=("Exercise Muscle Volume", "Pelland"))
    issues_out = [
        [r["issue_id"], r["status"], r["resolution"] or r["safe_handling"], r["evidence_reference"]]
        for r in reg_rows
    ]
    issues_out.append(
        [
            "D3-APP-TAXONOMY",
            "open",
            "Flutter/Supabase exercise and muscle taxonomy unavailable; provisional_region_taxonomy.csv is unverified contract only.",
            SPEC_PATH.name,
        ]
    )
    issues_out.append(
        [
            "MIT-LICENCE-NOTICE",
            "active_requirement",
            "MIT Licence (copyright smyrdev; original dataset by Hasan Emir Yildirim) retained from Phase C LICENSE.",
            "LICENSE",
        ]
    )

    ledger.check_true(
        "V07",
        "MIT attribution & M3-012/M3-013 carried forward with zero blocked columns",
        all(not (set(cols) & BLOCKED_COLUMNS) for cols in SCHEMAS.values())
        and any(r[0] == "M3-012" for r in issues_out)
        and any(r[0] == "M3-013" for r in issues_out),
        "M3-012/013 + MIT preserved",
    )

    row_counts: dict[str, int] = {}
    row_counts["catalogue_exercises"] = write_csv_table(stage / "catalogue_exercises.csv", SCHEMAS["catalogue_exercises"], exercises_out)
    row_counts["catalogue_muscle_involvement"] = write_csv_table(stage / "catalogue_muscle_involvement.csv", SCHEMAS["catalogue_muscle_involvement"], involvement_out)
    row_counts["provisional_region_taxonomy"] = write_csv_table(stage / "provisional_region_taxonomy.csv", SCHEMAS["provisional_region_taxonomy"], taxonomy_out)
    row_counts["mapping_override_schema"] = write_csv_table(stage / "mapping_override_schema.csv", SCHEMAS["mapping_override_schema"], [])
    row_counts["coverage_eligibility"] = write_csv_table(stage / "coverage_eligibility.csv", SCHEMAS["coverage_eligibility"], coverage_out)
    row_counts["lineage"] = write_csv_table(stage / "lineage.csv", SCHEMAS["lineage"], lineage_out)
    row_counts["feature_definitions"] = write_csv_table(stage / "feature_definitions.csv", SCHEMAS["feature_definitions"], feature_def_out)
    row_counts["unresolved_issues"] = write_csv_table(stage / "unresolved_issues.csv", SCHEMAS["unresolved_issues"], issues_out)

    hashes_after = verify_input_checksums(expected_hashes)
    ledger.check("V08", "Phase C inputs unchanged after processing", hashes_before, hashes_after)
    row_counts["validation_results"] = write_csv_table(stage / "validation_results.csv", SCHEMAS["validation_results"], ledger.records)
    log_rows = [(run_id, tbl, op, row_counts[tbl]) for tbl, op in TRANSFORMATION_OPS.items()]
    row_counts["transformation_log"] = write_csv_table(stage / "transformation_log.csv", SCHEMAS["transformation_log"], log_rows)

    _audit_staged_outputs(stage, row_counts)

    outputs_meta = {
        f"{tbl}.csv": {"columns": cols, "rows": row_counts[tbl], "sha256": sha256_file(stage / f"{tbl}.csv")}
        for tbl, cols in SCHEMAS.items()
    }
    manifest = {
        "dataset": DATASET,
        "run_id": run_id,
        "source_run_id": SOURCE_RUN_ID,
        "version": VERSION,
        "specification": "Model3_Exercise_Catalogue_Phase_D_v1.0.md",
        "specification_version": SPEC_VERSION,
        "utc": now_utc,
        "processed_dir": str(processed_dir),
        "licence": "MIT (copyright smyrdev; original dataset by Hasan Emir Yildirim)",
        "inputs_sha256_before_and_after": hashes_after,
        "counts": {
            "total_exercises": len(exercises_out),
            "mapped_exercises": mapped_count,
            "unmapped_exercises": unmapped_count,
            "volume_profiles": len(used_profiles),
            "source_muscles": len(muscle_id_by_name),
            "involvement_links": len(involvement_out),
        },
        "outputs": outputs_meta,
        "validation_passed": len(ledger.records),
        "status": "PASS with documented restrictions (provisional region contract; M3-012/013 retained)",
        "restrictions": [
            "Source weights 1.0 (direct) and 0.5 (indirect) are metadata only, not fractional-set or hypertrophy coefficients.",
            "provisional_region_taxonomy.csv is an unverified contract pending Flutter/Supabase taxonomy inspection.",
            "M3-012 upstream commit unpinned; MIT notice preserved.",
            "M3-013 Pelland absent; M03 disabled and M16 blocked.",
        ],
    }
    write_release_manifest(stage, manifest)
    return manifest


def run(processed_dir: Path, output_dir: Path, overwrite: bool = False, dry_run: bool = False) -> dict[str, Any]:
    """Execute staged Exercise_Muscle_Volume Phase D catalogue preparation."""
    require(processed_dir.is_dir(), f"Missing processed directory: {processed_dir}")
    protected = [
        processed_dir,
        BASE / "raw",
        BASE / "processed",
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
        lock_prefix="m3-cat-d4",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=BASE / "processed" / "Exercise_Muscle_Volume",
        help="Path to Phase C processed Exercise_Muscle_Volume directory",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=BASE / "features" / "Exercise_Muscle_Volume" / "v1.0",
        help="Target Phase D v1.0 catalogue feature output directory",
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate in temporary staging without publishing")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing Exercise_Muscle_Volume v1.0 release")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        manifest = run(args.processed_dir, args.output_dir, overwrite=args.overwrite, dry_run=args.dry_run)
        c = manifest["counts"]
        mode = "Dry run passed" if args.dry_run else f"Published {manifest['run_id']} to {args.output_dir}"
        print(f"{mode}: exercises={c['total_exercises']} (mapped={c['mapped_exercises']}, unmapped={c['unmapped_exercises']}), links={c['involvement_links']}.")
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        logging.error("[FAIL] %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
