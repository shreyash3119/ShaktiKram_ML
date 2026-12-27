"""
ShaktiKram_ML — OpenPowerlifting (Phase C, Model 1, primary external reference).
Spec: OpenPowerlifting Preprocessing Specification v1.1; release openpowerlifting-2026-11-07-f93a530c.

Streams the 830 MB source CSV once (constant memory). Reads ONLY the release CSV; the LICENSE, README, helper
scripts and `openpowerlifting_inspection/` files in the same folder are never read as data.

Writes -> datasets/progress_tracking/processed/OpenPowerlifting/ :
    competition_results.csv          one row per source entry (Name and the 12 attempt columns removed;
                                     source_record_id and lifter_id added; all other values copied as text)
    lift_attempts.csv.gz                one row per populated attempt cell of a lift that the entry's Event applies to
    openpowerlifting_preprocessing_report.txt, openpowerlifting_transformation_log.csv

Rules: lifter_id = SHA-256 of the trimmed UTF-8 Name (pseudonymous, NO fuzzy matching; M1-019). Name is never
written. Negative attempt = failed lift (load = absolute value); positive = successful; zero = retained with
is_successful left empty (no inference). No filtering, deduplication, imputation, unit conversion or recoding.
source_record_id = "<release>:<n>" where n is the 1-based data-record number in the source file (header excluded).

SHA-256 gate (M1-008): first run  --hash-only , record the value, then pass it with --expected-sha256 for the
full run. A full run without it is refused.

    python preprocess_openpowerlifting.py --hash-only
    python preprocess_openpowerlifting.py --limit-rows 50000 --output-dir D:\\scratch\\opl     (quick scratch run)
    python preprocess_openpowerlifting.py --expected-sha256 <hash>                           (full run)
"""
import argparse, csv, gzip, hashlib, json, logging, math, shutil, sqlite3, sys, tempfile, uuid
from contextlib import closing, contextmanager
from collections import Counter
from datetime import date as calendar_date, datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RELEASE = "openpowerlifting-2026-11-07-f93a530c"
RAW_DIR = PROJECT_ROOT / "datasets" / "progress_tracking" / "raw" / "OpenPowerlifting" / "openpowerlifting-2026-11-07"
SOURCE_FILE = RAW_DIR / f"{RELEASE}.csv"
OUTPUT_DIR = PROJECT_ROOT / "datasets" / "progress_tracking" / "processed" / "OpenPowerlifting"

RESULTS_OUT, ATTEMPTS_OUT = "competition_results.csv", "lift_attempts.csv.gz"
REPORT_OUT, LOG_OUT = "openpowerlifting_preprocessing_report.txt", "openpowerlifting_transformation_log.csv"
OUTPUT_FILES = (RESULTS_OUT, ATTEMPTS_OUT, REPORT_OUT, LOG_OUT, "release_manifest.json")
LOG_COLUMNS = ["step", "source_field", "output_field", "action", "reason", "affected_count"]
SCRIPT_ID, SCRIPT_VERSION, SPEC_VERSION = "scripts/preprocessing/preprocess_openpowerlifting.py", "0.1.1", "OpenPowerlifting Preprocessing Specification v1.1"

