# Model 1 — Phase D Implementation Plan & Greig Reference Disposition (D3 v1.0)

**Model:** Model 1 — Progress Tracking · **Stage:** D3 Release Plan · **Date:** 2026-12-15  
**Finalized D3 Specifications:**
1. [Model1_App_Analytics_Spec_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_1_Progress_Tracking/Model1_App_Analytics_Spec_v1.0.md)
2. [Jukic_2023_Phase_D_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_1_Progress_Tracking/Jukic_2023_Phase_D_v1.0.md)
3. [3-7RM_Phase_D_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_1_Progress_Tracking/3-7RM_Phase_D_v1.0.md)
4. [OpenPowerlifting_Phase_D_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_1_Progress_Tracking/OpenPowerlifting_Phase_D_v1.0.md)

---

## 1. Greig 2023 Reference-Only Disposition

- **Status:** Reference-only (`F22`, `CC BY-NC-SA 4.0`, Phase C run `9c699e77-348f-452f-9347-861a914d93b2`, `v0.1.2`).
- **Rule:** **No D4 feature engineering script or feature matrix is built for `Greig_2023`.** Its `107` study-level load–velocity `SEE%` rows remain cited only as methodological context (`M1-006`, `M1-007`, `M1-012`, `M1-020` preserved) and do not validate repetition-based `F01` e1RM formulas.

---

## 2. Recommended D4 Implementation Sequence

1. **Step 1 — Shared Core & App Analytics (`scripts/feature_engineering/model1_common.py` + `engineer_model1_app.py`):**
   - **Reusable utilities:** `sha256_file`, `atomic_stage_publish`, `write_release_manifest` (reusing Model 2 `engineer_pmdata.py` atomic-staging & manifest conventions), plus canonical `F01`–`F14` app formulas and contract tests.
   - **Smallest practical first release:** Start D4 with `model1_common.py` + `3-7RM_Strength_Test` (`v1.0`) + `Jukic_2023` (`v1.0`) candidate tables. Both inputs are tiny (`420` and `2,601` rows), verify `F01`/`F04` shared utilities end-to-end in seconds, and require zero heavy streaming.
2. **Step 2 — `3-7RM_Strength_Test` (`scripts/feature_engineering/engineer_3_7rm.py` $\to$ `datasets/progress_tracking/features/3-7RM_Strength_Test/v1.0/`):**
   - Depends on `model1_common.py` (`F01`/`F04`) and Phase C `v0.2.1` outputs.
3. **Step 3 — `Jukic_2023` (`scripts/feature_engineering/engineer_jukic.py` $\to$ `datasets/progress_tracking/features/Jukic_2023/v1.0/`):**
   - Depends on `model1_common.py` (`F01`) and Phase C `v0.1.1` `jukic_repetition_data.csv`; enforces `formula_eval_eligible = false` gate.
4. **Step 4 — `OpenPowerlifting` (`scripts/feature_engineering/engineer_openpowerlifting.py` $\to$ `datasets/progress_tracking/features/OpenPowerlifting/v1.0/`):**
   - Execute **last** in Model 1 D4 using constant-memory / streaming-friendly Python over `Raw + SBD` (`1,201,640` rows) to write `opl_raw_sbd_anchors.csv.gz`, the three lift-specific `T2` pair files, `opl_percentile_reference.csv`, lineage, and manifest.
5. **Step 5 — D5 Verification & Model 1 Phase D Handoff:**
   - Reconcile all release manifests, `.sha256` checksums, `validation_results.csv`, and Master Tracker entries after local user execution.

## 3. Validation Approach Across D4

- Pre-execution: lightweight `py_compile` + contract unit checks on `model1_common.py` and `--dry-run` / schema checks before requesting local full execution by the user.
- Post-execution: verify `release_manifest.json`, `.sha256`, `validation_results.csv`, input SHA-256 immutability, and bounded spot checks without re-scanning raw sources.

---

## 4. D4 Execution & Verification Log

- **D4.1 (`3-7RM_Strength_Test` `v1.0`):**
  - Initial `engineer_3_7rm.py v0.1.0` run failed with `ERROR [FAIL] 'issue_id'` due to UTF-8 BOM in `ShaktiKram_Model_1_Issue_Register_v1_2.csv`; no release was published. Fixed in `model1_common.py` (`load_issue_register_rows` with `utf-8-sig` + schema check) and `engineer_3_7rm.py v0.1.1`.
  - Verified local execution `5e16ae59-fe99-49b6-ad62-82f2ecd42aa4` (`v0.1.1`, `2026-12-15T13:56:38+00:00`): `14/14` validation checks passed, `release_manifest.sha256` (`78f5ac9b8664...`) and all `10` CSV + `3` Phase C input SHA-256 digests verified (`420` rows, `28` participants, `411` primary, `9` `REPS_OUTSIDE_3_7` separated, `383` Group C `F21` rows, `450` primary stat rows; `M1-005`/`016`/`021` restrictions preserved).
- **D4.2 (`Jukic_2023` `v1.0`):**
  - Verified local execution `8d84bf06-0ac3-438a-9dd9-2d031840755a` (`engineer_jukic.py v0.1.0`, `2026-12-15T14:01:32+00:00`): `14/14` validation checks passed, `release_manifest.sha256` (`f072094cc189...`) and all `8` CSV + `2` Phase C input SHA-256 digests verified (`276` candidate sets across `46` participants, `138` `Day 1` / `138` `Day 2`, `27` sets absent from `correlations` preserved, `formula_eval_eligible=false` on all `276` sets; `M1-002`/`003`/`013`/`014`/`015` preserved).
- **D4.3 (`App Deterministic Analytics`):**
  - Implementation completed (`scripts/feature_engineering/engineer_model1_app.py v0.1.0`) and targeted function validation passed — real app data execution and schema compatibility verification pending. (Earlier placeholder CLI example produced a PowerShell `ParserError` before Python started; no real workout export or verified Flutter/Supabase schema exists in this repository, and the default e1RM formula remains undecided.)
- **D4.4 (`OpenPowerlifting` `v1.0`):**
  - Verified local execution `084bb049-73e3-49a2-9485-2d1ddfdf0e0b` (`engineer_openpowerlifting.py v0.1.0`, `2026-12-15T14:08:30+00:00`): `16/16` validation checks passed, `release_manifest.sha256` (`5e38bf3cacef...`) and all `11` output + `2` Phase C input SHA-256 digests verified (`1,201,640` `Raw+SBD` rows, `718` exact dupes collapsed, `75,017` conflicted same-date keys [`151,754` post-exact rows; `1,720` 3rd+ rows beyond 2 per key] withheld, `1,124,185` anchors, `1,046,984` feature-available anchors [`885,614` with `Age`], `4,488` pre-2024 `F15` percentile strata, `T2` target-eligible `417,786` Squat / `415,485` Bench / `415,671` Deadlift, `eval_eligible` `151,962` / `150,957` / `150,833`; `M1-008`/`010`/`019` and domain restrictions preserved).
- **Consolidated D5 Validation Totals:** `44/44` automated external Phase D validation checks passed (`3-7RM`: `14/14`, `Jukic`: `14/14`, `OpenPowerlifting`: `16/16`), plus targeted function assertions passed on `engineer_model1_app.py` (real app export pending). See [Model1_Phase_D_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_1_Progress_Tracking/Model1_Phase_D_Handoff_v1.0.md).

