# ShaktiKram ML — Model 4 (Body Composition) Phase D2 Feature & Target Engineering Design v1.0

**Date:** 2026-12-15  
**Scope:** Model 4 Phase D2 Feature and Target Engineering Design (no scripts, full joins, feature releases, or model training).  
**Authoritative References:**
- Readiness Review: [Model4_Phase_D_Readiness_Review_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_Phase_D_Readiness_Review_v1.0.md)
- Provisional Plan: [ShaktiKram_Model_4_Provisional_Phase_D_Plan_v1.0.docx.docx](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/ShaktiKram_Model_4_Provisional_Phase_D_Plan_v1.0.docx.docx) *(double `.docx.docx` extension retained)*
- Phase B/C Handoff & Specs: [Model4_Consolidated_PhaseB_Handoff_DRAFT_v1.2.docx](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Consolidated_PhaseB_Handoff_DRAFT_v1.2.docx), [Model4_NHANES_PhaseB_Specification_DRAFT_v1.2.docx](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_4_Body_Composition/Model4_NHANES_PhaseB_Specification_DRAFT_v1.2.docx), [Model4_Colombian_PhaseB_Specification_DRAFT_v1.2.docx](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Colombian_PhaseB_Specification_DRAFT_v1.2.docx)
- Open Issues Register: [Model4_Master_Open_Issues_Register_v1.2.csv](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Master_Open_Issues_Register_v1.2.csv) (`35` issues: `30` open, `4` verified, `1` `accepted_unknown`)

> **D1 Inspection Clarification:** The first D1 Python command exited with code `1` (`KeyError: 'id_Sample'`) when attempting to merge Colombian `Anthropometric.csv` with `User.csv` on `["id_Sample", "id"]` because `User.csv` holds participant key `id` only. The immediate follow-up inspection merged on `id` and exited with code `0`, resolving the lookup cleanly.

---

## 1. Reconciled Feature & Target Disposition (`F01–F16`, `T1–T7`)

All existing provisional IDs from [ShaktiKram_Model_4_Provisional_Phase_D_Plan_v1.0.docx.docx](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/ShaktiKram_Model_4_Provisional_Phase_D_Plan_v1.0.docx.docx) are retained without renumbering. Because provisional ID `F08` already designates Phase E model-family transformations, the deterministic application body-composition analytics contract is explicitly identified as **`F08_APP`**.

### 1.1 Feature Registry & Predictor Group Separation

