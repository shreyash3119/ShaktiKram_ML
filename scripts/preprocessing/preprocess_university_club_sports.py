"""Stage the University Club Sports legacy workbook as a supplementary source."""
import csv
import platform
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import xlrd

from model4_common import ROOT, arguments, publish, require, sha256, tree_files, write_csv, write_json

DATASET = "University_Club_Sports"
ROLE = "Supplementary"
FILE = "Dataset_Excel.xls"
SOURCE_HASH = "84b7d9825310cc0b95e3448d499d95b1078d9eb60898b4804057d0624505a3e3"
SPEC = "University Club Sports v1.1 / Model 4 handoff v1.2; owner-approved source staging only"
VERSION = "0.1.0"
TABLE = "staging/participants.csv"
LOC = ("dataset", "role", "source_file", "source_sheet", "source_row")
REGISTER = ROOT / "docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Master_Open_Issues_Register_v1.2.csv"
HANDLING = {
    "M4-019": "Source URL, licence, collection date and recruitment unresolved; supplementary staging only.",
    "M4-020": "Retain numeric Sport, sex, Ethnicity and AthType codes. Code definitions unverified.",
    "M4-021": "Preserve all filter_$ states and all rows.",
    "M4-022": "Keep original measurements in source units. Instrument protocols and units require documentation.",
    "M4-023": "Preserve 4C and 5C columns separately, original stored values and BVpred zeros. No recalculation.",
    "M4-024": "Keep unexplained abbreviations as source headers without inferred expansions.",
    "M4-025": "Preserve original Position text and blanks. Reason for missingness is unknown.",
}
TYPES = ("empty", "text", "number", "date_serial", "boolean", "error_code", "blank")


def inventory(folder):
    result = {}
    for name in sorted(tree_files(folder)):
        require(name == FILE or any(p == ".DS_Store" or p.startswith("._") for p in Path(name).parts),
                f"Unexpected dataset input: {name}")
        result[name] = sha256(folder / name)
    require(result.get(FILE) == SOURCE_HASH, "Workbook missing or SHA-256 differs from the Phase B inventory")
    return result


def cell_text(cell):
    """Serialize xlrd scalar values; numeric repr round-trips binary doubles."""
    if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
        return ""
    if cell.ctype == xlrd.XL_CELL_TEXT:
        return cell.value
    if cell.ctype in (xlrd.XL_CELL_NUMBER, xlrd.XL_CELL_DATE):
        return repr(cell.value)
    require(cell.ctype in (xlrd.XL_CELL_BOOLEAN, xlrd.XL_CELL_ERROR), f"Unknown cell type {cell.ctype}")
    return str(cell.value)


def blank_label(value):
    # Whitespace is counted for the Position diagnostic only. CSV text is untouched.
    return isinstance(value, str) and not value.strip()


def profile(sheet, columns):
    def values(field):
        return sheet.col_values(columns.index(field), start_rowx=1)

    ids = values("ID")
    require(len(set(ids)) == len(ids) == 233 and not any(blank_label(x) for x in ids),
            "Missing or repeated participant ID")
    filter_counts = Counter(values("filter_$"))
    require(filter_counts == {1: 225, 0: 2, "": 6}, f"Unexpected filter_$ counts: {filter_counts}")
    bv = values("BVpred")
    require(bv.count(0) == 203 and bv.count("") == 1, "BVpred source counts differ")
    positions = values("Position")
    require(sum(map(blank_label, positions)) == 75, "Position blank count differs")
    codes = {name: Counter(values(name)) for name in ("Sport", "sex", "Ethnicity", "AthType")}
    require(len(codes["Sport"]) == 22 and codes["sex"] == {0: 89, 1: 144}
            and codes["Ethnicity"] == {1: 213, 2: 2, 3: 1, 4: 2, 7: 15}
            and codes["AthType"] == {1: 39, 2: 172, 3: 19, "": 3}, "Coded-field counts differ")
    for field in ("BF4C", "FM4C", "FiveC_FM", "FiveC_BFperc"):
        require(values(field).count("") == 7, f"{field}: missing count differs")
    return {"unique_ids": len(set(ids)), "duplicate_ids": 0, "full_row_duplicates": 0,
            "filter_$": {"ones": 225, "zeros": 2, "missing": 6}, "BVpred_zeros": 203,
            "BVpred_missing": 1, "Position_blank_or_whitespace": 75,
            "Position_distinct_nonblank_exact_text": len({x for x in positions if not blank_label(x)}),
            "source_code_frequencies": codes}


