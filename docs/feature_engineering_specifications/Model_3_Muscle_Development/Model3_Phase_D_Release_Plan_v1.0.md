# Model 3 — Phase D Implementation Sequence & Release Plan (D3 v1.0)

**Model:** Model 3 — Muscle Development · **Stage:** D3 Release Plan · **Date:** 2026-12-15  
**Design & Spec Index:**
1. [Model3_Phase_D_Design_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_3_Muscle_Development/Model3_Phase_D_Design_v1.0.md)
2. [Model3_Exercise_Catalogue_Phase_D_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_3_Muscle_Development/Model3_Exercise_Catalogue_Phase_D_v1.0.md)
3. [Model3_App_Analytics_Spec_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_3_Muscle_Development/Model3_App_Analytics_Spec_v1.0.md)
4. [Model3_Rules_Engine_Spec_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_3_Muscle_Development/Model3_Rules_Engine_Spec_v1.0.md)

---

## 1. D4 Implementation Batches & Execution Dependencies

| Batch | Scripts | Inputs & Dependencies | Outputs & Validation Scope |
|---|---|---|---|
| **D4.1** | `scripts/feature_engineering/model3_common.py`<br>`scripts/feature_engineering/engineer_exercise_catalogue.py` | Existing Phase C `Exercise_Muscle_Volume` (`14f63d17-...`); `model3_open_issues_v1.1.csv` | **Executable immediately** locally against Phase C processed data $\to$ `datasets/muscle_development/features/Exercise_Muscle_Volume/v1.0/` (`V01`–`V08`, checksums, manifest, atomic staging). |
| **D4.2** | `scripts/feature_engineering/engineer_model3_app.py` | Depends on `D4.1` (`model3_common.py` + `Exercise_Muscle_Volume/v1.0/` lookup) & provisional 5-table app contract | Pure functions + CLI for `M01`, `M02`, `M05`–`M08`, `M13`, `M14` & dual coverage. **Targeted function assertions only** (no synthetic dataset files; real-data execution & Flutter/Supabase schema check pending). |
| **D4.3** | `scripts/feature_engineering/engineer_model3_rules.py` | Depends on `D4.2` (`M01`–`M14` outputs) & `Model3_Rules_Engine_Spec_v1.0.md` | Pure rules engine + CLI for `R1`–`R6`, `M09`–`M11`, `M15`, conflict & explanation checks. **Targeted scenario assertions only** (real-data validation pending). |
| **D5** | — | Verified `D4.1` manifest + `D4.2`/`D4.3` targeted validation evidence + Group C dispositions | Consolidated Model 3 Phase D handoff & Phase E readiness (retaining real app export & `M3-*` restrictions). |

---

## 2. Research & Integration Boundaries

- **No FE scripts** for `Northampton_12_Week`, `Northampton_Detraining`, `Mendeley_Resistance_Study` (Group C descriptive evidence only) or `Pelland` (`M3-013` absent).
- **No synthetic workout datasets** generated or committed.
- **No modifications** to the main ShaktiKram Flutter/Supabase repository or live database connections.
- **Validation standard:** `D4.1` requires full Phase C checksum reconciliation, schema checks, and atomic staged publication (`release_manifest.json` + `.sha256`); `D4.2`–`D4.3` require lightweight syntax checks and in-memory targeted assertions covering `direct > indirect` anti-double-counting, `unclassified` set exclusion, `>= 90%`/`>= 95%` quality gates, rating staleness (`0–14`/`15–28`/`>28`), `R1 > R2 > R3 > R4` precedence, `M15` target-independence, and causal timestamp filtering.

---

## 3. D4 Execution & Preparation Log

- **D4.1 (`Exercise_Muscle_Volume` `v1.0`):**
  - Initial `engineer_exercise_catalogue.py v0.1.0` failed at `V06` (`ERROR [FAIL] V06 ...`) because `V06` hardcoded `"0003"` (`air bike`) as an unmapped test ID whereas `"0003"` has volume mappings (`Obliques: 1.0`, `Abs: 0.5`); no release or lock was left behind.
  - Corrected in `engineer_exercise_catalogue.py v0.1.1` (`model3_common.py` unchanged): selects `sample_unmapped_id` dynamically from the `209` unmapped IDs (`"0016"`) and splits `V06` into granular checks `V06a`–`V06d`.
  - Verified local execution `aa93938d-ad2c-413d-a66b-6bc5732f28a2` (`v0.1.1`, `2026-12-15T17:23:45+00:00`): `16/16` validation checks passed (`V01a`–`V08` incl. `V06a`–`V06d`), `release_manifest.sha256` (`65a01b32ba72...`) and all `10` CSV + `6` Phase C input SHA-256 digests verified (`1,324` exercises: `1,115` mapped, `209` unmapped, `37` profiles, `22` muscles, `3,247` metadata-only links; `M3-012`/`013` and MIT notice preserved).
- **D4.2 (`Model3_App_Analytics`):**
  - Implemented `scripts/feature_engineering/engineer_model3_app.py` (`v0.1.0`) for `M01`, `M02`, `M05`–`M09`, `M13`–`M15`, and dual coverage gates (`>=95%` classification, `>=90%` mapping).
  - Clarification on initial targeted assertion exit code `1`: `assert wk_sh[0]["m01_direct_working_sets"] == 1` failed due to a test-indexing error (`wk_sh[0]` pointed to `2026-W50` where `ohp_custom` was not logged, rather than `2026-W51`), not implementation logic. Test indexing was corrected to `iso_week == "2026-W51"` and regression assertions passed (`MODEL3_D4_2_TARGETED_ASSERTIONS_PASSED`). Real app export execution and Flutter/Supabase schema verification remain pending (`M03` disabled, `M04`/`M12` deferred, `M16` blocked).
- **D4.3 (`Model3_Rules_Engine`):**
  - Implemented `scripts/feature_engineering/engineer_model3_rules.py` (`v0.1.0`) consuming D4.2 analytics outputs for `M10` (user-target gaps), `M11` (categorical `weak`/`average`/`strong` priority with deterministic tie-breaking), and precedence `R1_INJURY_GUARD > R2_DATA_SUFFICIENCY > R3_INTERRUPTION_CONTEXT > R4_CONFIG_PREREQUISITE > R5_WEAK_MUSCLE_PRIORITY > R6_CONSISTENCY_AND_DESCRIPTIVE_FALLBACK` with descriptive fallback.
  - Syntax checks (`py_compile`, `--help`, `--version`) and all 15 targeted scenario assertions passed (`MODEL3_D4_3_ALL_15_SCENARIO_ASSERTIONS_PASSED`). Real app export execution and Flutter/Supabase schema verification remain pending.
- **D5 (`Consolidated Verification & Technical Handoff`):**
  - Cross-component contract check (`Exercise_Muscle_Volume/v1.0/` `aa93938d-...` $\to$ `compute_model3_app_analytics` $\to$ `evaluate_model3_rules`) passed (`D5_CROSS_COMPONENT_CONTRACT_CHECK_PASSED`).
  - Technical Phase D handoff completed in [Model3_Phase_D_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_3_Muscle_Development/Model3_Phase_D_Handoff_v1.0.md); real app execution, Flutter/Supabase schema/taxonomy verification, `M3-*` restrictions, and formal owner closure remain pending.
