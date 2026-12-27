"""WEEE Phase C, specification v1.2 and Model 2 handoff v1.3 (Python 3.11+).

Partition by original file, device and recording. Positional headerless
columns have no inferred physical meaning. Shared exports stay unassigned.
All input files remain in raw storage, including the Zephyr recording bundles.
"""

import argparse
import ast
import csv
import gzip
import hashlib
import json
import math
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets/recovery_performance"
EVIDENCE = BASE / "_inspection/WEEE"
REGISTER = ROOT / "docs/preprocessing_specifications/Model_2_Recovery_Performance/model2_open_issues_unified_v1.0.csv"
IDS = {f"P{i:02}" for i in range(1, 18)}
VERSION = "0.1.0"
SPEC = "WEEE v1.2 / Model 2 handoff v1.3"
PROV = ["source_dataset", "participant_id", "source_file", "source_session_id", "source_record"]
LOG = "dataset run_id source_file output_file transformation_id operation fields_affected rows_in rows_out parameters timestamp status".split()
ISSUE = "dataset participant_id source_file source_record_locator field issue_code severity observed_value expected_condition disposition".split()
E4 = {"acc": 3, "bvp": 1, "eda": 1, "hr": 1, "ibi": 2, "temp": 1, "tags": 1}
MUSE = {"acc": 4, "gyro": 4, "eeg": 6, "batt": 5, "blink": 2, "jaw_clench": 2,
        "touching_forehead": 2, "horseshoe": 5, **dict.fromkeys(
            ("alpha_absolute", "beta_absolute", "delta_absolute", "gamma_absolute", "theta_absolute"), 5)}
SESSION = re.compile(r"^(\d{4}_\d{2}_\d{2}-\d{2}_\d{2}_\d{2})_(.+)$")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def slug(name):
    return re.sub("[^a-z0-9]+", "_", name.lower()).strip("_")


def classify(src):
    p = Path(src)
    player = p.parts[0] if p.parts[0] in IDS else ""
    dev = p.parts[1] if player else p.parts[0] if len(p.parts) > 1 else "study"
    session = SESSION.match(p.stem) if dev == "ZEPHYR" else None
    family = session[2] if session else p.stem
    if dev == "EARBUDS":
        family = family.removeprefix(player).lstrip("-_")
    if dev == "Fitbit":
        family = re.sub(r"\s*-\s*(?:\d{4}-\d{2}-\d{2}|\d+)$", "", family)
    return player, dev, slug(family), session[1] if session else ""


class Progress:
    def __init__(self):
        self.start = self.last = time.monotonic()

    def show(self, message, force=False):
        now = time.monotonic()
        if force or now - self.last >= 12:
            print(f"[{now-self.start:,.0f}s] {message}", flush=True)
            self.last = now


class Number(str):
    """Keep original JSON number literals, including precision and exponent."""


def encode(obj):
    if isinstance(obj, Number):
        return str(obj)
    if isinstance(obj, list):
        return "[" + ",".join(map(encode, obj)) + "]"
    if isinstance(obj, dict):
        return "{" + ",".join(json.dumps(k) + ":" + encode(v) for k, v in obj.items()) + "}"
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON object keys")
    return obj


def json_partitions(path, dev):
    # Largest verified JSON is 13.3 MB. The multi-GB signal sources are CSV
    # and always streamed. Bound JSON decoding to a single inspected source.
    with path.open(encoding="utf-8-sig") as stream:
        obj = json.load(stream, parse_int=Number, parse_float=Number, object_pairs_hook=unique_object)
    if dev == "Fitbit":
        require(isinstance(obj, list), "Expected Fitbit array")
        yield "records", obj, {}, "$"
        return
    require(dev == "Apple watch" and isinstance(obj, dict) and set(obj) == {"data"}, "Unexpected Apple JSON root")
    data = obj["data"]
    require(isinstance(data, dict) and set(data) == {"metrics", "workouts"}, "Unexpected Apple export sections")
    yield "workouts", data["workouts"], {}, "$.data.workouts"
    require(isinstance(data["metrics"], list), "Invalid Apple metrics collection")
    for index, metric in enumerate(data["metrics"]):
        require(isinstance(metric, dict) and isinstance(metric.get("name"), str) and
                isinstance(metric.get("data"), list), f"Invalid Apple metric at {index}")
        metadata = {k: v for k, v in metric.items() if k != "data"}
        yield f"metric_{index}_{slug(metric['name'])[:60]}", metric["data"], metadata, f"$.data.metrics[{index}].data"


