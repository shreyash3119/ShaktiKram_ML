"""Stage the nine NHANES source modules without changing their native SAS representation."""
import csv
import hashlib
import platform
import shutil
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from model4_common import ROOT, arguments, publish, require, sha256, tree_files, write_csv, write_json

DATASET = "NHANES"
VERSION = "0.1.0"
SPEC = "NHANES v1.2 / Model 4 handoff v1.2; owner-approved Phase C staging only"
REGISTER = ROOT / "docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Master_Open_Issues_Register_v1.2.csv"
GATES = {"M4-001","M4-002","M4-003","M4-004","M4-005","M4-031","M4-033"}
DESIGN = {"WTMEC2YR", "WTINT2YR", "SDMVSTRA", "SDMVPSU"}
PROVENANCE = ("dataset","role","cycle","module","source_file","staged_table","source_record","SEQN")
# Frozen Phase B file inventory and column profiles. Digests identify the approved local release
# and the ordered, newline-delimited source variable names respectively.
EXPECTED = {
    "NHANES_2011_2012/BMX_G.xpt": (9338, 26,
        "4814bfc3047ed400b9d43d285f8c3ea7c940ac6489404a9b699579715d158ec3",
        "0dfe0f51b3bcb98c756027f2277b1ab43b94526bb9db52dec5f51d8b5e1e299d"),
    "NHANES_2011_2012/DEMO_G.xpt": (9756, 48,
        "eaf0525d1952626885af3e935415a1f66ad62c18698080e7354789c125af252d",
        "b44c529e8156b3b77a8f4fc73c7e697a599245a8dbdd94dcf78eeb140bf9df5f"),
    "NHANES_2011_2012/DXX_G.xpt": (5692, 93,
        "df4a9741ef55866ca039b0a01f55ab4d3dd55f83f4ee845ca03e8bfca9a65099",
        "40b60c92444e5e6878f3402bc253fa79c042fbb801e3e5fef31842ece7893488"),
    "NHANES_2013_2014/BMX_H.xpt": (9813, 26,
        "fd5e9fc6e6aab0a4aee6e699f51497bbc9b62101f7f43aee924c473e38fd9442",
        "0dfe0f51b3bcb98c756027f2277b1ab43b94526bb9db52dec5f51d8b5e1e299d"),
    "NHANES_2013_2014/DEMO_H.xpt": (10175, 47,
        "f8f0cbb3085a323d4cde22349b164878fea1e64dbc404e65b5815c7816b547d7",
        "9d939c2beab01bea7d03777b7209d1f163ef1e204970785442eff3e3e5e49d19"),
    "NHANES_2013_2014/DXX_H.xpt": (6033, 93,
        "792ebf3791156367832a01be0c96286ef8da1f540a1d674077f5af12951e99e5",
        "40b60c92444e5e6878f3402bc253fa79c042fbb801e3e5fef31842ece7893488"),
    "NHANES_2017_2018/BMX_J.xpt": (8704, 21,
        "8d675e42d8826ac98714b2c3dd4c5138a5e353fb4424f7eff5e6db4a01ce838a",
        "6d6c2377df612709c97924f4033c27e5a92b1168b4c60f7a6599a86db6aff416"),
    "NHANES_2017_2018/DEMO_J.xpt": (9254, 46,
        "c0b46e0345ea19404928656277c8b0d10b0cca348a9b2fe4fc3c67e8b7ee73ec",
        "577f70e6febeb74e37e34e2c0de9783f43561b66aaeae8026ba3840e2840417d"),
    "NHANES_2017_2018/DXX_J.xpt": (5114, 93,
        "de16420ff3f978f72dbcc6a83c64de041440f29ad1f516f5e1cc5476af994ff1",
        "40b60c92444e5e6878f3402bc253fa79c042fbb801e3e5fef31842ece7893488"),
}
POLICY = {
    "population": "Adult objective 18-59; retain every module record, including records outside that range.",
    "coverage": "Cross-sectional cycles and independent modules. SEQN overlap is descriptive only.",
    "missingness": "Native SAS missing values, status/invalidity flags and numeric codes preserved. Module absence is distinct from variable absence and item missingness.",
    "survey_design": "Retain original weights, strata and PSU. No pooled weights or population inference.",
    "method": "The NHANES BCA option adds 5% of lean mass to fat mass; retain source-adjusted estimates without further adjustment. Cross-method comparability is unresolved.",
    "units": "Identity mapping for all variables. Preserve DXA grams and percent fat; no target derivation. Choice of lean mass including/excluding BMC as fat-free mass counterpart remains open.",
    "scope": "Source staging only. No joins, filters, harmonization, feature engineering or modeling.",
}


