"""REST v1.0, Model 2 handoff v1.3. Preserve the three distinct source grains.

Python 3.11+. CSV source_row is the logical record number (header = 1).
The actigraphy filename supplies participant_id. Weekday and clock time stay
as recorded. The 30-second preview interval is a diagnostic comparison only.
"""

import argparse
import ast
import csv
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets/recovery_performance"
EVIDENCE = BASE / "_inspection/REST"
REGISTER = ROOT / "docs/preprocessing_specifications/Model_2_Recovery_Performance/model2_open_issues_unified_v1.0.csv"
VERSION = "0.1.0"
ACT = "rest_actigraphy.csv.gz"
DAILY = "rest_daily_responses.csv"
QUESTION = "rest_initial_questionnaire.csv"
PROVENANCE = ["source_dataset", "source_file", "source_row"]
WEEK = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
LOG = "dataset run_id source_file output_file transformation_id operation fields_affected rows_in rows_out parameters timestamp status".split()
ISSUE = "dataset participant_id source_file source_record_locator field issue_code severity observed_value expected_condition disposition".split()
INV = "relative_path bytes extension participant_id modality sha256_before sha256_after parse_status inclusion_reason".split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def table_file(path, mode):
    opener = gzip.open if path.suffix == ".gz" else open
    return opener(path, mode + "t", encoding="utf-8", newline="")


@lru_cache(maxsize=86400)
def clock_seconds(value):
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d", value):
        return None
    h, m, s = map(int, value.split(":"))
    return h * 3600 + m * 60 + s


def time_step(previous, weekday, clock, counts):
    seconds = clock_seconds(clock)
    if weekday not in WEEK or seconds is None:
        counts["invalid_weekday_or_time"] += 1
        return None
    current = WEEK.index(weekday), seconds
    if previous is None:
        return current
    day, prior = previous
    if current[0] == day:
        delta = seconds - prior
    elif current[0] == (day + 1) % 7:
        counts["next_weekday_transitions"] += 1
        delta = 86400 + seconds - prior
    else:
        counts["nonconsecutive_weekday_changes"] += 1
        return current
    if delta == 0:
        counts["consecutive_repeated_timestamp"] += 1
    elif delta < 0:
        counts["backwards_clock_same_weekday"] += 1
    elif delta > 30:
        counts["interval_over_30s"] += 1
    elif delta < 30:
        counts["interval_under_30s"] += 1
    else:
        counts["interval_30s"] += 1
    return current


def schema_for(name, header):
    if name == ACT:
        fields = ["participant_id", "source_row_index", *header[1:]]
    elif name == DAILY:
        fields = header + ["handgrip_kg_parsed"]
    else:
        fields = header.copy()
    require(len(set(fields + PROVENANCE)) == len(fields + PROVENANCE), f"{name}: ambiguous output columns")
    return fields + PROVENANCE


