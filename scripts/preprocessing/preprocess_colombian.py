"""Stage the four independent Colombian BIA workbook sheets, preserving source cell values."""
import csv
import hashlib
import platform
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from zipfile import BadZipFile

import openpyxl
from openpyxl.utils import get_column_letter

from model4_common import ROOT, arguments, publish, require, sha256, tree_files, write_csv, write_json
from preprocess_northampton_12week import numeric_tokens

DATASET = "Colombian_Body_Composition"
FILE = "Multidimensional dataset for the analysis of body composition in the Colombian adult population.xlsx"
VERSION = "0.1.0"
SPEC = "Colombian v1.2 / Model 4 handoff v1.2; owner-approved worksheet staging only"
SOURCE_HASH = "f98b6de5fa46182c20a8ea5ea095ec27986388f431e439e90382a9586cef5d0d"
REGISTER = ROOT / "docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Master_Open_Issues_Register_v1.2.csv"
GATES = {f"M4-{i:03}" for i in (*range(7, 14), 35)}
LOC = ("dataset", "role", "source_file", "source_sheet", "source_row")
# Source sheet name -> rows, columns, duplicate occurrences after the first, ordered header digest.
LAYOUT = {
    "User": (204, 6, 0, "8bd79aed48c8d22fba457cfb57f586a67e59acf030910a3c948c869b7453fe77"),
    "Anthropometric": (553, 31, 2, "05d52b0c4c88d8fa6f20db9750a562068730d67520b237950bc089d22da881cc"),
    "Metabolic": (553, 7, 5, "da3a40b9121f7887ef017e77e9e3ffd9dbaff8c21c5e3be347300df2a9e13bd5"),
    "Electrical ": (553, 137, 5, "e6838ebd5d6e43bebbbd8e1eb7605523f28a78d9828b02865fe84582ca14e2e1"),
}


def source_inventory(folder):
    result = {}
    for name in sorted(tree_files(folder)):
        require(name == FILE or any(part.startswith("._") or part == ".DS_Store" for part in Path(name).parts),
                f"Unexpected file in dataset directory: {name}")
        result[name] = sha256(folder / name)
    require(result.get(FILE) == SOURCE_HASH, "Workbook missing or differs from Phase B source SHA-256")
    return result


def native_value(cell, numbers):
    if cell.value is None:
        return ""
    if cell.coordinate in numbers:
        return numbers[cell.coordinate]
    require(cell.data_type in ("s", "inlineStr"), f"Unexpected cell type at {cell.parent.title}!{cell.coordinate}")
    return cell.value


