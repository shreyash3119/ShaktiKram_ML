"""Northampton 12-Week primary study: source-preserving Phase C export."""
import argparse
import csv
import platform
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from posixpath import join, normpath
from zipfile import BadZipFile, ZipFile
from xml.etree import ElementTree

import openpyxl
from openpyxl.utils import get_column_letter

from model3_common import ROOT, add_arguments, inventory, require, sha256, staged_run, write_csv, write_json

DATASET = "Northampton_12_Week"
FILE = "public_data_2.xlsx"
SHEET = "Sheet1"
VERSION = "0.1.0"
SPEC = "Northampton 12-Week v1.0 / Model 3 handoff v1.1"
REGISTER = ROOT / "docs/preprocessing_specifications/Model_3_Muscle_Development/model3_open_issues_v1.1.csv"
SOURCE = (DATASET, FILE, SHEET)
LOC = ("dataset", "source_file", "source_sheet")
PREFIX = "northampton_12week_"
MAP = ("source_column", "header_1", "header_2", "wide_field", "kind", "metric", "timepoint",
       "week", "interval_hours", "unit", "nomenclature_rows", "mapping_note")
EXPECTED_GROUPS = {"Control": 13, "G1X": 12, "G2X": 11}
BLANK = ""


def reviewed_mapping(sheet):
    """Construct the reviewed A:CW layout; compare both header cells at every position."""
    rows = []

    def add(header, sub="", kind="measurement", metric=None, phase="", week="", interval="",
            unit="", legend="", note=""):
        i = len(rows) + 1
        col = get_column_letter(i)
        require((sheet.cell(1, i).value, sheet.cell(2, i).value) == (header, sub or None),
                f"Header changed at {col}1:{col}2; review the column mapping")
        wide = header if i <= 7 else f"{col}_{header}" + (f"_{sub}" if sub else "")
        rows.append(dict(zip(MAP, (col, header, sub, wide, kind, metric or header, phase,
                                   week, interval, unit, legend, note))))

    for h in ("Group", "ID", "Age", "Height", "Mass", "BMI", "Adherence"):
        add(h, kind="identifier" if h in ("Group", "ID") else "participant_attribute")
    phases = (("Baseline", "BL"), ("MT", "MT"), ("PT", "PT"))
    for h, unit, legend in (("Power", "W", "50"), ("VL Thickness", "mm", "51"),
                            ("VL FL", "", "52,53"), ("VL PA", "", "52,53"), ("MVIC", "N·m", "54")):
        for sub, phase in phases:
            add(h, sub, phase=phase, unit=unit, legend=legend,
                note="Duplicate VL FL nomenclature; semantic mapping withheld (M3-003)"
                if legend == "52,53" else "")
    for h, weeks, unit, legend in (("MVEC", 13, "N", "55"), ("Work", 11, "kJ", "67"),
                                   ("RPE", 11, "", "68")):
        for week in range(1, weeks + 1, 2):
            add(h, f"Week {week}", week=week, unit=unit, legend=legend)
    bases = ("MVIC", "RTD100", "RTD150", "RTD200", "RTD250", "RTD300", "RTDPEAK",
             "J100", "J150", "J200", "J250", "J300")
    for base, legend in zip(bases, (54, *range(56, 67))):
        for sub, phase in phases:
            h = "MVIC_log" if base == "MVIC" else f"{base}_{phase}_Log"
            add(h, sub, kind="source_log", metric=base + "_log", phase=phase, legend=f"{legend},69",
                note="Source log value; no log base or transformed unit assigned")
    for interval in (24, 48):
        for week in range(1, 13):
            add(f"Muscle_soreness {interval} hr wk{week}", metric="Muscle_soreness",
                interval=interval, week=week)
    require(len(rows) == sheet.max_column == 101, "Expected exactly 101 reviewed source columns")
    return rows


