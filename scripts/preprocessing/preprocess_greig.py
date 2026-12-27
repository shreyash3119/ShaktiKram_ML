"""
ShaktiKram_ML — Greig 2023 (Phase C, Model 1, REFERENCE-ONLY). Spec: Greig 2023 Preprocessing Specification v1.0.

Study-level aggregate meta-analysis evidence. It is NOT participant-level data and must never be turned
into participant-level training records. Licence: CC BY-NC-SA 4.0 (attribution and non-commercial /
share-alike conditions apply to anything redistributed).

Reads (read-only), from raw/Greig_2023/GREIG 2023 The accuracy of load-velocity (DATASET)/ :
    GREIG 2023 Meta-analysis data aggregate OSF.csv        (study-level SEE results)
    GREIG 2023 Supplementary file1.xlsx                    (screening / exclusion metadata)
    README, protocol, supplementary files 2-4, R scripts   (copied byte-for-byte as source documentation)
Writes -> datasets/progress_tracking/processed/Greig_2023/ :
    greig_meta_analysis_results.csv, greig_study_screening_metadata.csv, greig_supplementary_evidence/,
    greig_preprocessing_report.txt, greig_transformation_log.csv

Values are copied as text, unchanged. `Mean.Pred.Act` is NOT renamed and NOT treated as `Criterion.Mean` (M1-007).
The IPD file `Meta_Data_Update.csv` is not part of the package and is never reconstructed (M1-006).

    python preprocess_greig.py --dry-run | --output-dir D:\\scratch\\greig | (final) | --overwrite
"""
import argparse, csv, hashlib, logging, math, json, shutil, sys, tempfile, uuid
from contextlib import closing, contextmanager
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from openpyxl import load_workbook

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = (PROJECT_ROOT / "datasets" / "progress_tracking" / "raw" / "Greig_2023"
           / "GREIG 2023 The accuracy of load-velocity (DATASET)")
AGG_NAME = "GREIG 2023 Meta-analysis data aggregate OSF.csv"
SCREEN_NAME = "GREIG 2023 Supplementary file1.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "datasets" / "progress_tracking" / "processed" / "Greig_2023"

RESULTS_OUT = "greig_meta_analysis_results.csv"
SCREEN_OUT = "greig_study_screening_metadata.csv"
EVIDENCE_DIR = "greig_supplementary_evidence"
REPORT_OUT = "greig_preprocessing_report.txt"
LOG_OUT = "greig_transformation_log.csv"
OUTPUT_ITEMS = (RESULTS_OUT, SCREEN_OUT, EVIDENCE_DIR, REPORT_OUT, LOG_OUT, "release_manifest.json")
LOG_COLUMNS = ["source_file", "source_field", "action", "reason", "affected_rows"]

SCRIPT_ID, SCRIPT_VERSION, SPEC_VERSION = "scripts/preprocessing/preprocess_greig.py", "0.1.2", "Greig 2023 Preprocessing Specification v1.0"
EXPECTED_AGG_HEADERS = [
    'Model',
    'Author',
    'Covidence.identifier',
    'Study',
    'Mean.Pred.Act',
    'Exercise',
    'Modality',
    'Data.source',
    'SEE.Est',
    'SEE_Percentage',
    'SEE_Percentage_Variance',
    'SEE_Var',
]
EXPECTED_SCREEN_HEADERS = [
    'Covidence identifier ',
    'Year',
    'Author ',
    'Study.Title',
    'Study design ',
    'Population',
    'Context',
    'Index.test ',
    'Reference.Test',
    'Target.Variable',
    'Primary exclusion reason ',
    'Exclusion comment ',
]          # compared after trimming; original spelling is written unchanged
EXPECTED_AGG_ROWS, EXPECTED_SCREEN_ROWS = 107, 78
NUMERIC_COLUMNS = ["Mean.Pred.Act", "SEE.Est", "SEE_Percentage", "SEE_Percentage_Variance", "SEE_Var"]
EXPECTED_MISSING = {"Mean.Pred.Act": 6, "SEE_Percentage": 13, "SEE_Percentage_Variance": 13}


