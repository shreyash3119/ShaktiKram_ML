"""Stage the complete Rancho Bernardo DIB4 wide table for Model 4 Phase C."""
import csv
import platform
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zipfile import BadZipFile

import openpyxl
from openpyxl.utils import get_column_letter

from model4_common import ROOT, arguments, publish, require, sha256, tree_files, write_csv, write_json
from preprocess_colombian import native_value
from preprocess_northampton_12week import numeric_tokens

DATASET = "Rancho_Bernardo"
ROLE = "Supplementary"
FILE = "DIB4.xlsx"
SHEET = "DIB4"
TABLE = "staging/DIB4.csv"
VERSION = "0.1.1"
SPEC = "Rancho Bernardo v1.2 / Model 4 handoff v1.2 and owner staging approval"
SOURCE_HASH = "0a5f575409b6637e9c4128d4e7e3f7400a23db67587ef3040d316372e9c8d194"
LOC = ("dataset", "role", "source_file", "source_sheet", "source_row")
N = 1466

# Explicit inventory, in original order. Classifications follow the revision addendum;
# spelling and case do not establish equivalence between measures at different visits.
BASELINE = """SubjNo sex diabetes hbp cancer bypass alcfreq v7weight V7height v7stroke
smoker v7age V7bmi v7handed v7pain_h v7surg_h""".split()
VISIT = """v7singst v8singst v9singst v10singst v7limp v8limp
v7tandem v8tandem v9tandem v10tandem v8up_go_av v9up_go_av v10up_go_av
v7grip v8grip v9grip v10grip stleanV7 stleanV8 stleanV9 stleanV10
totfatV8 totfatV9 totfatV10 tr_fatV8 tr_fatV9 tr_fatV10
V7ST_FAT V8ST_FAT V9SBFAT V10ST_FAT v7aplean v8aplean v9aplean v10aplean
v7apfat v8apfat v9apfat v10apfat apratioV7 apratioV8 apratioV9 apratioV10
v7log2stratio v8log2stratio v9log2stratio v10log2stratio""".split()
HEADERS = BASELINE + VISIT
AUDIT = {
    "V7": (("stleanV7", "apratioV7"), 1359),
    "V8": (("stleanV8", "totfatV8", "tr_fatV8", "apratioV8"), 766),
    "V9": (("stleanV9", "totfatV9", "tr_fatV9", "apratioV9"), 695),
    "V10": (("stleanV10", "totfatV10", "tr_fatV10", "apratioV10"), 423),
}
REGISTER = ROOT / "docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Master_Open_Issues_Register_v1.2.csv"
GATES = {f"M4-{n:03}" for n in (14, 15, 16, 17, 18, 34)}
USAGE = ("Source-preserving wide staging; potential methodological-reference use requires separate approval. "
         "Exclude Rancho Bernardo from training and validation for ages 18-59. Waist circumference is absent. "
         "Preserve native source units and codes. No longitudinal reshape, inferred pairings, visit dates, "
         "attrition explanations, imputation, derived measures or pooling.")


def suffix_audit_present(value):
    """The historical Excel import treated the literal text NA as missing in these 14 fields."""
    return value is not None and value != "NA"


def inventory(folder):
    hashes = {}
    for name in sorted(tree_files(folder)):
        require(name == FILE or any(p == ".DS_Store" or p.startswith("._") for p in Path(name).parts),
                f"Unexpected input: {name}")
        hashes[name] = sha256(folder / name)
    require(hashes.get(FILE) == SOURCE_HASH, "DIB4.xlsx differs from the inspected workbook or is missing")
    return hashes