def stage_sheet(stage, sheet, workbook_path):
    name = sheet.title
    rows, width, expected_duplicates, header_digest = LAYOUT[name]
    require((sheet.max_row, sheet.max_column) == (rows + 1, width), f"{name!r}: source dimensions changed")
    headers = [c.value for c in sheet[1]]
    require(hashlib.sha256("\n".join(headers).encode()).hexdigest() == header_digest
            and len(set(headers)) == width and not set(LOC).intersection(headers), f"{name!r}: source schema changed")
    tokens = numeric_tokens(workbook_path, name)
    filename = f"staging/{name.rstrip()}.csv"
    dest = stage / filename
    keys = {field: Counter() for field in ("id", "id_Sample") if field in headers}
    missing = Counter()
    seen = {}
    duplicates, no_ids, flags = [], [], []
    formats = {col: [] for col in headers}
    # Per-column runs retain cell types and Excel formats, including identifier display masks.
    # CSV values themselves use native numeric tokens and unchanged strings.
    with dest.open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((*LOC, *headers))
        for number, cells in enumerate(sheet.iter_rows(min_row=2), 2):
            require(all(c.data_type != "f" for c in cells), f"{name!r} row {number}: unreviewed formula")
            values = [native_value(c, tokens) for c in cells]
            writer.writerow((DATASET, "Primary", FILE, name, number, *values))
            for label, c in zip(headers, cells):
                missing[label] += int(c.value is None)
                typ = "blank" if c.value is None else "numeric" if c.coordinate in tokens else "text"
                runs = formats[label]
                if runs and runs[-1][2:] == [typ, c.number_format]:
                    runs[-1][1] = number
                else:
                    runs.append([number, number, typ, c.number_format])
            for field, counts in keys.items():
                key = values[headers.index(field)]
                if key != "":
                    counts[key] += 1
            row_key = tuple(c.value for c in cells)
            if row_key in seen:
                duplicates.append(number)
                flags.append((name, number, "M4-010", "repeat after first full row", str(seen[row_key])))
            else:
                seen[row_key] = number
            if name != "User":
                id_cell, sample_cell = (cells[headers.index(k)] for k in ("id", "id_Sample"))
                require((id_cell.value is None) == (sample_cell.value is None), f"{name!r}: partially missing key")
                if id_cell.value is None:
                    no_ids.append(number)
                    populated = ",".join(c.coordinate for c in cells if c.value is not None)
                    flags.append((name, number, "M4-008", "both source keys missing", populated))
    require(len(keys["id"]) == 204 and sum(keys["id"].values()) == (204 if name == "User" else 546),
            f"{name!r}: id coverage differs")
    if name != "User":
        require(len(no_ids) == 7 and len(keys["id_Sample"]) == sum(keys["id_Sample"].values()) == 546,
                f"{name!r}: sample key reconciliation failed")
        require(tokens.get("D554") == "417" and headers[3] == "timestamp",
                f"{name!r}: reviewed timestamp representation changed")
        flags.append((name, 554, "M4-012", "D554 numeric timestamp retained", "417"))
    require(len(duplicates) == expected_duplicates, f"{name!r}: duplicate flags differ")
    with dest.open(encoding="utf8", newline="") as stream:
        reader = csv.reader(stream)
        require(next(reader) == [*LOC, *headers], f"{name!r}: staged header mismatch")
        for n in range(2, rows+2):
            record = next(reader, None)
            require(record is not None and record[:5] == [DATASET, "Primary", FILE, name, str(n)]
                    and len(record) == width+5, f"{name!r}: invalid staged locator for row {n}")
            for col, text in enumerate(record[5:], 1):
                c = sheet.cell(n, col)
                require(text == native_value(c, tokens), f"{name!r}!{c.coordinate}: staged value differs")
        require(next(reader, None) is None, f"{name!r}: excess staged rows")
    summary = {"rows": rows, "source_columns": width, "reconciled_source_cells": rows*width,
               "missing_by_column": dict(missing), "identifierless_source_rows": no_ids,
               "duplicate_source_rows_after_first": duplicates,
               "key_profiles": {k: {"nonmissing":sum(v.values()), "distinct":len(v)} for k,v in keys.items()}}
    schema = {"file": filename, "sheet": name, "header_row": 1, "provenance_fields": LOC,
              "source_columns": {k: get_column_letter(i) for i,k in enumerate(headers,1)},
              "type_and_excel_number_format_runs": formats}
    return summary, schema, keys, flags


