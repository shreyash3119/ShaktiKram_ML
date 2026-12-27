"""ShaktiKram ML Phase C: SoccerMon subjective monitoring (Model 2).

Inputs are read-only. CSV source_row counts logical records (header = 1).
JSON source_array_index is zero-based within the original player array.
Run with --dry-run to validate staged outputs without publishing them.
"""

import argparse
import csv
import hashlib
import json
import logging
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets/recovery_performance"
EVIDENCE = BASE / "_inspection/SoccerMon"
REGISTER = (ROOT / "docs/preprocessing_specifications/Model_2_Recovery_Performance"
            / "model2_open_issues_unified_v1.0.csv")
SCRIPT_VERSION = "0.1.0"
SPEC = "SoccerMon v1.0 / Model 2 handoff v1.3"
WELLNESS = "fatigue mood readiness sleep_duration sleep_quality soreness stress".split()
LOAD = "acwr atl ctl28 ctl42 daily_load weekly_load monotony strain".split()
DAILY = "player_id date_raw date_parsed metric_name metric_value".split()
SESSION = "player_id date_raw date_parsed srpe rpe duration".split()
EVENTS = {
    "injury": ["player_name", "type", "timestamp"],
    "illness": ["player_name", "problems", "timestamp"],
    "game-performance": ["player_name", "team_performance", "offensive_performance",
                         "defensive_performance", "timestamp"],
}
EVENT_TABLE = {"injury": "injury_events", "illness": "illness_events",
               "game-performance": "game_performance"}
PROVENANCE = ["source_dataset", "source_file", "source_row"]
SCHEMAS = {"daily_wellness": DAILY + PROVENANCE, "training_load": DAILY + PROVENANCE,
           "session_records": SESSION + ["source_dataset", "source_file", "source_array_index"]}
SCHEMAS.update({EVENT_TABLE[k]: fields + PROVENANCE for k, fields in EVENTS.items()})
LOG = "dataset run_id source_file output_file transformation_id operation fields_affected rows_in rows_out parameters timestamp status".split()
ISSUES = "dataset participant_id source_file source_record_locator field issue_code severity observed_value expected_condition disposition".split()
INVENTORY = "relative_path bytes extension modality sha256_before sha256_after parse_status inclusion_reason".split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.reader(stream, strict=True))


def write_table(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def parsed_date(value):
    if re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}", value):
        try:
            return datetime.strptime(value, "%d.%m.%Y").date().isoformat()
        except ValueError:
            pass
    return ""


def profile(values):
    counts = Counter()
    low = high = None
    for value in values:
        if value is None or value == "":
            counts["empty"] += 1
            continue
        try:
            number = Decimal(str(value))
            if not number.is_finite():
                raise InvalidOperation
        except InvalidOperation:
            counts["text"] += 1
        else:
            counts["numeric"] += 1
            low = number if low is None else min(low, number)
            high = number if high is None else max(high, number)
    return {**counts, "min": str(low) if low is not None else None,
            "max": str(high) if high is not None else None}


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON object key in session.json")
    return result


def output_name(table):
    return f"soccermon_{table}.csv"


