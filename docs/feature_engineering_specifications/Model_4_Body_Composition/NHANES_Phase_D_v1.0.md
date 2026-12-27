# NHANES Body Composition Feature Engineering Specification — Phase D v1.0

**Dataset Role:** Primary Supervised Cross-Sectional Candidate (`R4-A`, DXA Domain)  
**Target Script:** `scripts/feature_engineering/engineer_nhanes.py` (`v0.1.0`)  
**Shared Utilities:** `scripts/feature_engineering/model4_common.py`  
**Phase C Input:** `datasets/body_composition/processed/NHANES/` (Run `9c0108f3-0f33-437d-88ac-d65f00af810a`, `0.1.0`, `PASS` / `WARN`)  
**Output Directory:** `datasets/body_composition/features/NHANES/v1.0/`  
**Related Specs:** [Model4_Phase_D_Design_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_Phase_D_Design_v1.0.md), [Model4_Phase_D_Release_Plan_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_Phase_D_Release_Plan_v1.0.md)

---

## 1. Inputs & Pinned Provenance Verification

Before loading data, `engineer_nhanes.py` must verify:
1. `datasets/body_composition/processed/NHANES/preprocessing_report.json` (`run_id == "9c0108f3-0f33-437d-88ac-d65f00af810a"`, `validation.status == "PASS"`).
2. SHA-256 checksums of `module_coverage.csv`, `schema_manifest.json`, `validation_issues.csv`, and all **9 native `.xpt` tables** against the pinned hashes in `preprocessing_report.json["artifacts"]`:
   - `2011-2012`: `staging/2011-2012/DEMO/DEMO_G.xpt` (`eaf0525d19526268...`), `BMX_G.xpt` (`4814bfc3047ed400...`), `DXX_G.xpt` (`df4a9741ef55866c...`)
   - `2013-2014`: `staging/2013-2014/DEMO/DEMO_H.xpt` (`f8f0cbb3085a323d...`), `BMX_H.xpt` (`fd5e9fc6e6aab0a4...`), `DXX_H.xpt` (`792ebf3791156367...`)
   - `2017-2018`: `staging/2017-2018/DEMO/DEMO_J.xpt` (`c0b46e0345ea1940...`), `BMX_J.xpt` (`8d675e42d8826ac9...`), `DXX_J.xpt` (`de16420ff3f978f7...`)
3. Never read pre-pandemic `P_` files or modify `raw/` / `processed/`.
4. **Required vs Optional Source Variables (identical names verified across G, H, J):**
   - `DEMO`: Required `SEQN`, `RIAGENDR`, `RIDAGEYR`, `RIDRETH3`, `WTMEC2YR`, `SDMVSTRA`, `SDMVPSU`; Optional/audit `RIDEXPRG`, `RIDSTATR`.
   - `BMX`: Required `SEQN`, `BMXWT`, `BMXHT`, `BMXWAIST`; Optional/audit `BMXBMI`, `BMIWT`, `BMIHT`, `BMIWAIST`.
   - `DXX`: Required `SEQN`, `DXAEXSTS`, `DXDTOPF`; Reference/optional `DXDTOFAT`, `DXDTOLE`, `DXDTOBMC`, `DXDTOTOT`.

---

## 2. Cycle-Specific Participant Linkage & Eligibility Funnel

- **Key Integrity Check:** Within every `(survey_cycle, module)` table, assert `SEQN` is non-null, integer-representable, and 100% unique before joining. Fail immediately on duplicate `SEQN`.
- **Linkage:** Per-cycle inner join `DEMO ∩ BMX ∩ DXX` on `(survey_cycle, SEQN)` preventing any many-to-many expansion, yielding **`16,839`** linked records (`5,692 G / 6,033 H / 5,114 J`). Unmatched module rows are logged in `eligibility_coverage.csv` via `module_coverage.csv` reconciliation.
- **Sequential Eligibility Funnel (Expected D1/D2 Counts):**
  1. `linked_demo_bmx_dxx`: `16,839` (`5,692 / 6,033 / 5,114`)
  2. `age_18_59` (`18 <= RIDAGEYR <= 59`): `11,582` (`3,928 / 4,139 / 3,515`) -> excludes `5,257` (`AGE_OUTSIDE_18_59`)
  3. `dxa_valid` (`DXAEXSTS == 1` and `RIDEXPRG != 1`): `9,870` (`3,158 / 3,726 / 2,986`) -> excludes `1,712` (`DXA_INVALID_OR_PREGNANT`)
  4. `complete_predictors_and_t1`: non-null finite `RIAGENDR in {1, 2}`, `RIDAGEYR`, `BMXWT > 0`, `BMXHT > 0`, `BMXWAIST > 0`, `0 < DXDTOPF < 100` -> **`8,717`** (`2,936 / 3,355 / 2,426`) -> excludes `1,153` (`MISSING_OR_INVALID_CORE_INPUT_OR_T1`)
