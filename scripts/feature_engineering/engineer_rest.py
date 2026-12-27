"""Build the REST supplementary Group A tables from the pinned Phase C release."""
import argparse
import csv
import gzip
import json
import os
import shutil
import sys
import tempfile
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from engineer_pmdata import read_json, require, rows, sha

VERSION = "0.1.0"
SOURCE_RUN = "eda7d870-7097-477f-ac03-aea854bc953c"
ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets/recovery_performance"
SPEC = ROOT / "docs/feature_engineering_specifications/Model_2_Recovery_Performance/REST_Phase_D.md"
DAILY = "rest_daily_responses.csv"
ACT = "rest_actigraphy.csv.gz"
HASHES = {
    DAILY: "8a586f388a05913cc6195c0f1ec9a74a12ee62ae0dd436479ae627660a763a59",
    ACT: "f9f091efd7572d180498156d0f757dff8a14d9a186c4658d1c52f1085b279b43",
}
FIELDS = ["sleepquality", "sleepdura_sr", "fatigue", "soreness", "readiness", "handgrip_kg_parsed"]
OBSERVED = [273, 280, 278, 273, 280, 142]
SIGNALS = ["x", "y", "z", "vm"]
LABELS = ["n", "s", "w", ""]
COUNTS = {
    "CK": [212613, 531698, 273769, 0],
    "Oakley": [212613, 333894, 471573, 0],
    "Sadeh": [212613, 334981, 470486, 0],
    "fourier_HMM": [212613, 334259, 471208, 0],
    "LSTM": [212613, 291145, 514142, 180],
}
RESP = "response_descriptors.csv"
COV = "actigraphy_coverage.csv"
MANIFEST = "release_manifest.json"
CHECKSUM = "release_manifest.sha256"
RESPONSE_COPIES = ["source_file", "source_row", "id", *FIELDS[:-1], "handgrip_kg", FIELDS[-1]]
RESP_HEADER = [*RESPONSE_COPIES, *(f + "_observed" for f in FIELDS), "duplicate_content"]
COV_HEADER = ["source_file", "participant_id", "recording_rows"]
for channel in SIGNALS:
    COV_HEADER.extend([channel + "_observed_count", channel + "_missing_count"])
for method in COUNTS:
    COV_HEADER.extend(method + "_" + suffix for suffix in
                      ("n_count", "s_count", "w_count", "missing_count", "observed_fraction"))


def flag(condition):
    return "true" if condition else "false"


def responses(src, header):
    source = list(rows(src / DAILY, header))
    require(len(source) == 370, "Response count mismatch")
    original = [k for k in header if k not in ("handgrip_kg_parsed", "source_dataset", "source_file", "source_row")]

    def content(r):
        return (r["source_file"], *(r[k] for k in original))

    frequency = Counter(content(r) for r in source)
    require(sorted(frequency.values()) == [1] * 368 + [2], "Duplicate content baseline mismatch")
    source.sort(key=lambda r: (r["source_file"], int(r["source_row"])))
    ids = Counter(r["id"] for r in source)
    require("" not in ids and len(ids) == 21 and min(ids.values()) == 17 and max(ids.values()) == 20,
            "Response ID coverage mismatch")
    require([sum(r[f] != "" for r in source) for f in FIELDS] == OBSERVED, "Response coverage mismatch")
    out = []
    for locator, r in enumerate(source, 2):
        require((r["source_dataset"], r["source_file"], r["source_row"]) ==
                ("REST", "daily_responses.csv", str(locator)), "Response locator mismatch")
        require(r["handgrip_kg"].strip().replace(",", ".") == r["handgrip_kg_parsed"]
                and bool(r["handgrip_kg"]) == bool(r["handgrip_kg_parsed"]), "Grip lineage mismatch")
        values = [r[k] for k in RESPONSE_COPIES]
        out.append([*values, *(flag(r[k] != "") for k in FIELDS), flag(frequency[content(r)] > 1)])
    return out