def scoped_inventory(raw):
    """Only inspect the three authorized cycle directories in the shared raw root."""
    result = {}
    for folder in sorted({Path(f).parent for f in EXPECTED}):
        source = raw / folder
        require(source.is_dir() and source.resolve().is_relative_to(raw), f"Invalid cycle directory: {source}")
        for name in tree_files(source):
            path = source / name
            result[path.relative_to(raw).as_posix()] = sha256(path)
    xpt_files = {f for f in result if f.lower().endswith(".xpt") and not Path(f).name.startswith("._")}
    require(xpt_files == set(EXPECTED), f"Unexpected or missing XPT files: {xpt_files ^ set(EXPECTED)}")
    return result


def module_info(source, target, expected, module):
    rows, width, digest, names_digest = expected
    require(sha256(target) == digest, f"Staged native table differs: {target}")
    # Each module fits comfortably in memory; only the current module pair is resident.
    with pd.read_sas(source, format="xport", iterator=True) as reader:
        metadata = [{k: v.decode("latin-1") if isinstance(v, bytes) else v for k,v in field.items()
                     if k in ("name","label","ntype","field_length","nform","niform","num_decimals")}
                    for field in reader.fields]
        original = reader.read()
    staged = pd.read_sas(target, format="xport")
    require(original.shape == (rows,width), f"{source.name}: unexpected dimensions {original.shape}")
    columns = list(original.columns)
    require(original.columns.is_unique and hashlib.sha256("\n".join(columns).encode()).hexdigest() == names_digest,
            f"{source.name}: ordered variable list differs from Phase B")
    require(original.equals(staged), f"{source.name}: values, types, missingness or row order differ")
    seqn = staged["SEQN"]
    require(seqn.notna().all() and seqn.is_unique, f"{source.name}: missing or duplicate SEQN")
    if module == "DEMO":
        require(DESIGN <= set(columns), f"{source.name}: survey design fields missing")
    # Store IDs as round-trip numeric strings in the index. Native identifiers stay in XPT.
    keys = [repr(float(v)) for v in seqn]
    return keys, {"rows": rows, "source_columns": columns, "variable_metadata": metadata,
                  "source_missing_counts": original.isna().sum().to_dict(), "seqn_unique": len(keys),
                  "seqn_missing": 0, "native_sha256": digest, "source_value_reconciliation": "PASS"}