def pandas_headers(fields):
    # The saved inspector supplied positional names for blanks and suffixed
    # repeated labels. Preserve the actual CSV header separately in the manifest.
    names = [v or f"Unnamed: {i}" for i, v in enumerate(fields)]
    used, result = set(), []
    for field in names:
        candidate, n = field, 0
        while candidate in used:
            n += 1
            candidate = f"{field}.{n}"
            while candidate in names:
                n += 1
                candidate = f"{field}.{n}"
        result.append(candidate)
        used.add(candidate)
    return result


def csv_layout(reader, dev, family, evidence):
    width = E4.get(family) if dev == "E4" else MUSE.get(family) if dev == "MUSE" else None
    if width:
        require(family == "tags" or len(evidence.get("columns", [])) == width,
                "Positional layout disagrees with saved inspection")
        fields = [f"source_column_{i+1}" for i in range(width)]
        return fields, fields, 1, reader, True
    require(dev != "E4" and (dev != "MUSE" or family.startswith("musemonitor_")), "Unverified headerless schema")
    header = next(reader, None)
    require(header is not None, "Missing header")
    fields = pandas_headers(header)
    require(fields == evidence.get("columns"), "Raw header differs from inspected schema")
    return fields, header, 2, reader, False


class Profile:
    """Constant-memory ranges, missingness and adjacent clock diagnostics."""

    def __init__(self, fields, dev, family, headerless):
        self.fields = fields
        self.dev, self.family = dev, family
        self.missing, self.zero, self.text, self.sentinels = Counter(), Counter(), Counter(), Counter()
        self.low, self.high = {}, {}
        self.time_index = next((fields.index(k) for k in ("Time[s]", "timestamp", "Time", "TimeStamp", "Timestamp",
                               "date_time", "source_timestamp") if k in fields), None)
        if dev == "MUSE" and headerless:
            self.time_index = 0
        self.clock_counts, self.steps = Counter(), Counter()
        self.prior = self.first = self.last = self.min_time = self.max_time = self.base_step = None

    def observe(self, values):
        for i, value in enumerate(values):
            if value == "":
                self.missing[i] += 1
                continue
            if value in ("-3276.8", "65535", "-128"):
                self.sentinels[i] += 1
            if value[:1] not in "-+.0123456789":
                self.text[i] += 1
                continue
            try:
                n = float(value)
            except ValueError:
                self.text[i] += 1
                continue
            if math.isfinite(n):
                if n == 0:
                    self.zero[i] += 1
                if i not in self.low or n < self.low[i]:
                    self.low[i] = n
                if i not in self.high or n > self.high[i]:
                    self.high[i] = n
        if self.time_index is None:
            return
        value = values[self.time_index]
        if not value:
            self.clock_counts["blank"] += 1
            self.prior = None
            return
        # Numeric clocks and ISO text are observed within one source only.
        # Slash dates are day/month only when confirmed by the session stem.
        try:
            n = float(value)
            if not math.isfinite(n):
                raise ValueError
        except ValueError:
            try:
                iso = value.replace(" +", "+").replace(" -", "-")
                if self.dev == "ZEPHYR" and "/" in value:
                    date, clock = value.split(" ", 1)
                    day, month, year = date.split("/")
                    if self.session_date != f"{year}_{month}_{day}":
                        raise ValueError
                    iso = f"{year}-{month}-{day}T{clock}"
                dt = datetime.fromisoformat(iso)
                # Compare wall clocks only within this file, without applying the host timezone.
                n = (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp()
            except (ValueError, OverflowError, OSError):
                self.clock_counts["unverified_format"] += 1
                self.prior = None
                return
        self.first = value if self.first is None else self.first
        self.last = value
        self.min_time = n if self.min_time is None else min(n, self.min_time)
        self.max_time = n if self.max_time is None else max(n, self.max_time)
        if self.prior is not None:
            delta = round(n-self.prior, 6)
            if delta <= 0:
                self.clock_counts["adjacent_equal" if delta == 0 else "backwards"] += 1
            else:
                if self.base_step is None:
                    self.base_step = delta
                if delta > self.base_step:
                    self.clock_counts["longer_than_first_positive_interval"] += 1
                if delta in self.steps or len(self.steps) < 16:
                    self.steps[delta] += 1
        self.prior = n

    def result(self):
        return {"columns": {f: {"missing": self.missing[i], "non_numeric": self.text[i], "zero": self.zero[i],
                                "min": self.low.get(i), "max": self.high.get(i), "sentinel_candidates": self.sentinels[i],
                                "constant_numeric": i in self.low and self.low[i] == self.high[i]}
                            for i, f in enumerate(self.fields)},
                "clock": {"first": self.first, "last": self.last, "observed_min": self.min_time,
                          "observed_max": self.max_time, "diagnostics": self.clock_counts,
                          "first_16_distinct_positive_intervals": self.steps}}


def output_partition(stage, name, fields, records, player, src, session, progress):
    """Write then reconcile the staged serialization, including every source locator."""
    path = stage / name
    path.parent.mkdir(parents=True, exist_ok=True)
    schema = PROV + fields
    require(len(schema) == len(set(schema)), f"{src}: ambiguous output schema")
    digest = hashlib.sha256()
    count = 0
    prefix = ["WEEE", player, src, session]
    with gzip.open(path, "wt", encoding="utf-8", newline="", compresslevel=1) as stream:
        writer = csv.writer(stream)
        writer.writerow(schema)
        for locator, row in records:
            require(len(row) == len(fields), f"{src}: incorrect output width at {locator}")
            writer.writerow([*prefix, locator, *row])
            digest.update(f"{locator}\n".encode())
            count += 1
            if count % 100000 == 0:
                progress.show(f"Writing {src}: {count:,} records")
    check = hashlib.sha256()
    staged = 0
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        require(next(reader) == schema, f"{name}: staged header mismatch")
        for row in reader:
            require(len(row) == len(schema) and row[:4] == prefix, f"{name}: invalid staged provenance")
            check.update((row[4] + "\n").encode())
            staged += 1
            if staged % 100000 == 0:
                progress.show(f"Checking {name}: {staged:,} records")
    require(staged == count and check.digest() == digest.digest(), f"{name}: row reconciliation failed")
    return count


class DuplicateCounts:
    """Spill duplicate diagnostics to scratch disk, one partition at a time."""

    def __init__(self, database):
        self.database = database
        self.batch = []

    def observe(self, row, timestamp):
        digest = hashlib.sha256(repr(row).encode("utf-8")).digest()
        self.batch.append((digest, timestamp or None))
        if len(self.batch) >= 8192:
            self.flush()

    def flush(self):
        self.database.executemany("INSERT INTO observations VALUES (?, ?)", self.batch)
        self.batch.clear()

    def finish(self):
        self.flush()
        exact, repeated = self.database.execute(
            "SELECT count(*) - count(DISTINCT payload), count(clock) - count(DISTINCT clock) FROM observations"
        ).fetchone()
        self.database.execute("DELETE FROM observations")
        self.database.commit()
        return {"repeated_payloads": exact, "repeated_raw_clock_values": repeated}


def transform(raw, stage, database):
    started = datetime.now(timezone.utc).isoformat()
    run_id = str(uuid.uuid4())
    progress = Progress()
    database.execute("PRAGMA temp_store=FILE")
    database.execute("CREATE TABLE observations(payload BLOB, clock TEXT)")
    baseline = {r["relative_path"]: int(r["size_bytes"]) for r in read_csv(EVIDENCE / "file_inventory.csv")}
    evidence = {f["relative_path"]: f["inspection"] for f in json.loads(
        (EVIDENCE / "inspection_report.json").read_bytes())["files"]}
    register = [r for r in read_csv(REGISTER) if r["dataset"] == "WEEE"]
    require(any(r["issue_id"] == "M2-WEEE-008" and r["status"] == "closed" for r in register), "Integrity gate open")
    paths = {p.relative_to(raw).as_posix(): p for p in raw.rglob("*") if p.is_file()}
    require(paths.keys() == baseline.keys() == evidence.keys(), "Raw inventory differs from approved inventory")
    csv.field_size_limit(40 * 1024 * 1024)
    before = {}
    progress.show(f"Hashing {len(paths):,} raw files", True)
    for src, path in paths.items():
        require(path.stat().st_size == baseline[src], f"{src}: size differs from inspection")
        before[src] = sha(path)
        progress.show(f"Raw integrity: {len(before):,}/{len(paths):,}")

    issues, logs, inventory = [], [], []
    manifest, outputs, profiles = {}, {}, {}
    coverage, sizes = Counter(), Counter()
    bundles = defaultdict(list)
    apple_sections = {}

    def warn(src, field, code, value, disposition, player=""):
        issues.append(["WEEE", player, src, "", field, code, "WARN", str(value)[:180],
                       "See WEEE v1.2 and source schema", disposition])

    for index, (src, path) in enumerate(sorted(paths.items()), 1):
        player, dev, family, session = classify(src)
        progress.show(f"Processing file {index:,}/{len(paths):,}: {src}")
        metadata = path.name == ".DS_Store" or path.name.startswith("._")
        analytical = not metadata and path.suffix.lower() in (".csv", ".json")
        reason = "source records" if analytical else "excluded macOS metadata" if metadata else "raw supporting file"
        if not metadata:
            coverage[player, dev, family] += 1
            sizes[player, dev, family] += baseline[src]
            if session:
                bundles[player, session].append(src)
        inventory.append([src, baseline[src], path.suffix, player, dev, family, session, before[src], "", reason])
        if not analytical:
            logs.append(["WEEE",run_id,src,"",f"T{index}",reason,"file",0,0,"preserved at source path",started,"PASS"])
            continue
        info = evidence[src]
        parent = f"{slug(dev)}/{player or 'shared'}/{family}"
        # The source path is the stable partition key; the ordinal shortens Windows paths.
        def save(label, fields, records, details):
            name = f"{parent}/{index:04}_{label}.csv.gz"
            require(name not in outputs, f"{src}: output collision")
            n = output_partition(stage, name, fields, records, player, src, session, progress)
            outputs[name] = {"rows": n, "source": src}
            manifest[name] = {"columns": PROV + fields, "types": "UTF-8 CSV text; source_record is a source locator",
                              "nullable": ["participant_id","source_session_id",*fields], "grain": "one original record",
                              "units": "Source labels only", "clock": "Source representation; alignment unverified",
                              **details}
            logs.append(["WEEE",run_id,src,name,f"T{index}_{label}","preserve original records","all",n,n,
                         "partition by source/device; no participant inference",started,"PASS"])
            return n

        if path.suffix.lower() == ".json":
            profile = {}
            for label, items, meta, pointer in json_partitions(path, dev):
                require(isinstance(items, list), f"{src}: invalid array {pointer}")
                qa = Profile(["source_timestamp"], dev, family, False)
                duplicates = DuplicateCounts(database)
                def json_rows():
                    for i, item in enumerate(items):
                        require(isinstance(item, dict), f"{src}: invalid item {pointer}[{i}]")
                        clock = next((item[k] for k in ("dateTime","date","startTime","start") if k in item), "")
                        require(isinstance(clock, str), f"{src}: unsupported time value")
                        qa.observe([clock])
                        serialized = encode(item)
                        duplicates.observe(serialized, clock)
                        yield i, [clock, serialized]
                n = save(label, ["source_timestamp","source_record_json"], json_rows(),
                         {"array": pointer, "metric_metadata_json": encode(meta), "source": src})
                require(n == len(items), f"{src}: incomplete JSON traversal")
                counts = duplicates.finish()
                profile[pointer] = {"rows": n, **counts, **qa.result()}
                for code, number in {**counts, **qa.clock_counts}.items():
                    if number:
                        warn(src, pointer, code, number, "Source records retained separately", player)
            profiles[src] = profile
            if dev == "Apple watch":
                apple_sections["json"] = sorted({p.split(".")[2].split("[")[0] for p in profile})
            continue

        empty_tags = dev == "E4" and family == "tags" and baseline[src] == 0
        with path.open(encoding=info.get("encoding") or "utf-8-sig", newline="") as stream:
            delim = ast.literal_eval(info["delimiter_repr"]) if info.get("delimiter_repr") and not empty_tags else ","
            reader = csv.reader(stream, delimiter=delim, strict=True)
            fields, raw_header, first, reader, positional = csv_layout(reader, dev, family, info)
            qa = Profile(fields, dev, family, positional)
            qa.session_date = session[:10]
            findings, respondents = Counter(), Counter()
            duplicates = DuplicateCounts(database)
            sections = set()
            id_col = fields.index("Participant ID") if "Participant ID" in fields else None
            user_col = fields.index("User") if "User" in fields else None
            detail = {"source": src, "raw_columns": raw_header if not positional else None,
                      "layout": "positional, first row retained" if positional else "source header",
                      "source_record_origin": first}
            def csv_records():
                prior = None
                for locator, row in enumerate(reader, first):
                    clock = row[qa.time_index] if qa.time_index is not None and len(row) == len(fields) else None
                    duplicates.observe(row, clock)
                    if row == prior:
                        findings["adjacent_identical_rows"] += 1
                    prior = row
                    if len(row) != len(fields):
                        findings["irregular_width"] += 1
                        # Preserve every token, including trailing or free-text fields;
                        # no field assignment for records of unverified width.
                        yield locator, [""] * len(fields) + [json.dumps(row, ensure_ascii=False)]
                        continue
                    if id_col is not None:
                        respondents[row[id_col]] += 1
                    if user_col is not None and player and row[user_col] != player:
                        findings["user_folder_mismatch"] += 1
                    if dev == "Apple watch":
                        sections.add(row[0])
                    qa.observe(row)
                    yield locator, [*row, ""]
            n = save("records", fields + ["unmapped_source_fields_json"], csv_records(), detail)
            findings.update(duplicates.finish())
        if empty_tags:
            require(n == 0, f"{src}: expected empty tags")
        if respondents or dev == "Questionnaires":
            findings["unknown_questionnaire_ids"] = sum(v for k,v in respondents.items() if k not in IDS)
            findings["repeated_questionnaire_ids"] = sum(v-1 for v in respondents.values())
            findings["absent_questionnaire_ids"] = len(IDS-respondents.keys())
        if dev == "VO2":
            for i, field in enumerate(fields):
                if field.startswith("HR["):
                    findings["blank_hr"] += qa.missing[i]
                    findings["zero_hr"] += qa.zero[i]
        findings["possible_sentinel_cells"] = sum(qa.sentinels.values())
        profiles[src] = {"rows": n, "counts": findings, "source_response_ids": respondents, **qa.result()}
        for code, value in {**findings, **qa.clock_counts}.items():
            if value:
                warn(src, "source records", code, value, "Original fields retained; no alignment, repair or deletion", player)
        if dev == "Apple watch":
            apple_sections["csv"] = sorted(sections)

    for (player, session), files in bundles.items():
        stems = defaultdict(set)
        for src in files:
            stems[Path(src).stem].add(Path(src).suffix.lower())
        for stem, extensions in stems.items():
            if extensions & {".dat",".hed"} and extensions != {".dat",".hed",".csv"}:
                warn(session, stem, "incomplete_bundle", sorted(extensions), "Preserve source bundle without decoding", player)
    for r in register:
        if r["status"] == "open":
            warn("", r["topic"], r["issue_id"], "open register entry", r["safe_handling"])
    progress.show("Verifying final raw hashes", True)
    for i, row in enumerate(inventory, 1):
        row[8] = sha(paths[row[0]])
        require(row[8] == row[7], f"{row[0]}: raw SHA-256 changed")
        progress.show(f"Final integrity: {i:,}/{len(inventory):,}")
    require(set(paths) == {p.relative_to(raw).as_posix() for p in raw.rglob("*") if p.is_file()},
            "Raw file membership changed during run")
    write_csv(stage / "input_inventory.csv", "source_file bytes extension participant_id device modality session sha256_before sha256_after disposition".split(), inventory)
    families = {(d,f) for p,d,f in coverage if p}
    availability = [(p,d,f,coverage[p,d,f],sizes[p,d,f]) for p in sorted(IDS) for d,f in sorted(families)]
    write_csv(stage / "participant_inventory.csv", ["participant_id","device","modality","file_count","bytes"], availability)
    write_csv(stage / "validation_issues.csv", ISSUE, issues)
    write_csv(stage / "transformation_log.csv", LOG, logs)
    dump(stage / "schema_manifest.json", manifest)
    try:
        git = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                                      stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        git = "unavailable"
    result = {"dataset":"WEEE","role":"supplementary","specification":SPEC,"run_id":run_id,"utc":started,
              "script_version":VERSION,"script_sha256":sha(Path(__file__)),"python":platform.python_version(),
              "dependencies":"standard library","git":git,"source":"Zenodo 6420886; verification recorded under M2-WEEE-008",
              "raw_root":str(raw),"inputs":"input_inventory.csv","outputs":outputs,"files":profiles,
              "participant_coverage":"participant_inventory.csv","session_bundles":[{"participant_id":p,"session":s,
              "files":v} for (p,s),v in bundles.items()],"apple_export_sections":apple_sections,
              "apple_shared_sections":sorted(set(apple_sections.get("csv",[])) & set(apple_sections.get("json",[]))),
              "limitations":"Shared Apple/Fitbit exports unassigned; Apple section overlap does not establish equivalent records. No synchronization or scoring.",
              "open_issue_register":register,"complete":True,"failed_files":[],"status":"WARN" if issues else "PASS",
              "validation":{"PASS":["Inventory reconciled","Staged schemas, provenance, locators and counts reconciled",
              "Raw SHA-256 unchanged"],"WARN":dict(Counter(r[5] for r in issues))}}
    artifacts = ["preprocessing_report.json","schema_manifest.json","input_inventory.csv","participant_inventory.csv",
                 "validation_issues.csv","transformation_log.csv","weee_preprocessing_report.txt"]
    result["artifacts"] = artifacts
    dump(stage / "preprocessing_report.json", result)
    summary = (f"WEEE {VERSION} | {run_id} | {result['status']} | {len(paths):,} inputs | "
               f"{len(outputs):,} partitions | {sum(v['rows'] for v in outputs.values()):,} records")
    (stage / "weee_preprocessing_report.txt").write_text(summary+"\n"+json.dumps(result["validation"],indent=2)+"\n",encoding="utf-8")
    progress.show(summary, True)


def run(args):
    raw, out = args.raw_dir.resolve(), args.output_dir.resolve()
    require(raw.is_dir(), f"Missing raw directory: {raw}")
    for protected in (raw,(BASE/"raw").resolve()):
        require(not (out.is_relative_to(protected) or protected.is_relative_to(out)), "Output overlaps raw storage")
    with ExitStack() as stack:
        if not args.dry_run:
            out.parent.mkdir(parents=True,exist_ok=True)
            lock = out.with_name("." + out.name + ".lock")
            with lock.open("x") as stream:
                stream.write(str(os.getpid()))
            stack.callback(lock.unlink)
            if out.exists() and any(out.iterdir()):
                require(args.overwrite, f"Output exists: {out}; use --overwrite")
                prior = json.loads((out/"preprocessing_report.json").read_bytes())
                require(prior["dataset"] == "WEEE" and prior["complete"], "Unrecognized previous run")
                owned = set(prior["outputs"]) | set(prior["artifacts"])
                entries = list(out.rglob("*"))
                require(all(not p.is_symlink() and not os.path.ismount(p) and
                            (not p.is_file() or p.relative_to(out).as_posix() in owned) for p in entries),
                        "Output contains unrelated entries")
        tmp = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=".weee-",dir=None if args.dry_run else out.parent)))
        stage = tmp/"stage"
        stage.mkdir()
        database = sqlite3.connect(tmp / "diagnostics.sqlite")
        try:
            transform(raw, stage, database)
        finally:
            database.close()
        if not args.dry_run:
            backup = out.with_name(f".{out.name}.{uuid.uuid4().hex}.previous")
            existed = out.exists()
            if existed:
                out.rename(backup)
            try:
                stage.rename(out)
            except BaseException:
                if existed:
                    backup.rename(out)
                raise
            if existed:
                shutil.rmtree(backup)
            print(f"Output: {out}",flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=BASE/"raw/WEEE")
    parser.add_argument("--output-dir", type=Path, default=BASE/"processed/WEEE")
    parser.add_argument("--overwrite",action="store_true")
    parser.add_argument("--dry-run",action="store_true")
    try:
        run(parser.parse_args())
    except (ValueError, OSError, csv.Error, KeyError, sqlite3.Error) as exc:
        print(f"[FAIL] {exc}",file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