def stage_table(sheet, tokens, stage):
    require([c.value for c in sheet[1][:63]] == HEADERS, "Source header names or order changed")
    if sheet.max_column > 63:
        require(all(c.value is None for row in sheet.iter_rows(min_col=64) for c in row),
                "Unexpected populated columns after the reviewed 63")
    if sheet.max_row > N+1:
        require(all(c.value is None for row in sheet.iter_rows(min_row=N+2) for c in row),
                "Unexpected populated rows after the participant region")
    require(sheet.max_row >= N+1, "Incomplete participant region")

    dest = stage / TABLE
    dest.parent.mkdir()
    ids, ages = set(), []
    missing = Counter()
    coverage = Counter()
    metadata = {h: [] for h in HEADERS}
    audit_indices = {v: [HEADERS.index(h) for h in cols] for v, (cols, _) in AUDIT.items()}
    source = (DATASET, ROLE, FILE, SHEET)
    with dest.open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((*LOC, *HEADERS))
        for n, row in enumerate(sheet.iter_rows(min_row=2, max_row=N+1, max_col=63), 2):
            identifier = row[0].value
            require(identifier is not None and identifier != "" and identifier not in ids,
                    f"Missing or repeated SubjNo at A{n}")
            ids.add(identifier)
            age = row[HEADERS.index("v7age")].value
            require(isinstance(age, (int, float)) and 60 <= age <= 97, f"Unexpected v7age at source row {n}")
            ages.append(age)
            for visit, indices in audit_indices.items():
                coverage[visit] += int(any(suffix_audit_present(row[j].value) for j in indices))
            for header, c in zip(HEADERS, row):
                require(c.data_type != "f", f"Unexpected formula at {c.coordinate}")
                missing[header] += int(c.value is None)
                kind = "blank" if c.value is None else "numeric" if c.coordinate in tokens else "text"
                runs = metadata[header]
                if runs and runs[-1][2:] == [kind, c.number_format]:
                    runs[-1][1] = n
                else:
                    runs.append([n, n, kind, c.number_format])
            writer.writerow((*source, n, *(native_value(c, tokens) for c in row)))
    require(len(ids) == N and (min(ages), max(ages)) == (60, 97), "Participant or age range reconciliation failed")

    audit = []
    for visit, (fields, expected) in AUDIT.items():
        require(coverage[visit] == expected, f"{visit}: scoped availability mismatch ({coverage[visit]})")
        audit.append((visit, ";".join(fields), len(fields), expected, N-expected))
    with dest.open(encoding="utf8", newline="") as stream:
        reader = csv.reader(stream)
        require(next(reader) == [*LOC, *HEADERS], "Staged ordered schema differs")
        for n in range(2, N+2):
            record = next(reader, None)
            require(record is not None and len(record) == len(LOC)+63 and record[:5] == [*source, str(n)],
                    f"Incorrect staged locator at source row {n}")
            for j, text in enumerate(record[5:], 1):
                c = sheet.cell(n, j)
                require(text == native_value(c, tokens), f"Value mismatch at {SHEET}!{c.coordinate}")
        require(next(reader, None) is None, "Unexpected additional staged participant rows")

    schema = {"source_file": FILE, "source_sheet": SHEET, "header_row": 1, "staged_table": TABLE,
              "provenance_columns": LOC, "source_columns": {h: get_column_letter(j) for j,h in enumerate(HEADERS, 1)},
              "baseline_or_other_columns": BASELINE, "visit_specific_columns": VISIT,
              "cell_type_and_format_runs": metadata, "format_runs": "[first source row, last source row, stored type, Excel number format]; inclusive",
              "values": "UTF-8 CSV, original numeric XML tokens and exact source strings. Blank fields preserve missing cells. Units and category meanings remain as supplied and unverified.",
              "dataset_level_absent": ["waist circumference", "neck circumference", "wrist circumference"]}
    checks = {"status": "PASS", "raw_integrity": "PASS", "staged_cell_reconciliation": "PASS",
              "participants": N, "unique_SubjNo": len(ids), "source_columns": len(HEADERS),
              "source_data_cells": N*len(HEADERS), "visit_specific_columns": len(VISIT),
              "baseline_or_other_columns": len(BASELINE), "v7age_range": [min(ages), max(ages)],
              "missing_cells_by_column": dict(missing), "missing_cells": sum(missing.values()),
              "availability_in_14_column_suffix_audit_only": dict(coverage),
              "suffix_audit_rule": "For the 14 audited fields, an empty cell or literal NA does not count as available. Wide staging retains both source representations; missing_cells counts physical blanks."}
    return checks, schema, audit