def transform(raw, stage):
    run_id = str(uuid.uuid4())
    stamp = datetime.now(timezone.utc).isoformat()
    inspections = json.loads((EVIDENCE / "inspection_report.json").read_bytes())["files"]
    inspected = {f["relative_path"]: f["inspection"] for f in inspections}
    with (EVIDENCE / "file_inventory.csv").open(encoding="utf-8-sig", newline="") as stream:
        inventory = {v["relative_path"]: int(v["size_bytes"]) for v in csv.DictReader(stream)}
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        gates = [v for v in csv.DictReader(stream) if v["dataset"] == "REST"]
    actual = {p.relative_to(raw).as_posix() for p in raw.rglob("*") if p.is_file()}
    require(actual == inventory.keys() == inspected.keys(),
            f"Input inventory mismatch: extra={actual-inventory.keys()}, missing={inventory.keys()-actual}")
    before = {src: sha(raw / src) for src in inventory}
    issues, logs, manifest, profiles, input_rows = [], [], {}, {}, []
    ids = defaultdict(Counter)
    empty_by_id = defaultdict(lambda: defaultdict(Counter))
    schemas, writers, expected = {}, {}, defaultdict(dict)

    def warn(src, field, code, observed, condition, action, player="", locator=""):
        issues.append(["REST", player, src, locator, field, code, "WARN", str(observed)[:160], condition, action])

    with ExitStack() as stack:
        for src, size in inventory.items():
            path = raw / src
            inspection = inspected[src]
            player = ""
            if src.startswith("actigraphy/"):
                player = path.stem
                uuid.UUID(player)
                name = ACT
            else:
                name = {"daily_responses.csv": DAILY, "initial_questionnaire.csv": QUESTION}[src]
            with path.open(encoding=inspection["encoding"], newline="") as stream:
                reader = csv.reader(stream, delimiter=ast.literal_eval(inspection["delimiter_repr"]), strict=True)
                header = next(reader, [])
                canonical = header.copy()
                if name == ACT and canonical and canonical[0] == "":
                    canonical[0] = "Unnamed: 0"
                require(canonical == inspection["columns"], f"{src}: header differs from inspected schema")
                fields = schema_for(name, canonical)
                if name not in writers:
                    schemas[name] = fields
                    writers[name] = csv.writer(stack.enter_context(table_file(stage / name, "w")))
                    writers[name].writerow(fields)
                require(fields == schemas[name], f"{src}: incompatible output schema")
                exact, indices, clocks = set(), set(), set()
                counts, timing, missing, labels = Counter(), Counter(), Counter(), defaultdict(Counter)
                previous_time = previous_index = None
                n = 0
                if name == ACT:
                    label_cols = [(k, canonical.index(k)) for k in ("CK", "Oakley", "Sadeh", "fourier_HMM", "LSTM")]
                    weekday_col, clock_col = canonical.index("weekday"), canonical.index("time")
                else:
                    id_col = canonical.index("id")
                    if name == DAILY:
                        grip_col = canonical.index("handgrip_kg")
                for locator, row in enumerate(reader, 2):
                    require(len(row) == len(header), f"{src}, source_row {locator}: field count mismatch")
                    n += 1
                    participant = player if name == ACT else row[id_col]
                    ids[name][participant] += 1
                    exact.add(tuple(row))
                    for col, value in zip(canonical, row):
                        if value == "":
                            missing[col] += 1
                            empty_by_id[name][participant][col] += 1
                    if name == ACT:
                        idx = row[0]
                        indices.add(idx)
                        if re.fullmatch(r"[+-]?\d+", idx):
                            current = int(idx)
                            if previous_index is not None and current != previous_index + 1:
                                counts["nonsequential_index_steps"] += 1
                            previous_index = current
                        else:
                            counts["nonnumeric_index"] += 1
                            previous_index = None
                        weekday, clock = row[weekday_col], row[clock_col]
                        clocks.add((weekday, clock))
                        previous_time = time_step(previous_time, weekday, clock, timing)
                        for key, col in label_cols:
                            labels[key][row[col]] += 1
                        values = [player, *row]
                    elif name == DAILY:
                        grip = row[grip_col]
                        parsed = ""
                        if re.fullmatch(r"[+-]?\d+(?:[,.]\d+)?", grip.strip()):
                            parsed = grip.strip().replace(",", ".")
                            counts["handgrip_parsed"] += 1
                        elif grip.strip():
                            warn(src, "handgrip_kg", "handgrip_parse", grip, "Unambiguous decimal",
                                 "Retained raw value; parsed value blank", participant, locator)
                        values = [*row, parsed]
                    else:
                        values = row
                    writers[name].writerow([*values, "REST", src, locator])
            counts["exact_duplicate_rows"] = n - len(exact)
            if name == ACT:
                counts["repeated_index_values"] = n - len(indices)
                counts["repeated_weekday_clock_pairs"] = n - len(clocks)
            for code in ("exact_duplicate_rows", "nonsequential_index_steps", "nonnumeric_index", "repeated_index_values"):
                if counts[code]:
                    warn(src, "source record/index", code, counts[code], "Review at source grain", "Rows retained", player)
            for code, amount in timing.items():
                if code not in ("interval_30s", "next_weekday_transitions"):
                    warn(src, "weekday/time", code, amount, "Compare with observed 30-second cadence",
                         "Raw clock retained; no dates inferred", player)
            if size != path.stat().st_size or n != inspection["rows_scanned"]:
                warn(src, "inventory", "inspection_drift", (path.stat().st_size, n),
                     f"Inspection bytes/rows {(size, inspection['rows_scanned'])}", "Current input fully traversed")
            profiles[src] = {"rows": n, "missing_by_column": missing, "checks": counts,
                             "weekday_clock_diagnostics": timing, "algorithm_label_counts": dict(labels)}
            expected[name][src] = n
            logs.append(["REST", run_id, src, name, f"T{len(logs)+1}", "Preserve each source record",
                         "all", n, n, "actigraphy index renamed; filename UUID retained" if name == ACT
                         else "original headers and response text retained", stamp, "PASS"])
            if name == DAILY:
                logs.append(["REST", run_id, src, name, "handgrip_decimal", "Parse decimal into companion column",
                             "handgrip_kg,handgrip_kg_parsed", n, n,
                             f"Parsed {counts['handgrip_parsed']}; raw preserved; parse failures flagged", stamp, "PASS"])

    outputs = {}
    for name, fields in schemas.items():
        readback = Counter()
        with table_file(stage / name, "r") as stream:
            reader = csv.reader(stream, strict=True)
            require(next(reader) == fields, f"{name}: staged header mismatch")
            for row in reader:
                require(len(row) == len(fields) and row[-3] == "REST", f"{name}: invalid staged row")
                src = row[-2]
                readback[src] += 1
                require(src in expected[name] and row[-1] == str(readback[src] + 1), f"{name}: provenance mismatch")
        require(readback == Counter(expected[name]), f"{name}: row reconciliation failed")
        outputs[name] = {"rows": sum(readback.values()), "sha256": sha(stage / name)}
        manifest[name] = {"columns": fields, "source_files": list(expected[name]), "key": ["source_file", "source_row"],
                          "grain": {ACT: "one actigraphy observation", DAILY: "one daily response",
                                    QUESTION: "one initial questionnaire record"}[name],
                          "types": {k: "integer" if k == "source_row" else "decimal text" if k == "handgrip_kg_parsed"
                                    else "source text" for k in fields},
                          "nullable_fields": [k for k in fields if k not in PROVENANCE + ["participant_id"]],
                          "source_mapping": "Original columns in order. Actigraphy first column becomes source_row_index; participant_id from filename. handgrip_kg_parsed from handgrip_kg.",
                          "units": "Only explicit source labels apply; other units unverified",
                          "time": "Original weekday and clock text; no calendar date, timezone or temporal join inferred"}
    cohort = set().union(*ids.values()) - {""}
    coverage = {}
    for name, frequencies in ids.items():
        absent = sorted(cohort - frequencies.keys())
        coverage[name] = {"counts_by_participant_id": frequencies, "absent_ids": absent,
                          "blank_id_rows": frequencies[""], "repeated_ids": {k: n for k, n in frequencies.items() if n > 1}}
        for participant in absent:
            warn(name, "participant_id", "coverage_gap", participant, "Compare participant sets", "Keep tables separate", participant)
        if frequencies[""]:
            warn(name, "id", "blank_id", frequencies[""], "Source identifier present", "Retain unassigned rows")
        if name == QUESTION:
            for participant, amount in frequencies.items():
                if participant and amount > 1:
                    warn(name, "id", "repeated_questionnaire_id", amount, "Review baseline repetitions",
                         "All responses retained", participant)
    for src, digest in before.items():
        path = raw / src
        after = sha(path)
        require(after == digest, f"{src}: raw SHA-256 changed during run")
        participant = path.stem if src.startswith("actigraphy/") else ""
        input_rows.append([src, path.stat().st_size, path.suffix, participant, path.parent.name if participant
                           else path.stem, digest, after, "PASS", "Phase B input"])
    for gate in gates:
        if gate["status"] == "open":
            warn("", gate["topic"], gate["issue_id"], "open", gate["resolution_gate"], gate["safe_handling"])
    write_csv(stage / "input_inventory.csv", INV, input_rows)
    write_csv(stage / "validation_issues.csv", ISSUE, issues)
    write_csv(stage / "transformation_log.csv", LOG, logs)
    shutil.copyfile(stage / "transformation_log.csv", stage / "rest_transformation_log.csv")
    dump(stage / "schema_manifest.json", manifest)
    try:
        git = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        git = "unavailable"
    validation = {"PASS": ["Source schemas checked", "Staged counts and source record locators reconciled",
                           "Raw SHA-256 unchanged"], "WARN": dict(Counter(i[5] for i in issues))}
    status = "WARN" if issues else "PASS"
    report = {"dataset": "REST", "role": "Supplementary", "dataset_version": "unversioned; identified by input hashes",
              "run_id": run_id, "utc": stamp, "status": status, "complete": True, "failed_files": [],
              "python": platform.python_version(), "dependencies": "standard library", "git": git,
              "script_version": VERSION, "script_sha256": sha(Path(__file__)), "specification": "REST v1.0 / handoff v1.3",
              "raw_dir": str(raw), "inputs": "input_inventory.csv", "outputs": outputs, "schema": manifest,
              "files": profiles, "participant_coverage": coverage, "missing_by_participant_and_table": empty_by_id,
              "open_issue_register": gates, "validation": validation, "exclusions": [],
              "limitations": "Weekday/clock pairs can recur across weeks. Cadence, study dates and scoring remain unverified."}
    dump(stage / "preprocessing_report.json", report)
    summary = "\n".join([f"REST {VERSION} | {stamp} | {run_id} | {status}",
                         *(f"[PASS] {v}" for v in validation["PASS"]),
                         *(f"[WARN] {k}: {v}" for k, v in validation["WARN"].items()),
                         *(f"{name}: {v['rows']} rows" for name, v in outputs.items()),
                         "See preprocessing_report.json for source counts, temporal diagnostics and ID coverage."])
    (stage / "rest_preprocessing_report.txt").write_text(summary + "\n", encoding="utf-8")
    return summary