- **Zero Silent Imputation / Outlier Removal:** Incomplete rows are excluded cleanly with row-level disposition preserved in `source_lineage.csv`. Physically valid numeric outliers are retained, not clipped or dropped.
- **Comment Flags (`BMIWT`, `BMIHT`, `BMIWAIST`):** Retain all **`58`** flagged complete rows (`BMIWT=3` clothing: `21`; `BMIWT=4` medical appliance: `5`; `BMIHT=3` posture/not straight: `32`; `BMIWAIST`: `0`) and expose `bmiwt_code`, `bmiht_code`, `bmiwaist_code`, `bmi_comment_flag` (`bool`), and `has_medical_appliance_flag` (`bool`) plus `flag_sensitivity_coverage.csv`.

---

## 3. Feature, Target & Evaluation Metadata Schema

### 3.1 Predictors (Base `F01–F05` & Derived `F06–F07`)

| Column | Feature ID | Type | Units / Coding | Definition & Validity | Group |
|---|---|---|---|---|---|
| `sex_code` | `F01` | `str` | `"M"` / `"F"` | `RIAGENDR == 1 -> "M"`, `2 -> "F"` | A (Base) |
| `sex_binary` | `F01` | `int` | `0`=M, `1`=F | Deterministic binary encoding of `sex_code` | A (Base) |
| `age_years` | `F02` | `float` | `years` (`18.0–59.0`) | `RIDAGEYR` | A (Base) |
| `weight_kg` | `F03` | `float` | `kg` (`> 0`) | `BMXWT` | A (Base) |
| `height_cm` | `F04` | `float` | `cm` (`> 0`) | `BMXHT` | A (Base) |
| `waist_cm` | `F05` | `float` | `cm` (`> 0`) | `BMXWAIST` | A (Base) |
| `bmi` | `F06` | `float` | `kg/m^2` | `weight_kg / ((height_cm / 100.0) ** 2)` | A (Derived) |
| `whtr` | `F07` | `float` | `ratio` | `waist_cm / height_cm` | A (Derived) |

*Note:* Base and derived feature groups remain explicitly separated in `feature_definitions.csv` for Phase E ablation. No dataset-wide scalers, imputers, or nonlinear transforms (`F08`) are fitted in Phase D.

### 3.2 Targets, DXA Reference Masses & Survey Metadata (Non-Predictors)

