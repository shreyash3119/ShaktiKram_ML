# Jukic 2023 — Phase D Feature Engineering Specification (D3 v1.0)

**Dataset:** `Jukic_2023` (Model 1 · Primary Research · Back Squat Only) · **Stage:** D3 Finalized Specification · **Date:** 2026-12-15  
**Phase C binding:** Run `3a5c1ff8-b2d5-4add-a711-13e231f50afd` (`preprocess_jukic.py v0.1.1`), input `datasets/progress_tracking/processed/Jukic_2023/jukic_repetition_data.csv` (`2,601` rows × `23` cols, `46` participants).  
**Design basis:** `Model1_Phase_D_Design_v1.0.md` §3.1.

---

## 1. Unresolved Semantic Gate & Release Scope

Verification of `ShaktiKram_Jukic_2023_Preprocessing_Specification_v1.1.docx`, `Analyses code.R`, and `ShaktiKram_Model_1_Issue_Register_v1_2.csv` (`M1-002`, `M1-014`) confirms:
- **Verified numerical structure:** All `46` participants have `Day 1` and `Day 2` sessions with 3 `Set.Type` levels each (`RTF70`, `RTF80`, `RTF90`), yielding `276` sets (`last Rep == row count` in `276/276`); `Day.1RM` is constant across `Day 1` and `Day 2` (`46/46`), and `Weight / Day.1RM * 100 == Day.Perc.1RM` within `4.3e-14`.
- **Unresolved reference & failure semantics (`M1-014`, `M1-002`):** Existing source documentation does **not** define `Day.1RM` measurement timing/protocol (`Day` vs paper Day 2/3/4) or verify true volitional failure termination on every set, and units (`Weight`, `Day.1RM`, `BM`, `BH`) remain undocumented (`M1-002`).
- **D3 Disposition:** Retain all **276 candidate RTF sets** with full source lineage, `Day 1` / `Day 2` separation, candidate dimensionless e1RM ratios, and `F18`/`T6` candidate RTF counts, **and set `formula_eval_eligible = false` (`exclusion_reason = 'M1-014_DAY_1RM_AND_RTF_UNVERIFIED'`)** to **block unsupported authoritative formula evaluation/selection**. Do **not** select a final e1RM formula during Phase D.

---

## 2. Source Columns, Observation Grain & Candidate Features

- **Source file:** `jukic_repetition_data.csv` (`jukic_velocity_loss_analysis.csv` is **not** used because it omits `27` sets: `26` `RTF90`, `1` `RTF80`).
- **Source columns used:** `ID`, `Sex`, `BM`, `1RM/BM`, `Day`, `Protocol`, `Set.Type`, `Weight`, `Set`, `Trial`, `Rep`, `Day.1RM`, `Day.Perc.1RM` (plus `RIGHT.GYM.MV`, `RIGHT.GYM.PV`, `VL` for Group C audit only).
- **Primary output grain:** `(ID, Day, Set.Type, Set, Trial)` — `Day 1` and `Day 2` preserved as separate rows (`276` expected rows).

| Output Field / Feature | Group | Formula / Rule | Unit / Type | Eligibility & Restriction |
|---|---|---|---|---|
| `max_rep` (`T6` candidate) | **B** | `max(Rep)` within `(ID, Day, Set.Type, Set, Trial)` | `int` (`reps`) | `set_structural_valid = (min_rep == 1 and max_rep == row_count)`; `rtf_failure_verified = false` (`M1-014`) |
| `cand_e1rm_{epley,brzycki,lombardi,mayhew}` | **A (cand)** | Applied to `(Weight, max_rep)` using shared `F01` equations | `float` (`unknown_unit`) | Retained for audit only; never exported as `kg` (`M1-002`) |
| `cand_ratio_{formula}` | **A (cand)** | `cand_e1rm_{formula} / Day.1RM` | `float` (`dimensionless`) | Dimensionless; `formula_eval_eligible = false` (`M1-014`) |
| `cand_rel_err_{formula}` | **A (cand)** | `(cand_e1rm_{formula} - Day.1RM) / Day.1RM` | `float` (`dimensionless`) | Blocked from formula ranking/selection until `M1-014` resolved |
| `rep_cap_10_flag` | **A (provisional)** | `max_rep > 10` | `bool` | Provisional configurable cap indicator |
| `participant_fold_group` | **A** | `ID` | `string` | Required participant-level grouping key for downstream CV |
| **F18** (RTF quantiles) | **B (cand)** | Candidate `max_rep` distribution by `(Set.Type, Day)` | `float` (`reps`) | Squat only ($n=46$); gated on `M1-014` failure verification |
| **F19–F20 / T9** | **C** | `RIGHT.GYM.MV/PV`, `VL` descriptors | Research-only | Separate audit metadata only; excluded from app features |
| **F24** | **D** | `QRIR`, `Qexp`, `Qreps`, `Qload`, personality scores | **Blocked** | `M1-003`/`M1-013` unknown codebooks |

---

## 3. Output Artifacts, Lineage, and Validation

- **Output root:** `datasets/progress_tracking/features/Jukic_2023/v1.0/`
- **Artifacts:**
  - `jukic_candidate_sets.csv` (`276` rows expected: keys `ID, Day, Set.Type, Set, Trial`, `Sex`, `Protocol`, `Weight`, `Day.1RM`, `Day.Perc.1RM`, `max_rep`, `rep_cap_10_flag`, candidate dimensionless `cand_ratio_*` & `cand_rel_err_*`, `set_structural_valid`, `reference_semantics_verified`, `formula_eval_eligible`, `exclusion_reason`, `participant_fold_group`).
  - `jukic_rtf_summary_by_day_load.csv` (descriptive candidate quantiles per `(Set.Type, Day)` with `n_sets`, `n_participants`, and `blocked_eval_notice`).
  - `coverage_eligibility.csv`, `lineage.csv` (mapping each of `276` sets to `source_excel_rows` / `jukic_repetition_data.csv` row range), `feature_definitions.csv`, `validation_results.csv`, `unresolved_issues.csv` (`M1-002`, `M1-003`, `M1-013`, `M1-014`, `M1-015`), `transformation_log.csv`, `release_manifest.json` (+ `.sha256`).
- **Mandatory validation checks (`V01`–`V07`):**
  - `V01`: Phase C `run_id` & input SHA-256 unchanged.
  - `V02`: Exactly `276` candidate sets across `46` `ID`s (`138` `Day 1`, `138` `Day 2`; `92` per `Set.Type`).
  - `V03`: `Day 1` and `Day 2` preserved separately (no cross-day collapsing).
  - `V04`: `max_rep == row_count` in `276/276` sets; zero missing required keys.
  - `V05`: `formula_eval_eligible == false` on `276/276` sets and zero kg-unit labels (`M1-002`/`M1-014` enforcement).
  - `V06`: Zero `F24` questionnaire/personality columns in feature outputs.
  - `V07`: Schema, lineage reconciliation, staged write, and output SHA-256 verification pass.
- **Downstream restrictions:** Squat only; $n=46$; no unit-dependent metrics; no formula selection in Phase D; OSF licence unverified (`M1-015`, no external redistribution).