EXPECTED_COLUMNS = [
    'Name',
    'Sex',
    'Event',
    'Equipment',
    'Age',
    'AgeClass',
    'BirthYearClass',
    'Division',
    'BodyweightKg',
    'WeightClassKg',
    'Squat1Kg',
    'Squat2Kg',
    'Squat3Kg',
    'Squat4Kg',
    'Best3SquatKg',
    'Bench1Kg',
    'Bench2Kg',
    'Bench3Kg',
    'Bench4Kg',
    'Best3BenchKg',
    'Deadlift1Kg',
    'Deadlift2Kg',
    'Deadlift3Kg',
    'Deadlift4Kg',
    'Best3DeadliftKg',
    'TotalKg',
    'Place',
    'Dots',
    'Wilks',
    'Glossbrenner',
    'Goodlift',
    'Tested',
    'Country',
    'State',
    'Federation',
    'ParentFederation',
    'Date',
    'MeetCountry',
    'MeetState',
    'MeetTown',
    'MeetName',
    'Sanctioned',
]
EXPECTED_SHA256 = "f6b6ce46917a4c0ea2972111f4b98e310ee8091b3cd06c5eb4258958ceb4bb46"
EXPECTED_ROWS = 4063068                                   # observed in the audited release
DOCUMENTED_ATTEMPT_CELLS = {"positive": 10636128, "negative": 3489857, "zero": 0, "total": 14125985}  # audit counts, all attempt cells
LIFTS = {"squat": ["Squat1Kg", "Squat2Kg", "Squat3Kg", "Squat4Kg"],
         "bench": ["Bench1Kg", "Bench2Kg", "Bench3Kg", "Bench4Kg"],
         "deadlift": ["Deadlift1Kg", "Deadlift2Kg", "Deadlift3Kg", "Deadlift4Kg"]}
EVENT_LIFTS = {"SBD": ("squat", "bench", "deadlift"), "BD": ("bench", "deadlift"), "SD": ("squat", "deadlift"),
               "SB": ("squat", "bench"), "S": ("squat",), "B": ("bench",), "D": ("deadlift",)}
ATTEMPT_COLUMNS = {c for cols in LIFTS.values() for c in cols}
DROP_FROM_RESULTS = ATTEMPT_COLUMNS | {"Name"}
ATTEMPT_HEADER = ["source_record_id", "lifter_id", "event_date", "event", "equipment", "lift_type", "attempt_number",
                  "load_kg", "is_successful", "source_attempt_value_kg"]

log = logging.getLogger("preprocess_openpowerlifting")


class StopProcessing(Exception):
    pass


def sha256_of(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 22), b""):
            h.update(c)
    return h.hexdigest()


def count_csv_data_rows(path, header):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="", encoding="utf-8") as f:
        rd = csv.reader(f)
        if next(rd, None) != header:
            raise StopProcessing(f"{path.name}: staged header mismatch")
        count = 0
        for row in rd:
            if len(row) != len(header):
                raise StopProcessing(f"{path.name}: malformed staged record {count+1}")
            count += 1
        return count


def fingerprint(fields):
    # JSON array encoding preserves cell boundaries. The temporary index contains only digests.
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).digest()


