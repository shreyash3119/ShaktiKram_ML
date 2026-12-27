"""Export the Northampton Detraining supplementary study without recalculating formulas."""
import argparse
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

from model3_common import ROOT, add_arguments, inventory, require, sha256, staged_run, write_csv, write_json
from preprocess_northampton_12week import numeric_tokens

DATASET = "Northampton_Detraining"
FILE = "Public_data.xlsx"
SHEET = "RAW"
VERSION = "0.1.0"
SPEC = "Northampton Detraining v1.1 / Model 3 handoff v1.1"
REGISTER = ROOT / "docs/preprocessing_specifications/Model_3_Muscle_Development/model3_open_issues_v1.1.csv"
SOURCE = (DATASET, FILE, SHEET)
LOC = ("dataset", "source_file", "source_sheet")
PREFIX = "northampton_detraining_"
COHORT = (*range(2, 12), *range(18, 29))
SUMMARY = (13, 14, 15, 16, 30, 31, 32, 34, 35, 36)
PHASES = ("BL", "PT", "MDT", "PDT")
BASES = ("Power", "TUG", "VLThick", "FA", "MVIC", "MVEC",
         "RTD100", "RTD150", "RTD200", "RTD250", "RTD300", "RTDPeak",
         "J100", "J150", "J200", "J250", "J300")
LEGEND = (
    ("G1X", "Once-weekly training group"), ("G2X", "Twice-weekly training group"),
    ("BL", "Baseline"), ("PT", "Post-training"), ("MDT", "Mid-detraining"),
    ("PDT", "Post-detraining"), ("TUG", "Timed up-and-go (s)"), ("Power", "Power (W)"),
    ("VL", "Vastus lateralis"), ("Thick", "Thickness (mm)"), ("FA", "Fascicle angle (°)"),
    ("FL", "Fascicle length (mm)"), ("ISOMVC", "Maximal Isometric Torque (N·m)"),
    ("ECCMVC", "Maximal Eccentric Force (N)"), ("RTD100", "RTD0-100 (N·m·s-1)"),
    ("RTD150", "RTD0-150  (N·m·s-1)"), ("RTD200", "RTD0-200 (N·m·s-1)"),
    ("RTD250", "RTD0-250 (N·m·s-1)"), ("RTD300", "RTD0-300 (N·m·s-1)"),
    ("RTDPeak", "RTDPeak (N·m·s-1)"), ("J100", "J0-100 (N·m·s)"),
    ("J150", "J0-150 (N·m·s)"), ("J200", "J0-200 (N·m·s)"), ("J250", "J0-250 (N·m·s)"),
    ("J300", "J0-300 (N·m·s)"),
)
MAP = ("source_column", "source_header", "kind", "source_base", "timepoint", "unit",
       "legend_rows", "mapping_status", "input_column", "header_formula")


def map_columns(sheet, cached):
    require(sheet["A37"].value == "NOMENCLATURE", "Missing nomenclature region")
    for row, pair in enumerate(LEGEND, 40):
        require((sheet.cell(row, 1).value, sheet.cell(row, 2).value) == pair,
                f"Nomenclature mismatch at A{row}:B{row}; review mapping")
    mapping = []
    def add(header, kind, base="", phase="", unit="", legend="", status="source label", operand=""):
        i = len(mapping) + 1
        c = sheet.cell(1, i)
        formula = f'=CONCATENATE({operand}1,"_log")' if operand else ""
        require(c.value == (formula or header) and cached.cell(1, i).value == header,
                f"Header or cache mismatch at {c.coordinate}")
        mapping.append(dict(zip(MAP, (c.column_letter, header, kind, base, phase, unit,
                                      legend, status, operand, formula))))
    add("Participant ID", "id")
    add("Group", "group", legend="40,41")
    columns = {}
    for base, row in zip(BASES, (47, 46, 49, 50, 52, 53, *range(54, 65))):
        definition = LEGEND[row - 40][1]
        unit = definition.rsplit("(", 1)[1][:-1]
        status = "source nomenclature"
        if base in ("MVIC", "MVEC"):
            unit, status = "", "source header only; alias and unit blocked (M3-006)"
        for phase in PHASES:
            header = f"{base}_{phase}"
            add(header, "measurement", base, phase, unit, "48,49" if base == "VLThick" else str(row), status)
            columns[header] = mapping[-1]["source_column"]
    for base in BASES[6:]:
        for phase in PHASES[1:]:
            raw_header = f"{base}_{phase}"
            add(raw_header + "_log", "source_log_cache", base, phase,
                legend=str(54 + BASES[6:].index(base)), status="derived; original unit withheld",
                operand=columns[raw_header])
    return mapping


