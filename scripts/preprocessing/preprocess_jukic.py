"""
ShaktiKram_ML — Jukic 2023 (Phase C, Model 1). Spec: Jukic 2023 Preprocessing Specification v1.1.

Reads (read-only): datasets/progress_tracking/raw/Jukic_2023/Datasets/Dataset.xlsx and Correlations.xlsx
Writes: jukic_repetition_data.csv, jukic_velocity_loss_analysis.csv, jukic_preprocessing_report.txt,
        jukic_transformation_log.csv, release_manifest.json ->  datasets/progress_tracking/processed/Jukic_2023/

Preservation only: all rows, columns, headers, order, IDs, codes and numeric precision are kept as supplied.
No unit assignment, no recoding of QRIR/Qexp/Qreps/Qload, no recalculation of 1RM/BM, Day.1RM or
Day.Perc.1RM, no imputation, deduplication or merging of the two sheets. `Analyses code.R` is never run.

    python preprocess_jukic.py --dry-run
    python preprocess_jukic.py --output-dir D:\\scratch\\jukic
    python preprocess_jukic.py                  # final location (refuses if outputs exist; --overwrite replaces)
"""
import argparse, csv, hashlib, json, logging, math, shutil, sys, tempfile, uuid
from contextlib import closing, contextmanager
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from openpyxl import load_workbook

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "datasets" / "progress_tracking" / "raw" / "Jukic_2023"
DATASET_FILE = RAW_DIR / "Datasets" / "Dataset.xlsx"
CORRELATIONS_FILE = RAW_DIR / "Datasets" / "Correlations.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "datasets" / "progress_tracking" / "processed" / "Jukic_2023"

DATA_OUT = "jukic_repetition_data.csv"
CORR_OUT = "jukic_velocity_loss_analysis.csv"
REPORT_OUT = "jukic_preprocessing_report.txt"
LOG_OUT = "jukic_transformation_log.csv"
OUTPUT_FILES = (DATA_OUT, CORR_OUT, REPORT_OUT, LOG_OUT, "release_manifest.json")
LOG_COLUMNS = ["source_file", "source_column", "rule", "affected_rows", "outcome"]

SCRIPT_ID, SCRIPT_VERSION, SPEC_VERSION = "scripts/preprocessing/preprocess_jukic.py", "0.1.1", "Jukic 2023 Preprocessing Specification v1.1"
EXPECTED_DATA_HEADERS = [
    'ID',
    'Sex',
    'BM',
    'BH',
    '1RM/BM',
    'Day',
    'Protocol',
    'Set.Type',
    'Weight',
    'Set',
    'Trial',
    'Rep',
    'Day.1RM',
    'Day.Perc.1RM',
    'RIGHT.GYM.MV',
    'RIGHT.GYM.PV',
    'Conscientiousness',
    'Emotional Stability',
    'VL',
    'QRIR',
    'Qexp',
    'Qreps',
    'Qload',
]
EXPECTED_CORR_HEADERS = [
    'ID',
    'Sex',
    'BM',
    'BH',
    '1RM/BM',
    'Day',
    'Protocol',
    'Set.Type',
    'max_velocity',
    'velocity_last',
    'total_velocity_loss',
    'velocity_reps_percentage',
    'max_reps',
    'rep_percentage',
    'VL',
    'max_rep_vl_range',
]
EXPECTED_ROWS = {"data": 2601, "corr": 602}          # observed in the supplied versions (mandatory for this release)
EXPECTED_PARTICIPANTS = 46
KEY_COLUMNS = ["ID", "Day", "Set.Type", "Set", "Trial", "Rep"]   # candidate key, used only to REPORT duplicates
CATEGORY_COLUMNS = ["Sex", "Day", "Protocol", "Set.Type", "VL", "QRIR", "Qexp", "Qreps", "Qload"]
UNIT_UNDOCUMENTED = ["BM", "BH", "Weight", "Day.1RM"]            # M1-002: units not documented
CODES_UNDOCUMENTED = ["QRIR", "Qexp", "Qreps", "Qload"]          # M1-003/M1-013: codebook not provided