| ID | Feature / Concept | Source / Formula | Units / Type | Group & Role |
|---|---|---|---|---|
| **F01** | Sex (`sex_code`, binary app input) | NHANES `RIAGENDR` (`1`=Male, `2`=Female); Colombian `User.gender` (`Male`/`Female`) | Categorical (`M`/`F` mapped explicitly) | **A** — Base predictor |
| **F02** | Age (`age_years`) | NHANES `RIDAGEYR` (`18–59`); Colombian `age` (reference unverified, `M4-012`) | Integer / Float (`years`) | **A** (NHANES); **B** (Colombian) — Base predictor |
| **F03** | Body weight (`weight_kg`) | NHANES `BMXWT`; Colombian `weight_value` (`M4-011`) | Float (`kg`) | **A** (NHANES); **B** (Colombian) — Base predictor |
| **F04** | Standing height (`height_cm`) | NHANES `BMXHT`; Colombian `height_value * 100` (provisional, unit-flagged `M4-011`) | Float (`cm`) | **A** (NHANES); **B** (Colombian) — Base predictor |
| **F05** | Waist circumference (`waist_cm`) | NHANES `BMXWAIST`; Colombian `waist_circumference_value * 100` (provisional, `M4-011`) | Float (`cm`) | **A** (NHANES); **B** (Colombian) — Base predictor |
| **F06** | Body Mass Index (`bmi`) | `weight_kg / (height_cm / 100.0) ** 2` *(keep separate from `BMXBMI` audit field)* | Float (`kg/m^2`) | **A** (NHANES); **B** (Colombian) — Derived predictor |
| **F07** | Waist-to-height ratio (`whtr`) | `waist_cm / height_cm` | Float (`ratio`) | **A** (NHANES); **B** (Colombian) — Derived predictor |
| **F08** | Model-family nonlinear transforms | `log(weight_kg)`, `log(waist_cm)`, `age_years^2`, sex interactions | Float | **B** — Deferred to Phase E linear baselines only *(fitted post-split)* |
| **F08_APP** | App deterministic analytics & trends | Timestamped `weight_kg`, `height_cm`, `waist_cm`, `bmi`, `whtr`, effective `BF%`, derived `FM/FFM`, EWMA/slope trends | Contract fields | **B** — Conditional on Flutter/Supabase schema & real export |
| **F09** | Neck & wrist circumference | Absent from all 4 datasets (`M4-029` verified) | `cm` | **C** — Never imputed/derived; no trained model use |
| **F10** | Published comparator formulas | RFM index (`64 - 20*(H/W) + 12*S`), BMI-BF%, Navy | `%` | **C** — Phase E baseline comparators only, not predictors |
| **F11** | Race/Hispanic origin (`RIDRETH3`) | NHANES `DEMO` (`1,2,3,4,6,7`) | Categorical | **C** — Evaluation equity stratifier only, not predictor |
| **F12** | Survey design & cycle metadata | NHANES `WTMEC2YR`, `SDMVSTRA`, `SDMVPSU`, `wtmec_combined_3cyc`, `survey_cycle` | Float / Int / Str | **C** — Evaluation metadata & splitting only, never predictor |
| **F13** | DXA/BIA target-domain fields | NHANES `DXDTOFAT/LE/BMC/TOT`, regional DXA; Colombian `FM`, `FFM`, `Electrical.csv`, `VAT`, `FMI`, `FFMI` | Mixed | **D** — Prohibited as predictors (target leakage) |
| **F14** | UCS criterion & broken fields | `BF4C`, `FiveC_BFperc`, `FM4C`, `FFM`, `BVpred`, `Errorsq`, `TGV` | Mixed | **D** — Leakage / unusable (`BVpred=0` in `203/233` rows) |
| **F15** | Colombian `relative_fat_mass_value` as input | `Anthropometric.relative_fat_mass_value` | Float | **D** — Target-coupled (`M4-035`) |
| **F16** | Dataset/method/cycle IDs as predictors | Source dataset/instrument/cycle labels | Categorical | **D** (as predictor) — Lineage & split grouping only |

> **Phase E Feature-Group Ablation:** R4-A outputs retain **Base Inputs (`F01–F05`)** and **Derived Features (`F06–F07`)** distinctly labeled so Phase E evaluates `{F01–F05}` alone vs `{F01–F07}` without pre-split fitting.

### 1.2 Target & Secondary Reference Registry

| ID | Target / Reference | Source & Formula | Role & Disposition |
|---|---|---|---|
| **T1** | Measured Whole-Body DXA `BF%` | NHANES `DXX.DXDTOPF` (`%`) | **Primary Supervised Target (`Group A`)** |
| **T2 / T2b** | Seca mBCA 525 BIA `BF%` | Colombian `relative_fat_mass_value` (`T2`); `absolute_fat_mass_value / weight_value * 100` (`T2b`) | **Group B Conditional (Release-Blocked until `M4-011/035` resolved)** |
| **T3** | Fat Mass (`kg`) | NHANES ref: `DXA_FM_kg = DXDTOFAT / 1000.0`; App output: `estimated_FM_kg = weight_kg * estimated_BF_pct / 100.0` | Measured reference (`NHANES`) + derived app identity *(independent regression deferred)* |
| **T4** | Fat-Free Mass (`kg`) | NHANES ref: `DXA_FFM_kg = (DXDTOLE + DXDTOBMC) / 1000.0`; App output: `estimated_FFM_kg = weight_kg - estimated_FM_kg` | Measured reference (`NHANES`) + derived app identity *(independent regression deferred)* |
| **T5 / T6** | DXA Lean Soft Tissue & BMC | `DXDTOLE / 1000.0` (`kg`), `DXDTOBMC` (`g`) | **Group C context only** — never equate `DXDTOLE` with FFM |
| **T7** | Athlete 4C/5C `BF%` | UCS `BF4C`, `FiveC_BFperc` | **Group C descriptive context only** (`M4-019`–`025`) |

---