| Column | ID | Type | Definition / Provenance |
|---|---|---|---|
| `t1_dxa_bf_pct` | `T1` | `float` | `DXDTOPF` (`%`, whole-body DXA fat %) — **Primary Target** |
| `dxa_fm_kg` | `T3` ref | `float` | `DXDTOFAT / 1000.0` (`g -> kg`) |
| `dxa_lst_kg` | `T5` ctx | `float` | `DXDTOLE / 1000.0` (lean soft tissue excl. BMC — **never equate with FFM**) |
| `dxa_bmc_kg` | `T6` ctx | `float \| NULL` | `DXDTOBMC / 1000.0` (`NaN` retained for `10` rows where `DXDTOBMC` missing) |
| `dxa_total_mass_kg` | `—` | `float` | `DXDTOTOT / 1000.0` |
| `dxa_ffm_kg` | `T4` ref | `float \| NULL` | `(DXDTOLE + DXDTOBMC) / 1000.0` when `DXDTOBMC` present (`8,707` rows); `NULL` otherwise |
| `dxa_ffm_available` | `—` | `bool` | `True` iff `DXDTOLE` and `DXDTOBMC` both non-null finite (`8,707` expected) |
| `scale_minus_dxa_total_kg` | `—` | `float` | `weight_kg - dxa_total_mass_kg` (evaluation metadata only) |
| `nhanes_bca_adjusted` | `M4-031` | `bool` | Always `True` (`APEX 4.0 + NHANES BCA` `+5%` lean-to-fat already in data; **no extra offset applied**) |
| `dxa_review_lab` | `M4-003` | `str` | `"UCSF"` (`2011-2012`, `2013-2014`) or `"University of Hawaii"` (`2017-2018`) |
| `ridreth3` | `F11` | `int` | `RIDRETH3` (evaluation stratifier only) |
| `wtmec2yr`, `wtmec_combined_3cyc` | `F12` | `float` | `WTMEC2YR`, `WTMEC2YR / 3.0` (provisional eval metadata only; nonconsecutive limitation applies) |
| `sdmvstra`, `sdmvpsu` | `F12` | `int` | Masked variance stratum and PSU |
| `survey_cycle`, `seqn` | `F16` | `str`, `int` | Primary key `(survey_cycle, seqn)` & Phase E cycle-held-out split key |

**Verified Mass-Reconciliation Tolerances:** Where `DXDTOBMC` is non-null, validate `|(DXDTOFAT + DXDTOLE + DXDTOBMC) - DXDTOTOT| <= 0.25 g` (observed max `0.14 g`) and `|DXDTOFAT / DXDTOTOT * 100 - DXDTOPF| <= 0.10 pp` (observed max `0.05 pp`).

---

## 4. Published Output Artifacts (`v1.0/`) & Mandatory Validation (`V01–V14`)

- **Artifacts:**
  1. `nhanes_body_comp_features.csv` (`8,717` eligible rows; PK `survey_cycle, seqn`)
  2. `eligibility_coverage.csv` (sequential funnel & missing-reason counts per cycle and total)
  3. `flag_sensitivity_coverage.csv` (`BMIWT`, `BMIHT`, `BMIWAIST`, `DXDTOBMC` NA sensitivity counts)
  4. `survey_cycle_coverage.csv` (cycle counts, `RIDRETH3`, sex, `WTMEC2YR` summary, `dxa_review_lab`)
  5. `source_lineage.csv` (all `16,839` linked records with `included_in_primary_t1`, `exclusion_stage`, `exclusion_reason`)
  6. `feature_definitions.csv` (`F01–F16`, `T1–T6`, evaluation metadata flags)
  7. `validation_ledger.csv` (`V01–V14` results)
  8. `unresolved_issues.csv` (NHANES/cross-dataset Model 4 open issues from v1.2 register)
  9. `transformation_log.csv`
  10. `release_manifest.json` + `release_manifest.sha256` (atomic staged publication, overwrite-protected)
- **Mandatory Validation (`V01–V14`):** `V01` Phase C manifest/SHA-256 verification; `V02` module `SEQN` uniqueness; `V03` `(survey_cycle, SEQN)` join non-expansion (`16,839`); `V04` sequential eligibility funnel reconciliation (`11,582` -> `9,870` -> `8,717`); `V05` predictor physical bounds & zero NA/inf; `V06` `BMI`/`WHtR` formula accuracy vs tolerance (`|bmi - BMXBMMI| <= 0.1`); `V07` `T1` bounds `(0, 100)` & zero clipping; `V08` `g -> kg` conversion & `FFM = (LE+BMC)/1000` (`10` `DXDTOBMC`-missing rows stay `NaN`, zero substitution); `V09` DXA mass-balance tolerance (`<= 0.25 g`, `<= 0.10 pp`); `V10` `58` `BMIWT`/`BMIHT` flagged rows preserved; `V11` predictor-leakage guard (`F11–F16`, `T1`, `T3–T6` excluded from `is_model_predictor=True`); `V12` `source_lineage.csv` exact `16,839` reconciliation; `V13` blocked Group D columns absent; `V14` output checksums, manifest integrity, inputs untouched.
