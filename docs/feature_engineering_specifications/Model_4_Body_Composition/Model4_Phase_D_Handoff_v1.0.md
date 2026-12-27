# ShaktiKram ML — Model 4 (Body Composition) Phase D Technical Handoff v1.0

**Date:** 2026-12-16  
> **Real App Validation Addendum & Formal Closure (2026-12-22):** **FORMALLY CLOSED — Owner Approved (2026-12-22) within verified supported scope.** Executed `engineer_model4_app.py` against de-identified `reconciled.db` (`SHA-256` unchanged; `78.0`/`73.0 kg` + causal `172.0 cm` → **`BMI=[26.37, 24.68]`**; `WHtR`/`BF%`/`FM`/`FFM` cleanly abstained due to absent `sex` & `waist_cm`). `rfm_recal_inference_params_v1.0.json` SHA-256 MATCH verifies parameter integrity only — **real-data BF% inference is NOT validated**. Profile `height_cm` change (`172.0 → 174.0 cm`) flagged for Phase F verification. Details: [ShaktiKram_ML_Consolidated_Phase_D_App_Validation_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/ShaktiKram_ML_Consolidated_Phase_D_App_Validation_v1.0.md).
**Milestone Status:** **Phase D Technical Handoff Complete (D1–D5)** — Official Phase D closure remains **partial** pending real application export, Flutter/Supabase schema verification, open scientific/Colombian gates (`30` open issues), formal Phase C/D owner approvals, and off-machine backup.  
**Authoritative Specifications (Referenced, Not Duplicated):**
- D1 Readiness: [Model4_Phase_D_Readiness_Review_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_Phase_D_Readiness_Review_v1.0.md)
- D2 Design: [Model4_Phase_D_Design_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_Phase_D_Design_v1.0.md)
- D3 NHANES Spec: [NHANES_Phase_D_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/NHANES_Phase_D_v1.0.md)
- D3 App Spec: [Model4_App_Analytics_Spec_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_App_Analytics_Spec_v1.0.md)
- Release Plan: [Model4_Phase_D_Release_Plan_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_Phase_D_Release_Plan_v1.0.md)
- Issue Register: [Model4_Master_Open_Issues_Register_v1.2.csv](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Master_Open_Issues_Register_v1.2.csv) (`35` total: `30` open, `4` verified, `1` `accepted_unknown`)

---

## 1. Published Artifacts, Script Versions & Verification Evidence

| Component | Script / Version | Verified Release / Status | Verification Evidence |
|---|---|---|---|
| **Shared Utilities** | [model4_common.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/model4_common.py) | Shared SHA-256 unchanged since D4.1 | Verified byte-identical to `NHANES` manifest `common_sha256`. |
| **R4-A NHANES DXA (`v1.0`)** | [engineer_nhanes.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/engineer_nhanes.py) (`v0.1.0`) | Published at `datasets/body_composition/features/NHANES/v1.0/` (`run_id` `c71bcdf3-dd03-487a-bf11-0ee90d1d1136`) | Manifest SHA-256 `550b3ea268c90d5d647403739d8e875e4d64bfe87b58bb9343f521385b832413` + `.sha256` sidecar; `11` total files (`9` verified CSVs + manifest + sidecar); `15` Phase C inputs untouched; zero locks/staging dirs; `V01–V14` **`14/14 PASS`**; `16,839` linked -> `8,717` eligible `T1`, `8,707` available FFM (`10` missing BMC kept `NULL`), `58` flagged records; `3` bounded XPT/output record checks (`SEQN=62161`, `65782`, `62332`) passed. *(Historical D4.1 prep fix preserved: corrected `module_coverage.csv` header lookup `intersection_count` -> `intersection_ids` before execution.)* |
| **F08_APP App Analytics** | [engineer_model4_app.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/engineer_model4_app.py) (`v0.1.0`) | Implementation & targeted checks complete (**real-data execution pending**) | `py_compile`, `--help`, `--version`, and `V_APP_01–V_APP_12` targeted in-memory assertions passed (`MODEL4_D4_2_ALL_TARGETED_ASSERTIONS_PASSED`; no synthetic CSVs). |
| **R4-B Colombian BIA** | `—` | **Conditional & Release-Blocked** | Blocked pending gates `G1–G5` (`M4-007`–`013`, `M4-033`, `M4-035`, licence). Require `GroupKFold` if ever unlocked. |
| **R4-C University Club Sports** | `—` | **Group C Research Context Only** | Waist absent; `M4-019`–`025` (licence/`sex` codes) open; no FE script. |
| **R4-D Rancho Bernardo** | `—` | **Excluded** (`M4-034`, ages `60–97`, no waist) | Wide Phase C staging retained; no FE script. |

