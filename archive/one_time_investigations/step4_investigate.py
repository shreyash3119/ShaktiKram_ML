#!/usr/bin/env python3
"""
ShaktiKram ML - Step 4 investigation (READ-ONLY)

Answers the open questions needed to write the preprocessing plan:
  * Rancho Bernardo  : age range, sex split, visit attrition
  * Colombian        : records per person, timestamp validity, time gaps
  * University Club Sports : size, sex split, BF4C vs BMI, leakage columns
  * Northampton 12-week / detraining : groups, participants, completeness
  * 3-7RM and Mendeley : raw header rows (to design the header fix)

Nothing is modified. Output: <root>/_audit/step4_investigation.txt  (also printed)

Usage:
  python step4_investigate.py --root "F:\\Projects\\ShaktiKram_ML\\datasets"
Needs: pandas, openpyxl, xlrd (for the University Club Sports .xls)
"""
import argparse
import io
import traceback
from contextlib import redirect_stdout
from pathlib import Path

import pandas as pd

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_colwidth", 40)


def find(root: Path, model: str, dataset: str, pattern: str):
    base = root / model / "raw" / dataset
    hits = sorted(p for p in base.rglob(pattern) if not p.name.startswith("._"))
    if not hits:
        raise FileNotFoundError(f"no {pattern} under {base}")
    return hits[0]


def pct_missing(df, cols=None):
    cols = cols or list(df.columns)
    return (df[cols].isna().mean() * 100).round(1)


def section(title):
    print("\n" + "=" * 90 + f"\n{title}\n" + "=" * 90)


# ------------------------------------------------------------------ sections
def rancho(root):
    section("RANCHO BERNARDO - DIB4.xlsx")
    df = pd.read_excel(find(root, "body_composition", "Rancho_Bernardo", "DIB4.xlsx"))
    print("rows:", len(df), "| unique SubjNo:", df["SubjNo"].nunique())
    print("sex counts:\n", df["sex"].value_counts(dropna=False).to_string())
    print("\nv7age:\n", df["v7age"].describe().round(1).to_string())
    print("share aged >=65 at V7: %.1f%%" % (100 * (df["v7age"] >= 65).mean()))
    print("\nv7weight / V7bmi:\n", df[["v7weight", "V7bmi"]].describe().round(1).to_string())
    lean = df[["stleanV7", "stleanV8", "stleanV9", "stleanV10"]]
    fat = df[["V7ST_FAT", "V8ST_FAT", "V9SBFAT", "V10ST_FAT"]]
    print("\nnon-missing lean mass per visit:\n", lean.notna().sum().to_string())
    n_vis = lean.notna().sum(axis=1)
    print("\nsubjects by number of lean-mass visits:\n", n_vis.value_counts().sort_index().to_string())
    print("with both V7 and V10 lean mass:", int((lean["stleanV7"].notna() & lean["stleanV10"].notna()).sum()))
    print("non-missing soft-tissue fat per visit:\n", fat.notna().sum().to_string())
    print("\nNOTE: visit dates are not in the file; spacing between visits is unknown (check source paper).")


def colombian(root):
    section("COLOMBIAN BODY COMPOSITION")
    f = find(root, "body_composition", "Colombian_Body_Composition", "*.xlsx")
    user = pd.read_excel(f, sheet_name="User")
    an = pd.read_excel(f, sheet_name="Anthropometric")
    print("users:", len(user), "| anthropometric records:", len(an))
    for c in ("gender", "ethnic", "location", "type_of_study", "device"):
        if c in user:
            print(f"\n{c}:\n", user[c].value_counts(dropna=False).head(10).to_string())
    print("\nmissing id/age/timestamp:", an[["id", "age", "timestamp"]].isna().sum().to_dict())
    per = an.dropna(subset=["id"]).groupby("id").size()
    print("\nrecords per person (distribution):\n", per.value_counts().sort_index().to_string())
    try:
        ts = pd.to_datetime(an["timestamp"], errors="coerce", utc=True, format="mixed")
    except TypeError:
        ts = pd.to_datetime(an["timestamp"], errors="coerce", utc=True)
    epoch = ts.dt.year.eq(1970)
    print("\nepoch (1970) timestamps:", int(epoch.sum()), "| unparseable:", int(ts.isna().sum() - an["timestamp"].isna().sum()))
    good = an.assign(ts=ts)[~epoch & ts.notna()].dropna(subset=["id"])
    print("valid timestamp range:", good["ts"].min(), "->", good["ts"].max())
    span = good.groupby("id")["ts"].agg(lambda s: (s.max() - s.min()).days)
    print("days between first and last record (people with >=2 records):\n",
          span[span > 0].describe().round(1).to_string())
    cols = [c for c in ("age", "weight_value", "relative_fat_mass_value", "waist_circumference_value",
                        "skeletal_muscle_mass_value") if c in an]
    print("\nkey measures:\n", an[cols].describe().round(1).to_string())