log = logging.getLogger("preprocess_jukic")


class StopProcessing(Exception):
    pass


def sha256_of(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def is_blank(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        raise StopProcessing("Unexpected boolean cell")
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        s = repr(v)
        if float(s) != v:
            raise StopProcessing(f"Round-trip failure for {v!r}")
        return s
    if isinstance(v, datetime):
        return v.isoformat()
    return str(v)


def read_single_sheet(path, expected_headers, sheet):
    with closing(load_workbook(path, read_only=True, data_only=True)) as wb:
        if wb.sheetnames != [sheet]:
            raise StopProcessing(f"{path.name}: expected {sheet!r}, found {wb.sheetnames}")
        return read_records(wb[sheet], expected_headers)


def read_records(ws, expected_headers):
    it = ws.iter_rows(values_only=True)
    header = list(next(it, ()))
    while header and header[-1] is None:
        header.pop()
    if header != expected_headers:
        diffs = [(i + 1, h, e) for i, (h, e) in enumerate(zip(header, expected_headers)) if h != e]
        raise StopProcessing(f"{ws.title}: header mismatch ({len(header)} vs {len(expected_headers)} columns): {diffs[:5]}")
    rows, locators, blank = [], [], 0
    for locator, r in enumerate(it, 2):
        if any(not is_blank(v) for v in r[len(expected_headers):]):
            raise StopProcessing(f"{ws.title}:{locator}: populated field outside approved schema")
        r = list(r)[:len(expected_headers)]
        r += [None] * (len(expected_headers) - len(r))
        if all(is_blank(v) for v in r):
            blank += 1
            continue
        rows.append(r)
        locators.append(locator)
    return ws.title, rows, blank, locators


def profile(headers, rows):
    """Descriptive statistics only; nothing is changed."""
    miss = {h: sum(1 for r in rows if is_blank(r[i])) for i, h in enumerate(headers)}
    cats = {c: dict(Counter(fmt(r[headers.index(c)]) for r in rows)) for c in CATEGORY_COLUMNS if c in headers}
    rng = {}
    for i, h in enumerate(headers):
        vals = [r[i] for r in rows if not is_blank(r[i])]
        if vals and all(is_num(v) for v in vals):
            rng[h] = (min(vals), max(vals))
    ids = [fmt(r[0]) for r in rows]
    sex_i = headers.index("Sex")
    sex_by_id = {}
    for r in rows:
        sex_by_id.setdefault(fmt(r[0]), set()).add(fmt(r[sex_i]))
    key_idx = [headers.index(k) for k in KEY_COLUMNS if k in headers]
    keys = Counter(tuple(fmt(r[i]) for i in key_idx) for r in rows) if len(key_idx) == len(KEY_COLUMNS) else Counter()
    exact = Counter(tuple(fmt(v) for v in r) for r in rows)
    return dict(miss=miss, cats=cats, rng=rng, ids=set(ids), rows_per_id=Counter(ids),
               sex_conflicts=[i for i, s in sex_by_id.items() if len(s) > 1],
               sex_unique=Counter(next(iter(s)) for s in sex_by_id.values() if len(s) == 1),
               key_dups=sum(1 for v in keys.values() if v > 1), exact_dups=sum(1 for v in exact.values() if v > 1))


def read_csv_rows(path, header):
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.reader(f)
        if next(rd, None) != header:
            raise StopProcessing(f"{path.name}: staged header mismatch")
        return [r for r in rd]


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow([fmt(x) for x in r])


@contextmanager
def release_stage(output_dir, overwrite, dry_run):
    """Use a private staging directory and serialize replacement of an owned release."""
    if dry_run:
        with tempfile.TemporaryDirectory(prefix="jukic-") as scratch:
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
        with tempfile.TemporaryDirectory(dir=output_dir.parent, prefix=".jukic-") as scratch:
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


def run(raw_data, raw_corr, output_dir, overwrite, dry_run, argv=None):
    for p in (raw_data, raw_corr):
        if not p.is_file():
            raise StopProcessing(f"Missing input: {p}")
    out = output_dir.resolve()
    if ("raw" in {x.lower() for x in out.parts} or
            any(out.is_relative_to(p.parent.resolve()) or p.resolve().is_relative_to(out) for p in (raw_data, raw_corr))):
        raise StopProcessing(f"Output must not be inside a raw folder: {out}")
    existing = [f for f in OUTPUT_FILES if (output_dir / f).exists()]
    if existing and not overwrite and not dry_run:
        raise StopProcessing("Refusing to overwrite without --overwrite: " + ", ".join(existing))
    before = {p: sha256_of(p) for p in (raw_data, raw_corr)}
    sheet_d, rows_d, blank_d, loc_d = read_single_sheet(raw_data, EXPECTED_DATA_HEADERS, "dataset")
    sheet_c, rows_c, blank_c, loc_c = read_single_sheet(raw_corr, EXPECTED_CORR_HEADERS, "correlations")
    pd_, pc = profile(EXPECTED_DATA_HEADERS, rows_d), profile(EXPECTED_CORR_HEADERS, rows_c)
    after = {p: sha256_of(p) for p in (raw_data, raw_corr)}
    checks = [
        ("V01", before == after, "raw workbooks unchanged (SHA-256 before == after)", False),
        ("V02", True, f"headers match the specification: {len(EXPECTED_DATA_HEADERS)} and {len(EXPECTED_CORR_HEADERS)} columns, original order", False),
        ("V03", len(rows_d) == EXPECTED_ROWS["data"], f"Dataset rows {len(rows_d)} (observed in supplied version: {EXPECTED_ROWS['data']})", False),
        ("V04", len(rows_c) == EXPECTED_ROWS["corr"], f"Correlations rows {len(rows_c)} (observed: {EXPECTED_ROWS['corr']})", False),
        ("V05", len(pd_["ids"]) == EXPECTED_PARTICIPANTS and not pd_["miss"]["ID"], f"unique participant IDs in Dataset: {len(pd_['ids'])} (observed: {EXPECTED_PARTICIPANTS})", False),
        ("V06", not pd_["sex_conflicts"] and not pc["sex_conflicts"], f"each ID has a single Sex value; conflicts: {pd_['sex_conflicts'][:5] + pc['sex_conflicts'][:5]}", True),
        ("V07", pc["ids"] == pd_["ids"] and not pc["miss"]["ID"], f"Correlations IDs {len(pc['ids'])}; not in Dataset: {sorted(pc['ids'] - pd_['ids'])[:5]}", False),
        ("V08", blank_d == 0 and blank_c == 0, f"completely blank rows skipped: Dataset {blank_d}, Correlations {blank_c}", True),
    ]
    # Unexpected values are retained with their Excel locators for review.
    labels = {"Sex": {"male", "female"}, "Day": {"Day 1", "Day 2"}, "Protocol": {"RTF"},
              "Set.Type": {"RTF70", "RTF80", "RTF90"},
              "VL": set("VL0 VL<5 VL5 VL10 VL15 VL20 VL25 VL30 VL35 VL40 VL45 VL50 VL55 VL60≥".split())}
    anomalies = []
    for path, cols, records, locs in ((raw_data, EXPECTED_DATA_HEADERS, rows_d, loc_d),
                                       (raw_corr, EXPECTED_CORR_HEADERS, rows_c, loc_c)):
        for idx, record in zip(locs, records):
            for col, value in zip(cols, record):
                if not is_blank(value):
                    unexpected = value not in labels[col] if col in labels else not is_num(value)
                    if unexpected:
                        anomalies.append([path.name, col, f"Excel row {idx}: unexpected value {value!r}", 1, "retained"])
    checks.append(("V09", not anomalies, f"Unexpected category or numeric values: {len(anomalies)}", True))
    failed = [c for c in checks if not c[1] and not c[3]]
    if failed:
        raise StopProcessing("Validation failed: " + "; ".join(f"{c[0]} {c[2]}" for c in failed))
    n_d, n_c = len(rows_d), len(rows_c)
    log_rows = [
        [raw_data.name, "all 23 columns", "retain all rows, columns, headers and order unchanged", n_d, "written to " + DATA_OUT],
        [raw_corr.name, "all 16 columns", "retain all rows, columns, headers and order unchanged; kept separate from the repetition data", n_c, "written to " + CORR_OUT],
        [raw_data.name, "ID", "participant IDs preserved exactly", n_d, "unchanged"],
        [raw_data.name, ", ".join(UNIT_UNDOCUMENTED), "units not documented (M1-002): no unit assigned, converted or used", n_d, "unchanged"],
        [raw_data.name, ", ".join(CODES_UNDOCUMENTED), "numeric codes preserved; no decoding (M1-003, M1-013)", n_d, "unchanged"],
        [raw_data.name, "1RM/BM, Day.1RM, Day.Perc.1RM", "source values preserved; not recalculated", n_d, "unchanged"],
        [raw_data.name, "VL", "source labels preserved; no derived numeric VL field created", n_d, "unchanged"],
        [raw_data.name, "Day, Day.1RM", "preserved as supplied; meaning unresolved (M1-014)", n_d, "unchanged"],
        [raw_data.name, "candidate key " + "+".join(KEY_COLUMNS), "duplicate key combinations REPORTED only", pd_["key_dups"], "no rows removed"],
        [raw_data.name, "all columns", "exact duplicate rows REPORTED only", pd_["exact_dups"], "no rows removed"],
        [raw_data.name, "missing values", "reported, not imputed", sum(pd_["miss"].values()), "unchanged"],
        [raw_corr.name, "missing values", "reported, not imputed", sum(pc["miss"].values()), "unchanged"],
    ]
    log_rows.extend(anomalies)
    run_id = str(uuid.uuid4())
    L = [f"Run ID: {run_id}", "ShaktiKram_ML \u2014 Jukic 2023 preprocessing report", "=" * 70,
         f"Script: {SCRIPT_ID} v{SCRIPT_VERSION}   Specification: {SPEC_VERSION}",
         f"Processed at (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}", "", "INPUTS (read-only)"]
    for p in (raw_data, raw_corr):
        L.append(f"  {p}\n    SHA-256 before: {before[p]}\n    SHA-256 after : {after[p]}")
    L += [f"  Sheets: {sheet_d!r} (Dataset), {sheet_c!r} (Correlations)", "",
          "COUNTS", f"  Dataset: {n_d} rows x {len(EXPECTED_DATA_HEADERS)} columns -> {n_d} rows (excluded: 0)",
          f"  Correlations: {n_c} rows x {len(EXPECTED_CORR_HEADERS)} columns -> {n_c} rows (excluded: 0)",
          f"  Participants: Dataset {len(pd_['ids'])}, Correlations {len(pc['ids'])}; Sex per unique ID (Dataset): {dict(pd_['sex_unique'])}",
          f"  Rows per ID (Dataset), min/max: {min(pd_['rows_per_id'].values())}/{max(pd_['rows_per_id'].values())}",
          f"  Duplicates (reported, not removed): candidate-key combinations {pd_['key_dups']}; exact duplicate rows {pd_['exact_dups']}", "",
          f"  Correlations exact duplicate groups (retained): {pc['exact_dups']}",
          "MISSING VALUES (Dataset)", "  " + (str({k: v for k, v in pd_["miss"].items() if v}) or "none"),
          "MISSING VALUES (Correlations)", "  " + (str({k: v for k, v in pc["miss"].items() if v}) or "none"), "",
          "CATEGORY COUNTS (Dataset; codes are preserved, not decoded)"]
    for k, v in pd_["cats"].items():
        L.append(f"  {k}: {v}")
    L += ["NUMERIC RANGES (Dataset, units undocumented)"] + [f"  {k}: {v}" for k, v in pd_["rng"].items()]
    L += ["", "VALIDATION"] + [f"  [{'PASS' if ok else 'WARN'}] {c}: {d}" for c, ok, d, _ in checks]
    L += ["", "KNOWN LIMITATIONS AND UNRESOLVED ISSUES",
          "  - Units of BM, BH, Weight and Day.1RM are not documented (M1-002).",
          "  - Numeric meanings of QRIR, Qexp, Qreps and Qload are unknown; the paper's category boundaries are inconsistent (M1-003, M1-013).",
          "  - Day numbering and Day.1RM are not defined (M1-014).  - OSF data licence unverified (M1-015).",
          "  - Passing these checks does not validate the dataset for modelling."]
    with release_stage(output_dir, overwrite, dry_run) as tmp:
        write_csv(tmp / DATA_OUT, EXPECTED_DATA_HEADERS, rows_d)
        write_csv(tmp / CORR_OUT, EXPECTED_CORR_HEADERS, rows_c)
        write_csv(tmp / LOG_OUT, LOG_COLUMNS, log_rows)
        for fname, header, source in ((DATA_OUT, EXPECTED_DATA_HEADERS, rows_d),
                                      (CORR_OUT, EXPECTED_CORR_HEADERS, rows_c), (LOG_OUT, LOG_COLUMNS, log_rows)):
            if any(len(r) != len(header) for r in source) or read_csv_rows(tmp / fname, header) != [[fmt(v) for v in r] for r in source]:
                raise StopProcessing(f"{fname}: staged schema or values differ from source")
        if before != {p: sha256_of(p) for p in before}:
            raise StopProcessing("Input workbooks changed during staging")
        L.append("Staged headers, row order, precision and transformation log: PASS")
        (tmp / REPORT_OUT).write_text("\n".join(L) + "\n", encoding="utf-8")
        manifest = {
            "run_id": run_id, "utc": datetime.now(timezone.utc).isoformat(), "script_version": SCRIPT_VERSION,
            "specification": SPEC_VERSION, "script_sha256": sha256_of(Path(__file__)), "cwd": str(Path.cwd()),
            "argv": argv, "dry_run": dry_run, "output_dir": str(out),
            "inputs_sha256_before_and_after": {str(p.resolve()): h for p, h in before.items()},
            "outputs_sha256": {n: sha256_of(tmp / n) for n in (DATA_OUT, CORR_OUT, LOG_OUT, REPORT_OUT)},
            "staged_csv_roundtrip": "PASS",
            "validation": [[c, "PASS" if ok else "WARN", detail] for c, ok, detail, _ in checks],
            "counts": {"data": n_d, "correlations": n_c, "participants": len(pd_["ids"]), "log": len(log_rows)},
            "unit_status": "undocumented_in_supplied_materials", "codebook_status": "not_provided",
            "lineage": {"convention": "Element 0 identifies the Excel row for CSV row 2 (header = row 1).",
                        DATA_OUT: {"source": raw_data.name, "sheet": sheet_d, "excel_rows": loc_d},
                        CORR_OUT: {"source": raw_corr.name, "sheet": sheet_c, "excel_rows": loc_c}},
        }
        (tmp / "release_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if dry_run:
            print("\n".join(L))
    if not dry_run:
        log.info("Published run %s to %s", run_id, out)
    return checks


def main(argv=None):
    ap = argparse.ArgumentParser(description="Jukic 2023 preprocessing (raw data is read-only)")
    ap.add_argument("--raw-dir", type=Path, default=RAW_DIR / "Datasets")
    ap.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="run everything, print the report, write nothing permanent")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        checks = run(a.raw_dir / "Dataset.xlsx", a.raw_dir / "Correlations.xlsx", a.output_dir, a.overwrite, a.dry_run,
                     sys.argv[1:] if argv is None else argv)
    except (StopProcessing, OSError) as exc:
        log.error("STOPPED: %s", exc)
        return 2
    for c, ok, d, _ in checks:
        log.info("[%s] %s %s", "PASS" if ok else "WARN", c, d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
