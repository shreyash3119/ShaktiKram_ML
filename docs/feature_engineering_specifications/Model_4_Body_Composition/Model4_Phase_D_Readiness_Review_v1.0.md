# ShaktiKram ML — Model 4 (Body Composition) Phase D1 Readiness Review v1.0

**Date:** 2026-12-15  
**Scope:** Phase D1 Readiness Review & Feature Engineering Scope Reconciliation (no D2 design, scripts, joins, or model training).  
**Authoritative Inputs Reused:**
- Provisional Plan: [ShaktiKram_Model_4_Provisional_Phase_D_Plan_v1.0.docx.docx](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/ShaktiKram_Model_4_Provisional_Phase_D_Plan_v1.0.docx.docx) *(actual filename preserved with double extension)*
- Phase B/C Handoff: [Model4_Consolidated_PhaseB_Handoff_DRAFT_v1.2.docx](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Consolidated_PhaseB_Handoff_DRAFT_v1.2.docx)
- Open Issues Register: [Model4_Master_Open_Issues_Register_v1.2.csv](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Master_Open_Issues_Register_v1.2.csv) (`35` issues: `4` verified `M4-006/028/029/030`, `1` `accepted_unknown` `M4-032`, `30` open)
- Dataset Registry: [dataset_decision_table.csv](file:///F:/Projects/ShaktiKram_ML/datasets/_registry/dataset_decision_table.csv)
- Master Tracker: [ShaktiKram_ML_Master_Tracker.xlsx](file:///F:/Projects/ShaktiKram_ML/archive/one_time_investigations/ShaktiKram_ML_Master_Tracker.xlsx)

---

## 1. Phase C Staging Readiness Confirmation

All four Model 4 datasets completed Phase C source-preserving staging with `validation.status = PASS` and `status = WARN` (documenting unresolved scientific/metadata issues rather than pipeline failures):

| Dataset | Phase C Run ID & Script | Staged Records | Phase C Readiness & Key Constraints |
|---|---|---|---|
| **NHANES** (2011–12 `G`, 2013–14 `H`, 2017–18 `J`) | `9c0108f3-0f33-437d-88ac-d65f00af810a` (`0.1.0`) | `73,879` across 9 native `.xpt` modules (`DEMO`, `BMX`, `DXX`) | `SEQN` 100% unique per module/cycle. Joined `DEMO∩BMX∩DXX` = `5,692 + 6,033 + 5,114 = 16,839`. DXA uses APEX 4.0 + NHANES BCA (+5% lean-to-fat calibration, `M4-031`). |
| **Colombian_Body_Composition** | `c8b4c8d8-8a54-4250-8c76-bcf37d63c460` (`0.1.0`) | `1,863` (`User` `204`; `Anthropometric`/`Metabolic`/`Electrical` `553` each) | `204` users (`123` `T`, `81` `L`, Seca mBCA 525), `546` keyed `id_Sample` rows, `7` ID-less rows (`548–554`) preserved with `36` row flags (`M4-008/010/012`). |
| **University_Club_Sports** | `567c25e6-cc74-4e20-a994-cd7b2e35c2eb` (`0.1.0`) | `233` (`participants.csv`, 48 cols) | `233` unique IDs; waist absent; `BVpred = 0` in `203` rows; `filter_$` (`225` ones, `2` zeros, `6` missing); `sex` `0/1` (`89/144`) & licence unresolved (`M4-019`–`025`). |
| **Rancho_Bernardo** | `7c876079-4299-4956-a533-66da3977a6d1` (`0.1.1`) | `1,466` (`DIB4.csv`, 63 cols) | `v7age` `60–97` (mean `74.7`), waist absent, 69% attrition by V10, `sex` `1/2` unverified. Excluded from 18–59 modeling (`M4-034`). |

---

## 2. Scientific Objective & Target / Predictor Reconciliation

- **Primary objective:** Estimate adult (`18–59`) whole-body fat percentage (`BF%`) from five accessible anthropometric/demographic inputs (`Sex`, `Age`, `Weight kg`, `Height cm`, `Waist cm`) plus derived `BMI` (`Weight_kg / (Height_m^2)`) and `WHtR` (`Waist_cm / Height_cm`). Neck and wrist circumferences are absent across all four datasets (`M4-029` verified).
- **Distinction of targets, identities, and descriptors:**
  1. **Measured regression targets:** `T1` (`DXDTOPF`, NHANES DXA total % fat) and conditional `T2`/`T2b` (Colombian Seca mBCA 525 BIA BF%).
  2. **Deterministic mathematical identities (derived secondary app outputs, NOT independent targets):** `FatMass_kg = Weight_kg * (BF% / 100)` and `FFM_kg = Weight_kg - FatMass_kg`. In NHANES DXA, bone mineral content must be included: **`FFM = DXDTOLE + DXDTOBMC`** (not `DXDTOLE` alone). Bounded inspection verified `|DXDTOFAT + DXDTOLE + DXDTOBMC - DXDTOTOT| <= 0.14 g` and `|DXDTOFAT / DXDTOTOT * 100 - DXDTOPF| <= 0.05 pp` across `G/H/J`, confirming mass fields are in **grams**.
  3. **Personal deterministic trend descriptors (`F08`):** App-side longitudinal tracking of user BF%/FM/FFM trajectories. Cross-sectional estimation accuracy does **not** establish longitudinal body-composition change accuracy.

---

## 3. Primary Dataset Readiness — NHANES DXA

Targeted inspection of [schema_manifest.json](file:///F:/Projects/ShaktiKram_ML/datasets/body_composition/processed/NHANES/schema_manifest.json) and staged `.xpt` modules confirms all required variables exist in all three cycles (`2011–12`, `2013–14`, `2017–18`):
- **DEMO:** `SEQN`, `RIDAGEYR`, `RIAGENDR`, `RIDRETH3`, `RIDEXPRG`, `RIDSTATR`, `WTMEC2YR`, `SDMVPSU`, `SDMVSTRA`.
- **BMX:** `SEQN`, `BMXWT` (kg), `BMXHT` (cm), `BMXWAIST` (cm), `BMXBMI`, `BMIWT`, `BMIHT`, `BMIWAIST`.
- **DXX:** `SEQN`, `DXAEXSTS` *(actual column name; `DXXEXSTS` does not exist)*, `DXDTOPF` (%), `DXDTOFAT` (g), `DXDTOLE` (g), `DXDTOBMC` (g), `DXDTOTOT` (g).

**Bounded Adult (18–59) Cohort Counts (G / H / J -> Total):**
- `DEMO ∩ BMX ∩ DXX`: `5,692 / 6,033 / 5,114` -> **`16,839`**
- `RIDAGEYR` in `18–59`: `3,928 / 4,139 / 3,515` -> **`11,582`**
- `DXAEXSTS == 1` (valid/completed DXA) among `18–59`: `3,158 / 3,726 / 2,986` -> **`9,870`** *(zero `RIDEXPRG == 1.0` confirmed pregnant; `BMIWAIST=1`, `BMIWT=1/3/4`, `BMIHT=1/3` present in ~`18–35` rows per cycle and require D2 rule definition)*
- Complete 5 core predictors + `DXDTOPF` among `18–59` & `DXAEXSTS == 1`: `2,936 / 3,355 / 2,426` -> **`8,717`**

**Readiness Verdict:** **Ready for D2 design** as primary supervised cross-sectional dataset (`R4-A`), keeping survey design variables (`WTMEC2YR`, `SDMVPSU`, `SDMVSTRA`) preserved and distinguishing survey-weighted population evaluation from unweighted individual error.

---

## 4. Conditional Dataset Readiness — Colombian BIA

Bounded inspection of [Anthropometric.csv](file:///F:/Projects/ShaktiKram_ML/datasets/body_composition/processed/Colombian_Body_Composition/staging/Anthropometric.csv) and [User.csv](file:///F:/Projects/ShaktiKram_ML/datasets/body_composition/processed/Colombian_Body_Composition/staging/User.csv) confirmed:
- **Units (`M4-011`):** Over all `546` keyed rows, `height_value` (`1.45–1.87`, median `1.69`) and `waist_circumference_value` (`0.49–1.26`, median `0.79`) are in **metres** (not cm), while `weight_value` (`40.5–118.3`, median `68.25`) is in kg.
- **Target identity (`M4-035`):** `|absolute_fat_mass_value + fat-free_mass_value - weight_value| = 0.0000` (max across all `546` rows), and `|absolute_fat_mass_value / weight_value * 100 - relative_fat_mass_value| <= 0.0138` pp (mean `0.0044` pp). By contrast, Woolcott RFM (`64 - 20*(H/W) + 12*S`) differs by `~5.17–5.18` pp on average, indicating `relative_fat_mass_value` is Seca mBCA 525 BIA % fat rather than the circular Woolcott anthropometric formula.
- **Grain & Exclusions (`M4-007`–`010`, `M4-012`–`013`):** `81` of `204` participants have `type_of_study = L` (repeated measures require participant-grouped splits); `15` rows have `age >= 60` (max `81`); `7` rows (`548–554`) lack IDs; Spanish AM/PM timestamps plus numeric `417` at `D554` exist.
- **Readiness Verdict:** **Retain Group B Conditional (`R4-B`) — BIA-only track.** Do **not** pool with NHANES DXA (`M4-031`), and do **not** promote to supervised modeling until unit conversion (`m -> cm`), Seca BIA device provenance (dependent on height/weight/age/sex/impedance), repeat-visit grain, and identifierless/age>=60 exclusions are formally specified in D2/D3 and verified against source documentation.

---

## 5. Dataset Separation & Feature / Target Disposition (Groups A–D)

| Release / Component | Role & Disposition | Candidate Scope |
|---|---|---|
| **R4-A: NHANES DXA** | **Group A Primary Supervised Candidate** | `F01` (`Sex`, `Age`, `Weight_kg`, `Height_cm`, `Waist_cm`, `BMI`, `WHtR`), `T1` (`DXDTOPF`), secondary `T3/T4` (`FM`/`FFM = DXDTOLE+DXDTOBMC` in g/kg), survey metadata (`WTMEC2YR`, `SDMVPSU`, `SDMVSTRA`), `RIDRETH3` subgroup audit only. |
| **R4-B: Colombian BIA** | **Group B Conditional Candidate (Separate BIA Track)** | `F02` (conditional inputs pending unit/grain verification), `T2`/`T2b` (Seca mBCA 525 BIA BF% — never pooled with DXA). |
| **R4-C: University Club Sports** | **Group C Descriptive Athlete Context Only** | `T7` (`BF4C`, `FiveC_BFperc` contextual benchmarks only; waist absent; unresolved codes/licence `M4-019`–`025`). |
| **R4-D: Rancho Bernardo** | **Group D Excluded from 18–59 Pipeline** | Preserve Phase C wide table (`M4-034`, `v7age` `60–97`, waist absent). |
| **App Deterministic Analytics (`F08`, identities)** | **Group B Conditional on App Schema** | `BMI`, `WHtR`, predicted `FM_kg`/`FFM_kg`, personal EWMA/slope trends; real Flutter/Supabase schema and export unavailable in `ShaktiKram_ML`. |
| **Group C Research Features (`F09`–`F12`)** | **Research-Only (Non-Production)** | `F09` `RIDRETH3` equity audit, `F10` UCS 4C/5C comparison, `F11` NHANES trunk/appendicular DXA, `F12` Colombian `Electrical.csv` BIA features. |
| **Group D Blocked (`F13`–`F16`)** | **Permanently Blocked / Prohibited** | Cross-dataset DXA+BIA+4C pooling; supervised longitudinal BF%-change forecasting from cross-sectional weights; Rancho 60–97 training; neck/wrist/skinfold models; uncalibrated South Asian generalization (`M4-032`). |

---

## 6. Open Blockers & Decisions Required Before / During D2

1. **D-01 / `M4-005` (NHANES Weights):** Confirm CDC Analytic Guidelines Table F 6-year MEC weight formula (`WTMEC6YR = WTMEC2YR / 3` across 3 two-year cycles) and weighted-vs-unweighted Phase E evaluation split.
2. **D-02 / `M4-001`–`004` (NHANES Eligibility):** Finalize `BMIWT`/`BMIHT`/`BMIWAIST` flag handling (e.g., `BMIWT=1/3` clothing/amputation, `BMIHT=3`, `BMIWAIST=1` could not obtain) and confirm `RIDEXPRG` / `DXAEXSTS` exclusions using `2013–14` official codebook.
3. **D-03 / `M4-031`, `M4-033` (DXA Semantics):** Confirm `FFM_kg = (DXDTOLE + DXDTOBMC) / 1000` and document NHANES BCA `+5%` lean-to-fat calibration as an explicit evaluation constraint against external BIA/4C references.
4. **D-04 / `M4-007`–`013`, `M4-035` (Colombian Gate):** Decide whether Colombian `R4-B` stays deferred/research-only or moves to conditional BIA feature build after verifying source descriptor (`m -> cm`, Seca BIA target definition, `age 18–59` filter, dropping `7` ID-less rows, participant-grouped `L` handling).
5. **D-05 / `M4-019`–`025`, `M4-034`:** Confirm UCS remains reference-only (or deferred pending licence/codebook) and Rancho Bernardo remains excluded (`R4-D` no-op).
6. **D-06 / `M4-032` & App Integration:** Confirm `Model 4` app data contract for `F08` trend descriptors and retain explicit South Asian out-of-distribution uncertainty disclosure (`M4-032` `accepted_unknown`).