## 2. NHANES Linkage, Eligibility Funnel & Comment Flags (`R4-A`)

### 2.1 Linkage & Sequential Eligibility Funnel
- **Join Key:** Cycle-specific deterministic inner join on **`(survey_cycle, SEQN)`** across `DEMO`, `BMX`, and `DXX` (`2011–2012 G`, `2013–2014 H`, `2017–2018 J`; never `P_` pre-pandemic files).
- **Preliminary Funnel Counts (D1/D2 evidence; non-final until D4 execution):**
  1. `DEMO ∩ BMX ∩ DXX` linked participants: `5,692 (G) + 6,033 (H) + 5,114 (J) =` **`16,839`**
  2. Adult age filter (`18 <= RIDAGEYR <= 59`): `3,928 + 4,139 + 3,515 =` **`11,582`** *(excludes `5,257` youth `< 18`; DXX max age is `59`)*
  3. Valid DXA exam (`DXAEXSTS == 1`): `3,158 + 3,726 + 2,986 =` **`9,870`** *(excludes `1,712` with `DXAEXSTS` `2..6`: invalid/incomplete/pregnancy/weight-height limits/not done; zero `RIDEXPRG == 1.0` confirmed pregnant remain)*
  4. Complete core predictors (`RIAGENDR`, `RIDAGEYR`, `BMXWT`, `BMXHT`, `BMXWAIST`) and `DXDTOPF` (zero silent imputation): `2,936 + 3,355 + 2,426 =` **`8,717`** *(excludes `1,153` incomplete records; retain excluded-record lineage & attrition-bias flag comparisons in `R4-A` metadata)*

### 2.2 Anthropometric Comment Flags (`BMIWT`, `BMIHT`, `BMIWAIST`)
Per CDC/NCHS `BMX` documentation:
- `1` = Could not obtain *(source measurement missing -> auto-excluded by complete-case check; `0` rows in `8,717`)*
- `2` = Exceeds capacity *(`0` rows in `8,717`)*
- `BMIWT = 3` = Regular clothing worn (`8 / 4 / 9 = 21` rows across `G/H/J`) -> **Retain & flag** (`bmi_comment_flag`), realistic for app users; test sensitivity in Phase E.
- `BMIHT = 3` = Not straight / posture limitation (`13 / 16 / 3 = 32` rows) -> **Retain & flag** (`bmi_comment_flag`), test sensitivity in Phase E.
- `BMIWT = 4` = Medical appliance (`3 / 2 / 0 = 5` rows) -> **Retain & flag** (`has_medical_appliance_flag`) for Phase E sensitivity exclusion.
- `BMIWAIST`: `0` non-missing comment codes across all `8,717` complete records.
**Policy:** Never blindly exclude all non-missing comment codes; emit granular boolean flags for downstream sensitivity reporting.

---

## 3. DXA Target Semantics, BCA Adjustment & Weight Discrepancy

- **Units & Identities:** Staged `DXDTOFAT`, `DXDTOLE`, `DXDTOBMC`, `DXDTOTOT` are in **grams** (`/ 1000.0 -> kg`), verified across `G/H/J` (`|DXDTOFAT + DXDTOLE + DXDTOBMC - DXDTOTOT| <= 0.14 g`, `|DXDTOFAT / DXDTOTOT * 100 - DXDTOPF| <= 0.05 pp`). Measured reference FFM is strictly `(DXDTOLE + DXDTOBMC) / 1000.0`.
- **NHANES BCA Adjustment (`M4-031`):** All three cycles (`G/H/J`) were acquired on Hologic Discovery A and analyzed with APEX 4.0 using the **NHANES BCA option** (`+5%` of lean mass added to fat mass to align QDR-4500A/Discovery calibration), affecting `DXDTOFAT`, `DXDTOLE`, and `DXDTOPF`. Do **not** apply an extra `+5%` or `-5%` offset. Note scan-review lab difference (`UCSF` in `G/H` vs `University of Hawaii` in `J`, `M4-003`).
- **Scale Weight vs DXA Total Mass:** Observed `|BMXWT - DXDTOTOT / 1000|` has cycle means `~0.505–0.511 kg` (`p95 ~1.15–1.20 kg`, `max 7.852 kg`). Secondary evaluation in Phase E must evaluate `estimated_FM_kg` (`BMXWT * pred_BF% / 100`) and `estimated_FFM_kg` against **both** measured DXA mass (`DXA_FM_kg`, `DXA_FFM_kg`) and scale-normalized DXA equivalents (`BMXWT * DXDTOPF / 100`).