def transform(raw, stage):
    before = scoped_inventory(raw)
    run_id = str(uuid.uuid4())
    stamp = datetime.now(timezone.utc).isoformat()
    with REGISTER.open(encoding="utf-8-sig",newline="") as stream:
        issues = [r for r in csv.DictReader(stream) if r["issue_id"] in GATES]
    require({r["issue_id"] for r in issues} == GATES, "Incomplete NHANES issue register")
    modules, ids, logs = {}, {}, []
    def index_rows():
        for rel, info in modules.items():
            for n, seqn in enumerate(ids[rel],1):
                yield (DATASET,"Primary",info["cycle"],info["module"],rel,info["table"],n,seqn)

    for rel, expected in EXPECTED.items():
        src = raw / rel
        cycle = Path(rel).parent.name.removeprefix("NHANES_").replace("_","-")
        module = src.stem.split("_")[0]
        require(before[rel] == expected[2], f"{rel}: SHA-256 differs from inspected source")
        table = f"staging/{cycle}/{module}/{src.name}"
        target = stage / table
        target.parent.mkdir(parents=True)
        shutil.copyfile(src,target)
        keys, info = module_info(src,target,expected,module)
        modules[rel] = dict(info,cycle=cycle,module=module,table=table)
        ids[rel] = keys
        logs.append((run_id,rel,table,"byte-preserving native XPT staging","all source variables",
                     len(keys),len(keys),"unchanged source order, units, SAS formats and missing encodings",VERSION,SPEC))
        print(f"[PASS] {cycle} {module}: {len(keys):,} rows, {len(info['source_columns'])} variables",flush=True)
    total = sum(len(keys) for keys in ids.values())
    require(total == 73879 and len(modules)==9,"Nine-module count reconciliation failed")
    provenance = "record_provenance.csv"
    write_csv(stage/provenance,PROVENANCE,index_rows())
    with (stage/provenance).open(encoding="utf8",newline="") as stream:
        reader = csv.reader(stream)
        require(next(reader)==list(PROVENANCE),"Provenance header mismatch")
        for expected in index_rows():
            require(next(reader,None)==list(map(str,expected)),f"Provenance mismatch at {expected[4:7]}")
        require(next(reader,None) is None,"Excess provenance records")
    logs.append((run_id,"nine independent modules",provenance,"index source records","cycle,module,SEQN,source_record",
                 total,total,"one-based record within named module; Primary role",VERSION,SPEC))
    coverage = []
    for cycle in sorted({info["cycle"] for info in modules.values()}):
        sets = {info["module"]:set(ids[rel]) for rel,info in modules.items() if info["cycle"]==cycle}
        for left,right in (("DEMO","BMX"),("DEMO","DXX"),("BMX","DXX")):
            overlap = len(sets[left] & sets[right])
            require(overlap==len(sets[right]),f"{cycle} {left}/{right}: coverage differs from Phase B")
            coverage.append((cycle,left,right,overlap,len(sets[left])-overlap,len(sets[right])-overlap))
    write_csv(stage/"module_coverage.csv",("cycle","left_module","right_module","intersection_ids","left_only_ids","right_only_ids"),coverage)
    presence = {}
    for info in modules.values():
        variables = presence.setdefault(info["module"],{})
        for col in info["source_columns"]:
            variables.setdefault(col,[]).append(info["cycle"])
    write_json(stage/"schema_manifest.json",{"version":VERSION,"specification":SPEC,"role":"Primary",
               "native_schema":"Staged XPT schema and labels are identical to source. Units unchanged; full scientific codebook review deferred.",
               "provenance_index":PROVENANCE,"modules":modules,"observed_cycles_by_module_and_variable":presence})
    after = scoped_inventory(raw)
    require(before == after, "Raw SHA-256 or cycle inventory changed during staging")
    write_csv(stage/"input_inventory.csv",("relative_file","bytes","sha256_before","sha256_after","disposition"),
              [(f,(raw/f).stat().st_size,h,after[f],"native table" if f in EXPECTED else "outside module inventory") for f,h in before.items()])
    write_csv(stage/"transformation_log.csv",("run_id","source","output","operation","fields","rows_in","rows_out","parameters","script_version","specification"),logs)
    write_csv(stage/"validation_issues.csv",("issue_id","status","severity","topic","resolution_gate","evidence_or_gap"),
              [(r["issue_id"],r["status"],"warning",r["topic"],r["resolution_gate"],r["evidence_or_gap"]) for r in issues])
    try:
        commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):
        commit = None
    shared = Path(__file__).with_name("model4_common.py")
    write_json(stage/"preprocessing_report.json",{"dataset":DATASET,"role":"Primary","complete":True,"status":"WARN",
        "run_id":run_id,"utc":stamp,"script_version":VERSION,"specification":SPEC,"raw_dir":str(raw),
        "python":platform.python_version(),"pandas":pd.__version__,"git":commit,"script_sha256":sha256(Path(__file__)),
        "shared_sha256":{p.name:sha256(p) for p in (shared,shared.with_name("model3_common.py"))},
        "validation":{"status":"PASS","tables":len(modules),"source_module_records":total,"staged_module_records":total,
        "raw_integrity":"PASS","native_bytes_and_decoded_values":"PASS","per_module_seqn":"PASS","record_provenance":"PASS",
        "records_by_source":{f:m["rows"] for f,m in modules.items()}},
        "coverage":"module_coverage.csv","schema_and_missingness":"schema_manifest.json","open_issues":issues,
        "restrictions":POLICY,"artifacts":{f:sha256(stage/f) for f in sorted(tree_files(stage))}})
    print(f"[PASS] {total:,} source module records; nine independent tables and record locators reconciled.")
    print("[WARN] See validation_issues.csv for deferred analytical decisions.")


def main():
    args = arguments(__doc__, DATASET)
    try:
        publish(args,DATASET,transform)
    except (OSError,ValueError,KeyError,csv.Error) as exc:
        print(f"[FAIL] {exc}",file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
