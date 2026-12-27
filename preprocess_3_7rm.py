"""
ShaktiKram_ML — 3-7RM Strength Test
Phase C, Model 1. Implements: 3-7RM Preprocessing Specification v1.3.

Reads (read-only):  datasets/progress_tracking/raw/3-7RM_Strength_Test/Data.xlsx
                    datasets/progress_tracking/raw/3-7RM_Strength_Test/ScalingData_all_measure_variables.xlsx
Writes (only after validation, never over existing files without --overwrite):
    exercise_performance.csv, participant_profile.csv, anthropometric_profile.csv,
    preprocessing_report.txt, transformation_log.csv
into datasets/progress_tracking/processed/3-7RM_Strength_Test/ (or --output-dir).

Importing this module has no side effects. Raw files are never written to; their SHA-256 is
recorded before and after the run as evidence.

Usage (from any folder):
    python preprocess_3_7rm.py --dry-run
    python preprocess_3_7rm.py --output-dir D:\\scratch\\3-7rm
    python preprocess_3_7rm.py                      # final location; refuses if outputs exist
    python preprocess_3_7rm.py --overwrite          # replace existing outputs deliberately
"""
import argparse
import csv
import hashlib
import logging
import math
import os
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

# =====================================================================================
# 1. PATHS
# Script location:
# F:\Projects\ShaktiKram_ML\scripts\preprocessing\preprocess_3_7rm.py
# parents[0] = preprocessing; parents[1] = scripts; parents[2] = project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = (
    PROJECT_ROOT / "datasets" / "progress_tracking" / "raw" / "3-7RM_Strength_Test"
)
INPUT_FILE = RAW_DIR / "Data.xlsx"
SCALING_INPUT_FILE = RAW_DIR / "ScalingData_all_measure_variables.xlsx"
OUTPUT_DIR = (
    PROJECT_ROOT / "datasets" / "progress_tracking" / "processed"
    / "3-7RM_Strength_Test"
)

PERFORMANCE_OUTPUT_FILE = "exercise_performance.csv"
PROFILE_OUTPUT_FILE = "participant_profile.csv"
ANTHROPOMETRIC_OUTPUT_FILE = "anthropometric_profile.csv"
REPORT_OUTPUT_FILE = "preprocessing_report.txt"
TRANSFORMATION_LOG_OUTPUT_FILE = "transformation_log.csv"
OUTPUT_FILES = (
    PERFORMANCE_OUTPUT_FILE, PROFILE_OUTPUT_FILE, ANTHROPOMETRIC_OUTPUT_FILE,
    REPORT_OUTPUT_FILE, TRANSFORMATION_LOG_OUTPUT_FILE,
)

SCRIPT_ID = "scripts/preprocessing/preprocess_3_7rm.py"
SCRIPT_VERSION = "0.2.0"
SPEC_VERSION = "3-7RM Preprocessing Specification v1.3"


# 2. WORKSHEETS
PERFORMANCE_SHEET = "3-7RM"
PROFILE_SHEET = "General descriptives"
SCALING_SHEET = "Scal_dat"


# 3. PARTICIPANT ROW RANGES (inclusive)
PERFORMANCE_FIRST_ROW = 3
PERFORMANCE_LAST_ROW = 30
PROFILE_FIRST_ROW = 3
PROFILE_LAST_ROW = 30
SCALING_HEADER_ROW = 1
SCALING_FIRST_ROW = 2
SCALING_LAST_ROW = 29


# 4. EXPECTED COUNTS
EXPECTED_PARTICIPANTS = 28
EXPECTED_EXERCISES = 15
EXPECTED_SCALING_COLUMNS = 40


# 5. PERFORMANCE WORKSHEET COLUMNS (1-based; Excel letters in comments)
PERFORMANCE_ID_COLUMN = 1       # A
EXERCISE_FIRST_COLUMN = 4       # D
EXERCISE_LAST_COLUMN = 33       # AG
EXERCISE_COLUMN_STEP = 2        # Weight/Reps pairs
EXERCISE_NAME_ROW = 1           # merged exercise names (value sits in the first cell of each pair)
EXERCISE_UNIT_ROW = 2           # "Weight (kg)" / "Reps"


# 6. PROFILE WORKSHEET COLUMNS (1-based; Excel letters in comments)
PROFILE_ID_COLUMN = 3                  # C
PROFILE_SEX_COLUMN = 4                 # D
PROFILE_AGE_COLUMN = 5                 # E
PROFILE_BODY_MASS_COLUMN = 6          # F
PROFILE_HEIGHT_COLUMN = 7             # G
PROFILE_BODY_FAT_PERCENT_COLUMN = 10  # J; column I deliberately excluded
PROFILE_TRAINING_EXPERIENCE_COLUMN = 11  # K
# Column L (training sessions/week) is deliberately excluded.
PROFILE_BODY_FAT_FRACTION_COLUMN = 9   # I (excluded from output; used only for a consistency check)
PROFILE_TRAINING_SESSIONS_COLUMN = 12  # L (excluded from output; Excel date conversion, M1-018)
PROFILE_NOTE_RANGE = ("N", 1, 4)       # workbook note cells N1:N4 copied into the report as provenance


