"""Preprocess six independent Mendeley worksheets under the Model 3 Phase B contract."""
import argparse
import csv
import platform
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from zipfile import BadZipFile

import openpyxl
from openpyxl.utils import get_column_letter

from model3_common import ROOT, add_arguments, inventory, require, sha256, staged_run, write_csv, write_json
from preprocess_northampton_12week import numeric_tokens

DATASET = "Mendeley_Resistance_Study"
FILE = "Raw data.xlsx"
VERSION = "0.1.0"
SPEC = "Mendeley v1.0 / Model 3 handoff v1.1"
REGISTER = ROOT / "docs/preprocessing_specifications/Model_3_Muscle_Development/model3_open_issues_v1.1.csv"
ISSUES = {"M3-007", "M3-008", "M3-009", "M3-010", "M3-014"}
LOC = ("dataset", "source_file", "source_sheet", "source_row")
LAYOUT = {
    "All subjects": ("all_subjects", 7, 47),
    "Biopsy subjects": ("biopsy_subjects", 9, 18),
    "Feret distribution T1": ("feret_t1", 4, 37),
    "Feret distribution T2": ("feret_t2", 4, 37),
    "Feret distribution T2a": ("feret_t2a", 4, 37),
    "CSA distribution T2": ("csa_t2", 4, 28),
}
PHASE = {"B": "Baseline", "T": "Post-training", "D": "Post-detraining", "R": "Post-retraining"}
BIOPSY = {
    "Fibretype1": (1, "%"), "Fibretype2a": (1, "%"), "Fibretype2ax": (1, "%"), "Fibretype2x": (1, "%"),
    **{f"Fibredia_{t}": (2, "µm") for t in ("T1", "T2", "T2a")},
    **{f"CSA_{t}": (3, "µm²") for t in ("T1", "T2", "T2a")},
    **{f"SC_{t}": (4, "per 100 fibres") for t in ("T1", "T2")},
    **{f"MYO_{t}": (5, "per fibre") for t in ("T1", "T2")},
    **{f"MND_{t}": (6, "mm² per myonucleus") for t in ("T1", "T2")},
}
ALL = {"SPT": (1, "Nm"), "PP": (2, "W"), "IKPT": (3, "Nm")}
ALL_LEGENDS = (
    "Static peak torque (Nm) at baseline (B), after training (T), after detraining (D) and after retraining (R)",
    "Peak Power (W)", "Isokinetic peak torque (Nm)",
    "1-repetition maximum on the leg press (kg) at week 0, 4, 8, 12 of the training period and at week 0, 4, 8, 12 of the retraining period",
)
BIOPSY_LEGENDS = ("Fibre type distribution (%) ", "Fibre size as minimum Feret diameter (µm)",
    "Fibre size as cross-sectional area (µm²)", "Number of satellite cells per 100 fibres ",
    "Number of myonuclei per fibre", "Myonuclear domain (mm² per myonucleus)")
MAP_FIELDS = (*LOC, "source_column", "source_header", "output", "output_field", "value_unit",
              "bin_unit", "source_phase", "phase_label", "source_week", "legend_cell")