---

## 2. Cross-Component Contract Review (`D5_CROSS_COMPONENT_CONTRACT_PASS`)

Verified compatibility between `model4_common.py`, `engineer_nhanes.py`, and `engineer_model4_app.py` (noting NHANES is an external cross-sectional training candidate and `engineer_model4_app.py` consumes personal user measurement logs + external estimates — **no trained BF% model exists yet**):
- **Shared Identities:** `compute_bmi`, `compute_whtr`, and `compute_fm_ffm_from_bf_pct` produce identical numeric outputs across both pipelines.
- **Predictor Contract (`F01–F07`):** Consistent metric units (`weight_kg`, `height_cm`/`height_effective_cm`, `waist_cm`, `bmi`, `whtr`, `age_years` `18–59`, `sex_code` `M`/`F`) and `%` target/estimate scale (`t1_dxa_bf_pct` vs `estimated_bf_pct`). *Adapter note for Phase E:* NHANES carries both `sex_code` (`M`/`F`) and `sex_binary` (`0`/`1`) with column `height_cm`, whereas `app_measurement_analytics` carries `sex_code` and `height_effective_cm`; inference wrappers must pass `sex_binary` (`M->0, F->1`) and map `height_effective_cm -> height_cm`.
- **Base vs Extended Ablation:** `nhanes_body_comp_features.csv` isolates base (`F01–F05`) and derived (`F06–F07`) predictors strictly via `feature_definitions.csv`, keeping `T1`, DXA masses, `ridreth3`, survey metadata, and IDs non-predictors.

---

## 3. Reconciled Feature & Target Disposition (`F01–F16`, `F08_APP`, `T1–T7`)

- **Group A Implemented (`R4-A`):** `F01` (`sex_code`/`sex_binary`), `F02` (`age_years`), `F03` (`weight_kg`), `F04` (`height_cm`), `F05` (`waist_cm`), `F06` (`bmi`), `F07` (`whtr`), `T1` (`t1_dxa_bf_pct` = `DXDTOPF`).
- **Group B Conditional / Implemented (`F08_APP`) / Deferred (`F08`, `T2/T2b`, `T3/T4`):**
  - `F08_APP`: Deterministic app analytics (`BMI`, `WHtR`, `FM`/`FFM` identities, segmented trends) implemented and targeted-checked; **pending real Flutter/Supabase schema & export**.
  - `F08`: Phase E nonlinear transforms (`log`, `age^2`, interactions) **deferred to post-split Phase E pipelines**.
  - `T2 / T2b`: Colombian BIA BF% **conditional & release-blocked** (`G1–G5`).
  - `T3 / T4`: Measured NHANES DXA references (`dxa_fm_kg`, `dxa_ffm_kg = (DXDTOLE+DXDTOBMC)/1000`) & app identities (`weight_kg*BF%/100`, `weight_kg-FM_kg`); independent secondary regression models deferred.