def ucs(root):
    section("UNIVERSITY CLUB SPORTS - Dataset_Excel.xls")
    f = find(root, "body_composition", "University_Club_Sports", "*.xls*")
    df = pd.read_excel(f, engine="xlrd" if f.suffix.lower() == ".xls" else None)
    print("shape:", df.shape, "| unique ID:", df["ID"].nunique())
    print("sex counts (coding undocumented):\n", df["sex"].value_counts(dropna=False).to_string())
    print("\nage by sex:\n", df.groupby("sex")["age"].describe().round(1).to_string())
    print("\nBF4C by sex:\n", df.groupby("sex")["BF4C"].describe().round(1).to_string())
    print("\nBMI by sex:\n", df.groupby("sex")["BMI"].describe().round(1).to_string())
    print("\nheight by sex:\n", df.groupby("sex")["Htcm"].describe().round(1).to_string())
    for s, g in df.groupby("sex"):
        print(f"corr(BMI, BF4C) sex={s}: {g['BMI'].corr(g['BF4C']):.2f}")
    print("\nSport codes:\n", df["Sport"].value_counts(dropna=False).to_string())
    print("\nPosition (top 12):\n", df["Position"].astype(str).value_counts().head(12).to_string())
    print("\nmissing % (columns with any missing):\n", pct_missing(df)[lambda s: s > 0].to_string())
    print("\nBVpred == 0 rows:", int((df["BVpred"] == 0).sum()), "| filter_$ values:",
          df["filter_$"].value_counts(dropna=False).to_dict())
    print("max |BF4C - FiveC_BFperc|: %.2f" % (df["BF4C"] - df["FiveC_BFperc"]).abs().max())
    print("\nLEAKAGE WARNING: if BF4C is the target, exclude FM4C, FFM, FFMI, FFMIadj, FiveC_*, "
          "Nonoss, TBM*, PROfrac, dFFM, Db, BV, TBW*, BMC*, BMD (all derived from the same measurement).")


def northampton(root):
    section("NORTHAMPTON 12-WEEK - public_data_2.xlsx")
    df = pd.read_excel(find(root, "muscle_development", "Northampton_12_Week", "*.xlsx"))
    print("rows:", len(df), "| unique ID:", df["ID"].nunique())
    print("Group:\n", df["Group"].value_counts(dropna=False).to_string())
    print("\nAge / BMI / Adherence:\n", df[["Age", "BMI", "Adherence"]].describe().round(1).to_string())
    th = [c for c in df.columns if str(c).startswith("VL Thickness")]
    print("\nVL thickness columns:", th)
    print("missing %:\n", pct_missing(df, th).to_string())
    print("complete cases across all VL thickness columns:", int(df[th].notna().all(axis=1).sum()))
    print("\nNOTE: Power/VL Thickness/MVIC have 3 columns (.1/.2 suffixes) - assumed time points; "
          "confirm order with the source paper before reshaping.")


def detraining(root):
    section("NORTHAMPTON DETRAINING - Public_data.xlsx")
    df = pd.read_excel(find(root, "muscle_development", "Northampton_Detraining", "*.xlsx"))
    print("rows:", len(df), "| unique Participant ID:", df["Participant ID"].nunique())
    print("Group:\n", df["Group"].value_counts(dropna=False).to_string())
    th = ["VLThick_BL", "VLThick_PT", "VLThick_MDT", "VLThick_PDT"]
    print("\nmissing % VL thickness by phase:\n", pct_missing(df, th).to_string())
    print("complete across all 4 phases:", int(df[th].notna().all(axis=1).sum()))
    print("age column present:", any("age" in str(c).lower() for c in df.columns), "(none -> check paper for population)")
    print("TUG baseline:\n", df["TUG_BL"].describe().round(2).to_string())


def raw_headers(root, model, dataset, pattern, label, n=6):
    section(f"RAW HEADER PREVIEW - {label}")
    f = find(root, model, dataset, pattern)
    xl = pd.ExcelFile(f)
    for sh in xl.sheet_names:
        raw = xl.parse(sh, header=None)
        print(f"\n--- sheet '{sh}'  shape={raw.shape}")
        print(raw.iloc[:n, :12].to_string(max_colwidth=22))


def seven_rm(root):
    raw_headers(root, "progress_tracking", "3-7RM_Strength_Test", "Data.xlsx", "3-7RM Data.xlsx")
    section("3-7RM ScalingData subject numbers")
    f = find(root, "progress_tracking", "3-7RM_Strength_Test", "ScalingData*.xlsx")
    sc = pd.read_excel(f)
    print("rows:", len(sc), "| unique SUBJECT_NUMBER:", sc["SUBJECT_NUMBER"].nunique())
    print("GENDER:", sc["GENDER"].value_counts(dropna=False).to_dict())


def mendeley(root):
    raw_headers(root, "muscle_development", "Mendeley_Resistance_Study", "*.xlsx", "Mendeley Raw data.xlsx", n=5)


SECTIONS = [rancho, colombian, ucs, northampton, detraining, seven_rm, mendeley]


def main():
    ap = argparse.ArgumentParser(description="ShaktiKram Step 4 read-only investigation")
    ap.add_argument("--root", required=True)
    args = ap.parse_args()
    root = Path(args.root)
    buf = io.StringIO()

    class Tee(io.TextIOBase):
        def write(self, s):
            buf.write(s)
            import sys
            sys.__stdout__.write(s)
            return len(s)

    import sys
    old = sys.stdout
    sys.stdout = Tee()
    try:
        for fn in SECTIONS:
            try:
                fn(root)
            except Exception as exc:  # noqa: BLE001
                print(f"\n[ERROR in {fn.__name__}] {type(exc).__name__}: {exc}")
                print(traceback.format_exc(limit=2))
    finally:
        sys.stdout = old
    out = root / "_audit"
    out.mkdir(exist_ok=True)
    (out / "step4_investigation.txt").write_text(buf.getvalue(), encoding="utf-8")
    print(f"\nWritten: {out / 'step4_investigation.txt'}")


if __name__ == "__main__":
    main()