def transform(raw, stage):
    folder = raw if (raw / FILE).is_file() else raw / DATASET
    require(folder.is_dir() and folder.resolve().is_relative_to(raw), "Invalid Rancho Bernardo source folder")
    before = inventory(folder)
    run_id = str(uuid.uuid4())
    stamp = datetime.now(timezone.utc).isoformat()
    path = folder / FILE
    book = openpyxl.load_workbook(path)
    try:
        require(book.sheetnames == [SHEET], f"Unexpected worksheet inventory: {book.sheetnames}")
        checks, schema, audit = stage_table(book[SHEET], numeric_tokens(path, SHEET), stage)
    finally:
        book.close()
    write_json(stage/"schema_manifest.json", dict(schema, specification=SPEC, role=ROLE))
    write_csv(stage/"suffix_audit_coverage.csv",
              ("source_suffix","source_columns","column_count","rows_with_any_value","rows_with_all_missing"), audit)
    after = inventory(folder)
    require(before == after, "Raw files or SHA-256 changed during staging")
    write_csv(stage/"input_inventory.csv", ("relative_file","bytes","sha256_before","sha256_after","disposition"),
              [(f,(folder/f).stat().st_size,h,after[f],"source workbook" if f==FILE else "excluded metadata")
               for f,h in before.items()])
    write_csv(stage/"transformation_log.csv", ("run_id","source_file","source_sheet","output","operation","fields",
              "rows_in","rows_out","parameters","script_version","specification"),
              [(run_id,FILE,SHEET,TABLE,"wide source-cell projection","all 63 fields",N,N,
                "No record selection or changes to source units or values",VERSION,SPEC),
               (run_id,FILE,SHEET,"suffix_audit_coverage.csv","reconcile original suffix audit","14 named fields",
                N,4,"Count rows with any available cell among the listed fields; exclude blanks and literal NA for this diagnostic only",VERSION,SPEC)])
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        issues = [r for r in csv.DictReader(stream) if r["issue_id"] in GATES]
    require({r["issue_id"] for r in issues} == GATES, "Incomplete Rancho Bernardo issue register")
    write_csv(stage/"validation_issues.csv", ("issue_id","status","severity","topic","resolution_gate","evidence_or_gap","safe_handling"),
              [(r["issue_id"],r["status"],"warning",r["topic"],r["resolution_gate"],r["evidence_or_gap"],r["safe_handling"])
               for r in issues])
    try:
        commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):
        commit = None
    write_json(stage/"preprocessing_report.json", {"dataset":DATASET,"role":ROLE,"run_id":run_id,"utc":stamp,
               "status":"WARN","complete":True,"script_version":VERSION,"specification":SPEC,"git":commit,
               "raw_dir":str(folder),"source_file":FILE,"python":platform.python_version(),"openpyxl":openpyxl.__version__,
               "script_sha256":sha256(Path(__file__)),"shared_sha256":{f:sha256(Path(__file__).with_name(f))
               for f in ("model4_common.py","model3_common.py","preprocess_colombian.py","preprocess_northampton_12week.py")},
               "validation":checks,"issues":issues,"usage":USAGE,"dataset_level_absent":schema["dataset_level_absent"],
               "artifacts":{f:sha256(stage/f) for f in sorted(tree_files(stage))}})
    print("[PASS] 1,466 unique SubjNo values, 63 original columns, 92,358 source cells and raw SHA-256 reconciled.")
    print("[PASS] 47 visit-specific and 16 baseline/other columns; original 14-column suffix audit reconciled.")
    print("[WARN] Ages 60-97; excluded from training and validation for ages 18-59. See validation_issues.csv.")


def main():
    try:
        publish(arguments(__doc__, DATASET), DATASET, transform)
    except (OSError, ValueError, KeyError, csv.Error, BadZipFile) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