def recordings(src, schema, profiles):
    files = schema["source_files"]
    require(len(files) == len(set(files)) == 21, "Recording inventory mismatch")
    summaries = {name: Counter() for name in files}
    header = schema["columns"]
    with gzip.open(src / ACT, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        require(next(reader) == header, "Actigraphy header mismatch")
        dataset, file_col, locator, pid = map(header.index, ("source_dataset", "source_file", "source_row", "participant_id"))
        signal_cols = [(k, header.index(k)) for k in SIGNALS]
        method_cols = [(k, header.index(k)) for k in COUNTS]
        players = {name: Path(name).stem for name in files}
        for record in reader:
            require(len(record) == len(header), "Actigraphy width mismatch")
            name = record[file_col]
            require(name in summaries and record[dataset] == "REST" and record[pid] == players[name],
                    "Actigraphy file or participant mismatch")
            c = summaries[name]
            c["rows"] += 1
            require(record[locator] == str(c["rows"] + 1), "Actigraphy locator missing, repeated or out of order")
            for k, i in signal_cols:
                if record[i] == "":
                    c[k] += 1
            for k, i in method_cols:
                label = record[i]
                require(label in LABELS, f"Unexpected {k} label {label!r}")
                c[k, label] += 1
    out = []
    pooled = Counter()
    for name, c in sorted(summaries.items()):
        profile = profiles[name]
        n = c["rows"]
        require(n == profile["rows"] == 48480, f"{name}: recording length mismatch")
        result = [name, players[name], str(n)]
        for k in SIGNALS:
            require(c[k] == profile["missing_by_column"].get(k, 0) == 0, f"{name}: {k} availability mismatch")
            result.extend([str(n - c[k]), str(c[k])])
        for k in COUNTS:
            counts = [c[k, label] for label in LABELS]
            require(sum(counts) == n and counts == [profile["algorithm_label_counts"][k].get(label, 0)
                                                     for label in LABELS], f"{name}: {k} label mismatch")
            result.extend(map(str, counts))
            result.append(f"{(n - counts[-1]) / n:.12f}")
        pooled.update(c)
        out.append(result)
    require(pooled["rows"] == 1018080, "Observation count mismatch")
    for k, baseline in COUNTS.items():
        require([pooled[k, label] for label in LABELS] == baseline, f"{k}: pooled label mismatch")
    return out


def write_verified(stage, name, header, records):
    path = stage / name
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(records)
    actual = [list(row.values()) for row in rows(path, header)]
    require(actual == records, f"{name}: staged values, types, locators or ordering mismatch")
    return {"rows": len(actual), "columns": header, "sha256": sha(path)}


def build(src, stage, dest, argv):
    names = [*HASHES, "preprocessing_report.json", "schema_manifest.json"]
    before = {n: sha(src / n) for n in names}
    report = read_json(src / "preprocessing_report.json")
    schema = read_json(src / "schema_manifest.json")
    require(report["dataset"] == "REST" and report["run_id"] == SOURCE_RUN and report["complete"] is True
            and not report["failed_files"] and report["status"] == "WARN", "Phase C release identity/status mismatch")
    for name, expected in HASHES.items():
        require(before[name] == report["outputs"][name]["sha256"] == expected, f"{name}: input checksum mismatch")
        require(schema[name] == report["schema"][name] and schema[name]["key"] == ["source_file", "source_row"],
                f"{name}: Phase C schema or key mismatch")
    outputs = {
        RESP: write_verified(stage, RESP, RESP_HEADER, responses(src, schema[DAILY]["columns"])),
        COV: write_verified(stage, COV, COV_HEADER, recordings(src, schema[ACT], report["files"])),
    }
    require(before == {n: sha(src / n) for n in names}, "Phase C input changed during build")
    manifest = {
        "dataset": "REST", "run_id": str(uuid.uuid4()), "version": VERSION, "specification_version": "1.0",
        "utc": datetime.now(timezone.utc).isoformat(), "source_run_id": SOURCE_RUN, "source_status": report["status"],
        "source_limitations": report["limitations"], "inputs_sha256_before_and_after": before,
        "specification_sha256": sha(SPEC), "script_sha256": sha(Path(__file__)), "argv": argv,
        "cwd": str(Path.cwd()), "processed_dir": str(src), "output_dir": str(dest), "outputs": outputs,
        "lineage": {
            RESP: {"input": DAILY, "grain": ["source_file", "source_row"], "copied": RESPONSE_COPIES,
                   "observed_flags": FIELDS, "observed_rule": "nonempty corresponding descriptor",
                   "duplicate_content": "all original response fields within source_file; both members retained"},
            COV: {"input": ACT, "group": "source_file", "input_key": ["source_file", "source_row"],
                  "participant_id": "copied local ID verified against filename stem", "signals": SIGNALS,
                  "methods": list(COUNTS), "literal_labels": LABELS, "denominator": "all rows in recording",
                  "counts": "exact label and empty-string counts; channel observed = denominator minus missing",
                  "observed_fraction": "nonblank method outputs divided by recording_rows"},
        },
        "validation": {"status": "PASS", "response_observed": dict(zip(FIELDS, OBSERVED)),
                       "response_missing": dict(zip(FIELDS, (370-n for n in OBSERVED))),
                       "duplicate_members": 2, "recordings": 21, "observations": 1018080,
                       "classifier_totals_in_literal_order": COUNTS,
                       "checks": ["input identity, schemas and checksums", "source keys, identities and duplicate content",
                                  "response coverage and handgrip provenance", "per-recording lineage and coverage",
                                  "pooled literal counts and denominators", "staged schemas and exact read-back",
                                  "unchanged Phase C inputs"]},
        "restrictions": ["Supplementary descriptive and coverage analysis only. Groups B-D restricted.",
                         "M2-REST-001 through 006 open. Questionnaire separate, including unassigned record.",
                         "Phase C explicit-path evidence, licensing and formal owner sign-off pending."],
    }
    path = stage / MANIFEST
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (stage / CHECKSUM).write_text(f"{sha(path)}  {MANIFEST}\n", encoding="ascii")
    require(read_json(path) == manifest and (stage / CHECKSUM).read_text().split() == [sha(path), MANIFEST],
            "Manifest read-back failed")
    require(all(sha(stage / n) == v["sha256"] for n, v in outputs.items()), "Staged artifact checksum mismatch")
    return manifest["run_id"]


def run(src, dest, overwrite, argv):
    require(not dest.is_symlink() and not dest.is_junction(), "Linked destination")
    src, dest = src.resolve(), dest.resolve()
    # Inside the project, confine publication to REST feature releases.
    if dest.is_relative_to(ROOT):
        require((BASE / "features/REST").resolve() in dest.parents, "Destination outside REST feature releases")
    require(not (src.is_relative_to(dest) or dest.is_relative_to(src) or ROOT.is_relative_to(dest)),
            "Destination overlaps protected files")
    dest.parent.mkdir(parents=True, exist_ok=True)
    lock = dest.with_name("." + dest.name + ".lock")
    with lock.open("x") as f:
        f.write(str(os.getpid()))
    try:
        exists = dest.exists()
        if exists:
            require(overwrite and dest.is_dir(), "Destination exists; --overwrite required for an owned release")
            require({p.name for p in dest.iterdir()} == {RESP, COV, MANIFEST, CHECKSUM}
                    and all(p.is_file() and not p.is_symlink() for p in dest.iterdir()), "Unrecognized destination")
            old = read_json(dest / MANIFEST)
            require(old.get("dataset") == "REST" and old.get("source_run_id") == SOURCE_RUN
                    and (dest / CHECKSUM).read_text().split() == [sha(dest / MANIFEST), MANIFEST]
                    and all(old["outputs"][n]["sha256"] == sha(dest / n) for n in (RESP, COV)),
                    "Existing release identity or integrity mismatch")
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".rest-d4-") as tmp:
            stage = Path(tmp) / "release"
            stage.mkdir()
            run_id = build(src, stage, dest, argv)
            backup = dest.with_name(f".{dest.name}.{uuid.uuid4().hex}.previous")
            if exists:
                dest.rename(backup)
            try:
                stage.rename(dest)
            except BaseException:
                if exists:
                    backup.rename(dest)
                raise
            if exists:
                shutil.rmtree(backup)
            print(f"Published {run_id} to {dest}; 370 responses and 21 recordings.")
    finally:
        lock.unlink()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version=VERSION)
    cli.add_argument("--processed-dir", type=Path, required=True)
    cli.add_argument("--output-dir", type=Path, required=True)
    cli.add_argument("--overwrite", action="store_true")
    args = cli.parse_args()
    try:
        run(args.processed_dir, args.output_dir, args.overwrite, sys.argv[1:])
    except (OSError, ValueError, csv.Error, KeyError, StopIteration) as exc:
        cli.exit(2, f"REST D4 failed: {exc}\n")


if __name__ == "__main__":
    main()