- **Group C Research / Context / Eval Only:** `F09` (neck/wrist absent), `F10` (Phase E comparator formulas), `F11` (`ridreth3` equity stratifier), `F12` (`WTMEC2YR`, provisional `wtmec_combined_3cyc = WTMEC2YR/3`, `SDMVSTRA`, `SDMVPSU`), `T5` (`dxa_lst_kg`), `T6` (`dxa_bmc_kg`), `T7` (UCS `BF4C`/`FiveC_BFperc`).
- **Group D Blocked / Non-Predictors:** `F13` (DXA/BIA target fields), `F14` (UCS criterion/`BVpred=0`), `F15` (Colombian `relative_fat_mass_value` input), `F16` (dataset/cycle IDs as predictors), cross-dataset pooling, longitudinal causal forecasting, and uncalibrated South Asian claims (`M4-032`).

---

## 4. Scientific Safeguards & Provisional Engineering Parameters

- **Preserved Safeguards:** DXA FFM includes BMC (`DXDTOLE + DXDTOBMC`; `10` BMC-missing rows remain `NULL` without invalidating `T1`), scale-weight vs DXA-total-mass discrepancy (`scale_minus_dxa_total_kg`) preserved, NHANES BCA `+5%` lean-to-fat calibration documented without extra adjustment (`M4-031`), `WTMEC2YR / 3` restricted to provisional eval metadata across nonconsecutive cycles (`M4-005`), missing BF% never fabricates `FM`/`FFM`, measured vs estimated BF% never mixed, method/model-version changes segment trends, causal `as_of_utc` + `available_at_utc` enforced, zero muscle-gain inference from FFM deltas (`FFM_INTERPRETATION_GUARD`).
- **Provisional Configurable Engineering Parameters (Not Scientifically Validated Guarantees):**
  - `min_trend_observations = 4` & `min_trend_span_days = 21` *(originated in D2 Design §6 & finalized in `Model4_App_Analytics_Spec_v1.0.md` §3.5)*.
  - `height_staleness_days = 365.0` *(finalized in D3 `Model4_App_Analytics_Spec_v1.0.md` §3.3 & exposed as configurable CLI/function parameter; causal `<= observed_at_utc` preserving `height_source_timestamp_utc`)*.
  - `age 18–59` *(owner scope decision `M4-030` restricting `bf_estimation_eligible` only; descriptive weight, BMI, WHtR logging remains enabled for all valid ages)*.

---

## 5. Phase E Readiness Dependencies & Outstanding Blockers

- **Phase E Candidate Input:** [nhanes_body_comp_features.csv](file:///F:/Projects/ShaktiKram_ML/datasets/body_composition/features/NHANES/v1.0/nhanes_body_comp_features.csv) (`8,717` rows). Phase E must enforce: (1) cycle-held-out evaluation (`G/H` vs `J` & leave-one-cycle-out), (2) `{F01–F05}` vs `{F01–F07}` ablation, (3) strictly post-split fitting of scalers/transforms (`F08`), (4) `58`-row `BMIWT/HT` comment-flag sensitivity runs, (5) unweighted individual error vs survey-weighted (`WTMEC2YR`/`wtmec_combined_3cyc`, `SDMVSTRA`, `SDMVPSU`) benchmarks + complex-survey limitations, (6) `RIDRETH3` subgroup audit & South Asian (`M4-032`) uncertainty disclosure, and (7) evaluating derived `FM`/`FFM` against both `dxa_fm_kg`/`dxa_ffm_kg` and scale-normalized DXA equivalents (`weight_kg * T1 / 100`).
- **Pending Official Closure Requirements:** Real app export & Flutter/Supabase schema compatibility verification, resolution/disposition of `30` open `v1.2` issues (NHANES `M4-001`–`005`/`031`/`033`, Colombian `G1–G5`, UCS `M4-019`–`025`), formal Phase C/D owner approvals, and off-machine backup. Note `unresolved_issues.csv` preserves all `14` NHANES/Cross-dataset register entries (`9` open, `4` verified, `1` `accepted_unknown`), while the `21` dataset-specific rows remain in `Model4_Master_Open_Issues_Register_v1.2.csv`.
