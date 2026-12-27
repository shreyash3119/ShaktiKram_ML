"""Validate and export the Exercise Muscle Volume reference catalogue."""

import argparse
import csv
import json
import platform
import shutil
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError

from model3_common import (
    ROOT, add_arguments, inventory, require, sha256, staged_run, write_csv, write_json,
)

DATASET = "Exercise_Muscle_Volume"
VERSION = "0.1.0"
SPEC = "Exercise Muscle Volume v1.0 / Model 3 handoff v1.1"
DATA = "data/exercises.json"
SCHEMA = "data/exercises.schema.json"
REGISTER = (ROOT / "docs/preprocessing_specifications/Model_3_Muscle_Development"
            / "model3_open_issues_v1.1.csv")
HIERARCHY = ("body_region", "movement_group", "volume_profile")
EXPECTED = {"primary_muscle": 1295, "secondary_muscle": 1245, "volume": 1115,
            **dict.fromkeys(HIERARCHY, 1115)}


def load_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def validate(records, schema):
    require(schema.get("$schema") == "https://json-schema.org/draft/2020-12/schema",
            "Expected supplied Draft 2020-12 schema")
    Draft202012Validator.check_schema(schema)
    checker = FormatChecker()
    require("date-time" in checker.checkers, "Date-time checker requires rfc3339-validator")
    validator = Draft202012Validator(schema, format_checker=checker)
    errors = 0

    def problem(index, field, message):
        nonlocal errors
        errors += 1
        record = records[index] if isinstance(index, int) else None
        identifier = record.get("id") if isinstance(record, dict) else None
        print(f"[FAIL] {DATA} index={index} id={identifier} {field}: {message}", file=sys.stderr)

    # Validate the array itself, resolving local references in the original schema.
    for error in validator.iter_errors(records):
        path = list(error.absolute_path)
        problem(path[0] if path and isinstance(path[0], int) else None, error.json_path,
                error.message)
    require(errors == 0, f"{errors} schema violations. See record diagnostics above.")
    seen, profiles, present = set(), {}, Counter()
    for i, record in enumerate(records):
        if record["id"] in seen:
            problem(i, "id", "duplicate exercise identifier")
        seen.add(record["id"])
        present.update(record.keys())
        grouped = [key in record for key in (*HIERARCHY, "volume")]
        if any(grouped) and not all(grouped):
            problem(i, "volume_profile", "incomplete source classification/volume group")
        if "volume" in record and record["category"] == "olympic":
            problem(i, "volume", "Olympic exercise carries a volume map")
        if all(grouped):
            profile = record["volume_profile"]
            signature = (record["body_region"], record["movement_group"], record["volume"])
            if profiles.setdefault(profile, signature) != signature:
                problem(i, "volume_profile", f"inconsistent hierarchy or map for {profile}")
    taxonomy = schema["$defs"]["muscleGroup"]["enum"]
    counts = {"records": len(records), "profiles": len(profiles), "taxonomy": len(taxonomy),
              **{field: present[field] for field in EXPECTED}}
    for field, expected in {"records": 1324, "profiles": 37, "taxonomy": 22, **EXPECTED}.items():
        if counts[field] != expected:
            problem(None, field, f"expected {expected}, observed {counts[field]}")
    require(errors == 0, f"{errors} source reconciliation violations")
    return counts, taxonomy