def process(src, res_path, att_path, limit, index):
    stats = Counter()
    miss = Counter()
    events, equip, unknown_events = Counter(), Counter(), Counter()
    with open(src, newline="", encoding="utf-8") as fin, open(res_path, "w", newline="", encoding="utf-8") as fres, \
            gzip.open(att_path, "wt", compresslevel=1, newline="", encoding="utf-8") as fatt:
        rd = csv.reader(fin)
        header = next(rd)
        if header != EXPECTED_COLUMNS:
            raise StopProcessing(f"Header mismatch: {len(header)} columns; first differences: "
                                 f"{[(i, a, b) for i, (a, b) in enumerate(zip(header, EXPECTED_COLUMNS)) if a != b][:5]}")
        ix = {c: i for i, c in enumerate(header)}
        comp_idx = [i for i, c in enumerate(header) if c not in DROP_FROM_RESULTS]
        att_idx = {lift: [ix[c] for c in cols] for lift, cols in LIFTS.items()}
        wres, watt = csv.writer(fres, lineterminator="\n"), csv.writer(fatt, lineterminator="\n")
        wres.writerow(["source_record_id", "lifter_id"] + [header[i] for i in comp_idx])
        watt.writerow(ATTEMPT_HEADER)
        n_cols = len(header)
        for n, row in enumerate(rd, 1):
            if limit and n > limit:
                break
            if len(row) != n_cols:
                raise StopProcessing(f"Record {n} has {len(row)} fields (expected {n_cols}); stopping to avoid silent loss")
            stats["rows"] += 1
            for i, c in enumerate(row):
                if c == "":
                    miss[header[i]] += 1
            name = row[ix["Name"]].strip()
            if name == "":
                stats["blank_name"] += 1
                lifter = ""
            else:
                lifter = hashlib.sha256(name.encode("utf-8")).hexdigest()
            rec = f"{RELEASE}:{n}"
            wres.writerow([rec, lifter] + [row[i] for i in comp_idx])
            event, eq, date = row[ix["Event"]], row[ix["Equipment"]], row[ix["Date"]]
            events[event] += 1
            equip[eq] += 1
            try:
                if calendar_date.fromisoformat(date).isoformat() != date:
                    raise ValueError
            except ValueError:
                stats["invalid_date"] += 1
            candidate = [lifter, date, row[ix["Federation"]], row[ix["MeetName"]], event, eq]
            index.execute("INSERT INTO signatures VALUES (?, ?)", (fingerprint(row), fingerprint(candidate)))
            applicable = EVENT_LIFTS.get(event)
            if applicable is None:
                unknown_events[event] += 1
                applicable = ()
            for lift, idxs in att_idx.items():
                for k, ci in enumerate(idxs, 1):
                    v = row[ci].strip()
                    if v == "":
                        continue
                    stats["populated"] += 1
                    try:
                        x = float(v)
                        if not math.isfinite(x):
                            raise ValueError
                    except ValueError:
                        stats["unparsable_attempt"] += 1
                        continue
                    sign = "negative" if x < 0 else ("zero" if x == 0 else "positive")
                    stats["all_" + sign] += 1
                    if lift not in applicable:
                        stats["non_applicable_populated"] += 1
                        continue
                    stats["out_" + sign] += 1
                    succ = "" if sign == "zero" else ("false" if sign == "negative" else "true")
                    load = v[1:] if v.startswith("-") else v
                    watt.writerow([rec, lifter, date, event, eq, lift, k, load, succ, v])
            if n % 500000 == 0:
                log.info("processed %s records", f"{n:,}")
    return stats, miss, events, equip, unknown_events


@contextmanager
def release_stage(output_dir, overwrite, dry_run):
    """Use a private staging directory and serialize replacement of an owned release."""
    if dry_run:
        with tempfile.TemporaryDirectory(prefix="opl-") as scratch:
            yield Path(scratch)
        return
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    lock = output_dir.with_name("." + output_dir.name + ".lock")
    with lock.open("x"):
        pass
    try:
        if output_dir.is_symlink() or (output_dir.exists() and not output_dir.is_dir()):
            raise StopProcessing(f"Invalid destination: {output_dir}")
        existing = list(output_dir.iterdir()) if output_dir.exists() else []
        if existing and (not overwrite or any(p.name not in OUTPUT_FILES or not p.is_file()
                                              or p.is_symlink() for p in existing)):
            raise StopProcessing(f"Destination contains existing or unrelated files: {output_dir}")
        with tempfile.TemporaryDirectory(dir=output_dir.parent, prefix=".opl-") as scratch:
            stage = Path(scratch) / "release"
            stage.mkdir()
            yield stage
            backup = output_dir.with_name(f".{output_dir.name}.{uuid.uuid4().hex}.previous")
            existed = output_dir.exists()
            if existed:
                output_dir.rename(backup)
            try:
                stage.rename(output_dir)
            except BaseException:
                if existed:
                    backup.rename(output_dir)
                raise
            if existed:
                shutil.rmtree(backup)
    finally:
        lock.unlink()