def transform(raw, stage):
    before = inventory(raw)
    require(FILE in before, f"Missing {FILE}")
    for name in before:
        require(name == FILE or any(p.startswith("._") or p == ".DS_Store" for p in Path(name).parts),
                f"Unexpected input: {name}")
    path = raw / FILE
    book = openpyxl.load_workbook(path)
    cached_book = openpyxl.load_workbook(path, data_only=True)
    run_id = str(uuid.uuid4())
    stamp = datetime.now(timezone.utc).isoformat()
    outputs, logs = {}, []
    def emit(name, fields, rows, count, operation):
        filename = PREFIX + name + ".csv"
        write_csv(stage / filename, fields, rows)
        with (stage / filename).open(encoding="utf8", newline="") as stream:
            reader = csv.reader(stream)
            require(next(reader) == list(fields), f"Staged header mismatch: {filename}")
            for i, row in enumerate(rows, 1):
                require(next(reader, None) == list(map(str, row)), f"Staged mismatch: {filename} row {i}")
            require(next(reader, None) is None, f"Excess staged records: {filename}")
        outputs[filename] = {"columns": fields, "records": len(rows), "source_mapping": operation}
        logs.append((run_id, FILE, SHEET, filename, operation, ",".join(fields), count, len(rows), VERSION, SPEC))

    try:
        require(book.sheetnames == [SHEET], "Unexpected workbook sheet inventory")
        sheet, cached = book[SHEET], cached_book[SHEET]
        mapping = map_columns(sheet, cached)
        tokens = numeric_tokens(path, SHEET)
        def value(c):
            if c.value is None:
                return ""
            if c.data_type == "n":
                require(c.coordinate in tokens, f"Missing stored number at {c.coordinate}")
                return tokens[c.coordinate]
            return str(c.value)

        groups, ids, wide, long = Counter(), set(), [], []
        missing, missing_by_id, missing_by_phase = Counter(), Counter(), Counter()
        for n in COHORT:
            identifier, group = value(sheet.cell(n, 1)), value(sheet.cell(n, 2))
            require(identifier.isdigit() and identifier not in ids and group == ("G1X" if n < 12 else "G2X"),
                    f"Participant key or group mismatch at row {n}")
            groups[group] += 1
            ids.add(identifier)
            record = []
            for j, m in enumerate(mapping, 1):
                c = sheet.cell(n, j)
                if j <= 70:
                    require(c.data_type != "f", f"Unexpected formula at {c.coordinate}")
                record.append(value(cached.cell(n, j)))
                if 3 <= j <= 70:
                    require(c.data_type == "n", f"Unexpected source type at {c.coordinate}")
                    blank = c.value is None
                    missing[m["source_header"]] += int(blank)
                    missing_by_id[identifier] += int(blank)
                    missing_by_phase[m["timepoint"]] += int(blank)
                    long.append((*SOURCE, n, c.column_letter, identifier, group, m["source_header"],
                                 m["source_base"], m["timepoint"], m["unit"], m["mapping_status"], record[-1]))
            wide.append((*SOURCE, n, *record))
        require(groups == {"G1X": 10, "G2X": 11} and len(ids) == 21 and len(long) == 1428,
                "Participant or measurement reconciliation failed")

        formulas, regions, cache_states, edges = [], Counter(), Counter(), Counter()
        populated_columns = set()
        for row in sheet.iter_rows():
            for c in row:
                if c.value is None:
                    continue
                populated_columns.add(c.column)
                n, j = c.row, c.column
                require(n in (1, *COHORT, *SUMMARY) or 37 <= n <= 64, f"Unexpected data at {c.coordinate}")
                if c.data_type != "f":
                    continue
                cached_cell = cached[c.coordinate]
                state = "missing" if cached_cell.value is None else ("error" if cached_cell.data_type == "e" else "present")
                operand = input_value = edge = ""
                if n == 1 and 71 <= j <= 103:
                    region, pattern = "generated_header", "CONCATENATE"
                    operand = mapping[j-1]["input_column"] + "1"
                elif n in COHORT and 71 <= j <= 103:
                    region, pattern = "participant_log", "LN"
                    operand = mapping[j-1]["input_column"] + str(n)
                    require(c.value == f"=LN({operand})", f"Log reference differs at {c.coordinate}")
                    source = sheet[operand]
                    input_value = value(source)
                    if source.value is None:
                        edge = "blank input"
                    elif source.value <= 0:
                        edge = "zero input" if source.value == 0 else "negative input"
                    if edge:
                        edges[edge] += 1
                elif n in SUMMARY:
                    region = "summary"
                    if n in (13, 30, 34):
                        pattern = "AVERAGE"
                    elif n in (14, 31, 35):
                        pattern = "STDEV"
                    elif n == 16:
                        pattern = "COUNT"
                    else:
                        pattern = "division by SQRT"
                    marker = "/SQRT(" if "SQRT" in pattern else "=" + pattern + "("
                    require(marker in c.value, f"Summary pattern changed at {c.coordinate}")
                else:
                    raise ValueError(f"Unclassified formula at {c.coordinate}")
                if region == "generated_header":
                    input_value = value(sheet[operand])
                regions[region] += 1
                cache_states[state] += 1
                formulas.append((*SOURCE, c.coordinate, region, pattern, c.value, state,
                                 value(cached_cell), operand, input_value, edge))
        require(populated_columns == set(range(1,104)), "Expected populated columns A:CY")
        require(regions == {"generated_header": 33, "participant_log": 693, "summary": 910},
                f"Formula reconciliation failed: {regions}")
        emit("column_mapping", (*LOC, *MAP), [(*SOURCE, *(m[k] for k in MAP)) for m in mapping],
             103, "One row per populated header; source-only aliases remain blocked for interpretation")
        emit("participants", (*LOC, "source_row", *(m["source_header"] for m in mapping)), wide,
             21, "One row per participant; retain original numeric text and source log caches in BS:CY")
        emit("measurements_long", (*LOC, "source_row", "source_column", "participant_id", "group",
             "source_header", "source_base", "timepoint", "unit", "mapping_status", "value"), long,
             1428, "One row per participant cell in C:BR, including blanks; derived caches are kept separately")
        emit("formula_inventory", (*LOC, "source_cell", "region", "formula_pattern", "formula_text",
             "cache_status", "cached_value", "operand_cell", "operand_value", "input_edge_case"), formulas,
             1636, "All workbook formulas by source address; exact formula and stored cache, no recalculation")
        with (stage / (PREFIX+"measurements_long.csv")).open(encoding="utf8", newline="") as stream:
            seen = set()
            for r in csv.DictReader(stream):
                cell = sheet[r["source_column"]+r["source_row"]]
                require(cell.row in COHORT and 3 <= cell.column <= 70 and cell.coordinate not in seen
                        and r["value"] == value(cell) and r["source_header"] == sheet.cell(1,cell.column).value
                        and r["participant_id"] == value(sheet.cell(cell.row,1)), f"Source mismatch: {cell.coordinate}")
                seen.add(cell.coordinate)
            require(len(seen) == 1428, "Incomplete staged measurement coverage")
        with (stage / (PREFIX+"formula_inventory.csv")).open(encoding="utf8", newline="") as stream:
            seen = set()
            for r in csv.DictReader(stream):
                address = r["source_cell"]
                require(address not in seen and sheet[address].data_type == "f" and r["formula_text"] == sheet[address].value
                        and r["cached_value"] == value(cached[address]), f"Formula reconciliation failed at {address}")
                seen.add(address)
            require(len(seen) == 1636, "Incomplete staged formula coverage")
        dimensions = sheet.calculate_dimension()
        blank_columns = [get_column_letter(j) for j in range(1,sheet.max_column+1) if j not in populated_columns]
        nomenclature = {c.coordinate: value(c) for row in sheet.iter_rows(min_row=37) for c in row if c.value is not None}
    finally:
        book.close()
        cached_book.close()

    after = inventory(raw)
    require(before == after, "Raw inventory or SHA-256 changed")
    write_csv(stage/"input_inventory.csv", ("dataset","relative_path","extension","bytes","sha256_before","sha256_after","disposition"),
              [(DATASET,k,Path(k).suffix,(raw/k).stat().st_size,v,after[k],"source workbook" if k==FILE else "excluded metadata")
               for k,v in before.items()])
    write_csv(stage/"transformation_log.csv", ("run_id","source_file","sheet","output","operation","fields","source_count",
              "output_count","script_version","specification"), logs)
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        issues = [r for r in csv.DictReader(stream) if r["issue_id"] in ("M3-001","M3-005","M3-006")]
    require(len(issues)==3, "Missing register entries")
    write_csv(stage/"validation_issues.csv", ("issue_id","status","severity","source_file","source_sheet","topic","evidence","disposition"),
              [(r["issue_id"],r["status"],"warning",FILE,SHEET,r["topic"],r["evidence_or_gap"],r["safe_handling"]) for r in issues])
    write_json(stage/"schema_manifest.json", {"specification":SPEC,"output_version":VERSION,"source_file":FILE,
               "source_sheet":SHEET,"outputs":outputs,"column_mapping":PREFIX+"column_mapping.csv",
               "types":{"identifiers_and_labels":"string","source_row":"integer","measurement":"original numeric text or blank",
               "source_log_cache":"cached numeric text, error or blank; see formula_inventory.cache_status"},
               "nullable":"Blank source cells and unavailable caches remain blank. Unverified units are blank.",
               "timepoints":PHASES,"units":"As mapped from RAW nomenclature; no transformed units assigned."})
    try:
        commit = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):
        commit = None
    write_json(stage/"preprocessing_report.json", {"dataset":DATASET,"role":"Supplementary participant study",
               "status":"WARN","run_id":run_id,"utc":stamp,"script_version":VERSION,"specification":SPEC,"git":commit,
               "raw_dir":str(raw),"source_version":"Local workbook identified by SHA-256","python":platform.python_version(),
               "openpyxl":openpyxl.__version__,"script_sha256":sha256(Path(__file__)),
               "shared_code_sha256":{p:sha256(Path(__file__).with_name(p)) for p in ("model3_common.py","preprocess_northampton_12week.py")},
               "worksheet_extent":dimensions,"populated_columns":"A:CY","blank_columns_in_extent":blank_columns,
               "participant_rows":COHORT,"summary_rows":SUMMARY,"nomenclature":nomenclature,
               "validation":{"status":"PASS","groups":dict(groups),"participants":len(ids),"measurement_columns":68,
               "log_columns":33,"measurement_cells":len(long),"missing_measurements":sum(missing.values()),
               "formula_count":sum(regions.values()),"formulas_by_region":dict(regions),"formula_caches":dict(cache_states),
               "observed_log_input_edge_cases":dict(edges),"raw_integrity":"PASS","staged_reconciliation":"PASS"},
               "missing_by_field":dict(missing),"missing_by_id":dict(missing_by_id),"missing_by_timepoint":dict(missing_by_phase),
               "issues":issues,"usage":"Independent study cohort. Group descriptions in RAW!A40:B41 apply only to this workbook. "
               "No cross-study linkage, imputation, formula recalculation or inferred time windows. MVIC/MVEC semantic aliases blocked.",
               "artifacts":{p.name:sha256(p) for p in sorted(stage.iterdir())}})
    print(f"[PASS] {dict(groups)}, 68 measurement columns, 33 log columns, {len(long)} cells, {len(formulas)} formulas. Raw hashes and staged outputs reconciled.")
    print("[WARN] See validation_issues.csv for group scope, formula semantics and unresolved nomenclature.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser, DATASET)
    try:
        staged_run(parser.parse_args(), DATASET, transform)
    except (ValueError, OSError, KeyError, BadZipFile, csv.Error) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