def stage_table(sheet, stage):
    require((sheet.nrows, sheet.ncols) == (234, 48), f"Unexpected worksheet dimensions: {sheet.nrows} x {sheet.ncols}")
    headers = sheet.row_values(0)
    require(all(isinstance(h, str) and h for h in headers) and len(set(headers)) == 48
            and not set(headers).intersection(LOC), "Invalid source header")
    diagnostics = profile(sheet, headers)
    runs = {h: [] for h in headers}
    missing = Counter()
    dest = stage / TABLE
    dest.parent.mkdir()
    source = (DATASET, ROLE, FILE, sheet.name)
    with dest.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((*LOC, *headers))
        for i in range(1, sheet.nrows):
            cells = sheet.row(i)
            writer.writerow((*source, i+1, *(cell_text(c) for c in cells)))
            for header, c in zip(headers, cells):
                kind = TYPES[c.ctype]
                missing[header] += int(c.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK))
                spans = runs[header]
                if spans and spans[-1][2] == kind:
                    spans[-1][1] = i+1
                else:
                    spans.append([i+1, i+1, kind])

    with dest.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        require(next(reader) == [*LOC, *headers], "Staged schema differs from source")
        for i in range(1, sheet.nrows):
            row = next(reader, None)
            require(row is not None and len(row) == 53 and row[:5] == [*source, str(i+1)],
                    f"Invalid staged record locator for source row {i+1}")
            for j, value in enumerate(row[5:]):
                c = sheet.cell(i, j)
                require(value == cell_text(c), f"Value mismatch at {xlrd.cellname(i,j)}")
                if c.ctype in (xlrd.XL_CELL_NUMBER, xlrd.XL_CELL_DATE):
                    require(float(value).hex() == float(c.value).hex(), f"Numeric precision loss at {xlrd.cellname(i,j)}")
        require(next(reader, None) is None, "Unexpected additional staged rows")
    diagnostics.update({"status":"PASS", "raw_integrity":"PASS", "staged_reconciliation":"PASS",
                        "rows":233, "source_fields":48, "source_cells_reconciled":233*48,
                        "empty_or_blank_cells_by_field":dict(missing)})
    schema = {"source_file":FILE, "source_sheet":sheet.name, "source_header_row":1, "output":TABLE,
              "role":ROLE, "provenance_fields":LOC, "ordered_source_fields":headers,
              "source_columns":{h:xlrd.colname(i) for i,h in enumerate(headers)},
              "cell_type_runs":runs, "run_encoding":"[first source row, last source row, xlrd cell type], inclusive",
              "representation":"Original text and whitespace; round-trip numeric strings; empty/blank cells as empty CSV fields. Cell types are retained in the runs. Dates, if present, are source serials; error codes remain codes.",
              "measurement_units":"Source scale preserved; unit and method interpretations deferred.",
              "dataset_level_absent":["waist circumference","neck circumference","wrist circumference"]}
    return diagnostics, schema


def transform(raw, stage):
    folder = raw if (raw / FILE).is_file() else raw / DATASET
    require(folder.is_dir() and folder.resolve().is_relative_to(raw), "Invalid University Club Sports folder")
    before = inventory(folder)
    run_id = str(uuid.uuid4())
    stamp = datetime.now(timezone.utc).isoformat()
    book = xlrd.open_workbook(str(folder / FILE))
    try:
        require(book.nsheets == 1 and book.biff_version in (20, 21), f"Unexpected workbook layout or BIFF version {book.biff_version}")
        sheet = book.sheet_by_index(0)
        sheet_name = sheet.name
        diagnostics, schema = stage_table(sheet, stage)
        schema.update({"biff_version":book.biff_version, "source_encoding":book.encoding,
                       "excel_datemode":book.datemode, "specification":SPEC})
    finally:
        book.release_resources()
    write_json(stage / "schema_manifest.json", schema)
    after = inventory(folder)
    require(before == after, "Raw inventory or SHA-256 changed during staging")
    write_csv(stage / "input_inventory.csv", ("source_file","bytes","sha256_before","sha256_after","disposition"),
              [(f,(folder/f).stat().st_size,h,after[f],"source workbook" if f==FILE else "excluded metadata")
               for f,h in before.items()])
    write_csv(stage / "transformation_log.csv",
              ("run_id","source_file","source_sheet","output","operation","fields","rows_in","rows_out","parameters","script_version","specification"),
              [(run_id,FILE,sheet_name,TABLE,"source-cell projection with provenance","all 48 fields",233,233,
                "source order and values retained; no filter, unit conversion or 4C/5C calculation",VERSION,SPEC)])
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        issues = [r for r in csv.DictReader(stream) if r["issue_id"] in HANDLING]
    require({r["issue_id"] for r in issues} == HANDLING.keys(), "University Club Sports issue entries missing")
    write_csv(stage / "validation_issues.csv", ("issue_id","status","severity","topic","source","evidence_or_gap","disposition"),
              [(r["issue_id"],r["status"],"warning",r["topic"],FILE,r["evidence_or_gap"],HANDLING[r["issue_id"]]) for r in issues])
    try:
        commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    write_json(stage / "preprocessing_report.json", {"dataset":DATASET, "role":ROLE, "run_id":run_id,
               "utc":stamp,"status":"WARN","complete":True,"script_version":VERSION,"specification":SPEC,
               "raw_dir":str(folder),"python":platform.python_version(),"xlrd":xlrd.__version__,"git":commit,
               "script_sha256":sha256(Path(__file__)),"shared_sha256":{f:sha256(Path(__file__).with_name(f))
               for f in ("model4_common.py","model3_common.py")},"source_sheet":sheet_name,"validation":diagnostics,
               "issues":issues,"usage":"Source-preserving supplementary staging only. Waist is absent from the dataset. "
               "Keep 4C and 5C fields separate. No participant selection, method substitution, training, model validation, "
               "contextual comparison, or cross-dataset pooling authorized.",
               "artifacts":{f:sha256(stage/f) for f in sorted(tree_files(stage))}})
    print("[PASS] 233 unique IDs, 48 source fields and 11,184 source cells reconciled; raw SHA-256 unchanged.")
    print("[WARN] Supplementary staging only. See validation_issues.csv for M4-019 through M4-025.")


def main():
    try:
        publish(arguments(__doc__, DATASET), DATASET, transform)
    except (OSError, ValueError, KeyError, csv.Error, xlrd.XLRDError) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
