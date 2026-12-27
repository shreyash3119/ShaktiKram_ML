# 3-7RM Strength Test — Phase D Feature Engineering Specification (D3 v1.0)

**Dataset:** `3-7RM_Strength_Test` (Model 1 · Supplementary Cross-Sectional Reference) · **Stage:** D3 Finalized Specification · **Date:** 2026-12-15  
**Phase C binding:** Run `43cddb99-6b04-4213-97d6-560f98130aa2` (`preprocess_3_7rm.py v0.2.1`), inputs under `datasets/progress_tracking/processed/3-7RM_Strength_Test/`: `exercise_performance.csv` (`420` rows), `participant_profile.csv` (`28` rows), `anthropometric_profile.csv` (`28` rows, not used for features).  
**Design basis:** `Model1_Phase_D_Design_v1.0.md` §3.2.

---

## 1. Source Columns, Grain & Eligibility Rules

- **Source columns:**
  - `exercise_performance.csv`: `subject_id`, `exercise`, `load_kg`, `reps`, `qa_flag`.
  - `participant_profile.csv`: `subject_id`, `sex_code`, `sex`, `age`, `body_mass_kg`, `height_m`, `training_experience_years` (`body_fat_pct` excluded per `M1-021`).
- **Primary observation grain:** `(subject_id, exercise)` — `420` rows (`28` participants × `15` exercises).
- **Verified counts (D1/Phase C):** `420` total records; `411` primary eligible records (`reps` in `3..7`, `qa_flag == ''`); **`9` flagged records** (`qa_flag == 'REPS_OUTSIDE_3_7'`, all `reps == 8` across `Hyper extension`, `Side bends`, `Crunches`); `28` participants (`sex_code=1` male: `21`; `sex_code=2` female: `7`, verified via `README.txt`, `M1-017` closed).

---

## 2. Finalized Feature & Target Registry

| Feature / Target | Group | Grain | Formula & Unit | Eligibility & Exclusion Rule |
|---|---|---|---|---|
| `cand_e1rm_{formula}_kg` (`F01`) | **A (descriptive)** | `(subject_id, exercise)` | Candidate `F01` formulas (Epley, Brzycki, Lombardi, Mayhew) on `(load_kg, reps)` in `kg` | Computed on all `420` rows in staged table; `primary_norm_eligible = (qa_flag == '' and 3 <= reps <= 7)` (`411` rows) |
| `cand_rel_strength_{formula}` (`F04`) | **A (descriptive)** | `(subject_id, exercise)` | `cand_e1rm_{formula}_kg / body_mass_kg` (`ratio`) | Same as above; `body_mass_kg > 0` verified for `28/28` |
| `T7` Primary descriptive stats | **A (descriptive)** | `(exercise, sex_code)` & `(exercise)` | Count, median, IQR, min, max of `load_kg`, `reps`, `cand_e1rm_*`, `cand_rel_strength_*` | **Excludes** the `9` `REPS_OUTSIDE_3_7` (`reps=8`) records; states `n_participants <= 28` warning |
| `flagged_reps_8_report` | **A (audit)** | `(subject_id, exercise)` | Separate listing & stats for the `9` `qa_flag == 'REPS_OUTSIDE_3_7'` rows | Preserved separately; never merged into primary `T7` norms |
| **F21** Cross-exercise ratios | **C** | `subject_id` | `cand_e1rm(exercise) / cand_e1rm('Bench press')` (`ratio`) | Optional Group C table on `primary_norm_eligible` pairs only; descriptive only |
| **F23** (`Scal_dat` 37 fields) | **D** | — | **Blocked** | `M1-005` anthropometric units undocumented |
| **F25** (`body_fat_pct`) | **D** | — | **Blocked** | `M1-021` BMI-formula provenance (not measured) |

---

## 3. Output Artifacts, Lineage, and Validation

- **Output root:** `datasets/progress_tracking/features/3-7RM_Strength_Test/v1.0/`
- **Artifacts:**
  - `strength_3_7rm_features.csv` (`420` rows: all records retained with `primary_norm_eligible`, `exclusion_reason`, `qa_flag`, `sex_code`, `sex`, candidate `F01`/`F04` columns).
  - `descriptive_norms_primary.csv` (per-exercise & sex-stratified primary descriptive summary over `411` eligible rows; explicit small-sample disclaimer).
  - `flagged_reps_separate_summary.csv` (all `9` `reps == 8` records with candidate values).
  - `cross_exercise_ratios_group_c.csv` (`F21` Group C descriptive table).
  - `coverage_eligibility.csv`, `lineage.csv`, `feature_definitions.csv`, `validation_results.csv`, `unresolved_issues.csv` (`M1-005`, `M1-016`, `M1-018`, `M1-021`), `transformation_log.csv`, `release_manifest.json` (+ `.sha256`).
- **Mandatory validation checks (`V01`–`V07`):**
  - `V01`: Phase C `run_id` & input SHA-256 unchanged.
  - `V02`: Row accounting: `420` staged rows = `411` `primary_norm_eligible` + `9` `REPS_OUTSIDE_3_7`.
  - `V03`: `primary_norm_eligible` counts in `descriptive_norms_primary.csv` sum to `411`; zero `reps == 8` rows included in primary stats.
  - `V04`: `flagged_reps_separate_summary.csv` has exact count `9`, all `reps == 8`.
  - `V05`: Zero `body_fat_pct` (`F25`) and zero `Scal_dat` (`F23`) columns in any output feature table.
  - `V06`: Exact `sex_code` (`1`/`2`) preserved alongside `sex` (`Male`/`Female`) (`M1-017`).
  - `V07`: Schema, lineage, staged atomic write, and output SHA-256 verification pass.
- **Downstream restrictions:** $n=28$ (21 Male, 7 Female); **prohibit** population-wide normative claims or supervised ML training; licence/DOI (`M1-016`) unverified (no redistribution).