def run(src, output_dir, overwrite, dry_run, expected_sha, limit, argv=None):
    if not src.is_file():
        raise StopProcessing(f"Source file not found: {src}")
    out = output_dir.resolve()
    if "raw" in {x.lower() for x in out.parts}:
        raise StopProcessing(f"Output must not be inside a raw folder: {out}")
    if out.is_relative_to(src.parent.resolve()) or src.resolve().is_relative_to(out):
        raise StopProcessing("Output overlaps source storage")
    if limit < 0:
        raise StopProcessing("Row limit must be nonnegative")
    if limit and not dry_run and (out == OUTPUT_DIR.resolve() or (out.exists() and any(out.iterdir()))):
        raise StopProcessing("Partial runs require a separate empty scratch destination")
    existing = [f for f in OUTPUT_FILES if (output_dir / f).exists()]
    if existing and not overwrite and not dry_run:
        raise StopProcessing("Refusing to overwrite without --overwrite: " + ", ".join(existing))
    if dry_run and not limit:
        limit = 50000                      # a dry run never streams the whole 830 MB file
    full = not limit and not dry_run
    if full and (src.name != SOURCE_FILE.name or not expected_sha or expected_sha.lower() != EXPECTED_SHA256):
        raise StopProcessing("Full run requires the audited release filename and confirmed --expected-sha256")
    log.info("Computing SHA-256 of the source file ...")
    before = sha256_of(src)
    log.info("SHA-256 = %s", before)
    if expected_sha and before.lower() != expected_sha.lower():
        raise StopProcessing(f"SHA-256 mismatch: expected {expected_sha}, found {before}")
    if full and not expected_sha:
        raise StopProcessing("Full run requires --expected-sha256 (record the value from --hash-only first; M1-008)")
    run_id = str(uuid.uuid4())
    with release_stage(output_dir, overwrite and not limit, dry_run) as tmp:
        db = tmp / "duplicates.sqlite"
        with closing(sqlite3.connect(db)) as index:
            index.execute("PRAGMA temp_store=FILE")
            index.execute("CREATE TABLE signatures (exact BLOB, candidate BLOB)")
            stats, miss, events, equip, unknown = process(src, tmp / RESULTS_OUT, tmp / ATTEMPTS_OUT, limit, index)
            index.commit()
            duplicate_counts = {}
            for field in ("exact", "candidate"):
                sql = f"SELECT COUNT(*), COALESCE(SUM(n-1),0) FROM (SELECT COUNT(*) n FROM signatures GROUP BY {field} HAVING COUNT(*)>1)"
                duplicate_counts[field] = list(index.execute(sql).fetchone())
        db.unlink()
        after = sha256_of(src)
        rows = stats["rows"]
        out_total = stats["out_positive"] + stats["out_negative"] + stats["out_zero"]
        att_rows = count_csv_data_rows(tmp / ATTEMPTS_OUT, ATTEMPT_HEADER)        # independent re-read of the staged outputs
        res_rows = count_csv_data_rows(tmp / RESULTS_OUT, ["source_record_id", "lifter_id"] + [c for c in EXPECTED_COLUMNS if c not in DROP_FROM_RESULTS])
        all_total = stats["all_positive"] + stats["all_negative"] + stats["all_zero"]
        checks = [("V01", before == after, "source CSV unchanged (SHA-256 before == after)", False),
                  ("V02", True, f"header matches the specification ({len(EXPECTED_COLUMNS)} columns)", False),
                  ("V03", att_rows == out_total, f"staged lift_attempts rows {att_rows:,} == populated applicable attempt cells {out_total:,}", False),
                  ("V04", stats["populated"] == all_total + stats["unparsable_attempt"],
                   f"populated attempt cells {stats['populated']:,} == numeric {all_total:,} + unparsable {stats['unparsable_attempt']:,}", False),
                  ("V05", out_total + stats["non_applicable_populated"] == all_total,
                   f"applicable {out_total:,} + non-applicable {stats['non_applicable_populated']:,} == numeric {all_total:,}", False),
                  ("V06", res_rows == rows, f"staged competition_results rows {res_rows:,} == source records read {rows:,}", False),
                  ("V07", bool(limit) or rows == EXPECTED_ROWS, f"records {rows:,} (audited release: {EXPECTED_ROWS:,})", False),
                  ("V08", bool(limit) or (stats["all_positive"], stats["all_negative"], stats["all_zero"], stats["populated"]) ==
                   tuple(DOCUMENTED_ATTEMPT_CELLS[k] for k in ("positive", "negative", "zero", "total")),
                   f"populated cells positive/negative/zero/total = {stats['all_positive']:,}/{stats['all_negative']:,}/{stats['all_zero']:,}/{stats['populated']:,} (audit: {DOCUMENTED_ATTEMPT_CELLS['positive']:,}/{DOCUMENTED_ATTEMPT_CELLS['negative']:,}/{DOCUMENTED_ATTEMPT_CELLS['zero']:,}/{DOCUMENTED_ATTEMPT_CELLS['total']:,})", False),
                  ("V09", not unknown and not stats["unparsable_attempt"] and not stats["blank_name"],
                   f"unknown Event values {dict(unknown)}; unparsable attempt cells {stats['unparsable_attempt']}; blank Names {stats['blank_name']}", True)]
        checks.extend([
            ("V10", not stats["unparsable_attempt"], f"Malformed/non-finite attempt cells: {stats['unparsable_attempt']}", False),
            ("V11", not stats["invalid_date"], f"Invalid ISO meet dates retained: {stats['invalid_date']}", True),
            ("V12", not unknown, f"Unmapped events: {dict(unknown)}", False),
        ])
        if not checks[0][1] or not all(c[1] for c in checks if not c[3]):
            raise StopProcessing("Validation failed: " + "; ".join(c[2] for c in checks if not c[1] and not c[3]))
        L = [f"Run ID: {run_id}", "ShaktiKram_ML \u2014 OpenPowerlifting preprocessing report", "=" * 70,
             f"Script: {SCRIPT_ID} v{SCRIPT_VERSION}   Specification: {SPEC_VERSION}",
             f"Processed at (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
             f"Mode: {'PARTIAL RUN, first ' + format(limit, ',') + ' records' if limit else 'FULL RUN'}{' (dry run)' if dry_run else ''}", "",
             "INPUT (read-only)", f"  {src}", f"    SHA-256 before: {before}", f"    SHA-256 after : {after}",
             f"    Expected SHA-256 supplied: {expected_sha or 'no'}", "",
             "COUNTS", f"  Source records read: {rows:,}  -> competition_results rows: {rows:,} (excluded: 0)",
             "  Distinct lifter_id values: not computed (constant-memory design; derive from the output if needed)",
             f"  lift_attempts rows (re-read from the staged file): {att_rows:,}; competition_results rows (re-read): {res_rows:,}",
             f"  Populated attempt cells: {stats['populated']:,}; unparsable (counted, not written): {stats['unparsable_attempt']:,}",
             f"  Attempt cells: positive {stats['all_positive']:,}; negative {stats['all_negative']:,}; zero {stats['all_zero']:,}; "
             f"populated for a lift not applicable to the Event (not output): {stats['non_applicable_populated']:,}",
             f"  Zero-valued attempts retained for review (is_successful empty): {stats['out_zero']:,}", "",
             f"Duplicate groups / excess records (all retained): {duplicate_counts}",
             "Candidate key: lifter_id, Date, Federation, MeetName, Event, Equipment",
             "EVENT COUNTS", "  " + str(dict(events)), "EQUIPMENT COUNTS", "  " + str(dict(equip)), "",
             "MISSING VALUES BY SOURCE COLUMN (empty strings)", "  " + str({k: v for k, v in miss.items() if v}), "",
             "VALIDATION"] + [f"  [{'PASS' if ok else 'WARN'}] {c}: {d}" for c, ok, d, _ in checks] + [
             "", "KNOWN LIMITATIONS AND UNRESOLVED ISSUES",
             "  - M1-008: Audited source SHA-256 recorded in the issue register. Compare full-run manifest before owner sign-off.",
             "  - M1-019: lifter_id is name-based; spelling variants cannot be linked; same-name lifters are separated only where the source added #n.",
             "  - Competition best-of attempts, not training logs; powerlifters only; self-selected population.",
             "  - Passing these checks does not validate the dataset for modelling."]
        log_rows = [
            ["1", "(whole file)", RESULTS_OUT + ", " + ATTEMPTS_OUT, "stream the pinned release CSV once; no filtering, deduplication, imputation or recoding", "specification", rows],
            ["2", "(record position)", "source_record_id", f"add '{RELEASE}:<1-based data-record number>'", "traceability to the source row", rows],
            ["3", "Name", "lifter_id", "SHA-256 of the trimmed UTF-8 Name; Name not written; no fuzzy matching", "pseudonymous identifier (M1-019)", rows - stats["blank_name"]],
            ["4", "Name + 12 attempt columns", "(removed from competition_results)", "columns moved to lift_attempts / dropped for privacy", "specification", rows],
            ["5", "all other 29 columns", "same names", "copied as text, unchanged", "preserve source values", rows],
            ["6", "Squat/Bench/Deadlift 1-4 Kg", ATTEMPTS_OUT, "unpivot populated attempt cells of applicable lifts; negative -> is_successful=false, load=absolute value; positive -> true", "specification", out_total],
            ["7", "attempt cells", "(not output)", "populated cells for lifts not applicable to the Event counted, not written", "specification", stats["non_applicable_populated"]],
            ["8", "attempt cells == 0", "is_successful", "retained, is_successful left empty; no success/failure inferred", "review required", stats["out_zero"]],
            ["9", "attempt cells (non-numeric text)", "(not output)", "counted and reported, not written; no value invented", "data integrity", stats["unparsable_attempt"]]]
        with open(tmp / LOG_OUT, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(LOG_COLUMNS)
            w.writerows(log_rows)
        (tmp / REPORT_OUT).write_text("\n".join(L) + "\n", encoding="utf-8")
        with (tmp / LOG_OUT).open(newline="", encoding="utf-8") as f:
            if list(csv.reader(f)) != [LOG_COLUMNS] + [[str(v) for v in row] for row in log_rows]:
                raise StopProcessing("Staged transformation log mismatch")
        manifest = {
            "run_id": run_id, "release": RELEASE, "implementation_version": SCRIPT_VERSION, "specification": SPEC_VERSION,
            "script_sha256": sha256_of(Path(__file__)), "mode": "full" if full else "partial",
            "source": str(src.resolve()), "output_dir": str(out), "cwd": str(Path.cwd()), "argv": argv,
            "source_sha256_before": before, "source_sha256_after": after,
            "competition_rows": res_rows, "applicable_attempt_rows": att_rows, "counts": dict(stats),
            "duplicate_counts_groups_and_excess": duplicate_counts,
            "validation": [[c, "PASS" if ok else "WARN", detail] for c, ok, detail, _ in checks],
            "outputs_sha256": {n: sha256_of(tmp / n) for n in (RESULTS_OUT, ATTEMPTS_OUT, REPORT_OUT, LOG_OUT)},
        }
        (tmp / "release_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if dry_run:
            print("\n".join(L))
    if not dry_run:
        log.info("Published run %s to %s", run_id, out)
    return checks


def main(argv=None):
    ap = argparse.ArgumentParser(description="OpenPowerlifting preprocessing (raw data is read-only)")
    ap.add_argument("--source", type=Path, default=SOURCE_FILE)
    ap.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="process to a temp folder, print the report, keep nothing")
    ap.add_argument("--hash-only", action="store_true", help="print the SHA-256 of the source CSV and exit")
    ap.add_argument("--expected-sha256", default=None, help="required for a full run (M1-008)")
    ap.add_argument("--limit-rows", type=int, default=0, help="process only the first N records (scratch tests)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        if a.hash_only:
            print(f"SHA-256  {sha256_of(a.source)}  {a.source}")
            return 0
        checks = run(a.source, a.output_dir, a.overwrite, a.dry_run, a.expected_sha256, a.limit_rows,
                     sys.argv[1:] if argv is None else argv)
    except StopProcessing as exc:
        log.error("STOPPED: %s", exc)
        return 2
    for c, ok, d, _ in checks:
        log.info("[%s] %s %s", "PASS" if ok else "WARN", c, d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