def numeric_tokens(path, sheet):
    """Keep the workbook's exact stored numeric text, including formula caches."""
    # Obtain the actual worksheet part from the workbook relationships.
    with ZipFile(path) as z:
        book = ElementTree.fromstring(z.read("xl/workbook.xml"))
        entry = next(s for s in book.findall(".//{*}sheet") if s.get("name") == sheet)
        rel_id = next(v for k, v in entry.attrib.items() if k.endswith("}id"))
        rels = ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels if r.get("Id") == rel_id)
        part = normpath(join("xl", target)).lstrip("/")
        xml = ElementTree.fromstring(z.read(part))
    return {c.get("r"): c.findtext("{*}v") for c in xml.findall(".//{*}c")
            if c.get("t", "n") == "n" and c.findtext("{*}v") not in (None, "")}


def transform(raw, stage):
    before = inventory(raw)
    require(FILE in before, f"Missing {FILE}")
    for name in before:
        require(name == FILE or any(p.startswith("._") or p == ".DS_Store" for p in Path(name).parts),
                f"Unexpected input requires review: {name}")
    path = raw / FILE
    book = openpyxl.load_workbook(path)
    cache = openpyxl.load_workbook(path, data_only=True)
    try:
        require(book.sheetnames == [SHEET], "Worksheet inventory changed")
        sheet = book[SHEET]
        require(sheet.max_row == 108, "Worksheet row extent changed")
        mapping = reviewed_mapping(sheet)
        tokens = numeric_tokens(path, SHEET)
        def value(c):
            if c.value is None:
                return BLANK
            if c.data_type == "n":
                require(c.coordinate in tokens, f"Missing numeric token at {c.coordinate}")
                return tokens[c.coordinate]
            return c.value

        legend = {c.coordinate: c.value for row in sheet.iter_rows(min_row=45, max_row=69)
                  for c in row if c.value is not None}
        anchors = {"A45": "NOMENCLATURE", "A52": "VL FL", "A53": "VL FL",
                   "C52": "Vastus lateralis fascicle length (mm)",
                   "C53": "Vastus lateralis pennation angle (°)", "C50": "Power (W)",
                   "C51": "Vastus lateralis thickness (mm)", "C54": "Maximal Isometric Torque (N·m)",
                   "C55": "Maximal Eccentric Force (N)", "C67": "Mechanical work (kJ)",
                   "C69": "Log transformed metric"}
        require(all(legend.get(k) == v for k, v in anchors.items()), "Nomenclature changed; review units")
        require(all(c.value is None for row in sheet.iter_rows(min_row=39, max_row=44) for c in row),
                "Unexpected content in blank separator rows")

        run_id = str(uuid.uuid4())
        stamp = datetime.now(timezone.utc).isoformat()
        outputs, logs = {}, []
        def emit(name, fields, rows, operation, source_count, parameters):
            filename = PREFIX + name + ".csv"
            write_csv(stage / filename, fields, rows)
            with (stage / filename).open(encoding="utf8", newline="") as stream:
                reader = csv.reader(stream)
                require(next(reader) == list(fields), f"{filename}: staged columns differ")
                for number, row in enumerate(rows, 1):
                    require(next(reader, None) == [str(v) for v in row],
                            f"{filename}: staged row {number} differs from its source projection")
                require(next(reader, None) is None, f"{filename}: excess rows")
            outputs[filename] = {"fields": fields, "rows": len(rows), "mapping": parameters}
            logs.append((run_id, FILE, SHEET, filename, operation, ",".join(fields), source_count,
                         len(rows), parameters, VERSION, SPEC))

        wide, long, calculation = [], [], []
        ids, groups = set(), Counter()
        missing, by_id, by_period = Counter(), Counter(), Counter()
        for row in sheet.iter_rows(min_row=3, max_row=38):
            number = row[0].row
            group, identifier = value(row[0]), value(row[1])
            require(group in EXPECTED_GROUPS and row[1].data_type == "n" and identifier.isdigit(),
                    f"Invalid participant key at row {number}")
            require(identifier not in ids, f"Duplicate participant ID at row {number}")
            ids.add(identifier)
            groups[group] += 1
            require(all(c.data_type == "n" for c in row[2:]), f"Non-numeric participant field at row {number}")
            require(group != "Control" or row[6].value is None, f"Unexpected Control adherence at G{number}")
            wide.append((*SOURCE, number, *(value(c) for c in row)))
            for c, m in zip(row, mapping):
                is_null = c.value is None
                missing[m["wide_field"]] += int(is_null)
                by_id[identifier] += int(is_null)
                if c.column <= 7:
                    continue
                period = (m["timepoint"] or f"Week {m['week']}") + (
                    f" / {m['interval_hours']} h" if m["interval_hours"] else "")
                by_period[period] += int(is_null)
                long.append((*SOURCE, number, c.column_letter, identifier, group, m["metric"],
                             m["kind"], m["timepoint"], m["week"], m["interval_hours"], m["unit"], value(c)))
        numeric_ids = sorted(map(int, ids))
        require(len(wide) == len(ids) == 36 and groups == EXPECTED_GROUPS and
                (numeric_ids[0], numeric_ids[-1]) == (1, 42), "Participant reconciliation failed")
        require(len(long) == 36 * 94, "Participant measurement-cell count differs")
        # Inventory every nonempty calculation-region cell, including literal operands.
        # Fail on formulas outside that region rather than exporting them as measurements.
        formula_count = 0
        for row in sheet.iter_rows():
            for c in row:
                if c.data_type == "f":
                    require(c.row >= 70, f"Formula outside reviewed calculation region: {c.coordinate}")
                if c.row < 70 or c.value is None:
                    continue
                formula = c.data_type == "f"
                cached = cache[SHEET][c.coordinate]
                formula_count += int(formula)
                calculation.append((*SOURCE, c.coordinate, "formula" if formula else "literal",
                                    c.value if formula else "", value(cached) if formula else "",
                                    value(c) if not formula else "", "unverified purpose; excluded"))
        require(formula_count == 35 and len(calculation) == 70, "Calculation-region layout changed")
        emit("column_mapping", (*LOC, *MAP), [(*SOURCE, *(m[k] for k in MAP)) for m in mapping],
             "map both headers", 101, "Reviewed A1:CW2; exact source column and wide field identify each mapping")
        emit("participants", (*LOC, "source_row", *(m["wide_field"] for m in mapping)), wide,
             "retain participant rows", 36, "Sheet1 rows 3-38; group and ID are the first two source columns")
        emit("measurements_long", (*LOC, "source_row", "source_column", "participant_id", "group",
             "metric", "kind", "timepoint", "week", "interval_hours", "unit", "value"), long,
             "reshape measurement cells", 36 * 94, "H:CW; one row per source cell including nulls; join mapping on source_column")
        # Reconcile from staged locators back to the workbook, independently of output order.
        with (stage / (PREFIX + "measurements_long.csv")).open(encoding="utf8", newline="") as stream:
            seen_cells = set()
            for item in csv.DictReader(stream):
                address = item["source_column"] + item["source_row"]
                c = sheet[address]
                require(3 <= c.row <= 38 and 8 <= c.column <= 101 and address not in seen_cells
                        and item["value"] == value(c) and item["group"] == value(sheet.cell(c.row, 1))
                        and item["participant_id"] == value(sheet.cell(c.row, 2)),
                        f"Staged long record differs at {address}")
                seen_cells.add(address)
            require(len(seen_cells) == 36 * 94, "Incomplete staged measurement coverage")
        emit("formula_inventory", (*LOC, "source_cell", "kind", "formula_text", "cached_value",
             "literal_value", "disposition"), calculation, "inventory calculation region", len(calculation),
             "Rows 70-108; formulas and literal cells retained separately by kind; no recalculation")
    finally:
        book.close()
        cache.close()

    after = inventory(raw)
    require(after == before, "Raw inventory or SHA-256 changed during preprocessing")
    write_csv(stage / "input_inventory.csv", ("dataset", "relative_path", "extension", "bytes",
              "sha256_before", "sha256_after", "disposition"),
              [(DATASET, k, Path(k).suffix, (raw / k).stat().st_size, v, after[k],
                "source workbook" if k == FILE else "excluded metadata") for k, v in before.items()])
    write_csv(stage / "transformation_log.csv", ("run_id", "source_file", "sheet", "output", "operation",
              "fields", "source_count", "output_count", "parameters", "script_version", "specification"), logs)
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        issues = [r for r in csv.DictReader(stream) if r["dataset"] == "Northampton 12-Week"]
    require({r["issue_id"] for r in issues} >= {f"M3-00{i}" for i in range(1, 5)}, "Missing issue dispositions")
    write_csv(stage / "validation_issues.csv", ("issue_id", "status", "severity", "source_file",
              "source_sheet", "topic", "evidence", "disposition"), [(r["issue_id"], r["status"], "warning",
              FILE, SHEET, r["topic"], r["evidence_or_gap"], r["safe_handling"]) for r in issues])
    write_json(stage / "schema_manifest.json", {"version": VERSION, "specification": SPEC,
               "inputs": {FILE: {"sheet": SHEET, "headers": [1, 2], "column_mapping": PREFIX+"column_mapping.csv"}},
               "outputs": outputs, "csv_rules": {"encoding": "UTF-8", "null": "empty field",
               "source_values": "Numeric cells retain their exact stored XML numeric text. IDs are identifiers.",
               "integer_fields": ["source_row", "week", "interval_hours"],
               "nullable_fields": "Source measurements and attributes may be blank; optional mapping, unit, schedule and formula fields are blank when unavailable.",
               "other_fields": "Source labels, provenance and formula expressions are text."}})
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                                         stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    report = {"dataset": DATASET, "role": "Primary participant study", "run_id": run_id, "utc": stamp,
              "status": "WARN", "script_version": VERSION, "specification": SPEC, "git": commit,
              "python": platform.python_version(), "openpyxl": openpyxl.__version__, "raw_dir": str(raw),
              "source_version": "Local workbook identified by input SHA-256; release version unpinned",
              "script_sha256": sha256(Path(__file__)), "shared_sha256": sha256(Path(__file__).with_name("model3_common.py")),
              "validation": {"status": "PASS", "participants": len(ids), "groups": dict(groups),
              "id_gaps": sorted(set(range(1, 43))-set(numeric_ids)), "mapped_columns": len(mapping),
              "source_measurement_cells": len(long), "formula_cells": formula_count,
              "missing_formula_caches": sum(r[4] == "formula" and r[6] == "" for r in calculation),
              "raw_integrity": "PASS", "staged_reconciliation": "PASS"},
              "regions": {"1-2": "headers", "3-38": "participants", "39-44": "blank",
                          "45-69": "nomenclature", "70-108": "calculation inventory only"},
              "nomenclature": legend, "missing_by_source_field": dict(missing),
              "missing_by_participant": dict(by_id), "missing_by_measurement_period": dict(by_period),
              "issues": issues, "usage": "Separate study cohort. Preserve nulls, source groups, RPE values and source logs. No cross-study joins or physiological interpretation.",
              "artifacts": {p.name: sha256(p) for p in sorted(stage.iterdir())}}
    write_json(stage / "preprocessing_report.json", report)
    print(f"[PASS] {len(ids)} participants {dict(groups)}, {len(mapping)} columns, {len(long)} measurement cells, {formula_count} formulas; raw and staged outputs reconciled.")
    print("[WARN] See validation_issues.csv for group definitions, RPE, VL nomenclature and calculation purpose.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser, DATASET)
    try:
        staged_run(parser.parse_args(), DATASET, transform)
    except (OSError, ValueError, KeyError, csv.Error, BadZipFile) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