# 7. EXPECTED HEADER LABELS
EXPECTED_WEIGHT_HEADER = "Weight (kg)"
EXPECTED_REPS_HEADER = "Reps"
# Scal_dat: exact header names, original order. Columns 1-3 are NOT measurements.
EXPECTED_SCALING_HEADERS = [
    'SUBJECT_NUMBER',
    'GENDER',
    'AGE-ANSUR88',
    'WEIGHT',
    'ACR_HT-SIT',
    'ACR-RADL_LNTH',
    'AXILLA_HT',
    'BIACROMIAL_BRTH',
    'BIDELTOID_BRTH',
    'BUTT_DEPTH',
    'CALF_HT',
    'CERVIC_HT_SITTING',
    'CHEST_BRTH',
    'CHEST_DEPTH',
    'CHEST_HT',
    'CROTCH_HT',
    'FOOT_BRTH',
    'FOOT_LNTH',
    'FOREARM-HAND_LENTH',
    'HAND_BRTH_AT_METACARPALE',
    'HAND_LNTH',
    'HEAD_BRTH',
    'HEAD_LNTH',
    'HEEL_BRTH',
    'HIP_BRTH',
    'ILIOCRISTALE_HT',
    'INTERPUPILLARY_DIST',
    'PATELLA-MID_HT',
    'LATERAL_FEMORAL_EPICONDYLE_HT',
    'LATERAL-MALLEOUS_HT',
    'RADIALE-STYLION_LNTH',
    'SCYE_DEPTH',
    'SHOULDER_ELBOW_LNTH',
    'SHOULDER_LNTH',
    'SLEEVE-OUTSEAM_LNTH',
    'STATURE',
    'SUPRASTERNALE_HT',
    'TENTH_RIB',
    'TROCHANTERION_HT',
    'WRIST_CIRC-STYLION',
]
SCALING_NON_MEASUREMENT_COLUMNS = 3     # 1 SUBJECT_NUMBER key, 2 GENDER attribute, 3 AGE-ANSUR88 demographic
SCALING_COLUMN_ROLES = (["participant key", "participant attribute", "demographic attribute"]
                        + ["anthropometric measurement"] * 37)


# 8. LABEL MAPS
EXERCISE_NAME_MAP = {
    "Tricpes extension": "Triceps extension",
}
SEX_CODE_MAP = {
    1: "Male",
    2: "Female",
}


# 9. MEASUREMENT VALIDATION POLICIES
ZERO_LOAD_POLICY = "retain_and_flag_for_review"
MIN_EXPECTED_REPS = 3
MAX_EXPECTED_REPS = 7
OUT_OF_RANGE_REPS_POLICY = "retain_and_flag"

MISSING_LOAD_POLICY = "exclude_and_log"
MISSING_REPS_POLICY = "exclude_and_log"
NEGATIVE_LOAD_POLICY = "exclude_and_log"
NON_WHOLE_REPS_POLICY = "exclude_and_log"
# Not stated in the specification (gap-filling, conservative, awaiting owner confirmation):
NON_NUMERIC_LOAD_POLICY = "exclude_and_log"
# Whole-number validation must accept 7 and 7.0:
# after numeric/finite checks, test value == int(value).
QA_ZERO_LOAD = "ZERO_LOAD_REVIEW"
QA_REPS_OUTSIDE = "REPS_OUTSIDE_3_7"
QA_SEPARATOR = "|"
HEIGHT_PLAUSIBLE_METRES = (1.0, 2.5)    # unit sanity check only; no conversion is ever applied


# 10. OUTPUT SCHEMAS
# qa_flag is empty for clean records. If flagged, use:
# ZERO_LOAD_REVIEW and/or REPS_OUTSIDE_3_7, joined with "|".
PERFORMANCE_OUTPUT_COLUMNS = [
    "subject_id", "exercise", "load_kg", "reps", "qa_flag"
]
PROFILE_OUTPUT_COLUMNS = [
    "subject_id", "sex_code", "sex", "age", "body_mass_kg",
    "height_m", "body_fat_pct", "training_experience_years"
]
TRANSFORMATION_LOG_COLUMNS = [
    "source_file", "source_sheet", "source_field_or_label", "output_field",
    "transformation", "reason", "affected_count",
]

log = logging.getLogger("preprocess_3_7rm")