def column_contract(sheet, header_row, output):
    """Keep original fields verbatim; timepoint and unit annotations live only in this map."""
    name = sheet.title
    fields = []
    def add(label, unit="", bin_unit="", phase="", description="", week="", legend=""):
        pos = len(fields) + 1
        require(sheet.cell(header_row, pos).value == label,
                f"{name}!{get_column_letter(pos)}{header_row}: unexpected source header")
        fields.append((DATASET, FILE, name, header_row, get_column_letter(pos), label, output,
                       label, unit, bin_unit, phase, description, week, legend))

    add("SubjectID" if name == "Biopsy subjects" else "ID")
    add("GROUP")
    if header_row == 4:
        add("Time")
        csa = name.startswith("CSA")
        bin_unit = "µm²" if csa else "µm"
        fibre_type = {"T1": "I", "T2": "II", "T2a": "IIa"}[name.split()[-1]]
        legends = ("Cross sectional area categories (µm²)" if csa else "Feret diameter categories (µm)",
                   f"% of the total number of type {fibre_type} fibres")
        labels = [f"{n}-{n+500}" for n in range(500,15000,500)] + ["22000-22500"] if csa else [
            f"{n}-{n+5}" for n in range(25,110,5)]
        for label in labels:
            add(label, "%", bin_unit, legend="B1,B2")
    else:
        biopsy = name == "Biopsy subjects"
        legends = BIOPSY_LEGENDS if biopsy else ALL_LEGENDS
        for base, (line, unit) in (BIOPSY if biopsy else ALL).items():
            for phase, description in PHASE.items():
                label = "Fibretype 1_R" if (base, phase) == ("Fibretype1", "R") else f"{base}_{phase}"
                add(label, unit, phase=phase, description=description, legend=f"B{line}")
        if not biopsy:
            for phase, period in (("T","training"), ("R","retraining")):
                for week in (0,4,8,12):
                    add(f"1RM_{phase}{week}", "kg", phase=phase, description=period, week=week, legend="B4")
    for i, text in enumerate(legends,1):
        require(sheet.cell(i,2).value == text, f"{name}!B{i}: unit or source definition changed")
    require(sheet.max_column == len(fields), f"{name}: unexpected column extent")
    return fields


def stored(cell, tokens):
    if cell.value is None:
        return ""
    if cell.data_type == "n":
        require(cell.coordinate in tokens, f"{cell.parent.title}!{cell.coordinate}: missing numeric token")
        return tokens[cell.coordinate]
    return str(cell.value)


def staged_table(stage, filename, fields, rows):
    write_csv(stage / filename, fields, rows)
    with (stage / filename).open(encoding="utf8", newline="") as stream:
        reader = csv.reader(stream)
        require(next(reader) == list(fields), f"{filename}: staged header mismatch")
        for i, row in enumerate(rows, 1):
            require(next(reader, None) == [str(v) for v in row], f"{filename}: staged row {i} differs")
        require(next(reader, None) is None, f"{filename}: excess staged rows")