def transform(raw, stage):
    run_id = str(uuid.uuid4())
    stamp = datetime.now(timezone.utc).isoformat()
    before = inventory(raw)
    required = {DATA, SCHEMA, "LICENSE", "README.md"}
    require(required <= before.keys(), f"Missing required inputs: {sorted(required - before.keys())}")
    copies = {DATA: "exercises_canonical.json", SCHEMA: "exercises.schema.json", "LICENSE": "LICENSE"}
    for src, dst in copies.items():
        shutil.copyfile(raw / src, stage / dst)
        require(sha256(stage / dst) == before[src], f"Copy differs from input: {src}")
    schema = load_json(stage / copies[SCHEMA])
    records = load_json(stage / copies[DATA])
    print("Validating the complete catalogue and source profiles...", flush=True)
    counts, taxonomy = validate(records, schema)
    n = len(records)
    print(f"Validated {n} records. Reconciling staged reference tables...", flush=True)
    manifest = {"output_version": VERSION, "source_schema": copies[SCHEMA],
                "source_schema_sha256": before[SCHEMA], "source": DATA,
                "index_convention": "Zero-based index in the source JSON array",
                "units": "volume weights are dimensionless source mappings",
                "outputs": {}}
    logs = []

    def log(src, dst, operation, fields, rows_in, rows_out, parameters):
        logs.append((run_id, src, dst, operation, fields, rows_in, rows_out,
                     parameters, VERSION, SPEC))

    for src, dst in copies.items():
        log(src, dst, "byte-identical copy", "*", n if src == DATA else 1,
            n if src == DATA else 1, "SHA-256 verified")
    locator = ("source_index", "id")
    scalar = ("name", "equipment", "category", "created_at")

    def table(name, fields, rows, mapping, src=DATA):
        # Read the staged CSV back as text so that leading zeroes and ordering are checked.
        filename = name + ".csv"
        write_csv(stage / filename, fields, rows)
        with (stage / filename).open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream)
            require(next(reader) == list(fields), f"{filename}: header mismatch")
            for number, row in enumerate(rows, 1):
                require(next(reader, None) == [str(v) for v in row],
                        f"{filename}: row {number} differs from source projection")
            require(next(reader, None) is None, f"{filename}: excess rows")
        manifest["outputs"][filename] = {"columns": fields, "source": src, "mapping": mapping,
            "rows": len(rows), "nullable": [], "types": {f: {"source_index": "integer",
            "position": "integer", "weight": "number", "volume_json": "JSON object"}.get(f, "string")
            for f in fields}}
        log(src, filename, "project and reconcile", ", ".join(fields),
            n if src == DATA else len(taxonomy), len(rows), mapping)

    masters, muscles, volumes, classes, instructions = [], [], [], [], []
    profiles = {}
    for i, r in enumerate(records):
        key = (i, r["id"])
        masters.append((*key, *(r[f] for f in scalar)))
        if "primary_muscle" in r:
            muscles.append((*key, "primary_muscle", 0, r["primary_muscle"]))
        for position, muscle in enumerate(r.get("secondary_muscle", [])):
            muscles.append((*key, "secondary_muscle", position, muscle))
        if "volume" in r:
            hierarchy = tuple(r[f] for f in HIERARCHY)
            classes.append((*key, *hierarchy))
            for muscle, weight in r["volume"].items():
                volumes.append((*key, r["volume_profile"], muscle, weight))
            profiles.setdefault(r["volume_profile"], (*key, *hierarchy, json.dumps(r["volume"])))
        instructions.append({"source_index": i, **{f: r[f] for f in
                             ("id", "instructions", "instruction_steps")}})

    require(len(masters) == n and len(classes) == counts["volume"] and
            len(profiles) == counts["profiles"] and len(instructions) == n and
            len(volumes) == sum(len(r.get("volume", {})) for r in records) and
            len(muscles) == counts["primary_muscle"] + sum(
                len(r.get("secondary_muscle", [])) for r in records), "Projection count mismatch")
    table("exercise_master", (*locator, *scalar), masters, "Copy named scalars from each exercise")
    table("exercise_muscle_mapping", (*locator, "role", "position", "muscle"), muscles,
          "role names the source field; position is zero for primary or the secondary array index")
    table("exercise_volume_mapping", (*locator, "volume_profile", "muscle", "weight"), volumes,
          "One row per volume object entry: muscle = key, weight = unchanged value")
    table("exercise_classification", (*locator, *HIERARCHY), classes,
          "Copy hierarchy fields for each exercise declaring volume")
    table("volume_profile_registry", (*locator, *HIERARCHY, "volume_json"), list(profiles.values()),
          "First source occurrence per profile; copy its verified hierarchy and volume object")
    table("muscle_taxonomy", ("source_index", "muscle"), list(enumerate(taxonomy)),
          "Index and value in #/$defs/muscleGroup/enum", SCHEMA)
    inst = "exercise_instructions.json"
    write_json(stage / inst, instructions)
    require(load_json(stage / inst) == instructions, "Staged nested instructions differ")
    log(DATA, inst, "project and reconcile", "source_index,id,instructions,instruction_steps",
        n, n, "Preserve both nested objects and ordered steps")
    manifest["outputs"][inst] = {"rows": n, "source_index": "array index",
        "source_fields": ["id", "instructions", "instruction_steps"], "types_from": copies[SCHEMA]}
    manifest["outputs"][copies[DATA]] = {"rows": n, "source": DATA, "schema": copies[SCHEMA],
                                         "mapping": "identity, including optional field absence"}
    write_json(stage / "schema_manifest.json", manifest)
    write_csv(stage / "transformation_log.csv", ("run_id", "source", "output", "operation",
              "fields", "rows_in", "rows_out", "parameters", "script_version", "specification"), logs)

    after = inventory(raw)
    require(before == after, "Raw file inventory or SHA-256 changed during preprocessing")
    def disposition(src):
        if src in required:
            return "source data" if src == DATA else "schema or documentation"
        if any(p.startswith("._") or p == ".DS_Store" for p in Path(src).parts):
            return "excluded metadata"
        return "excluded: outside specified inputs"

    write_csv(stage / "input_inventory.csv", ("dataset", "relative_path", "extension", "bytes",
              "sha256_before", "sha256_after", "disposition"),
              [(DATASET, src, Path(src).suffix, (raw / src).stat().st_size, digest, after[src],
                disposition(src)) for src, digest in before.items()])
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        issues = [r for r in csv.DictReader(stream) if r["dataset"] == "Exercise Muscle Volume"]
    require({"M3-011", "M3-012"} <= {r["issue_id"] for r in issues}, "Missing register entries")
    write_csv(stage / "validation_issues.csv",
              ("issue_id", "status", "source", "topic", "run_evidence", "safe_handling"),
              [(r["issue_id"], r["status"], r["evidence_reference"], r["topic"],
                "Full local validation passed; pending review" if r["issue_id"] == "M3-011"
                else r["evidence_or_gap"], r["safe_handling"]) for r in issues])
    properties = schema["$defs"]["exercise"]["properties"]
    validation = {"run_id": run_id, "source": DATA, "schema": SCHEMA, "status": "PASS",
                  "counts": counts, "records_schema_validated": n, "invalid_records": 0,
                  "duplicate_ids": 0, "format_checks": ["date-time"],
                  "categories": dict(Counter(r["category"] for r in records)),
                  "missing_by_field": {f: sum(f not in r for r in records) for f in properties},
                  "staged_outputs_reconciled": list(manifest["outputs"]), "raw_integrity": "PASS"}
    write_json(stage / "exercise_validation_report.json", validation)
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                         stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    write_json(stage / "preprocessing_report.json", {
        "dataset": DATASET, "role": "Reference-only", "run_id": run_id, "utc": stamp,
        "status": "WARN", "validation": validation, "open_issues": issues,
        "usage": "Source exercise taxonomy and fractional mapping weights only. No participant "
                 "measurements, growth estimates, effective-set calculations or prescriptions.",
        "source_url": "https://github.com/smyrdev/exercises-dataset", "upstream_commit": None,
        "licence": "MIT. Include the copyright and permission notices in copies or substantial "
                   "portions. Both original copyright notices are preserved in LICENSE.",
        "raw_dir": str(raw), "inventory": "input_inventory.csv", "script_version": VERSION,
        "script_sha256": sha256(Path(__file__)), "shared_sha256": sha256(
            Path(__file__).with_name("model3_common.py")), "git": commit, "specification": SPEC,
        "python": platform.python_version(), "dependencies": {p: version(p) for p in
            ("jsonschema", "rfc3339-validator", "referencing")}, "artifacts": {
                p.name: sha256(p) for p in sorted(stage.iterdir())}})
    print(f"[PASS] {n} exercises, {counts['volume']} volume maps, {counts['profiles']} profiles, "
          f"{len(taxonomy)} muscles. Raw hashes and staged projections reconciled.")
    print("[WARN] Upstream commit unpinned (M3-012). Local validation awaits review (M3-011).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser, DATASET)
    try:
        staged_run(parser.parse_args(), DATASET, transform)
    except (ValueError, OSError, csv.Error, KeyError, SchemaError) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
