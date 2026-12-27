"""Publish WEEE Group A field availability from the D3 partition registry."""
import argparse
import csv
import gzip
import json
import os
import shutil
import sys
import tempfile
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from engineer_pmdata import read_json, require, rows, sha

VERSION = "0.1.0"
SOURCE_RUN = "0d0c43d0-9f09-44bc-82b2-b3762681a768"
ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets/recovery_performance"
SPEC = ROOT / "docs/feature_engineering_specifications/Model_2_Recovery_Performance/WEEE_Phase_D.md"
SPEC_HASH = "00220be560f077998f258274259f57c7de50c81ac5e5de6e0993c939bb7ba2da"
TABLE = "field_coverage.csv"
MANIFEST = "release_manifest.json"
CHECKSUM = "release_manifest.sha256"
HEADER = ["partition", "source_file", "source_family", "participant_id", "field_name",
          "source_records", "observed_count", "missing_count", "observed_fraction"]
FAMILY_ROWS = {"fitbit": 4, "vo2": 34, "questionnaires": 10, "study": 6}
SOURCE_ROWS = {"fitbit": 428, "vo2": 29944, "questionnaires": 17, "study": 17}


def registry():
    require(sha(SPEC) == SPEC_HASH, "D3 specification checksum mismatch")
    block = SPEC.read_text(encoding="utf-8").split("```json\n")[1].split("\n```")[0]
    return json.loads(block)


def field_coverage(path, name, source, expected_count, columns, fields):
    family, folder = name.split("/")[:2]
    player = folder if family == "vo2" else ""
    prefix = ["WEEE", player, source, ""]
    counts = Counter()
    n = 0
    with gzip.open(path, "rt", newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream, strict=True)
        require(next(reader) == columns and len(columns) == len(set(columns)), f"{name}: header mismatch")
        require(columns[:5] == ["source_dataset", "participant_id", "source_file", "source_session_id",
                                "source_record"], f"{name}: provenance schema")
        indices = [columns.index(f) for f in fields]
        extra = columns.index("unmapped_source_fields_json")
        for n, record in enumerate(reader, 1):
            require(len(record) == len(columns) and record[:4] == prefix and record[4] == str(n + 1),
                    f"{name}: invalid record width or lineage at record {n+1}")
            require(record[extra] == "", f"{name}: unmapped source fields at record {n+1}")
            for i in indices:
                if record[i] != "":
                    counts[i] += 1
    require(n == expected_count and n > 0, f"{name}: row count mismatch")
    return [[name, source, family, player, columns[i], str(n), str(counts[i]), str(n-counts[i]),
             f"{counts[i]/n:.12f}"] for i in indices]