def transform(stage, raw):
    run_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()
    evidence = json.loads((EVIDENCE / "inspection_report.json").read_text(encoding="utf-8-sig"))
    inspected = {f["relative_path"]: f["inspection"] for f in evidence["files"]}
    with (EVIDENCE / "file_inventory.csv").open(encoding="utf-8-sig", newline="") as stream:
        sizes = {r["relative_path"]: int(r["size_bytes"]) for r in csv.DictReader(stream)}
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        unresolved = [r for r in csv.DictReader(stream) if r["dataset"] == "SoccerMon"]
    sources = {f"subjective/wellness/{m}.csv": "daily_wellness" for m in WELLNESS}
    sources.update({f"subjective/training-load/{m}.csv": "training_load" for m in LOAD})
    sources["subjective/training-load/session.json"] = "session_records"
    sources.update({f"subjective/{m}/{m}.csv": EVENT_TABLE[m] for m in EVENTS})
    require(set(sources) == set(sizes) == set(inspected), "Phase B source manifests disagree")
    present = {p.relative_to(raw).as_posix() for p in raw.rglob("*") if p.is_file()}
    require(present == set(sources), f"Inventory mismatch: missing={set(sources)-present}, extra={present-set(sources)}")
    before = {src: sha(raw / src) for src in sources}
    issues, logs, inventory = [], [], []
    stats, coverage, expected = {}, {}, {}

    def warn(src, field, code, value, condition, disposition, player="", locator=""):
        issues.append(["SoccerMon", player, src, locator, field, code, "WARN",
                       str(value)[:200], condition, disposition])

    def dates_for(src, values, locators):
        parsed = [parsed_date(v) for v in values]
        stats[src]["date_parse_failures"] = parsed.count("")
        for i, date in enumerate(parsed):
            if not date:
                warn(src, "date", "date_format", values[i], "Valid DD.MM.YYYY",
                     "Preserved raw dates; parsed dates withheld for whole file", locator=locators[i])
        return parsed if all(parsed) else [""] * len(parsed)

    with ExitStack() as stack:
        writers = {}
        for table, fields in SCHEMAS.items():
            stream = stack.enter_context((stage / output_name(table)).open("w", encoding="utf-8", newline=""))
            writers[table] = csv.writer(stream)
            writers[table].writerow(fields)
        for src, table in sources.items():
            path = raw / src
            metric = path.stem
            writer = writers[table]
            info = stats[src] = {}
            if path.stat().st_size != sizes[src]:
                warn(src, "size_bytes", "inventory_drift", path.stat().st_size, sizes[src], "Validate current input")
            if table == "session_records":
                records = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object,
                                     parse_float=str)
                require(isinstance(records, dict), f"{src}: expected player-keyed object")
                sessions, counts, malformed = [], {}, []
                for player, items in records.items():
                    require(player.strip() and isinstance(items, list), f"{src}: invalid array for {player!r}")
                    counts[player] = len(items)
                    for idx, item in enumerate(items):
                        if (not isinstance(item, dict) or set(item) != {"date", "srpe", "rpe", "duration"}
                                or any(isinstance(v, (dict, list, bool)) for v in item.values())
                                or not isinstance(item["date"], str)):
                            malformed.append((player, idx))
                            continue
                        sessions.append((player, idx, item))
                require(not malformed, f"{src}: {len(malformed)} malformed sessions, first locators {malformed[:5]}")
                date_values = [s["date"] for _, _, s in sessions]
                parsed = dates_for(src, date_values, [f"{p}[{i}]" for p, i, _ in sessions])
                keys, exact = set(), set()
                for (player, idx, item), date in zip(sessions, parsed):
                    values = [item[k] for k in ("srpe", "rpe", "duration")]
                    writer.writerow([player, item["date"], date, *values, "SoccerMon", src, idx])
                    keys.add((player, item["date"]))
                    exact.add((player, item["date"], *values))
                n_in = n_out = sum(counts.values())
                info.update(sessions_per_player=counts, malformed=0,
                    profiles={k: profile(s[k] for _, _, s in sessions) for k in ("srpe", "rpe", "duration")})
                coverage[src] = set(counts)
                operation, affected = "Traverse player arrays", "date,srpe,rpe,duration"
            else:
                rows = csv_rows(path)
                require(rows and rows[0] == inspected[src]["columns"], f"{src}: header differs from inspected schema")
                header, rows = rows[0], rows[1:]
                for i, row in enumerate(rows, 2):
                    require(len(row) == len(header), f"{src}: wrong field count at source_row {i}")
                n_in = len(rows)
                exact = set(map(tuple, rows))
                if table in ("daily_wellness", "training_load"):
                    players = header[1:]
                    require(players and len(set(players)) == len(players) and all(p.strip() for p in players),
                            f"{src}: ambiguous player columns")
                    coverage[src] = set(players)
                    dates = [r[0] for r in rows]
                    parsed = dates_for(src, dates, range(2, n_in + 2))
                    keys = set(dates)
                    values = profile(v for row in rows for v in row[1:])
                    n_out = n_in * len(players)
                    info.update(first_date=dates[0] if dates else None, last_date=dates[-1] if dates else None,
                                date_header=header[0], duplicate_dates=n_in-len(keys), profile=values,
                                populated_cells=n_out-values.get("empty", 0), empty_cells=values.get("empty", 0))
                    info["empty_cells_by_player"] = {
                        player: sum(row[column] == "" for row in rows)
                        for column, player in enumerate(players, 1)}
                    for i, (row, date) in enumerate(zip(rows, parsed), 2):
                        writer.writerows((p, row[0], date, metric, v, "SoccerMon", src, i)
                                         for p, v in zip(players, row[1:]))
                    operation, affected = "Unpivot every player cell", "player columns,date"
                else:
                    require(header == EVENTS[metric], f"{src}: unexpected event schema")
                    coverage[src] = {r[0] for r in rows if r[0]}
                    keys = {(r[0], r[-1]) for r in rows}
                    formats = Counter("DD.MM.YYYY" if parsed_date(r[-1]) else "unverified" for r in rows)
                    info.update(timestamp_formats=dict(formats), profiles={
                        field: profile(r[j] for r in rows) for j, field in enumerate(header)})
                    if formats["unverified"]:
                        warn(src, "timestamp", "unverified_format", formats["unverified"],
                             "Documented timestamp format", "Retained original strings")
                    for i, row in enumerate(rows, 2):
                        writer.writerow([*row, "SoccerMon", src, i])
                    n_out = n_in
                    operation, affected = "Preserve source event rows", ",".join(header)
            info.update(source_rows=n_in, output_rows=n_out, exact_duplicate_source_rows=n_in-len(exact),
                        repeated_candidate_keys=n_in-len(keys))
            if n_in != len(keys):
                warn(src, "date or player/date", "repeated_candidate_keys", n_in-len(keys),
                     "Review repeated keys at source grain", "All records retained")
            if n_in != len(exact):
                warn(src, "source record", "exact_duplicates", n_in-len(exact),
                     "Review identical source records", "All records retained")
            expected[src] = n_out
            logs.append(["SoccerMon", run_id, src, output_name(table), f"T{len(logs)+1:02}", operation,
                         affected, n_in, n_out, "Preserve source values and record positions", timestamp, "PASS"])

    all_players = set.union(*coverage.values())
    for src, players in coverage.items():
        stats[src]["players_present"] = sorted(players)
        if sources[src] in ("daily_wellness", "training_load"):
            missing = sorted(all_players - players)
            stats[src]["players_missing_from_metric"] = missing
            for player in missing:
                warn(src, "player_id", "coverage_gap", player, "Compare cohort coverage", "No imputation", player)
    manifest, outputs = {}, {}
    for table, fields in SCHEMAS.items():
        name = output_name(table)
        counts = Counter()
        with (stage / name).open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            require(next(reader) == fields, f"{name}: output header mismatch")
            source_col = fields.index("source_file")
            for row in reader:
                require(len(row) == len(fields), f"{name}: invalid output width")
                counts[row[source_col]] += 1
        inputs = [s for s in sources if sources[s] == table]
        require(counts == Counter({s: expected[s] for s in inputs}), f"{name}: source reconciliation failed")
        outputs[name] = {"rows": sum(counts.values()), "sha256": sha(stage / name)}
        grain = ("one player cell per metric/source row" if table in ("daily_wellness", "training_load")
                 else "one item per player array index" if table == "session_records" else "one source event row")
        manifest[name] = {"columns": fields, "source_files": inputs, "grain": grain,
                          "types": {f: "integer" if f in ("source_row", "source_array_index") else "text" for f in fields},
                          "units": "unverified", "nullable": [f for f in fields if f not in
                          PROVENANCE + ["source_array_index", "metric_name", "player_id"]],
                          "timestamp_semantics": "Original date/time retained; date_parsed is ISO calendar date only after full-file validation; timezone unverified."}
    for src, table in sources.items():
        path = raw / src
        after = sha(path)
        require(before[src] == after, f"Raw SHA-256 changed during processing: {src}")
        inventory.append([src, path.stat().st_size, path.suffix, table, before[src], after, "PASS", "Phase B input"])
    for issue in unresolved:
        if issue["issue_id"] in ("M2-SOC-005", "M2-SOC-006", "M2-SOC-007"):
            warn("", issue["topic"], issue["issue_id"], "unverified semantics",
                 "Source documentation", issue["safe_handling"])
    write_table(stage / "input_inventory.csv", INVENTORY, inventory)
    write_table(stage / "validation_issues.csv", ISSUES, issues)
    write_table(stage / "transformation_log.csv", LOG, logs)
    shutil.copyfile(stage / "transformation_log.csv", stage / "soccermon_transformation_log.csv")
    dump(stage / "schema_manifest.json", manifest)
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                         stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = "unavailable"
    status = "WARN" if issues else "PASS"
    report = {"dataset": "SoccerMon", "dataset_version": "unversioned; see input hashes",
              "run_id": run_id, "utc": timestamp, "status": status, "complete": True, "failed_files": [],
              "python": platform.python_version(), "dependencies": "standard library", "git": commit,
              "script_version": SCRIPT_VERSION, "script_sha256": sha(Path(__file__)), "specification": SPEC,
              "raw_dir": str(raw), "inputs": "input_inventory.csv", "outputs": outputs, "schema": manifest,
              "files": stats, "open_issue_register": unresolved, "exclusions": ["GPS archive outside subjective scope"],
              "validation": {"PASS": ["Source inventory and schemas checked", "Staged row counts reconciled per source",
                                      "Raw SHA-256 unchanged"], "WARN": dict(Counter(r[5] for r in issues))}}
    dump(stage / "preprocessing_report.json", report)
    lines = [f"SoccerMon preprocessing {SCRIPT_VERSION} | {SPEC}", f"{timestamp} | {run_id} | {status}",
             *("[PASS] " + check for check in report["validation"]["PASS"]),
             *(f"[WARN] {code}: {n}" for code, n in report["validation"]["WARN"].items()),
             *(f"{name}: {item['rows']} rows" for name, item in outputs.items()),
             "Per-source profiles, duplicate counts, coverage and open issues: preprocessing_report.json",
             "Before/after SHA-256: input_inventory.csv"]
    (stage / "soccermon_preprocessing_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "\n".join(lines)


def run(raw, output, overwrite, dry_run):
    raw, output = raw.resolve(), output.resolve()
    for protected in (raw, (BASE / "raw").resolve()):
        require(not (output.is_relative_to(protected) or protected.is_relative_to(output)),
                "Output directory overlaps raw storage")
    require(raw.is_dir(), f"Raw directory missing: {raw}")
    if dry_run:
        with tempfile.TemporaryDirectory(prefix="soccermon-") as scratch:
            print(transform(Path(scratch), raw))
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.with_name(f".{output.name}.lock")
    with lock.open("x") as stream:
        stream.write("SoccerMon preprocessing in progress")
    try:
        if output.exists():
            require(output.is_dir(), f"Output is not a directory: {output}")
            require(overwrite or not any(output.iterdir()), f"Outputs exist; use --overwrite: {output}")
        with tempfile.TemporaryDirectory(dir=output.parent, prefix=".soccermon-") as scratch:
            stage = Path(scratch) / "stage"
            stage.mkdir()
            summary = transform(stage, raw)
            # Keep the backup outside the auto-cleaned staging tree until publication succeeds.
            backup = output.with_name(f".{output.name}.{uuid.uuid4().hex}.previous")
            existed = output.exists()
            if existed:
                allowed = {p.name for p in stage.iterdir()}
                require(all(p.name in allowed and p.is_file() and not p.is_symlink() for p in output.iterdir()),
                        f"Output directory contains unrelated entries: {output}")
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
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=BASE / "raw/SoccerMon")
    parser.add_argument("--output-dir", type=Path, default=BASE / "processed/SoccerMon")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        run(args.raw_dir, args.output_dir, args.overwrite, args.dry_run)
    except (ValueError, OSError, csv.Error) as exc:
        logging.error("[FAIL] %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