def transform(raw, stage):
    folder = raw if (raw / FILE).is_file() else raw / DATASET
    require(folder.is_dir() and folder.resolve().is_relative_to(raw), "Invalid Colombian source directory")
    before = source_inventory(folder)
    path = folder / FILE
    stamp = datetime.now(timezone.utc).isoformat()
    run_id = str(uuid.uuid4())
    (stage/"staging").mkdir()
    book = openpyxl.load_workbook(path)
    profiles, schemas, keys, flags, logs = {}, {}, {}, [], []
    try:
        require(set(book.sheetnames) == set(LAYOUT), f"Unexpected sheet names: {book.sheetnames!r}")
        for name in book.sheetnames:
            profile, schema, counts, local_flags = stage_sheet(stage, book[name], path)
            profiles[name], schemas[name], keys[name] = profile, schema, counts
            flags.extend(local_flags)
            logs.append((run_id, FILE, name, schema["file"], "identity projection of worksheet cells",
                         "all source columns", profile["rows"], profile["rows"],
                         "source row preserved; exact numeric tokens; native text; no record selection", VERSION, SPEC))
            print(f"[PASS] {name!r}: {profile['rows']} rows x {profile['source_columns']} source fields", flush=True)
    finally:
        book.close()
    # This diagnostic counts shared key values. It never pairs records across worksheets.
    overlap = []
    for left, right in combinations(keys,2):
        for field in sorted(keys[left].keys() & keys[right].keys()):
            a, b = set(keys[left][field]), set(keys[right][field])
            require(a == b, f"Phase B key-set coverage differs for {field} in {left!r}/{right!r}")
            overlap.append((left,right,field,len(a & b),len(a-b),len(b-a)))
    write_csv(stage/"key_set_coverage.csv", ("left_sheet","right_sheet","key","shared_values","left_only","right_only"), overlap)
    write_csv(stage/"row_flags.csv", ("source_sheet","source_row","issue_id","flag","source_detail"), flags)
    write_json(stage/"schema_manifest.json", {"specification": SPEC, "dataset":DATASET,"role":"Primary",
               "source":FILE, "sheets":schemas, "units":"Source values unchanged; undocumented units unassigned.",
               "cell_locator":"Exact source_sheet + source_columns[field] + one-based source_row.",
               "format_runs":"[first source row, last source row, stored type, Excel number format]; bounds inclusive.",
               "csv_encoding":"UTF-8. Blank cells produce empty fields; use type runs to distinguish text and numeric tokens."})
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        issues = [r for r in csv.DictReader(stream) if r["issue_id"] in GATES]
    require({r["issue_id"] for r in issues} == GATES, "Incomplete Colombian issue register")
    write_csv(stage/"validation_issues.csv", ("issue_id","status","severity","topic","resolution_gate","evidence_or_gap"),
              [(r["issue_id"],r["status"],"warning",r["topic"],r["resolution_gate"],r["evidence_or_gap"]) for r in issues])
    after = source_inventory(folder)
    require(before == after, "Raw inventory or SHA-256 changed during staging")
    write_csv(stage/"input_inventory.csv", ("source_file","bytes","sha256_before","sha256_after","disposition"),
              [(f,(folder/f).stat().st_size,h,after[f],"source workbook" if f==FILE else "excluded metadata")
               for f,h in before.items()])
    write_csv(stage/"transformation_log.csv", ("run_id","source_file","source_sheet","output","operation","fields",
              "rows_in","rows_out","parameters","script_version","specification"), logs)
    try:
        commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):
        commit = None
    write_json(stage/"preprocessing_report.json", {"dataset":DATASET,"role":"Primary","run_id":run_id,"utc":stamp,
               "status":"WARN","complete":True,"script_version":VERSION,"specification":SPEC,"git":commit,
               "raw_dir":str(folder),"python":platform.python_version(),"openpyxl":openpyxl.__version__,
               "script_sha256":sha256(Path(__file__)),"shared_sha256":{f:sha256(Path(__file__).with_name(f))
               for f in ("model4_common.py","model3_common.py","preprocess_northampton_12week.py")},
               "validation":{"status":"PASS","raw_integrity":"PASS","staged_cell_reconciliation":"PASS",
               "worksheets":profiles,"duplicate_definition":"All original fields equal to an earlier row in the same sheet. Flag subsequent occurrences only."},
               "issues":issues,"usage":"Independent BIA source sheets. Preserve raw id/id_Sample and repeated records. "
               "Key set overlap does not establish row alignment, participant linkage or visit grain. No joins, age filters, "
               "unit conversions or target derivation. Waist units, timestamps, protocol, age reference and relative_fat_mass_value interpretation remain unresolved.",
               "artifacts":{f:sha256(stage/f) for f in sorted(tree_files(stage))}})
    print("[PASS] Four independent worksheet tables reconciled. Raw SHA-256 unchanged.")
    print("[WARN] See row_flags.csv and validation_issues.csv for retained source uncertainties.")


def main():
    args = arguments(__doc__, DATASET)
    try:
        publish(args, DATASET, transform)
    except (OSError, ValueError, KeyError, csv.Error, BadZipFile) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