def print_configuration_summary():
    """Print resolved paths and key configuration; create nothing."""
    print("=" * 65)
    print("SHAKTIKRAM ML — 3-7RM PREPROCESSING CONFIGURATION")
    print("=" * 65)
    print(f"Script / version:   {SCRIPT_ID} {SCRIPT_VERSION}  ({SPEC_VERSION})")
    print(f"Project root:       {PROJECT_ROOT}")
    print(f"Input workbook:     {INPUT_FILE}")
    print(f"Input exists:       {INPUT_FILE.exists()}")
    print(f"Scaling workbook:   {SCALING_INPUT_FILE}")
    print(f"Scaling exists:     {SCALING_INPUT_FILE.exists()}")
    print(f"Output directory:   {OUTPUT_DIR}")
    print("Output directory created by import/summary: No")
    print(f"Worksheets:         {PERFORMANCE_SHEET!r}, {PROFILE_SHEET!r}, {SCALING_SHEET!r}")
    print(f"Expected people:    {EXPECTED_PARTICIPANTS}")
    print(f"Expected exercises: {EXPECTED_EXERCISES}")
    print(f"Performance rows:   {PERFORMANCE_FIRST_ROW}-{PERFORMANCE_LAST_ROW}")
    print(f"Profile rows:       {PROFILE_FIRST_ROW}-{PROFILE_LAST_ROW}")
    print(f"Scaling rows:       {SCALING_FIRST_ROW}-{SCALING_LAST_ROW} ({EXPECTED_SCALING_COLUMNS} columns)")
    print(f"Performance cols:   {PERFORMANCE_OUTPUT_COLUMNS}")
    print(f"Profile cols:       {PROFILE_OUTPUT_COLUMNS}")
    print(f"Zero-load policy:   {ZERO_LOAD_POLICY}")
    print(f"Expected reps:      {MIN_EXPECTED_REPS}-{MAX_EXPECTED_REPS} ({OUT_OF_RANGE_REPS_POLICY})")
    print("Output filenames:")
    for filename in OUTPUT_FILES:
        print(f"  - {filename}")
    print("=" * 65)