---

## 4. Complex Survey Design Requirements (`M4-005`)

Per CDC/NCHS NHANES Analytic Guidelines:
- **Applicable Weight:** `WTMEC2YR` (Mobile Examination Center exam weight) governs both `BMX` and `DXX`. Preserved with `0%` missingness alongside `SDMVSTRA` (stratum) and `SDMVPSU` (PSU).
- **Nonconsecutive Cycles (`2011–12`, `2013–14`, `2017–18`):** CDC permits combining nonconsecutive 2-year cycles when protocols/instrumentation align (`APEX 4.0 + BCA`), constructing provisional `wtmec_combined_3cyc = WTMEC2YR / 3` (`k = 3`). Never combine with `2017–March 2020 P_` files.
- **Limitations:** (1) Pooling nonconsecutive cycles (`2015–16` omitted) defines a synthetic composite period rather than one contiguous 6-year interval; (2) No DXA-specific post-stratification weight exists, so `WTMEC2YR` does not adjust for non-random `DXAEXSTS != 1` loss (age/high-BMI table limits, `M4-004`).
- **Role Separation:** Keep `F12` (`WTMEC2YR`, `wtmec_combined_3cyc`, `SDMVSTRA`, `SDMVPSU`) strictly as **evaluation metadata**, never as model predictors. Default training targets individual conditional expectation `E[BF% | X]` unweighted; Phase E reports both unweighted individual error and survey-weighted US population benchmarks (per-cycle and 3-cycle combined), with any training-weight experiment deferred to Phase E.

---

## 5. Colombian Conditional BIA Design & Release Gates (`R4-B`)

- **Confirmed Baseline Evidence:** `User.csv` (`204` IDs: `123` `T` single-visit, `81` `L` multi-visit `2–16` rows; `127` Male, `77` Female; `device = Seca mBCA 525`). Exact row-by-row `id_Sample` alignment holds across `Anthropometric`, `Metabolic`, and `Electrical` (`553` rows: `546` keyed + `7` ID-less rows `548–554`; `531` adult `18–59` keyed rows over `190` unique `id`s, `15` rows `age >= 60`, `0` missing core fields among adult keyed rows). `height_value` (`1.45–1.87`) and `waist_circumference_value` (`0.49–1.26`) appear in metres; `|FM/weight*100 - relative_fat_mass_value| <= 0.0138 pp`.
- **Instrument-Prediction Caveat (`M4-035`):** Although mathematically consistent with `FM/weight*100` (not Woolcott RFM), Seca mBCA 525 `relative_fat_mass_value`, `absolute_fat_mass_value`, and `fat-free_mass_value` are **proprietary BIA predictions** derived from electrical impedance plus height/weight/age/sex — NOT independent DXA/4C criterion measurements, and NOT interchangeable with NHANES DXA.
- **Mandatory `R4-B` Release Gates (Supervised Feature Build Currently BLOCKED):**
  1. `G1` (`M4-011`, `M4-033`): Official protocol/descriptor confirming `m` vs `cm` and `kg` units before applying `× 100` conversion.
  2. `G2` (`M4-007`–`010`, `M4-013`): Formal resolution of `id`/`id_Sample`/`type_of_study` grain, explicit exclusion of `7` ID-less rows (`548–554`) and duplicate flags.
  3. `G3` (`M4-012`): Confirmation of age reference (`age >= 60` exclusion) and localized/numeric `timestamp` semantics before visit-interval features.
  4. `G4` (`M4-035`): Documentation of Seca mBCA 525 equation provenance and independence vs predictors.
  5. `G5`: Confirmed dataset licence and explicit owner go-ahead to build conditional BIA features.

---

## 6. Deterministic App Body Composition Analytics (`F08_APP`)