def transform(raw, stage):
    before = inventory(raw)
    require(FILE in before, f"Missing {FILE}")
    for name in before:
        require(name == FILE or any(p.startswith("._") or p == ".DS_Store" for p in Path(name).parts),
                f"Unexpected input requires review: {name}")
    run_id = str(uuid.uuid4())
    stamp = datetime.now(timezone.utc).isoformat()
    path = raw / FILE
    book = openpyxl.load_workbook(path)
    stats, outputs, mappings, registry, logs, findings = {}, {}, [], [], [], []
    def emit(filename, fields, rows, source_sheet, operation, count, parameters):
        staged_table(stage, filename, fields, rows)
        outputs[filename] = {"fields": fields, "rows": len(rows), "mapping": parameters}
        logs.append((run_id, FILE, source_sheet, filename, operation, ",".join(fields),
                     count, len(rows), parameters, VERSION, SPEC))

    try:
        require(set(book.sheetnames) == set(LAYOUT), "Unexpected worksheet inventory")
        for name, (suffix, header, last) in LAYOUT.items():
            print(f"Validating {name}...", flush=True)
            sheet = book[name]
            output = "mendeley_" + suffix + ".csv"
            fields = column_contract(sheet, header, output)
            labels = [f[5] for f in fields]
            mappings.extend(fields)
            tokens = numeric_tokens(path, name)
            # This source release contains literals only. A new formula requires
            # classification and cache review before its value can enter these tables.
            legend = {}
            for cells in sheet.iter_rows():
                for c in cells:
                    if c.value is None:
                        continue
                    require(c.data_type != "f", f"{name}!{c.coordinate}: unreviewed formula; export blocked")
                    require(c.row <= last, f"{name}!{c.coordinate}: unexpected content below participant region")
                    if c.row < header:
                        legend[c.coordinate] = stored(c, tokens)
            dist = header == 4
            offset = 3 if dist else 2
            data, keys, local_ids, groups = [], set(), {}, Counter()
            missing, missing_by_id, observations = Counter(), Counter(), Counter()
            totals = []
            for n in range(header+1,last+1):
                row = sheet[n][:len(labels)]
                values = [stored(c,tokens) for c in row]
                identifier, group = values[:2]
                require(identifier and group in ("CTR","EXE"), f"{name}!A{n}: invalid ID/group")
                time = values[2] if dist else ""
                require(not dist or time in PHASE.values(), f"{name}!C{n}: unexpected time label")
                key = (identifier,time)
                require(key not in keys, f"{name} row {n}: duplicate local observation {key}")
                keys.add(key)
                first_row, first_group = local_ids.setdefault(identifier,(n,group))
                require(group == first_group, f"{name}!B{n}: inconsistent local group for {identifier}")
                groups[group] += 1
                observations[identifier] += 1
                for label, c in zip(labels[offset:],row[offset:]):
                    require(c.data_type == "n", f"{name}!{c.coordinate}: unexpected measurement type")
                    missing[label] += int(c.value is None)
                    missing_by_id[identifier] += int(c.value is None)
                data.append((DATASET, FILE, name, n, *values))
                if dist:
                    bins = values[offset:]
                    if "" in bins:
                        findings.append(("M3-008",name,n,"incomplete distribution; sum unavailable"))
                    else:
                        total = sum(map(Decimal,bins))
                        totals.append(total)
                        if total != 100:
                            findings.append(("M3-008",name,n,f"source bin sum = {total}%"))
            if name == "All subjects":
                require(len(local_ids)==40 and groups=={"EXE":30,"CTR":10}, "All-subject cohort mismatch")
            else:
                expected_ids = "ABCDEF" if suffix == "csa_t2" else "ABCDEFGHI"
                require(set(local_ids)==set(expected_ids), f"{name}: local ID coverage mismatch")
                for identifier in expected_ids:
                    expected_group = "EXE" if identifier in "ABCDEF" else "CTR"
                    expected_count = (4 if expected_group=="EXE" else 3) if dist else 1
                    require(local_ids[identifier][1]==expected_group and observations[identifier]==expected_count,
                            f"{name}: unexpected local coverage for {identifier}")
            for identifier,(n,group) in local_ids.items():
                registry.append((DATASET,FILE,name,n,identifier,group,observations[identifier]))
            emit(output, (*LOC,*labels),data,name,"extract worksheet",last-header,
                 f"Rows {header+1}-{last}, original columns and ordering; blanks retained")
            # Reconcile independently using the written locators and source cells.
            with (stage / output).open(encoding="utf8",newline="") as stream:
                seen = set()
                for record in csv.DictReader(stream):
                    n = int(record["source_row"])
                    require(n not in seen and header<n<=last and record["source_sheet"]==name,
                            f"{output}: invalid source locator")
                    seen.add(n)
                    for j,label in enumerate(labels,1):
                        c = sheet.cell(n,j)
                        require(record[label]==stored(c,tokens),f"{output}: source mismatch at {c.coordinate}")
                require(len(seen)==last-header,f"{output}: incomplete coverage")
            stats[name] = {"header_row":header, "source_rows":[header+1,last], "records":len(data),
                           "worksheet_local_ids":len(local_ids),"group_record_counts":dict(groups),
                           "observations_per_id":dict(observations),"missing_by_column":dict(missing),
                           "missing_by_id":dict(missing_by_id),"legend":legend,"formula_cells":0}
            if dist:
                stats[name]["complete_row_sum_range_percent"] = [str(min(totals)),str(max(totals))] if totals else []
                stats[name]["complete_distribution_rows"] = len(totals)
                stats[name]["exact_sums_outside_100"] = sum(x!=100 for x in totals)
    finally:
        book.close()
    emit("mendeley_column_mapping.csv", MAP_FIELDS, mappings, "six worksheets", "map source headers",
         len(mappings), "Keep exact source column, header and position; annotate units and phase separately")
    emit("mendeley_participant_registry.csv", (*LOC,"local_id","source_group","worksheet_records"),registry,
         "six worksheets","index worksheet-local IDs",sum(s["records"] for s in stats.values()),
         "One row per worksheet and local ID; source_row is its first occurrence. No shared participant key.")
    after = inventory(raw)
    require(before == after,"Raw source inventory or SHA-256 changed")
    write_csv(stage/"input_inventory.csv",("dataset","relative_path","bytes","extension","sha256_before","sha256_after","disposition"),
              [(DATASET,k,(raw/k).stat().st_size,Path(k).suffix,v,after[k],"source workbook" if k==FILE else "excluded metadata")
               for k,v in before.items()])
    with REGISTER.open(encoding="utf-8-sig",newline="") as stream:
        issues = [r for r in csv.DictReader(stream) if r["issue_id"] in ISSUES]
    require({r["issue_id"] for r in issues}==ISSUES,"Missing Mendeley issue dispositions")
    findings.append(("M3-009","CSA distribution T2",4,"AG4: 22000-22500 retained after 14500-15000"))
    findings.append(("M3-009","Biopsy subjects",9,"F9: source spelling Fibretype 1_R retained"))
    issue_rows = [(r["issue_id"],r["status"],"warning",FILE,"","",r["topic"],r["safe_handling"]) for r in issues]
    issue_rows.extend((i,"open","warning",FILE,s,n,detail,"Preserve source values and order")
                      for i,s,n,detail in findings)
    write_csv(stage/"validation_issues.csv",("issue_id","status","severity","source_file","source_sheet","source_row","finding","disposition"),issue_rows)
    write_csv(stage/"transformation_log.csv",("run_id","source_file","source_sheet","output","operation","fields",
              "rows_in","rows_out","parameters","script_version","specification"),logs)
    write_json(stage/"schema_manifest.json",{"version":VERSION,"specification":SPEC,"outputs":outputs,
               "workbook":FILE,"column_mapping":"mendeley_column_mapping.csv","source_row":"one-based integer",
               "types":"IDs, source headers, groups and time labels are strings. Measurement cells are numeric; CSV retains original workbook numeric text.",
               "null":"empty field","units":"See column mapping and verbatim source legends in report."})
    try:
        commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):
        commit = None
    write_json(stage/"preprocessing_report.json",{"dataset":DATASET,"role":"Supplementary participant study",
               "status":"WARN","utc":stamp,"run_id":run_id,"script_version":VERSION,"specification":SPEC,
               "git":commit,"python":platform.python_version(),"openpyxl":openpyxl.__version__,"raw_dir":str(raw),
               "source_version":"Local workbook identified by input SHA-256","script_sha256":sha256(Path(__file__)),
               "shared_code_sha256":{p:sha256(Path(__file__).with_name(p)) for p in ("model3_common.py","preprocess_northampton_12week.py")},
               "validation":{"status":"PASS","raw_integrity":"PASS","staged_reconciliation":"PASS","worksheets":stats},
               "issues":issues,"usage":"Keep each sheet independent. No participant linkage or pooling across sheets or studies. "
               "Preserve source codes, missingness, bin order and percentages; exact timing and reasons for missingness remain unknown.",
               "artifacts":{p.name:sha256(p) for p in sorted(stage.iterdir())}})
    print("[PASS] 40 all-subject and 9 biopsy records; Feret 33/33/33, CSA 24. All six source tables and raw hashes reconciled.")
    print("[WARN] Review validation_issues.csv and preprocessing_report.json before sign-off.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser,DATASET)
    try:
        staged_run(parser.parse_args(),DATASET,transform)
    except (ValueError,OSError,KeyError,csv.Error,BadZipFile) as exc:
        print(f"[FAIL] {exc}",file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