# =====================================================================================
# HELPERS
class StopProcessing(Exception):
    """A hard validation failure: nothing is written."""


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_blank(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def is_finite_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def fmt(v):
    """CSV text for a value. Floats use the shortest round-trip repr: exact, never rounded."""
    if v is None:
        return ""
    if isinstance(v, bool):
        raise StopProcessing(f"Unexpected boolean value {v!r}")
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        s = repr(v)
        if float(s) != v:
            raise StopProcessing(f"Round-trip failure formatting {v!r}")
        return s
    return str(v)


def check_paths(raw_dir, output_dir, overwrite, dry_run):
    for p in (raw_dir / INPUT_FILE.name, raw_dir / SCALING_INPUT_FILE.name):
        if not p.is_file():
            raise StopProcessing(f"Required input file not found: {p}")
    out, raw = output_dir.resolve(), raw_dir.resolve()
    if out == raw or raw in out.parents or out in raw.parents:
        raise StopProcessing(f"Output directory must be outside the raw directory: {out}")
    if "raw" in {part.lower() for part in out.parts}:
        raise StopProcessing(f"Output path must not be inside any 'raw' folder: {out}")
    existing = [f for f in OUTPUT_FILES if (output_dir / f).exists()]
    if existing and not overwrite and not dry_run:
        raise StopProcessing(
            "Refusing to overwrite existing outputs without --overwrite: " + ", ".join(existing))


# =====================================================================================
# READERS
def read_exercise_blocks(ws):
    """Validate the two-row header and return the exercise blocks in source order."""
    blocks = []
    for col in range(EXERCISE_FIRST_COLUMN, EXERCISE_LAST_COLUMN + 1, EXERCISE_COLUMN_STEP):
        name = ws.cell(EXERCISE_NAME_ROW, col).value
        wh = ws.cell(EXERCISE_UNIT_ROW, col).value
        rh = ws.cell(EXERCISE_UNIT_ROW, col + 1).value
        loc = f"{get_column_letter(col)}:{get_column_letter(col + 1)}"
        if is_blank(name):
            raise StopProcessing(f"Missing exercise name above {loc}")
        if wh != EXPECTED_WEIGHT_HEADER or rh != EXPECTED_REPS_HEADER:
            raise StopProcessing(
                f"Unexpected sub-headers for {name!r} at {loc}: {wh!r}, {rh!r} "
                f"(expected {EXPECTED_WEIGHT_HEADER!r}, {EXPECTED_REPS_HEADER!r})")
        out_name = EXERCISE_NAME_MAP.get(name, name)
        blocks.append({"source_name": name, "name": out_name, "weight_col": col, "reps_col": col + 1, "loc": loc})
    if len(blocks) != EXPECTED_EXERCISES:
        raise StopProcessing(f"Expected {EXPECTED_EXERCISES} exercises, found {len(blocks)}")
    names = [b["name"] for b in blocks]
    if len(set(names)) != len(names):
        raise StopProcessing("Duplicate exercise names after mapping")
    return blocks


def read_ids(ws, col, first, last, label):
    ids = [ws.cell(r, col).value for r in range(first, last + 1)]
    if any(is_blank(i) for i in ids):
        raise StopProcessing(f"{label}: blank participant ID inside rows {first}-{last}")
    ids = [i if isinstance(i, str) else str(i) for i in ids]
    if len(set(ids)) != len(ids):
        raise StopProcessing(f"{label}: duplicate participant IDs")
    if len(ids) != EXPECTED_PARTICIPANTS:
        raise StopProcessing(f"{label}: expected {EXPECTED_PARTICIPANTS} participants, found {len(ids)}")
    return ids


# =====================================================================================
# BUILDERS
def build_performance(ws, blocks, ids):
    rows, exclusions, flag_counts = [], [], Counter()
    for offset, sid in enumerate(ids):
        r = PERFORMANCE_FIRST_ROW + offset
        for b in blocks:
            load = ws.cell(r, b["weight_col"]).value
            reps = ws.cell(r, b["reps_col"]).value
            reasons = []
            if is_blank(load):
                reasons.append("missing_load")
            elif not is_finite_number(load):
                reasons.append("non_numeric_load")
            elif load < 0:
                reasons.append("negative_load")
            if is_blank(reps):
                reasons.append("missing_reps")
            elif not is_finite_number(reps):
                reasons.append("non_numeric_reps")
            elif reps != int(reps):
                reasons.append("non_whole_reps")
            if reasons:
                exclusions.append({"subject_id": sid, "exercise": b["name"], "cells": f"{get_column_letter(b['weight_col'])}{r}:{get_column_letter(b['reps_col'])}{r}",
                                   "reasons": reasons, "load": load, "reps": reps})
                continue
            flags = []
            if load == 0:
                flags.append(QA_ZERO_LOAD)
            reps_int = int(reps)
            if not (MIN_EXPECTED_REPS <= reps_int <= MAX_EXPECTED_REPS):
                flags.append(QA_REPS_OUTSIDE)
            for f in flags:
                flag_counts[f] += 1
            rows.append([sid, b["name"], load, reps_int, QA_SEPARATOR.join(flags)])
    return rows, exclusions, flag_counts


def build_profile(ws, ids, formula_ws):
    rows, warnings, sex_counts = [], [], Counter()
    for offset, sid in enumerate(ids):
        r = PROFILE_FIRST_ROW + offset
        code = ws.cell(r, PROFILE_SEX_COLUMN).value
        sex = ""
        if is_finite_number(code) and code == int(code) and int(code) in SEX_CODE_MAP:
            code = int(code)
            sex = SEX_CODE_MAP[code]
        else:
            warnings.append(f"{sid}: sex code {code!r} not in {sorted(SEX_CODE_MAP)}; sex left empty")
        sex_counts[code] += 1
        vals = []
        for label, col in (("age", PROFILE_AGE_COLUMN), ("body_mass_kg", PROFILE_BODY_MASS_COLUMN),
                           ("height_m", PROFILE_HEIGHT_COLUMN), ("body_fat_pct", PROFILE_BODY_FAT_PERCENT_COLUMN),
                           ("training_experience_years", PROFILE_TRAINING_EXPERIENCE_COLUMN)):
            v = ws.cell(r, col).value
            if is_blank(v):
                warnings.append(f"{sid}: {label} missing (kept empty)")
                v = None
            elif not is_finite_number(v):
                warnings.append(f"{sid}: {label} non-numeric {v!r} (kept as read)")
            vals.append(v)
        age, mass, height, bf, exp = vals
        lo, hi = HEIGHT_PLAUSIBLE_METRES
        if is_finite_number(height) and not (lo <= height <= hi):
            warnings.append(f"{sid}: height {height} outside {lo}-{hi} m; NO conversion applied")
        rows.append([sid, code, sex, age, mass, height, bf, exp])
    # consistency / provenance checks (informational)
    frac_ok = 0
    formula_cols = Counter()
    for offset in range(len(ids)):
        r = PROFILE_FIRST_ROW + offset
        i, j = ws.cell(r, PROFILE_BODY_FAT_FRACTION_COLUMN).value, ws.cell(r, PROFILE_BODY_FAT_PERCENT_COLUMN).value
        if is_finite_number(i) and is_finite_number(j) and abs(i * 100 - j) < 1e-6:
            frac_ok += 1
        for col in range(PROFILE_ID_COLUMN, PROFILE_TRAINING_SESSIONS_COLUMN + 1):
            v = formula_ws.cell(r, col).value
            if isinstance(v, str) and v.startswith("="):
                formula_cols[get_column_letter(col)] += 1
    col_letter, r0, r1 = PROFILE_NOTE_RANGE
    notes = [(f"{col_letter}{r}", ws[f"{col_letter}{r}"].value) for r in range(r0, r1 + 1)
             if not is_blank(ws[f"{col_letter}{r}"].value)]
    return rows, warnings, sex_counts, frac_ok, formula_cols, notes


def read_scaling(path):
    wb = load_workbook(path, data_only=True)
    if SCALING_SHEET not in wb.sheetnames:
        raise StopProcessing(f"Sheet {SCALING_SHEET!r} not found in {path.name}")
    ws = wb[SCALING_SHEET]
    header = [ws.cell(SCALING_HEADER_ROW, c).value for c in range(1, ws.max_column + 1)]
    if header != EXPECTED_SCALING_HEADERS:
        diffs = [(i + 1, h, e) for i, (h, e) in enumerate(zip(header, EXPECTED_SCALING_HEADERS)) if h != e]
        raise StopProcessing(f"Scal_dat header mismatch (columns {len(header)} vs {EXPECTED_SCALING_COLUMNS}): {diffs[:5]}")
    if ws.max_row > SCALING_LAST_ROW:
        raise StopProcessing(f"Scal_dat has rows beyond row {SCALING_LAST_ROW} (max_row={ws.max_row}); not covered by the specification")
    rows, warnings = [], []
    missing = Counter()
    for r in range(SCALING_FIRST_ROW, SCALING_LAST_ROW + 1):
        row = [ws.cell(r, c).value for c in range(1, EXPECTED_SCALING_COLUMNS + 1)]
        if is_blank(row[0]):
            raise StopProcessing(f"Scal_dat row {r}: blank SUBJECT_NUMBER")
        for idx, v in enumerate(row):
            if v is None:
                missing[EXPECTED_SCALING_HEADERS[idx]] += 1
            elif idx >= SCALING_NON_MEASUREMENT_COLUMNS and not is_finite_number(v):
                warnings.append(f"{row[0]}: {EXPECTED_SCALING_HEADERS[idx]} has non-numeric value {v!r} (kept as read)")
        rows.append(row)
    if len(rows) != EXPECTED_PARTICIPANTS:
        raise StopProcessing(f"Scal_dat: expected {EXPECTED_PARTICIPANTS} rows, found {len(rows)}")
    return rows, missing, warnings


# =====================================================================================
# TRANSFORMATION LOG
def build_log(perf_rows, exclusions, flag_counts, profile_rows, sex_counts, scal_rows, summary_rows_excluded):
    d, s = INPUT_FILE.name, SCALING_INPUT_FILE.name
    L = []
    add = lambda *a: L.append(list(a))
    n_pairs = len(perf_rows) + len(exclusions)
    add(d, PERFORMANCE_SHEET, "D1:AG30 (15 exercise pairs \u00d7 28 participants)", "exercise_performance rows",
        "reshape wide pairs to one row per participant-exercise", "long format required by specification", n_pairs)
    add(d, PERFORMANCE_SHEET, "Sub ID (col A)", "subject_id", "header-safe rename", "common key name", EXPECTED_PARTICIPANTS)
    add(d, PERFORMANCE_SHEET, EXPECTED_WEIGHT_HEADER, "load_kg", "header-safe rename; unit kg per source header and README; no rounding", "specification \u00a74", len(perf_rows))
    add(d, PERFORMANCE_SHEET, EXPECTED_REPS_HEADER, "reps", "header-safe rename; whole numbers stored as integers (7.0 -> 7)", "specification \u00a74", len(perf_rows))
    for src, dst in EXERCISE_NAME_MAP.items():
        n = sum(1 for r in perf_rows if r[1] == dst)
        add(d, PERFORMANCE_SHEET, src, dst, "exercise spelling correction", "source typo", n)
    for reason, n in sorted(Counter(x for e in exclusions for x in e["reasons"]).items()):
        add(d, PERFORMANCE_SHEET, "Weight/Reps pair", "(excluded)", f"exclude pair: {reason}", "specification \u00a74", n)
    for flag, n in sorted(flag_counts.items()):
        add(d, PERFORMANCE_SHEET, "Weight/Reps pair", "qa_flag", f"retain and set {flag}", "specification \u00a74", n)
    add(d, PROFILE_SHEET, "Sub ID (col C)", "subject_id", "header-safe rename", "common key name", EXPECTED_PARTICIPANTS)
    add(d, PROFILE_SHEET, "Gender", "sex_code", "copy original code", "preserve source code", EXPECTED_PARTICIPANTS)
    for code, n in sorted(sex_counts.items(), key=lambda x: str(x[0])):
        add(d, PROFILE_SHEET, "Gender", "sex", f"map {code} -> {SEX_CODE_MAP.get(code, '(unmapped)')}", "README: male = 1, female = 2", n)
    for src, dst in (("Age", "age"), ("Weight", "body_mass_kg"), ("Height", "height_m"),
                     ("% Body fat (*100)", "body_fat_pct"), ("Experience (years)", "training_experience_years")):
        add(d, PROFILE_SHEET, src, dst, "header-safe rename; no unit conversion (README: age years, weight kg, height m)", "specification \u00a75", EXPECTED_PARTICIPANTS)
    add(d, PROFILE_SHEET, "% Body fat (col I)", "(not output)", "column excluded", "fractional duplicate of column J (J = I \u00d7 100)", EXPECTED_PARTICIPANTS)
    add(d, PROFILE_SHEET, "Training sessions per week (col L)", "(not output)", "column excluded", "values converted to dates by Excel (M1-018); not reconstructed", EXPECTED_PARTICIPANTS)
    add(d, PROFILE_SHEET, "rows 31-46", "(not output)", "rows excluded", "summary statistic blocks, not participants", summary_rows_excluded)
    add(s, SCALING_SHEET, "all 40 columns", "anthropometric_profile.csv", "retain all columns in source order with original headers; no renaming",
        "owner-approved classification: 1 key, 1 attribute, 1 demographic attribute, 37 measurements", len(scal_rows))
    return L


# =====================================================================================
# VALIDATION
class Validation:
    def __init__(self):
        self.items = []

    def add(self, code, ok, detail, warn=False):
        self.items.append((code, "PASS" if ok else ("WARN" if warn else "FAIL"), detail))

    @property
    def failed(self):
        return [i for i in self.items if i[1] == "FAIL"]


def validate(v, ids_perf, ids_prof, ids_scal, blocks, perf_rows, exclusions, profile_rows, scal_rows, hashes_before, hashes_after, flag_counts):
    v.add("V01", set(ids_perf) == set(ids_prof) == set(ids_scal) and ids_perf == ids_prof == ids_scal,
          f"subject IDs identical (exact string match, same order) across the three sources: {len(ids_perf)} participants")
    v.add("V02", hashes_before == hashes_after, "raw workbooks unchanged (SHA-256 before == after)")
    v.add("V03", len(blocks) == EXPECTED_EXERCISES, f"{len(blocks)} exercise pairs, all sub-headers = {EXPECTED_WEIGHT_HEADER!r}/{EXPECTED_REPS_HEADER!r}")
    expected_pairs = EXPECTED_PARTICIPANTS * EXPECTED_EXERCISES
    v.add("V04", len(perf_rows) + len(exclusions) == expected_pairs,
          f"pair accounting: {len(perf_rows)} retained + {len(exclusions)} excluded = {len(perf_rows) + len(exclusions)} (expected {expected_pairs})")
    v.add("V05", len(profile_rows) == EXPECTED_PARTICIPANTS and len(scal_rows) == EXPECTED_PARTICIPANTS,
          f"profile rows {len(profile_rows)}, anthropometric rows {len(scal_rows)}")
    v.add("V06", all(len(r) == len(PERFORMANCE_OUTPUT_COLUMNS) for r in perf_rows) and all(len(r) == len(PROFILE_OUTPUT_COLUMNS) for r in profile_rows),
          "performance and profile rows match the specified column counts")
    v.add("V07", all(len(r) == EXPECTED_SCALING_COLUMNS for r in scal_rows) and
          len(SCALING_COLUMN_ROLES) == EXPECTED_SCALING_COLUMNS and Counter(SCALING_COLUMN_ROLES) ==
          Counter({"participant key": 1, "participant attribute": 1, "demographic attribute": 1, "anthropometric measurement": 37}),
          "anthropometric_profile: 40 columns; roles 1 key / 1 attribute / 1 demographic attribute / 37 measurements")
    allowed = {"", QA_ZERO_LOAD, QA_REPS_OUTSIDE, QA_ZERO_LOAD + QA_SEPARATOR + QA_REPS_OUTSIDE}
    v.add("V08", all(r[4] in allowed for r in perf_rows), "qa_flag values within the allowed set")
    v.add("V09", all(isinstance(r[3], int) and not isinstance(r[3], bool) for r in perf_rows), "reps stored as integers")
    v.add("V10", all(float(fmt(r[2])) == r[2] for r in perf_rows), "load_kg serialisation round-trips exactly (no rounding)")
    v.add("V11", all(r[2] >= 0 for r in perf_rows), "no negative load retained")


# =====================================================================================
# WRITERS
def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow([fmt(x) for x in r])


def write_report(path, ctx):
    L = []
    P = L.append
    P("ShaktiKram_ML \u2014 3-7RM preprocessing report")
    P("=" * 70)
    P(f"Script: {SCRIPT_ID} v{SCRIPT_VERSION}   Specification: {SPEC_VERSION}")
    P(f"Processed at (UTC): {ctx['timestamp']}")
    P(f"Mode: {ctx['mode']}")
    P("")
    P("INPUTS (read-only)")
    for p, h_before, h_after in ctx["hashes"]:
        P(f"  {p}\n    SHA-256 before: {h_before}\n    SHA-256 after : {h_after}")
    P(f"  Sheets read: {PERFORMANCE_SHEET!r}, {PROFILE_SHEET!r} (Data.xlsx); {SCALING_SHEET!r} (ScalingData)")
    P(f"  Formula cells in {PROFILE_SHEET!r} participant rows (values read as cached results), by column: {dict(ctx['formula_cols']) or 'none'}")
    P(f"  Workbook note cells in {PROFILE_SHEET!r}: {ctx['notes'] or 'none'}")
    P("")
    P("COUNTS")
    P(f"  Participants: performance {EXPECTED_PARTICIPANTS}, profile {len(ctx['profile_rows'])}, anthropometric {len(ctx['scal_rows'])}")
    P(f"  Exercises: {len(ctx['blocks'])}")
    P(f"  Performance: {len(ctx['perf_rows']) + len(ctx['exclusions'])} source pairs -> {len(ctx['perf_rows'])} output rows; {len(ctx['exclusions'])} excluded")
    P(f"  Profile rows: {len(ctx['profile_rows'])} x {len(PROFILE_OUTPUT_COLUMNS)} columns")
    P(f"  Anthropometric rows: {len(ctx['scal_rows'])} x {EXPECTED_SCALING_COLUMNS} columns")
    P("")
    P("EXCLUSIONS BY REASON")
    reasons = Counter(x for e in ctx["exclusions"] for x in e["reasons"])
    P("  none" if not reasons else "\n".join(f"  {k}: {n}" for k, n in sorted(reasons.items())))
    for e in ctx["exclusions"][:50]:
        P(f"    {e['subject_id']} / {e['exercise']} ({e['cells']}): {','.join(e['reasons'])}; load={e['load']!r}, reps={e['reps']!r}")
    P("")
    P("QA FLAGS (rows retained)")
    P("  none" if not ctx["flag_counts"] else "\n".join(f"  {k}: {n}" for k, n in sorted(ctx["flag_counts"].items())))
    P("")
    P("MISSINGNESS")
    P(f"  Anthropometric measurement fields with missing values: {dict(ctx['scal_missing']) or 'none'}")
    P(f"  Profile warnings: {ctx['profile_warnings'] or 'none'}")
    P(f"  Anthropometric warnings: {ctx['scal_warnings'] or 'none'}")
    P("")
    P("ID MATCHING")
    P(f"  Exact-string comparison of 3-7RM col A, General descriptives col C and Scal_dat SUBJECT_NUMBER: "
      f"{'all 28 match in the same order' if ctx['ids_match'] else 'MISMATCH (see validation)'}")
    P(f"  Sex counts in General descriptives rows 3-30: {dict(ctx['sex_counts'])}")
    P(f"  Column J equals column I \u00d7 100 in {ctx['frac_ok']} of {len(ctx['profile_rows'])} rows")
    P("")
    P("VALIDATION")
    for code, status, detail in ctx["validation"].items:
        P(f"  [{status}] {code}: {detail}")
    P("")
    P("KNOWN LIMITATIONS AND UNRESOLVED ISSUES")
    for t in (
        "Load unit is kg per source header and README (decision M1-011); implementation conformity is shown by validation V10-V11 only.",
        "body_fat_pct comes from workbook formula cells (see formula count and note cells above); it is a calculated field of the source workbook, not a separately measured value. Do not treat it as a measured target.",
        "training_experience_years follows the README: 0-5 years of experience over the past five years.",
        "Units of the 37 anthropometric measurements are not documented in the README or protocol (M1-005); values are preserved unchanged.",
        "Training sessions per week (column L) was converted to dates by Excel and is excluded, not reconstructed (M1-018).",
        "Source, DOI and licence are not stated in README.txt or TestProtocol.txt (M1-016); do not redistribute outputs until verified.",
        f"NON_NUMERIC_LOAD_POLICY ({NON_NUMERIC_LOAD_POLICY}) is not stated in the specification and awaits owner confirmation.",
        "Passing these checks is not a claim that the dataset is validated for modelling."):
        P("  - " + t)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


# =====================================================================================
# MAIN
def run(raw_dir, output_dir, overwrite, dry_run):
    check_paths(raw_dir, output_dir, overwrite, dry_run)
    data_path, scal_path = raw_dir / INPUT_FILE.name, raw_dir / SCALING_INPUT_FILE.name
    hashes_before = {p: sha256_of(p) for p in (data_path, scal_path)}
    log.info("Reading %s", data_path)
    wb = load_workbook(data_path, data_only=True)
    wf = load_workbook(data_path, data_only=False)
    for name in (PERFORMANCE_SHEET, PROFILE_SHEET):
        if name not in wb.sheetnames:
            raise StopProcessing(f"Sheet {name!r} not found in {data_path.name}")
    ws_perf, ws_prof = wb[PERFORMANCE_SHEET], wb[PROFILE_SHEET]

    blocks = read_exercise_blocks(ws_perf)
    ids_perf = read_ids(ws_perf, PERFORMANCE_ID_COLUMN, PERFORMANCE_FIRST_ROW, PERFORMANCE_LAST_ROW, PERFORMANCE_SHEET)
    ids_prof = read_ids(ws_prof, PROFILE_ID_COLUMN, PROFILE_FIRST_ROW, PROFILE_LAST_ROW, PROFILE_SHEET)
    stray = [(r, c) for r in range(PERFORMANCE_LAST_ROW + 1, ws_perf.max_row + 1) for c in range(1, EXERCISE_LAST_COLUMN + 1)
             if not is_blank(ws_perf.cell(r, c).value)]
    if stray:
        raise StopProcessing(f"Unexpected content below the participant rows in {PERFORMANCE_SHEET!r}: {stray[:5]}")
    summary_rows = max(0, ws_prof.max_row - PROFILE_LAST_ROW)

    perf_rows, exclusions, flag_counts = build_performance(ws_perf, blocks, ids_perf)
    profile_rows, profile_warnings, sex_counts, frac_ok, formula_cols, notes = build_profile(ws_prof, ids_prof, wf[PROFILE_SHEET])
    scal_rows, scal_missing, scal_warnings = read_scaling(scal_path)
    ids_scal = [r[0] if isinstance(r[0], str) else str(r[0]) for r in scal_rows]

    hashes_after = {p: sha256_of(p) for p in (data_path, scal_path)}
    val = Validation()
    validate(val, ids_perf, ids_prof, ids_scal, blocks, perf_rows, exclusions, profile_rows, scal_rows, hashes_before, hashes_after, flag_counts)
    val.add("V12", frac_ok == len(profile_rows), f"column J = column I \u00d7 100 in {frac_ok} of {len(profile_rows)} rows", warn=True)
    val.add("V13", not profile_warnings, f"profile warnings: {len(profile_warnings)}", warn=True)
    val.add("V14", not scal_warnings, f"anthropometric warnings: {len(scal_warnings)}", warn=True)
    log_rows = build_log(perf_rows, exclusions, flag_counts, profile_rows, sex_counts, scal_rows, summary_rows)
    ctx = dict(timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"), mode="DRY RUN (nothing written)" if dry_run else f"WRITE to {output_dir}",
               hashes=[(str(p), hashes_before[p], hashes_after[p]) for p in (data_path, scal_path)], formula_cols=formula_cols, notes=notes,
               profile_rows=profile_rows, scal_rows=scal_rows, blocks=blocks, perf_rows=perf_rows, exclusions=exclusions, flag_counts=flag_counts,
               scal_missing=scal_missing, profile_warnings=profile_warnings, scal_warnings=scal_warnings, ids_match=val.items[0][1] == "PASS",
               sex_counts=sex_counts, frac_ok=frac_ok, validation=val)
    if val.failed:
        for code, status, detail in val.failed:
            log.error("%s %s", code, detail)
        raise StopProcessing("Validation failed; nothing written")
    if dry_run:
        tmp = Path(os.environ.get("TMPDIR", ".")) / "preprocess_3_7rm_dryrun_report.txt"
        write_report(tmp, ctx)
        print(tmp.read_text(encoding="utf-8"))
        tmp.unlink()
        return val
    # write to a temporary sibling folder, then move into place (no partial outputs on failure)
    tmp_dir = output_dir.parent / f".{output_dir.name}.tmp"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True)
    try:
        write_csv(tmp_dir / PERFORMANCE_OUTPUT_FILE, PERFORMANCE_OUTPUT_COLUMNS, perf_rows)
        write_csv(tmp_dir / PROFILE_OUTPUT_FILE, PROFILE_OUTPUT_COLUMNS, profile_rows)
        write_csv(tmp_dir / ANTHROPOMETRIC_OUTPUT_FILE, EXPECTED_SCALING_HEADERS, scal_rows)
        write_csv(tmp_dir / TRANSFORMATION_LOG_OUTPUT_FILE, TRANSFORMATION_LOG_COLUMNS, log_rows)
        write_report(tmp_dir / REPORT_OUTPUT_FILE, ctx)
        output_dir.mkdir(parents=True, exist_ok=True)
        for f in OUTPUT_FILES:
            os.replace(tmp_dir / f, output_dir / f)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    log.info("Wrote %d files to %s", len(OUTPUT_FILES), output_dir)
    return val


def main(argv=None):
    ap = argparse.ArgumentParser(description="3-7RM preprocessing (spec v1.3). Raw data is read-only.")
    ap.add_argument("--raw-dir", type=Path, default=RAW_DIR, help="override raw input folder (tests only)")
    ap.add_argument("--output-dir", type=Path, default=OUTPUT_DIR, help="output folder (default: the final processed folder)")
    ap.add_argument("--overwrite", action="store_true", help="replace existing outputs")
    ap.add_argument("--dry-run", action="store_true", help="run every step and print the report; write nothing")
    ap.add_argument("--show-config", action="store_true", help="print the configuration and exit")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if a.show_config:
        print_configuration_summary()
        return 0
    try:
        val = run(a.raw_dir, a.output_dir, a.overwrite, a.dry_run)
    except StopProcessing as exc:
        log.error("STOPPED: %s", exc)
        return 2
    for code, status, detail in val.items:
        log.info("[%s] %s %s", status, code, detail)
    return 0


if __name__ == "__main__":
    sys.exit(main())