def build(src, stage, dest, argv):
    reg = registry()
    parts = reg["partitions"]
    hashes = {**reg["metadata"], **{n: entry[2] for n, entry in parts.items()}}
    require(len(parts) == 21, "Invalid partition inventory")
    for name, expected_hash in hashes.items():
        require(sha(src/name) == expected_hash, f"{name}: input checksum mismatch")
    report = read_json(src/"preprocessing_report.json")
    schema = read_json(src/"schema_manifest.json")
    require(report["dataset"] == "WEEE" and report["run_id"] == SOURCE_RUN and report["complete"] is True
            and report["status"] == "WARN" and not report["failed_files"], "Unexpected Phase C release")
    expected = []
    source_totals = Counter()
    for name, (source, n, _) in parts.items():
        sc = schema[name]
        family = name.split("/")[0]
        require(report["outputs"][name] == {"rows": n, "source": source}
                and sc["source"] == source and sc["source_record_origin"] == 2, f"{name}: manifest mismatch")
        expected.extend(field_coverage(src/name, name, source, n, sc["columns"], reg["fields"][family]))
        source_totals[family] += n
    require(source_totals == SOURCE_ROWS, "Source family count mismatch")
    table = stage/TABLE
    with table.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        writer.writerows(expected)
    staged = list(rows(table, HEADER))
    require([list(r.values()) for r in staged] == expected, "Staged table differs from source tallies")
    require(len(staged) == len({(r["partition"], r["source_file"], r["field_name"]) for r in staged}) == 54
            and Counter(r["source_family"] for r in staged) == FAMILY_ROWS, "Field inventory mismatch")
    for r in staged:
        n, seen, missing = (int(r[k]) for k in ("source_records", "observed_count", "missing_count"))
        require(n == parts[r["partition"]][1] and seen + missing == n and min(seen, missing) >= 0
                and r["observed_fraction"] == f"{seen/n:.12f}", "Denominator or fraction mismatch")
    for name, expected_hash in hashes.items():
        require(sha(src/name) == expected_hash, f"{name}: input changed during execution")
    manifest = {
        "dataset": "WEEE", "run_id": str(uuid.uuid4()), "version": VERSION, "specification_version": "1.0",
        "source_run_id": SOURCE_RUN, "source_status": report["status"], "phase_c_warnings": report["validation"]["WARN"],
        "inputs_sha256_before_and_after": hashes, "partition_lineage": parts, "fields_by_family": reg["fields"],
        "missingness": "Exact empty cell only; all source records in each partition form the denominator.",
        "version_time_utc": datetime.now(timezone.utc).isoformat(), "argv": argv, "cwd": str(Path.cwd()),
        "processed_dir": str(src), "output_dir": str(dest), "script_sha256": sha(Path(__file__)),
        "specification_sha256": SPEC_HASH, "outputs": {TABLE: {"rows": 54, "columns": HEADER, "sha256": sha(table)}},
        "validation": {"status": "PASS", "coverage_rows_by_family": FAMILY_ROWS, "source_rows_by_family": SOURCE_ROWS,
                       "partitions": 21, "checks": ["pinned inputs before and after", "schemas and source locators",
                       "partition counts and field allowlist", "keys, marginal counts and fractions", "staged read-back"]},
        "restrictions": "Within-source descriptive coverage only. Groups B-D restricted. M2-WEEE-002 through 007 open. Historical Phase C explicit paths and formal sign-off pending.",
    }
    path = stage/MANIFEST
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (stage/CHECKSUM).write_text(f"{sha(path)}  {MANIFEST}\n", encoding="ascii")
    require(read_json(path) == manifest and (stage/CHECKSUM).read_text().split() == [sha(path), MANIFEST]
            and sha(table) == manifest["outputs"][TABLE]["sha256"], "Release integrity mismatch")
    return manifest["run_id"]


def run(src, dest, overwrite, argv):
    require(not dest.is_symlink() and not dest.is_junction(), "Linked destination")
    src, dest = src.resolve(), dest.resolve()
    # Inside the project, confine publication to WEEE feature releases.
    if dest.is_relative_to(ROOT):
        require((BASE / "features/WEEE").resolve() in dest.parents, "Destination outside WEEE feature releases")
    require(not (src.is_relative_to(dest) or dest.is_relative_to(src) or ROOT.is_relative_to(dest)),
            "Destination overlaps protected files")
    dest.parent.mkdir(parents=True, exist_ok=True)
    lock = dest.with_name("." + dest.name + ".lock")
    with lock.open("x") as f:
        f.write(str(os.getpid()))
    try:
        exists = dest.exists()
        if exists:
            require(overwrite and dest.is_dir(), "Destination exists; --overwrite required for an owned release")
            require({p.name for p in dest.iterdir()} == {TABLE, MANIFEST, CHECKSUM}
                    and all(p.is_file() and not p.is_symlink() for p in dest.iterdir()), "Unrecognized destination")
            old = read_json(dest / MANIFEST)
            require(old.get("dataset") == "WEEE" and old.get("source_run_id") == SOURCE_RUN
                    and (dest / CHECKSUM).read_text().split() == [sha(dest / MANIFEST), MANIFEST]
                    and old["outputs"][TABLE]["sha256"] == sha(dest / TABLE),
                    "Existing release identity or integrity mismatch")
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".weee-d4-") as tmp:
            stage = Path(tmp) / "release"
            stage.mkdir()
            run_id = build(src, stage, dest, argv)
            backup = dest.with_name(f".{dest.name}.{uuid.uuid4().hex}.previous")
            if exists:
                dest.rename(backup)
            try:
                stage.rename(dest)
            except BaseException:
                if exists:
                    backup.rename(dest)
                raise
            if exists:
                shutil.rmtree(backup)
            print(f"Published {run_id} to {dest}; 54 coverage rows from 21 partitions.")
    finally:
        lock.unlink()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version=VERSION)
    cli.add_argument("--processed-dir", type=Path, required=True)
    cli.add_argument("--output-dir", type=Path, required=True)
    cli.add_argument("--overwrite", action="store_true")
    args = cli.parse_args()
    try:
        run(args.processed_dir, args.output_dir, args.overwrite, sys.argv[1:])
    except (OSError, ValueError, csv.Error, KeyError, StopIteration) as exc:
        cli.exit(2, f"WEEE D4 failed: {exc}\n")


if __name__ == "__main__":
    main()