@contextmanager
def output_lock(output):
    lock = output.with_name("." + output.name + ".lock")
    with lock.open("x") as stream:
        stream.write(str(os.getpid()))
    try:
        yield
    finally:
        lock.unlink()


def run(args):
    raw, output = args.raw_dir.resolve(), args.output_dir.resolve()
    require(raw.is_dir(), f"Missing input directory: {raw}")
    for protected in (raw, (BASE / "raw").resolve()):
        require(not (output.is_relative_to(protected) or protected.is_relative_to(output)), "Output overlaps raw storage")
    if args.dry_run:
        with tempfile.TemporaryDirectory(prefix="rest-") as tmp:
            print(transform(raw, Path(tmp)))
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    with output_lock(output), tempfile.TemporaryDirectory(dir=output.parent, prefix=".rest-") as tmp:
        existed = output.exists()
        if existed:
            require(output.is_dir() and (args.overwrite or not any(output.iterdir())), f"Output exists: {output}; use --overwrite")
        stage = Path(tmp) / "stage"
        stage.mkdir()
        summary = transform(raw, stage)
        backup = output.with_name(f".{output.name}.{uuid.uuid4().hex}.previous")
        if existed:
            allowed = {p.name for p in stage.iterdir()}
            require(all(p.name in allowed and p.is_file() and not p.is_symlink() for p in output.iterdir()),
                    "Output contains unrelated entries")
            output.rename(backup)
        try:
            stage.rename(output)
        except BaseException:
            if existed:
                backup.rename(output)
            raise
        if existed:
            shutil.rmtree(backup)
        print(summary, f"\nOutput: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=BASE / "raw/REST")
    parser.add_argument("--output-dir", type=Path, default=BASE / "processed/REST")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    try:
        run(parser.parse_args())
    except (ValueError, OSError, csv.Error, KeyError) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
