# ShaktiKram ML — Model 4 (Body Composition) Phase D Release Plan v1.0

**Date:** 2026-12-15  
**Scope:** Implementation sequence, shared utilities, dataset release disposition, Colombian release gates, validation requirements, and Phase E closure rules.  
**Authoritative Specifications:**
- Design: [Model4_Phase_D_Design_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_Phase_D_Design_v1.0.md)
- NHANES Spec: [NHANES_Phase_D_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/NHANES_Phase_D_v1.0.md)
- App Analytics Spec: [Model4_App_Analytics_Spec_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_App_Analytics_Spec_v1.0.md)
- Issue Register: [Model4_Master_Open_Issues_Register_v1.2.csv](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Master_Open_Issues_Register_v1.2.csv)

---

## 1. Shared Utilities Contract (`scripts/feature_engineering/model4_common.py`)

Reuses proven Model 1 & Model 3 patterns without cross-model coupling or redundant abstractions:
- `sha256_file`, `verify_input_checksums`: pinned SHA-256 verification against Phase C `preprocessing_report.json`.
- `load_model4_issue_register`: UTF-8-BOM-safe CSV loader validating Model 4's 13-column schema (`issue_id, model, dataset, role, topic, ...`).
- `require`, `is_finite_positive`, `compute_bmi`, `compute_whtr`, `compute_fm_ffm_from_bf_pct`.
- `ValidationLedger`: structured `V*` check recording with pass/fail counts and detailed diagnostics.
- `write_csv_table`, `read_json`, `write_release_manifest`, `publish_staged_release`: `.staging_<run_id>` atomic publication, `.sha256` sidecar, staging cleanup, and overwrite protection (`--allow-overwrite` explicit opt-in only).

---

## 2. D4 Execution Sequence & Release Disposition

| Batch | Target Script & Inputs | Target Output / Verification Mode | Status |
|---|---|---|---|
| **D4.1** | `model4_common.py` + `engineer_nhanes.py` `v0.1.0` (`datasets/body_composition/processed/NHANES/`) | `datasets/body_composition/features/NHANES/v1.0/` (`8,717` eligible `T1` rows; `8,707` available FFM, `10` missing FFM; `58` flagged; `16,839` lineage rows). Run `c71bcdf3-dd03-487a-bf11-0ee90d1d1136` verified `14/14 PASS`. | Completed & verified |
| **D4.2** | `engineer_model4_app.py` `v0.1.0` (Provisional `F08_APP` contract) | `scripts/feature_engineering/engineer_model4_app.py` (`V_APP_01–V_APP_12` targeted in-memory assertions passed; real app export & Flutter/Supabase schema verification pending). | Implemented & targeted checks passed; real export pending |
| **R4-B** | Colombian BIA (`Colombian_Body_Composition`) | **Conditional & Release-Blocked** pending gates `G1–G5` (below). No D4 implementation scheduled unless gates clear and owner authorizes. | Blocked (`G1–G5`) |
| **R4-C** | University Club Sports | Descriptive Group C athlete context only (`M4-019`–`025`); no FE script in first release. | Deferred / Context-Only |
| **R4-D** | Rancho Bernardo | Permanently excluded from 18–59 pipeline (`M4-034`); no FE script. | Excluded |
| **D5** | Consolidated Model 4 Phase D Verification & Phase E Handoff | [Model4_Phase_D_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_Phase_D_Handoff_v1.0.md) + Master Tracker updated (`D5_CROSS_COMPONENT_CONTRACT_PASS`; technical handoff complete; official Phase D closure remains partial pending real app export/schema verification, formal approvals, `G1–G5`, and backup). | Technical handoff complete; official closure partial |

---

## 3. Colombian Conditional Release Gates (`R4-B`, Separate BIA Track)

`R4-B` remains **strictly separate** from NHANES DXA (`M4-031`) and **blocked from supervised feature release** until all five gates pass:

| Gate | Required Authoritative Evidence | Current Status | Blocking Issues | Consequence if Failed | Owner Approval Needed |
|---|---|---|---|---|---|
| **G1** | Published descriptor/codebook confirming `height_value` & `waist_circumference_value` in `m` and `weight_value`/`absolute_fat_mass_value` in `kg`. | **Open** (empirically `m` observed, unverified) | `M4-011`, `M4-033` | No unit conversion or BMI/WHtR release permitted. | Owner / Domain sign-off |
| **G2** | Formal resolution of `id`/`id_Sample`/`type_of_study` semantics, `7` ID-less rows (`548–554`), and `2/5/5` duplicate flags. | **Open** | `M4-007`–`010`, `M4-013` | Record selection & `GroupKFold` integrity unverified. | Owner sign-off on exclusion rules |
| **G3** | Age reference confirmation (`18–59` filter excluding `15` rows `>=60`) & timestamp timezone/epoch `417` resolution. | **Open** | `M4-012` | No age-filtered modeling or visit-interval features. | Owner sign-off |
| **G4** | Seca mBCA 525 formula provenance for `relative_fat_mass_value`, confirming independence from circular anthropometric equations (`M4-035`). | **Open** (`<=0.0138 pp` vs `FM/wt` seen; Seca dependence open) | `M4-035` | Target validity unestablished; circularity risk remains. | Scientific & Owner approval |
| **G5** | Verified dataset licence & explicit authorization to open conditional BIA track (`GroupKFold` participant splits required). | **Open** | Licensing / Role | `R4-B` stays deferred / non-released. | Formal Owner authorization |

---

## 4. Technical Handoff vs Official Closure & Phase E Dependencies

Following the established Model 1 and Model 3 standard:
- **Technical Phase D Completion (D5)** is achieved when `R4-A` (`NHANES v1.0`) passes all `V01–V14` release checks locally and `engineer_model4_app.py` (`F08_APP`) passes `V_APP_01–V_APP_12` targeted assertions.
- **Official Phase D Closure** remains **partial** until: (1) real Flutter/Supabase schema verification & real app export execution succeed; (2) unresolved open issues (`30` open in `v1.2` register, including `M4-005` survey-weight evaluation plan, `M4-031` BCA comparability, `M4-032` South Asian out-of-distribution disclaimer) and formal Phase C/D owner approvals are addressed; and (3) off-machine project backup is completed.
- **Phase E Prerequisites:** Cycle-held-out NHANES splitting (`G/H` vs `J` & leave-one-cycle-out), base (`F01–F05`) vs extended (`F01–F07`) ablation, survey-weighted (`WTMEC2YR / 3`, `SDMVSTRA`, `SDMVPSU`) vs unweighted evaluation, `RIDRETH3` subgroup audit, `BMIWT/HT` comment-flag sensitivity, and baseline comparison against `F10` published formulas.