def is_aggregate_missing(column, value):
    return not value.strip() or (column in EXPECTED_MISSING and value == "NA")


CANDIDATE_DUP_KEY = ["Covidence.identifier", "Model", "Exercise", "Modality", "Data.source"]  # reporting only
EVIDENCE_FILES = (
    "README.txt", "GREIG 2023 Load-velocity meta-analysis protocol OSF.pdf",
    "GREIG 2023 Supplementary file2.docx", "GREIG 2023 Supplementary file3.docx",
    "GREIG 2023 Supplementary file4.docx", "Code for analyses/One Stage IPD LG V3.R",
    "Code for analyses/Two stage meta-analysis script LG V4.R",
)

log = logging.getLogger("preprocess_greig")


class StopProcessing(Exception):
    pass


def sha256_of(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        raise StopProcessing("Unexpected boolean cell")
    if isinstance(v, float):
        s = repr(v)
        if float(s) != v:
            raise StopProcessing(f"Round-trip failure for {v!r}")
        return s
    if isinstance(v, datetime):
        return v.isoformat()
    return str(v)


def read_aggregate(path):
    for enc in ("utf-8-sig", "cp1252"):
        try:
            with open(path, newline="", encoding=enc) as f:
                rows = list(csv.reader(f))
            break
        except UnicodeDecodeError:
            continue
    else:
        raise StopProcessing(f"Cannot decode {path.name}")
    if not rows:
        raise StopProcessing(f"Empty aggregate file: {path}")
    header, data = rows[0], rows[1:]
    if header != EXPECTED_AGG_HEADERS:
        raise StopProcessing(f"{path.name}: header mismatch: {header} vs {EXPECTED_AGG_HEADERS}")
    bad = [i + 2 for i, r in enumerate(data) if len(r) != len(header)]
    if bad:
        raise StopProcessing(f"{path.name}: rows with wrong field count: {bad[:5]}")
    return enc, header, data


def read_screening(path):
    with closing(load_workbook(path, read_only=True, data_only=True)) as wb:
        if len(wb.sheetnames) != 1:
            raise StopProcessing(f"{path.name}: expected one sheet, found {wb.sheetnames}")
        ws = wb[wb.sheetnames[0]]
        it = ws.iter_rows(values_only=True)
        header = list(next(it))
        while header and header[-1] is None:
            header.pop()
        if [str(h).strip() for h in header] != [h.strip() for h in EXPECTED_SCREEN_HEADERS]:
            raise StopProcessing(f"{path.name}: header mismatch: {header}")
        rows = []
        for r in it:
            if any(v is not None for v in r[len(header):]):
                raise StopProcessing("Non-empty screening cell outside the specified schema")
            r = list(r[:len(header)])
            if all(v is None or str(v).strip() == "" for v in r):
                continue
            rows.append(r)
        return ws.title, header, rows


def copy_evidence(raw_dir, dest):
    copied = []
    for name in EVIDENCE_FILES:
        p = raw_dir / name
        target = dest / p.relative_to(raw_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target)
        if sha256_of(p) != sha256_of(target):
            raise StopProcessing(f"Copy verification failed: {p.name}")
        copied.append(str(p.relative_to(raw_dir)))
    return copied


def read_csv_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.reader(f)
        return [r for r in rd]


def write_csv(path, header, rows, raw_text=False):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow(r if raw_text else [fmt(x) for x in r])


@contextmanager
def release_stage(output_dir, overwrite, dry_run):
    """Use a private staging directory and serialize replacement of an owned release."""
    if dry_run:
        with tempfile.TemporaryDirectory(prefix="greig-") as scratch:
            yield Path(scratch)
        return
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    lock = output_dir.with_name("." + output_dir.name + ".lock")
    with lock.open("x"):
        pass
    try:
        if output_dir.is_symlink() or output_dir.is_junction() or (output_dir.exists() and not output_dir.is_dir()):
            raise StopProcessing(f"Invalid destination: {output_dir}")
        existing = list(output_dir.iterdir()) if output_dir.exists() else []
        if existing and (not overwrite or any(p.is_symlink() or p.is_junction()
                                              or p.name not in OUTPUT_ITEMS
                                              or (p.is_dir() != (p.name == EVIDENCE_DIR))
                                              for p in existing)):
            raise StopProcessing(f"Destination contains existing or unrelated files: {output_dir}")
        evidence = output_dir / EVIDENCE_DIR
        if evidence.is_dir():
            allowed = set(EVIDENCE_FILES) | {"Code for analyses"}
            for item in evidence.rglob("*"):
                if (item.is_symlink() or item.is_junction() or item.relative_to(evidence).as_posix() not in allowed
                        or (item.is_dir() != (item.relative_to(evidence).as_posix() == "Code for analyses"))):
                    raise StopProcessing(f"Unrelated evidence at destination: {item}")
        with tempfile.TemporaryDirectory(dir=output_dir.parent, prefix=".greig-") as scratch:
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


def run(raw_dir, output_dir, overwrite, dry_run, argv=None):
    run_id = str(uuid.uuid4())
    agg_p, scr_p = raw_dir / AGG_NAME, raw_dir / SCREEN_NAME
    inputs = [agg_p, scr_p, *(raw_dir / name for name in EVIDENCE_FILES)]
    for p in inputs:
        if not p.is_file():
            raise StopProcessing(f"Missing input: {p}")
    out = output_dir.resolve()
    if ("raw" in {x.lower() for x in out.parts} or out.is_relative_to(raw_dir.resolve())
            or raw_dir.resolve().is_relative_to(out)):
        raise StopProcessing(f"Output must not be inside a raw folder: {out}")
    existing = [f for f in OUTPUT_ITEMS if (output_dir / f).exists()]
    if existing and not overwrite and not dry_run:
        raise StopProcessing("Refusing to overwrite without --overwrite: " + ", ".join(existing))
    before = {p: sha256_of(p) for p in inputs}
    enc, agg_header, agg_rows = read_aggregate(agg_p)
    sheet, scr_header, scr_rows = read_screening(scr_p)
    miss = {h: sum(is_aggregate_missing(h, r[i]) for r in agg_rows) for i, h in enumerate(agg_header)}
    unparsable = {}
    for c in NUMERIC_COLUMNS:
        i = agg_header.index(c)
        n = 0
        for r in agg_rows:
            if not is_aggregate_missing(c, r[i]):
                try:
                    if not math.isfinite(float(r[i])):
                        n += 1
                except ValueError:
                    n += 1
        unparsable[c] = n
    ki = [agg_header.index(k) for k in CANDIDATE_DUP_KEY]
    keys = Counter(tuple(r[i] for i in ki) for r in agg_rows)
    cand = sum(1 for v in keys.values() if v > 1)
    exact = sum(1 for v in Counter(tuple(r) for r in agg_rows).values() if v > 1)
    studies = len({r[agg_header.index("Covidence.identifier")] for r in agg_rows})
    cats = {c: dict(Counter(r[agg_header.index(c)] for r in agg_rows)) for c in ("Model", "Exercise", "Modality", "Data.source") if c in agg_header}
    scr_miss = {str(h).strip(): sum(1 for r in scr_rows if r[i] is None or str(r[i]).strip() == "") for i, h in enumerate(scr_header)}
    checks = [("V02", True, "headers match the specification (aggregate exact; screening compared after trimming)", False),
              ("V03", len(agg_rows) == EXPECTED_AGG_ROWS, f"aggregate rows {len(agg_rows)} (observed: {EXPECTED_AGG_ROWS})", False),
              ("V04", len(scr_rows) == EXPECTED_SCREEN_ROWS, f"screening rows {len(scr_rows)} (observed: {EXPECTED_SCREEN_ROWS})", False),
              ("V05", not any(unparsable.values()), f"non-numeric text in numeric columns: {unparsable}", False)]
    checks.extend([
        ("V06", all(miss[k] == n for k, n in EXPECTED_MISSING.items()) and exact == 0,
         f"Audited outcome missingness and exact duplicate groups: {miss}, {exact}", False),
        ("V07", cats["Exercise"] == {"Bench Press": 46, "Squat": 35, "Deadlift": 24, "Power clean": 2}
         and cats["Modality"] == {"Free-weight": 90, "Smith": 17}
         and cats["Data.source"] == {"Author": 61, "Digitised": 46},
         f"Audited category counts: {cats}", False),
    ])
    failed = [f"{c}: {detail}" for c, ok, detail, _ in checks if not ok]
    if failed:
        raise StopProcessing("Validation failed: " + "; ".join(failed))
    log_rows = [
        [AGG_NAME, "all 12 columns", "copied as text, unchanged, original order", "study-level data preserved as supplied", len(agg_rows)],
        [AGG_NAME, "Mean.Pred.Act", "NOT renamed and NOT equated with Criterion.Mean", "equivalence unconfirmed (M1-007)", len(agg_rows)],
        [AGG_NAME, "Covidence.identifier", "study identifiers preserved; no participant records created", "reference-only, study-level evidence", len(agg_rows)],
        [AGG_NAME, "missing values", "reported, not imputed", "no unsupported imputation", sum(miss.values())],
        [AGG_NAME, "candidate duplicate key " + "+".join(CANDIDATE_DUP_KEY), "REPORTED only; nothing removed", "no unsupported deduplication", cand],
        [AGG_NAME, "exact duplicate rows", "REPORTED only; nothing removed", "no unsupported deduplication", exact],
        [SCREEN_NAME, "all columns", "copied unchanged with original header spelling; kept separate from the results", "screening metadata is not results data", len(scr_rows)],
        ["README, protocol, supplements 2-4, R scripts", "files", "copied byte-for-byte with SHA-256 verification", "source documentation; CC BY-NC-SA 4.0 attribution preserved", 0],
        ["Meta_Data_Update.csv", "(absent)", "individual-participant file not in the package; not reconstructed", "M1-006", 0]]
    L = ["ShaktiKram_ML \u2014 Greig 2023 preprocessing report (REFERENCE-ONLY, study-level)", "=" * 70,
         f"Run ID: {run_id}", f"Script: {SCRIPT_ID} v{SCRIPT_VERSION}   Specification: {SPEC_VERSION}",
         f"Processed at (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}", "",
         "Licence: CC BY-NC-SA 4.0 (README). Dataset DOI 10.17605/OSF.IO/6DXP5; cite Greig, Aspe, Hall, Comfort, Cooper and Swinton (2023).",
         "", "INPUTS (read-only)"]
    for p in (agg_p, scr_p):
        L.append(f"  {p}\n    SHA-256: {before[p]}")
    L += [f"  Aggregate CSV encoding used: {enc}; screening sheet: {sheet!r}", "",
          "COUNTS", f"  Aggregate: {len(agg_rows)} rows x {len(agg_header)} columns -> {len(agg_rows)} rows; distinct Covidence identifiers: {studies}",
          f"  Screening metadata: {len(scr_rows)} rows x {len(scr_header)} columns -> {len(scr_rows)} rows",
          f"  Duplicates (reported, not removed): candidate-key {cand}; exact {exact}", "",
          "MISSING VALUES (aggregate)", "  " + (str({k: v for k, v in miss.items() if v}) or "none"),
          "MISSING VALUES (screening)", "  " + (str({k: v for k, v in scr_miss.items() if v}) or "none"), "",
          "CATEGORY COUNTS (aggregate)"] + [f"  {k}: {v}" for k, v in cats.items()]
    L += ["", "KNOWN LIMITATIONS AND UNRESOLVED ISSUES",
          "  - Study-level aggregate data; it cannot train a participant-level model.",
          "  - Whether Mean.Pred.Act equals Criterion.Mean is unconfirmed (M1-007).",
          "  - The README lists the aggregate file as xlsx; the supplied file is a CSV (M1-020).",
          "  - The participant-level file Meta_Data_Update.csv is not available (M1-006)."]
    with release_stage(output_dir, overwrite, dry_run) as tmp:
        write_csv(tmp / RESULTS_OUT, agg_header, agg_rows, raw_text=True)
        write_csv(tmp / SCREEN_OUT, scr_header, scr_rows)
        if read_csv_rows(tmp / RESULTS_OUT) != [agg_header, *agg_rows] or read_csv_rows(tmp / SCREEN_OUT) != [scr_header, *([fmt(x) for x in r] for r in scr_rows)]:
            raise StopProcessing("Staged outputs do not equal the source rows; nothing published")
        copied = copy_evidence(raw_dir, tmp / EVIDENCE_DIR)
        log_rows[7][4] = len(copied)
        L += ["", f"SUPPLEMENTARY EVIDENCE COPIED ({len(copied)} files, hashes verified):"] + [f"  {c}" for c in copied]
        if any(len(r) != len(LOG_COLUMNS) for r in log_rows):
            raise StopProcessing("Transformation log rows do not match its schema")
        write_csv(tmp / LOG_OUT, LOG_COLUMNS, log_rows)
        if read_csv_rows(tmp / LOG_OUT) != [LOG_COLUMNS, *([str(x) for x in r] for r in log_rows)]:
            raise StopProcessing("Transformation log failed staged read-back")
        if any(sha256_of(p) != before[p] for p in inputs):
            raise StopProcessing("Source package changed during staging")
        if any(sha256_of(tmp / EVIDENCE_DIR / n) != before[raw_dir / n] for n in EVIDENCE_FILES):
            raise StopProcessing("Evidence differs from the original package")
        checks.append(("V08", True, "Staged schemas, rows, order, transformation log and seven evidence files verified", False))
        checks.insert(0, ("V01", True, "All nine source SHA-256 hashes unchanged after staging", False))
        L += ["", "VALIDATION"] + [f"  [PASS] {c}: {d}" for c, _, d, _ in checks]
        (tmp / REPORT_OUT).write_text("\n".join(L) + "\n", encoding="utf-8")
        manifest = {
            "run_id": run_id, "implementation_version": SCRIPT_VERSION, "specification": SPEC_VERSION,
            "cwd": str(Path.cwd()), "argv": argv, "raw_dir": str(raw_dir.resolve()), "output_dir": str(out),
            "source_sha256": {p.relative_to(raw_dir).as_posix(): h for p, h in before.items()},
            "aggregate_rows": len(agg_rows), "screening_rows": len(scr_rows), "evidence_files": len(copied),
            "validation": [{"check": c, "status": "PASS", "detail": d} for c, _, d, _ in checks],
            "outputs_sha256": {p.relative_to(tmp).as_posix(): sha256_of(p) for p in tmp.rglob("*") if p.is_file()},
        }
        (tmp / "release_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if dry_run:
            print("\n".join(L))
    if not dry_run:
        log.info("Published run %s to %s", run_id, out)
    return checks


def main(argv=None):
    ap = argparse.ArgumentParser(description="Greig 2023 preprocessing (reference-only; raw data is read-only)")
    ap.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    ap.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        checks = run(a.raw_dir, a.output_dir, a.overwrite, a.dry_run, sys.argv[1:] if argv is None else argv)
    except StopProcessing as exc:
        log.error("STOPPED: %s", exc)
        return 2
    for c, ok, d, _ in checks:
        log.info("[%s] %s %s", "PASS" if ok else "WARN", c, d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