Provisional contract (real Flutter/Supabase schema & export unavailable in `ShaktiKram_ML`):
- **Input Schema (`body_composition_logs`):** `measurement_id`, `user_id`, `observed_at_utc`, `age_years` (`18–59`), `sex_code`, `weight_kg`, `height_cm`, `waist_cm`, `unit_provenance`, optional `measured_bf_pct`, optional `measurement_method` (`manual_scale`, `bia`, `dxa`, `caliper`, `none`), optional `device_id`, and `model_prediction_output` (`estimated_bf_pct`, `model_version`, `estimator_provenance`).
- **Deterministic Outputs:**
  - `bmi` (`F06`), `whtr` (`F07`).
  - `bf_pct_effective` with mandatory `bf_source_type` (`measured` | `estimated` | `unavailable`; **never fabricate `BF%`**).
  - Derived `fat_mass_kg = weight_kg * bf_pct_effective / 100` and `ffm_kg = weight_kg - fat_mass_kg` only when valid `bf_pct_effective` exists.
  - **Longitudinal Trend Descriptors:** Rolling/EWMA level and slope over `weight_kg`, `waist_cm`, `bmi`, `whtr`, and `bf_pct_effective` / `FM` / `FFM` requiring provisional minimum history (`>= 4` valid observations across `>= 21` days; configurable).
- **Safeguards & Abstention:** (1) Segment or suppress uninterrupted BF% trend slopes across **method transitions** (e.g., BIA -> DXA -> model estimate) or **`model_version` changes**; (2) Abstain from estimation when `age` is outside `18–59` or any core predictor (`F01–F05`) is missing/out of valid bounds; (3) Emit explicit South Asian out-of-distribution caveat (`M4-032`); (4) Never present cross-sectional `BF%` accuracy as validation of longitudinal fat-loss/muscle-gain tracking accuracy.

---

## 7. Dataset Restrictions, Leakage Safeguards & Evaluation Readiness

- **Release Separation:** `R4-A` (NHANES DXA primary), `R4-B` (Colombian BIA conditional/blocked), `R4-C` (UCS 4C/5C research context only; licence & `filter_$`/`sex` unresolved), `R4-D` (Rancho Bernardo excluded, ages `60–97`, no waist). Zero cross-dataset pooling (`M4-026`, `M4-031`), zero manufactured waist values, zero longitudinal causal body-composition forecasting, and zero uncalibrated South Asian accuracy claims (`M4-032`).
- **Evaluation Readiness & Anti-Leakage:**
  - **NHANES (`R4-A`):** Preserve `survey_cycle` (`G`, `H`, `J`) and `SEQN` for cycle-held-out evaluation (leave-one-cycle-out and temporal train `2011–14` -> test `2017–18`), stratified audit by `RIDRETH3` (`F11`), sex, and BMI/age bands.
  - **Colombian (`R4-B`, if ever unlocked):** Require strict participant `id` grouping (`GroupKFold`) across longitudinal `L` records (`2–16` visits/person).
  - **Zero Pre-Split Fitting:** Do not fit scalers, encoders, imputers, or feature selectors on the combined release before Phase E splitting; keep `T1`, `T3–T6`, `F11`, `F12`, `F16` strictly separated from model inputs `F01–F07`.

---

## 8. Issue Status, Remaining Decisions & D3 Readiness

- **Issue Register (`Model4_Master_Open_Issues_Register_v1.2.csv`):** Preserved at `30` open, `4` verified (`M4-006/028/029/030`), `1` `accepted_unknown` (`M4-032`); no premature closures (`M4-001`–`005`, `007`–`027`, `031`, `033`–`035` retained).
- **Decisions Needed Before / At D3:**
  1. Confirm D2 policy retaining `BMIWT=3/4` and `BMIHT=3` (`58` rows) with boolean comment flags for Phase E sensitivity runs.
  2. Confirm `R4-A` first-release scope: NHANES (`2011–12`, `2013–14`, `2017–18`) schema + provisional `F08_APP` contract specification, keeping `R4-B` (Colombian) specification gate-blocked (`G1–G5`), `R4-C` (UCS) context-only pending `M4-019`, and `R4-D` (Rancho) no-op.
- **D3 Readiness:** NHANES (`R4-A`) and `F08_APP` are ready to proceed to **Phase D3** specification finalization upon owner/D2 approval.
