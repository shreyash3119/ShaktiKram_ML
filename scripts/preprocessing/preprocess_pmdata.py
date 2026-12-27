"""PMData, Model 2 Phase C. Python 3.11+ and openpyxl.

Keep source-specific tables. Each Fitbit JSON row carries an original array
item as JSON text so nested fields and numeric literals survive exactly.
No date alignment, schema-dependent numerical normalization or image decoding.
"""

import argparse
import csv
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import uuid
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import openpyxl


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets/recovery_performance"
EVIDENCE = BASE / "_inspection/PMData"
REGISTER = ROOT / "docs/preprocessing_specifications/Model_2_Recovery_Performance/model2_open_issues_unified_v1.0.csv"
VERSION = "0.1.0"
SPEC = "PMData v1.0 / Model 2 handoff v1.3"
IDS = {f"p{i:02}" for i in range(1, 17)}
CSV_TABLES = {
    "pmsys/srpe.csv": ("session_rpe", "end_date_time"),
    "pmsys/wellness.csv": ("daily_wellness", "effective_time_frame"),
    "pmsys/injury.csv": ("injury_records", "effective_time_frame"),
    "googledocs/reporting.csv": ("food_reporting", "timestamp"),
    "fitbit/sleep_score.csv": ("fitbit_sleep_score", "sleep_log_entry_id"),
}
LOG = "dataset run_id source_file output_file transformation_id operation fields_affected rows_in rows_out parameters timestamp status".split()
ISSUE = "dataset participant_id source_file source_record_locator field issue_code severity observed_value expected_condition disposition".split()
INV = "relative_path bytes extension participant_id modality sha256_before sha256_after parse_status reason".split()
PROV = ["participant_id", "source_dataset", "source_modality", "source_file"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def dictionary_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def table(path, mode):
    opener = gzip.open if path.suffix == ".gz" else open
    options = {"compresslevel": 1} if opener is gzip.open and mode == "w" else {}
    return opener(path, mode + "t", encoding="utf-8", newline="", **options)


def write_csv(path, fields, rows):
    with table(path, "w") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def unique_fields(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON object keys")
    return obj


def bad_constant(token):
    raise ValueError(f"Invalid JSON number {token}")


def array_items(path):
    """Consume a strict JSON array with a bounded buffer and one-item lookahead."""
    decoder = json.JSONDecoder(object_pairs_hook=unique_fields, parse_float=Decimal, parse_constant=bad_constant)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        buf, pos = "", 0

        def token():
            nonlocal buf, pos
            while True:
                while pos < len(buf) and buf[pos] in " \t\r\n":
                    pos += 1
                if pos < len(buf):
                    return buf[pos]
                buf, pos = stream.read(65536), 0
                if not buf:
                    return ""

        require(token() == "[", "expected a top-level JSON array")
        pos += 1
        if token() != "]":
            while True:
                require(token() == "{", "expected an object at array index")
                while True:
                    try:
                        obj, end = decoder.raw_decode(buf, pos)
                        break
                    except json.JSONDecodeError as exc:
                        require(len(buf) - pos < 16 * 1024 * 1024,
                                "invalid JSON or individual event exceeds 16 MiB character limit")
                        more = stream.read(65536)
                        if not more:
                            raise ValueError(f"invalid or truncated JSON object: {exc}") from exc
                        buf, pos = buf[pos:] + more, 0
                yield obj, buf[pos:end]
                pos = end
                sep = token()
                if sep == "]":
                    break
                require(sep == ",", "expected comma between JSON events")
                pos += 1
        pos += 1
        require(token() == "", "unexpected content after JSON array")


def canonical(value):
    """Typed, order-independent object representation for per-source duplicate checks."""
    if isinstance(value, dict):
        return tuple((k, canonical(v)) for k, v in sorted(value.items()))
    if isinstance(value, list):
        return [canonical(v) for v in value]
    return value


def nested_types(value, field, observed):
    """Describe nested Fitbit structures without expanding arrays into output rows."""
    if isinstance(value, dict):
        for key, child in value.items():
            child_field = f"{field}.{key}"
            observed[child_field].add(type(child).__name__)
            if isinstance(child, (dict, list)):
                nested_types(child, child_field, observed)
    elif isinstance(value, list):
        for child in value:
            observed[field + "[]"].add(type(child).__name__)
            if isinstance(child, (dict, list)):
                nested_types(child, field + "[]", observed)


def overview(path, inspection):
    book = openpyxl.load_workbook(path, read_only=True, data_only=False)
    try:
        sheets = inspection["sheets"]
        require(book.sheetnames == [s["sheet_name"] for s in sheets] and len(sheets) == 1, "overview sheet mismatch")
        rows = iter(book.active.values)
        groups, labels = list(next(rows)), list(next(rows))
        require([groups, labels] == sheets[0]["preview"][:2], "overview header mismatch")
        width = len([x for x in labels if x is not None])
        columns, group = [], ""
        for name, section in zip(labels[:width], groups[:width]):
            if section:
                group = section
            columns.append(f"{group} / {name}" if group else name)
        require(columns[0] == "Participant ID", "overview participant key missing")
        records = []
        for locator, row in enumerate(rows, 3):
            if all(v is None for v in row):
                continue
            require(row[0] in IDS and not any(v is not None for v in row[width:]), f"unmapped overview row {locator}")
            records.append((row[0], locator, list(row[:width])))
        return columns, records
    finally:
        book.close()


def transform(raw, stage, scratch):
    run_id = str(uuid.uuid4())
    stamp = datetime.now(timezone.utc).isoformat()
    inventory = {r["relative_path"]: r for r in dictionary_rows(EVIDENCE / "file_inventory.csv")}
    report = json.loads((EVIDENCE / "inspection_report.json").read_bytes())
    inspections = {f["relative_path"]: f["inspection"] for f in report["files"]}
    register = [r for r in dictionary_rows(REGISTER) if r["dataset"] == "PMData"]
    actual = {p.relative_to(raw).as_posix() for p in raw.rglob("*") if p.is_file()}
    require(actual == inventory.keys() == inspections.keys(),
            f"Phase B inventory mismatch: missing={inventory.keys()-actual}, extra={actual-inventory.keys()}")
    before = {s: sha(raw / s) for s in inventory}
    # Derive schema anchors from the saved bounded previews across participants,
    # including smaller inspected peers of the metadata-only heart-rate files.
    value_types = defaultdict(set)
    for src, info in inspections.items():
        if src.endswith(".json"):
            for item in info.get("preview") or []:
                if isinstance(item, dict) and "value" in item:
                    value_types[Path(src).stem].add(type(item["value"]).__name__)
    issues, logs, input_rows = [], [], []
    schemas, writers, profiles = {}, {}, {}
    coverage = defaultdict(set)
    expected = defaultdict(dict)
    excluded = []

    def warn(src, field, code, value, condition, disposition, player=""):
        issues.append(["PMData", player, src, "", field, code, "WARN", str(value)[:160], condition, disposition])

    def log(src, target, operation, n, out, params):
        logs.append(["PMData", run_id, src, target, f"T{len(logs)+1}", operation, "source fields",
                     n, out, params, stamp, "PASS"])

    with ExitStack() as stack:
        db = sqlite3.connect(scratch / "duplicates.sqlite")
        stack.callback(db.close)
        db.execute("PRAGMA temp_store=FILE")
        db.execute("CREATE TABLE records (exact BLOB, candidate TEXT)")
        # Structured sources first, then inventory-only images and Fitbit arrays.
        for src in sorted(inventory, key=lambda s: (s.endswith(".json"), s)):
            path = raw / src
            info = inspections[src]
            player = src.split("/")[0] if "/" in src else ""
            is_image = "food-images" in path.relative_to(raw).parts
            is_json = path.suffix == ".json"
            if player:
                require(player in IDS, f"{src}: unexpected participant folder")
            if is_image:
                require(path.suffix.lower() in (".jpg", ".jpeg", ".png"), f"{src}: unknown food image extension")
                excluded.append(src)
                log(src, "", "Exclude food image", 1, 0, "Inventory and integrity only")
                continue
            if path.stat().st_size != int(inventory[src]["size_bytes"]):
                warn(src, "bytes", "inventory_drift", path.stat().st_size, inventory[src]["size_bytes"], "Profile current file")
            n = 0
            missing, key_presence, timestamp_shapes = Counter(), Counter(), Counter()
            types, ranges, numeric_failures = defaultdict(set), {}, Counter()
            batch = []
            profile_ids = set()
            with ExitStack() as source:
                if is_json:
                    require(path.parent.name == "fitbit", f"{src}: unrecognized JSON source")
                    modality = path.stem
                    complex_event = modality in ("exercise", "sleep")
                    require(complex_event or value_types.get(modality), f"{src}: missing inspected modality schema")
                    key = "logId" if complex_event else "dateTime"
                    clock = "startTime" if complex_event else "dateTime"
                    fields = ["source_timestamp", "source_record_json"]
                    name = f"pmdata_fitbit_{modality}.csv.gz"
                    locator_col = "source_array_index"
                    iterator = enumerate(array_items(path))
                elif path.suffix == ".csv":
                    modality, key = CSV_TABLES[src.split("/", 1)[1]]
                    name = f"pmdata_{modality}.csv"
                    require(info["delimiter_repr"] == "','", f"{src}: unsupported delimiter")
                    reader = csv.reader(source.enter_context(path.open(encoding=info["encoding"], newline="")), strict=True)
                    fields = next(reader, [])
                    require(fields == info["columns"] and key in fields, f"{src}: source schema mismatch")
                    key_index = fields.index(key)
                    iterator = enumerate(reader, 2)
                    locator_col = "source_row"
                else:
                    require(src == "participant-overview.xlsx", f"{src}: unsupported source")
                    modality, key = "participant_profile", "Participant ID"
                    name = "pmdata_participant_profile.csv"
                    fields, rows = overview(path, info)
                    key_index = fields.index(key)
                    iterator = ((idx, row) for _, idx, row in rows)
                    locator_col = "source_row"
                header = PROV + [locator_col] + fields
                if name not in schemas:
                    schemas[name] = header
                    writers[name] = csv.writer(stack.enter_context(table(stage / name, "w")))
                    writers[name].writerow(header)
                require(schemas[name] == header and len(set(header)) == len(header), f"{src}: incompatible modality header")
                if player:
                    coverage[modality].add(player)
                for locator, record in iterator:
                    n += 1
                    if is_json:
                        obj, literal = record
                        require(key in obj and clock in obj and (complex_event or "value" in obj),
                                f"{src}[{locator}]: missing required event keys")
                        require(isinstance(obj[clock], str), f"{src}[{locator}]: unsupported timestamp structure")
                        if not complex_event and obj["value"] is not None:
                            require(type(obj["value"]).__name__ in value_types[modality],
                                    f"{src}[{locator}]: unverified value schema")
                        values = [obj[clock], literal]
                        candidate = obj[key]
                        identity = canonical(obj)
                        items = obj.items()
                        timestamp_shapes[re.sub(r"\d+", "D", obj[clock])] += 1
                    else:
                        require(len(record) == len(fields), f"{src} row {locator}: width differs from header")
                        values, candidate = record, record[key_index]
                        identity = record
                        items = zip(fields, record)
                        if modality == "participant_profile":
                            player = candidate
                            profile_ids.add(player)
                            coverage[modality].add(player)
                    for field, value in items:
                        key_presence[field] += 1
                        types[field].add(type(value).__name__)
                        if is_json and isinstance(value, (dict, list)):
                            nested_types(value, field, types)
                        if value is None or value == "":
                            missing[field] += 1
                            continue
                        # Only profile scalar magnitudes. Nested Fitbit values remain intact.
                        expected_numeric = field in ("perceived_exertion", "duration_min", "sleep_duration_h") or (
                            field == "value" and is_json and value_types[modality] == {"str"})
                        if expected_numeric or isinstance(value, (int, float, Decimal)) or (
                                isinstance(value, str) and value[:1] in "+-.0123456789" and
                                (not is_json or field == "value") and len(value) < 50):
                            try:
                                magnitude = Decimal(str(value))
                            except InvalidOperation:
                                if expected_numeric:
                                    numeric_failures[field] += 1
                                continue
                            if magnitude.is_finite():
                                lo, hi = ranges.get(field, (magnitude, magnitude))
                                ranges[field] = min(lo, magnitude), max(hi, magnitude)
                    writers[name].writerow([player, "PMData", modality, src, locator, *values])
                    batch.append((hashlib.sha256(repr(identity).encode("utf-8")).digest(),
                                  str(candidate) if candidate not in ("", None) else None))
                    if len(batch) == 4096:
                        db.executemany("INSERT INTO records VALUES (?,?)", batch)
                        batch.clear()
            db.executemany("INSERT INTO records VALUES (?,?)", batch)
            duplicate_count, repeated_key = db.execute(
                "SELECT count(*)-count(DISTINCT exact),count(candidate)-count(DISTINCT candidate) FROM records"
            ).fetchone()
            db.execute("DELETE FROM records")
            db.commit()
            for code, count in (("exact_duplicate", duplicate_count), ("repeated_candidate_key", repeated_key)):
                if count:
                    warn(src, key, code, count, "Review repeated source records", "All rows retained")
            for field, count in numeric_failures.items():
                warn(src, field, "numeric_profile", count, "Numeric magnitude for range summary", "Source value retained")
            baseline = info.get("top_level_length") if is_json else info.get("rows_scanned")
            if baseline is not None and baseline != n:
                warn(src, "rows", "inspection_count_difference", n, baseline, "Current source fully traversed")
            if modality == "participant_profile" and profile_ids != IDS:
                warn(src, key, "profile_coverage", sorted(IDS-profile_ids), "Cover participant folders", "Preserve observed IDs")
            expected[name][src] = n
            profiles[src] = {"rows": n, "candidate_key": key, "exact_duplicates": duplicate_count,
                             "repeated_candidate_keys": repeated_key, "observed_types": {k: sorted(v) for k,v in types.items()},
                             "missing_or_null": {k: missing[k] + n - v for k,v in key_presence.items()},
                             "numeric_ranges": {k: [str(lo),str(hi)] for k,(lo,hi) in ranges.items()},
                             "timestamp_shapes": timestamp_shapes,
                             "structure": "array of objects" if is_json else "source table"}
            log(src, name, "Stream source JSON items" if is_json else "Preserve structured rows", n, n,
                "One row per original record; source timestamps and units unchanged")

    outputs, manifest = {}, {}
    csv.field_size_limit(32 * 1024 * 1024)
    for name, header in schemas.items():
        counts = Counter()
        last = {}
        with table(stage / name, "r") as stream:
            reader = csv.reader(stream, strict=True)
            require(next(reader) == header, f"{name}: staged schema mismatch")
            for row in reader:
                require(len(row) == len(header), f"{name}: staged width mismatch")
                player, dataset, modality, src, locator = row[:5]
                require(dataset == "PMData" and player in IDS and src in expected[name] and
                        (src == "participant-overview.xlsx" or src.split("/",1)[0] == player),
                        f"{name}: invalid staged provenance")
                pos = int(locator)
                if src == "participant-overview.xlsx":
                    require(pos > last.get(src, 2), f"{name}: overview source row mismatch")
                    last[src] = pos
                else:
                    offset = 0 if src.endswith(".json") else 2
                    require(pos == counts[src] + offset, f"{name}: source locator mismatch")
                counts[src] += 1
        require(counts == Counter(expected[name]), f"{name}: staged counts do not reconcile")
        outputs[name] = {"rows": sum(counts.values()), "sha256": sha(stage / name)}
        manifest[name] = {"columns": header, "source_files": list(expected[name]), "grain": "one source record",
                          "key": ["source_file", header[4]], "types": {k: "integer" if k == header[4] else
                          "original JSON object text" if k == "source_record_json" else "text" for k in header},
                          "nullable_fields": header[5:], "units": "Source labels only; other units unverified",
                          "timestamp_semantics": "Original representation; timezone and alignment unverified"}
    for modality, covered in coverage.items():
        for player in sorted(IDS-covered):
            warn("", modality, "coverage_gap", player, "Compare participant file coverage", "No imputation", player)
    for r in register:
        if r["status"] == "open":
            warn("", r["topic"], r["issue_id"], "open register entry", r["resolution_gate"], r["safe_handling"])
    for src, entry in inventory.items():
        path = raw / src
        after = sha(path)
        require(before[src] == after, f"{src}: raw SHA-256 changed")
        image = "food-images" in Path(src).parts
        input_rows.append([src, path.stat().st_size, path.suffix, src.split("/")[0] if "/" in src else "",
                           path.stem if not image else "food image", before[src], after,
                           "excluded" if image else "PASS", "Image excluded by specification" if image else "Phase B input"])
    write_csv(stage / "input_inventory.csv", INV, input_rows)
    write_csv(stage / "validation_issues.csv", ISSUE, issues)
    write_csv(stage / "transformation_log.csv", LOG, logs)
    shutil.copyfile(stage / "transformation_log.csv", stage / "pmdata_transformation_log.csv")
    dump(stage / "schema_manifest.json", manifest)
    try:
        git = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        git = "unavailable"
    checks = ["Input inventory and schemas checked", "Staged row counts and record locators reconciled",
              "Before/after raw SHA-256 matched", f"{len(excluded)} food images excluded"]
    status = "WARN" if issues else "PASS"
    result = {"dataset": "PMData", "role": "Primary", "dataset_version": "unversioned; see raw hashes",
              "run_id": run_id, "utc": stamp, "complete": True, "failed_files": [], "status": status,
              "python": platform.python_version(), "openpyxl": openpyxl.__version__, "git": git,
              "script_version": VERSION, "script_sha256": sha(Path(__file__)), "specification": SPEC,
              "source": "PMData: A Sports Logging Dataset (https://datasets.simula.no/pmdata/)",
              "license": "CC BY-NC 4.0 (non-commercial), per project dataset decision table; verify attribution before redistribution or deployment.",
              "raw_dir": str(raw), "inputs": "input_inventory.csv", "outputs": outputs, "schema": manifest,
              "files": profiles, "coverage": {k: sorted(v) for k,v in coverage.items()}, "excluded_food_images": excluded,
              "open_issue_register": register, "validation": {"PASS": checks, "WARN": dict(Counter(i[5] for i in issues))}}
    dump(stage / "preprocessing_report.json", result)
    summary = "\n".join([f"PMData {VERSION} | {stamp} | {run_id} | {status}", *("[PASS] " + c for c in checks),
                         *(f"[WARN] {k}: {v}" for k,v in result["validation"]["WARN"].items()),
                         *(f"{k}: {v['rows']} rows" for k,v in outputs.items()),
                         result["source"], result["license"]])
    (stage / "pmdata_preprocessing_report.txt").write_text(summary + "\n", encoding="utf-8")
    return summary


def run(args):
    raw, out = args.raw_dir.resolve(), args.output_dir.resolve()
    require(raw.is_dir(), f"Missing raw directory: {raw}")
    for protected in (raw, (BASE / "raw").resolve()):
        require(not (out.is_relative_to(protected) or protected.is_relative_to(out)), "Output overlaps raw storage")
    if not args.dry_run:
        out.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        if not args.dry_run:
            lock = out.with_name(f".{out.name}.lock")
            with lock.open("x") as stream:
                stream.write(str(os.getpid()))
            stack.callback(lock.unlink)
            require(not out.exists() or (out.is_dir() and (args.overwrite or not any(out.iterdir()))),
                    f"Output exists: {out}; use --overwrite")
        scratch = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=".pmdata-", dir=None if args.dry_run else out.parent)))
        stage = scratch / "stage"
        stage.mkdir()
        summary = transform(raw, stage, scratch)
        if not args.dry_run:
            backup = out.with_name(f".{out.name}.{uuid.uuid4().hex}.previous")
            existed = out.exists()
            if existed:
                allowed = {p.name for p in stage.iterdir()}
                require(all(p.name in allowed and p.is_file() and not p.is_symlink() for p in out.iterdir()),
                        "Output contains unrelated entries")
                out.rename(backup)
            try:
                stage.rename(out)
            except BaseException:
                if existed:
                    backup.rename(out)
                raise
            if existed:
                shutil.rmtree(backup)
        print(summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=BASE / "raw/PMData")
    parser.add_argument("--output-dir", type=Path, default=BASE / "processed/PMData")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    try:
        run(parser.parse_args())
    except (ValueError, OSError, csv.Error, KeyError, sqlite3.Error) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
