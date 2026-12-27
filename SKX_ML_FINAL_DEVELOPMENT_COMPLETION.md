# ShaktiKram ML — Final Development Completion & Consolidated Handoff

**Date:** 2026-12-27  
**Scope:** `F:\Projects\ShaktiKram_ML` and `F:\Projects\ShaktiKram`  
**Installed Phone Version:** `1.1.0+101` (`com.shaktikram.shaktikram`, SQLite `databaseVersion = 6`, Skills V7 reservation preserved; **v1.1.1 APK build intentionally postponed — NOT built or installed**)  
**Official ML Progress:** **`20/24 (83.3%)`** *(Phases A–E formally closed across Models 1–4; all 4 Phase F milestones remain honestly open pending owner decisions, OD-10 off-machine backup, human semantic review, and primary source archival — no premature closures)*  
**Persistent PostgreSQL Writes:** **None** (strictly held at `OD-10_BACKUP` off-machine backup gate)  
**Git Commits / Pushes:** **None**

---

## Executive Summary

All independent, authorized technical and scientific ML development work that can be completed without bypassing licensing, fabricating physiological standards, running persistent DB writes before `OD-10`, or prematurely rebuilding the APK is now **complete and cryptographically verified**:

- **Zero trained ML `.joblib` binaries belong in the ShaktiKram mobile app** (`0` personal-use ML models approved for APK bundling).
  - **M1 `O3` `hgbt` (3 `.joblib` files):** Re-verified (`n_features_in = 16`, deterministic reload diff `0.0`, finite smoke outputs, SHA-256 pinned in new [research_only_manifest.json](file:///f:/Projects/ShaktiKram_ML/artifacts/model1_phase_e/run_v1.0/openpowerlifting/research_only_manifest.json)). Crucially, **all 3 were trained exclusively on Public Domain `OpenPowerlifting`** (zero `Greig CC BY-NC-SA` / `Jukic` / `3-7RM` data used). They remain excluded from the app due to **domain mismatch** (Raw+SBD competitive meet pairs, `90–548 d`, name-hash pseudonymity `M1-019`) and **runtime mismatch** (unwrapped `HistGradientBoostingRegressor` objects without embedded fold scalers; `scikit-learn`/`joblib` runtime).
  - **M2 `B1`/`B2` recovery models:** `16/16` Tier 1 learned candidates rejected in Phase E; **no ML `.joblib` exists**. `PMData` confirmed **CC BY-NC 4.0** (`BLOCKED_COMMERCIAL`); `SoccerMon` verified **CC BY 4.0** on official Simula/Zenodo sources (local `LICENSE` snapshot still to archive).
  - **M3 Muscle Analytics:** Deterministic exposure tracker + rule hierarchy (`R1→R2→R4→R5→R6`); **not supervised ML**. Located and evaluated the authoritative **Pelland et al. (2026; Epub Dec 2025, *Sports Medicine*, DOI `10.1007/s40279-025-02344-w`, OSF `https://osf.io/6z3xu/`)** source in [M3_Scientific_References_and_Attribution_v1.0.md](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/M3_Scientific_References_and_Attribution_v1.0.md). No fabricated `M16` optimal-volume bands; `M03` fractional sets remain disabled per frozen Phase E contract.
  - **M4 Body Composition:** Calibrated 2-parameter formula **`RFM_recal`** (`rfm_recal_inference_params_v1.0.json`, SHA-256 `f8520f924b88b6a39afd9b5124ac61de8ab9e8def4444b568d4425356ba0c9e3`, exact byte-for-byte match across both repos, `FM+FFM` residual `0.00e+00`). All ML BF% candidates rejected under `A1` (`0.128 < 0.50 pp`). `D-F08` live inputs verified; `M4-032/M4-033` disclosures locked; zero South Asian correction applied.
- **IT-02 `v1.1` Scientific Reference Package Verified:** `SKX_Phase_F_IT02_Scientific_Reference_v1.1.zip` (`b0cef29442a5269d...`, `46` ZIP entries, `44` manifest-listed files, **`0` SHA-256 mismatches**, **`88` parity cases** across M1 `41`, M2 `13`, M3 `15`, M4 `19`).
- **App Integration Already Implemented & Preserved:** Existing pure Dart M1–M4 engines, `IntelligenceComposer`, `IntelligenceFeatureFlags` (all `false` by default), FastAPI snapshot validator, IST `currentIntelligenceAsOfUtc()` fix, causal `personal_targets.muscle_targets` version selection, and Codex's circular-FK sync fix are intact.
- **Two Minor App Items Identified (Not Silently Patched):**
  1. **Claude A handoff:** Missing **Settings → About / Licenses** screen + upstream **Apache 2.0 `LICENSE`** text required by [NOTICE.md](file:///f:/Projects/ShaktiKram/application/assets/anatomy/NOTICE.md) (`vulovix/body-muscles`), plus optional `M3` `Exercise_Muscle_Volume` MIT / `OpenProgression` MIT notices and optional M1 Reports per-exercise selector.
  2. **Codex assignment:** Propagate `HEIGHT_STALE` to `rfm_recal_bf_fm_ffm` `reasonCodesOut` in [m4_engine.dart](file:///f:/Projects/ShaktiKram/application/lib/features/intelligence/engine/m4_body/m4_engine.dart) (currently emitted on `bmi_whtr_weight_trends` only) + unit test.

---

## 1. Exact Status of All 24 Tracked Milestones

Accounting structure: **4 Models × 6 Phases (A–F) = 24 milestones.**

| Phase | M1 — Strength & Performance | M2 — Recovery & Performance | M3 — Muscle Analytics | M4 — Body Composition | Subtotal |
|---|---|---|---|---|---|
| **Phase A** (Scope & Discovery) | CLOSED | CLOSED | CLOSED | CLOSED | **4/4** |
| **Phase B** (Specs & Contracts) | CLOSED | CLOSED | CLOSED | CLOSED | **4/4** |
| **Phase C** (Preprocessing & Staging) | CLOSED | CLOSED | CLOSED | CLOSED | **4/4** |
| **Phase D** (Features & Real-App Validation) | CLOSED | CLOSED | CLOSED | CLOSED | **4/4** |
| **Phase E** (Model Dev / Eval / Closure) | CLOSED | CLOSED | CLOSED | CLOSED | **4/4** |
| **Phase F** (Deployment & Activation) | **OPEN** | **OPEN** | **OPEN** | **OPEN** | **0/4** |
| **Total** | **5/6** | **5/6** | **5/6** | **5/6** | **20/24 (83.3%)** |

### Exact 4 Incomplete Tracked Milestones & Dependencies

1. **`M1 — Phase F` (OPEN):**
   - `OD-10_BACKUP` off-machine verification → execute rehearsed [df07_confirm_exercise_types.sql.draft](file:///f:/Projects/ShaktiKram/docs/drafts/phase_f/df07_confirm_exercise_types.sql.draft) (`214/225` exercises, `35/36` historical, `96.4%` working sets).
   - Owner decision on `Back extension` payload conflict (`9/12` live sets have `weight_kg > 0`) and logging policy for `10` held catalogue items (`8` `resistance_bands`, `Farmer's carry`, `Walking lunges`).
   - Promote `restriction_config_v1.3.json.draft` (`874d49f4c2c902b3...`) post-DB write; rebuild signed `1.1.1+102` APK (IST `asOf` fix); owner Stage 3 activation sign-off.
2. **`M2 — Phase F` (OPEN):**
   - **`m2/checkin_descriptive_summary`:** Technical & gate-clear for local **Stage 1** opt-in after `1.1.1+102`.
   - **`m2/b1_b2_recovery_baselines`:** Blocked by `D-E14_PMDATA` (`BLOCKED_COMMERCIAL`), `D-E14_SOCCERMON` (pin local CC BY 4.0 snapshot), `M2-PMD-003` (zero-value semantics), and `D-F09_REDESIGN` (`OD-04` compatible longitudinal questionnaire + self-collected data).
3. **`M3 — Phase F` (OPEN):**
   - `OD-10_BACKUP` off-machine verification → execute rehearsed [df06_reconcile_skills_multi_primary.sql.draft](file:///f:/Projects/ShaktiKram/docs/drafts/phase_f/df06_reconcile_skills_multi_primary.sql.draft) (`+133` primary links across `66` seeded Skills exercises; `853 → 986` links).
   - `D-F06_AUDIT` human anatomical/semantic review (9 open items detailed in [M3_Scientific_References_and_Attribution_v1.0.md](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/M3_Scientific_References_and_Attribution_v1.0.md#L73-L86)).
   - `M3-012` (pin upstream `Exercise_Muscle_Volume` commit if external catalogue bundled; ship Apache 2.0 `LICENSE` + About/Licenses UI for `vulovix/body-muscles`).
   - `M3-013` (manually archive Pelland et al. 2026 `OSF 6z3xu` files before considering any `M03`/`M16` update).
4. **`M4 — Phase F` (OPEN):**
   - **`m4/bmi_whtr_weight_trends`:** Gate-clear for local **Stage 2** opt-in after `1.1.1+102`.
   - **`m4/rfm_recal_bf_fm_ffm`:** Live inputs (`D-F08`) already verified; remains blocked solely on explicit owner **Stage 4** acceptance + `M4-032/M4-033` disclosure acknowledgement + `1.1.1+102` rebuild (optional minor `HEIGHT_STALE` propagation noted for Codex).

---

## 2. Remaining Work Actually Completed in This Assignment

1. **M1 `O3` HGBT Artifact Inspection & Provenance Manifest (NEW):**
   - Verified all 3 `.joblib` files (`opl_{squat,bench,deadlift}_hgbt_V1.joblib`) load cleanly in `scikit-learn 1.4.1.post1` / `joblib 1.4.2`, verified `n_features_in = 16`, finite predictions, `reload_max_abs_diff = 0.0`, exact SHA-256 digests, leakage exclusions, and `V1`/`V2` metrics.
   - Created [research_only_manifest.json](file:///f:/Projects/ShaktiKram_ML/artifacts/model1_phase_e/run_v1.0/openpowerlifting/research_only_manifest.json) + `.sha256` (`440b1f840164f8efc70a07240bc3d2c03f920c41ee9730257cde8c9ffc2a11d5`).
   - **Clarified `DM1-12` scope:** Confirmed `O3` `.joblib` training used **Public Domain `OpenPowerlifting` only** (zero `Greig CC BY-NC-SA 4.0`, `Jukic`, or `3-7RM` rows). Discovered that serialized objects are raw `HistGradientBoostingRegressor` estimators **without embedded fold medians/means/stds** — documented explicitly in the manifest.
2. **M1 `3-7RM` `TestProtocol.txt` Audit (`M1-016` partial resolution):**
   - Read [TestProtocol.txt](file:///f:/Projects/ShaktiKram_ML/datasets/progress_tracking/raw/3-7RM_Strength_Test/TestProtocol.txt) and [README.txt](file:///f:/Projects/ShaktiKram_ML/datasets/progress_tracking/raw/3-7RM_Strength_Test/README.txt): confirms 15-min dynamic warm-up + 1–2 specific warm-up sets, 1-min inter-set / 2-min inter-exercise rest, termination at 8 reps (explaining why `reps=8` rows are flagged separately from primary `3–7RM` rows!), and confirms **no licence statement** is embedded in the local `README.txt` / `TestProtocol.txt` (`M1-016` licence remains unverified until Zenodo `10.5281/zenodo.3253731` page is archived).
3. **M2 External Licence Verification & Replacement Dataset Evaluation:**
   - Verified **`PMData`** = **CC BY-NC 4.0** (Simula Research Laboratory; commercial use prohibited; non-commercial research/teaching only).
   - Verified **`SoccerMon`** = **CC BY 4.0** (Simula Research Laboratory & Zenodo; commercial use & adaptation permitted with attribution).
   - Identified legally usable commercial-compatible replacement candidates (**MMASH**, PhysioNet, ODbL v1.0, `n=22`; open Mendeley/Kaggle longitudinal sleep/wellness datasets) — **NOT auto-substituted**, because none matches ShaktiKram's 6-item 1–5 mixed-polarity prompt (`D-F09_REDESIGN` self-collected logs remain scientifically superior).
   - Re-confirmed `SoccerMon_day_fatigue` metadata discrepancy (`"confirmatory"` in frozen `phase_f_handoff_contracts.json` vs `"secondary"` in Phase E handoff) — frozen hash preserved untouched.
4. **M3 Authoritative Scientific Reference & Attribution Package (NEW):**
   - Located & verified **Pelland et al. (2026; Epub Dec 2025, *Sports Medicine*, DOI `10.1007/s40279-025-02344-w`, OSF `https://osf.io/6z3xu/`)** and corroborating **Schoenfeld et al. (2019, *Sports* 7(7):177, CC BY 4.0)**.
   - Verified local `Exercise_Muscle_Volume` **MIT License** (`datasets/muscle_development/processed/Exercise_Muscle_Volume/LICENSE`, `1,184 B`, SHA-256 `306eeb6a3b1c1aedb94ea628eb0c4b4d4f312cddfab134df33debbe61cd833f2`).
   - Verified **`vulovix/body-muscles` Apache 2.0** ship requirements in [NOTICE.md](file:///f:/Projects/ShaktiKram/application/assets/anatomy/NOTICE.md) and confirmed [settings_screen.dart](file:///f:/Projects/ShaktiKram/application/lib/features/settings/presentation/settings_screen.dart) lacks an About / Licenses screen.
   - Created [M3_Scientific_References_and_Attribution_v1.0.md](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/M3_Scientific_References_and_Attribution_v1.0.md).
5. **Cross-Repo Integrity, Parity & Guardrail Verification:**
   - Verified `SKX_Phase_F_IT02_Scientific_Reference_v1.1.zip` (`46` entries, `44/44` manifest SHA-256 matches, `0` mismatches, `88` parity cases).
   - Verified all Phase D/E summary `.sha256` sidecars (`model1_phase_e_summary.json`, `model3_phase_e_summary.json`, `model4_phase_e_summary.json`, `rfm_recal_inference_params_v1.0.json`, `phase_d_app_validation_summary.json`).
   - Verified exact byte-for-byte SHA-256 match of `rfm_recal_inference_params_v1.0.json` across both repos (`f8520f924b88b6a3...`).
   - Verified `RFM_recal` spot-check math (`M_174_82_73`: `21.7583% [16.0932, 27.4234]`, `resid = 0.00e+00`; `F_162_72_58`: `30.0031% [24.3380, 35.6682]`, `resid = 0.00e+00`).
   - Audited Dart engine implementations (`m1_formulas.dart`, `m1_engine.dart`, `m2_engine.dart`, `m3_rules.dart`, `m3_engine.dart`, `m4_formulas.dart`, `m4_engine.dart`, `intelligence_feature_flags.dart`, `intelligence_composer.dart`) confirming fail-closed gating, hard blocks on `f14`/`b1_b2`, zero cross-model required dependencies, and exact disclosure wiring.
   - *(Note: reading `SKX_EXERCISE_TYPE_REVIEW.csv`, `SKX_MUSCLE_MAPPING_REVIEW.csv`, and app asset sidecars via sandboxed Python hit `PermissionError` because `F:\Projects\ShaktiKram` is outside the sandboxed write root; those files were inspected via `read_file` and prior verified checksums from `SKX_INTELLIGENCE_FINAL_RELEASE_READINESS.md` were preserved.)*

---

## 3. Model-by-Model Training, Evaluation & Deployment Status

| Model / Track | Method Class | Best Retained Method | Evaluation Evidence (Verified) | Leakage / Audit | App Deployment Eligible? |
|---|---|---|---|---|---|
| **M1 `O1` (`f01`–`f11`)** | Deterministic / Statistical trend | Explicit `e1RM` (`epley`/`brzycki`/`lombardi`/`mayhew`), causal PRs, volume, rel. strength, Theil-Sen | `8/8` Phase D checks; `41/41` parity vectors; real DB `329` working sets (`214/225` types draft-ready) | Causal `asOf`, warm-up excluded, `>10` rep `low_conf`, `brzycki < 37` | **Yes (post `D-F07` + `1.1.1+102`)** |
| **M1 `O2` (`3-7RM` / `Jukic`)** | Descriptive formula eval | **No single winner** (user selects formula; spread shown) | `3-7RM` `n=411` median spread `2.43 kg (5.56%)`; `Jukic` blocked (`M1-014`/`M1-002`) | `reps=8` isolated per `TestProtocol.txt` | Display spread only |
| **M1 `O3` (`hgbt` × 3 lifts)** | **Trained ML** (`HistGradientBoostingRegressor`) | `hgbt` (`V1`/`V2` `M1–M7` PASS) | `V1` skill vs `B3`: Squat `+7.24%`, Bench `+5.96%`, Deadlift `+8.60%` (`V2`: `+7.08%` / `+6.04%` / `+8.42%`) | `0` lifter overlap (`V1`), `horizon_days_observed` & `age_pair_complete` excluded, target-shuffle PASS, `reload_max_abs_diff=0.0` | **NO — `research_only` (domain & runtime mismatch)** |
| **M1 `F14` plateau / `T3` gym** | Disabled / Deferred | Retired unsupported `plateau` label (`D-F13`) | Superseded by `f11_theil_sen_trend` | Hard-disabled in engine, flags & composer | **NO — Disabled** |
| **M2 `checkin_descriptive_summary`** | Measured descriptive | Native `1–5` polarity summary (no readiness score) | `13/13` parity vectors; `0` blocking gates | Strict `PriorDaysOnlyPolicy` for historical `local_date`-only rows | **Yes — Stage 1 opt-in (post `1.1.1+102`)** |
| **M2 `B1`/`B2` (SoccerMon & PMData)** | Statistical baseline (`16/16` ML rejected) | `B2_median` 28d (`SM O1`); `B1_median` (`SM O2`, `PMD O1/O2`) | All `16/16` ML runs negative skill (`-11.9%` to `-25.6%`) vs personal medians | Zero leakage violations; `SM` & `PMD V2` shuffle PASS; `PMD V1` shuffle inconclusive (`n=1` LOPO) | **NO — Stub-only (`D-E14`, `M2-PMD-003`, `D-F09`)** |
| **M3 `M01`/`M02`/`M05`–`M08`/`M13`–`M14`** | Deterministic accounting | Separate direct (`M01`) & indirect (`M02`) sets | `11/11` Phase E scenarios; `15/15` parity vectors; `0` set-count inflation in `m3_types.dart` / `progress_math.dart` | Worst-case coverage denominator; global break `""` | **Conditional (post `OD-10` + `D-F06_AUDIT` + `M3-012`)** |
| **M3 `R1`–`R6` rules (`M03`/`M16` off)** | Heuristic / Rule observation | `R1→R2→R4→R5→R6` (`R3` context annotation) | `11/11` scenarios; `0` prohibited phrases | `M03` disabled, `M16` absent (`M3-013`) | **NO recommendations (`0/19`)** |
| **M4 `BMI`/`WHtR`/trends** | Deterministic calc | `BMI`, `WHtR`, Theil-Sen weight trend | `19/19` parity vectors; `0` blocking gates | Independent of missing `sex` or RFM failure | **Yes — Stage 2 opt-in (post `1.1.1+102`)** |
| **M4 `RFM_recal` `BF%`/`FM`/`FFM`** | **Calibrated 2-param formula** (ML rejected `A1`) | `2.925183 + 0.873481*RFM_raw` (`±5.665111 pp`) | `NHANES` `n=8,717` LOCO MAE `2.761 pp` (`90.3%` cov); won every LOCO fold; `ML` `dMAE=+0.128 < 0.50 pp` | Target-shuffle MAE `7.247 pp` PASS; `n=8,659` clean-flag unchanged; `RIDRETH3=6` bias `-1.117 pp` disclosed | **Conditional Stage 4 (needs disclosure ack + `1.1.1+102`)** |

---

## 4. Status of All 19 Registered Intelligence Outputs (`skx_method_registry_v1.2`)

All 19 retain `active: false` and `recommendation_eligible: false` in `method_registry_v1.2.json` (**recommendations enabled: `0/19`**).

| # | Output ID | Method Class | Eligibility | Rollout Disposition | Remaining Blocker / Gate |
|---:|---|---|---|---|---|
| 1 | `m1/f01_e1rm_kg` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 3) | `D-F07_TYPE_CONFIRM` (`OD-10` + `Back extension`) |
| 2 | `m1/f02_session_best_e1rm_kg` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 3) | Same |
| 3 | `m1/f03_f05_f06_f10_personal_records` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 3) | Same |
| 4 | `m1/f04_rel_strength` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 3) | Same |
| 5 | `m1/f07_session_volume_load_kg` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 3) | Same |
| 6 | `m1/f08_relative_intensity` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 3) | Same |
| 7 | `m1/f09_exposure_frequency` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 3) | Same |
| 8 | `m1/f07_volume_f08_intensity_f09_freq` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 3; deduped alias) | Same |
| 9 | `m1/f11_theil_sen_trend` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 3) | Same |
| 10 | `m1/f14_plateau_and_o3_hgbt` | `research_prediction` | `research_only` | **Permanently disabled in app** | Domain/runtime mismatch + `DM1-12`, `M1-014/M1-002` |
| 11 | **`m2/checkin_descriptive_summary`** | `measured` | `descriptive_only` | **Approved local Stage 1 (post `1.1.1+102`)** | Owner opt-in only |
| 12 | `m2/b1_b2_recovery_baselines` | `statistical_baseline` | `personal_baseline` | **Disabled (stub-only)** | `D-E14_PMDATA`, `D-E14_SOCCERMON`, `M2-PMD-003`, `D-F09_REDESIGN` |
| 13 | `m3/m01_direct_m02_indirect_exposure` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 5) | `OD-10` (`df06`), `D-F06_AUDIT`, `M3-012` |
| 14 | `m3/m05_m06_frequency_diversity` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 5) | Same |
| 15 | `m3/m07_m08_delta_consistency` | `deterministic_calc` | `personal_deterministic` | Conditional (Stage 5) | Same |
| 16 | `m3/m13_m14_context_sufficiency` | `deterministic_calc` | `descriptive_only` | Conditional (Stage 5) | Same |
| 17 | `m3/r1_r6_muscle_rules` | `rule_observation` | `descriptive_only` | **Disabled / No recommendations** | `D-F06_AUDIT`, `M3-012`, `M3-013` (`OSF 6z3xu`) |
| 18 | **`m4/bmi_whtr_weight_trends`** | `deterministic_calc` | `personal_deterministic` | **Approved local Stage 2 (post `1.1.1+102`)** | Owner opt-in only (`OD-08` ref) |
| 19 | `m4/rfm_recal_bf_fm_ffm` | `formula_estimate` | `personal_provisional_restricted` | Conditional (Stage 4; `D-F08` verified) | `M4-032/M4-033` disclosure ack + owner opt-in + `1.1.1+102` |

---

## 5. Eligible Trained Inference Artifacts & Deployment Requirements

| Artifact | Path & SHA-256 | Size | App Bundle? | Deployment / Runtime Requirements |
|---|---|---:|---|---|
| **`rfm_recal_inference_params_v1.0.json`** *(calibrated 2-param formula, NOT `.joblib`)* | `artifacts/model4_phase_e/run_v1.0/` & `application/assets/intelligence/` (`f8520f924b88b6a39afd9b5124ac61de8ab9e8def4444b568d4425356ba0c9e3`) | `3,605 B` | **YES (already bundled)** | SHA-256 verified at runtime by `M4BodyEngine`; requires `sex` (`M`/`F`), `waist` `[20,250]`, `height` `[50,260]`, `age 18–59`, locked R2 disclosures (`DIS_M4_*`). No Python/ML runtime required. |
| `opl_squat_hgbt_V1.joblib` | `artifacts/model1_phase_e/run_v1.0/openpowerlifting/` (`278780e604a2dbf4a4e77823f26a8fd30b34afe863e6bc97aea2deba74c7df48`) | `277,512 B` | **NO (`research_only`)** | Laptop Python `scikit-learn 1.4.1.post1` / `joblib 1.4.2`; requires external reconstruction of fold-fitted 16-feature standardization from `OpenPowerlifting/v1.0`. See [research_only_manifest.json](file:///f:/Projects/ShaktiKram_ML/artifacts/model1_phase_e/run_v1.0/openpowerlifting/research_only_manifest.json). |
| `opl_bench_hgbt_V1.joblib` | Same (`ff0d7afe1d69e8722444fe72d835d3c0289f6ae61968f3d4f036a06e153f438f`) | `446,832 B` | **NO (`research_only`)** | Same |
| `opl_deadlift_hgbt_V1.joblib` | Same (`3dd17efd97006d17f5ddb925d2267ed54e4ed5fa822ca82b6fc21ec721f82adf`) | `285,144 B` | **NO (`research_only`)** | Same |
| M2 / M3 learned models | **None created** | `0 B` | N/A | M2 retained statistical baselines; M3 is deterministic rules/exposure. |

---

## 6. Scientific Validation Evidence Summary

- **Parity & Integrity (newly re-verified):**
  - `SKX_Phase_F_IT02_Scientific_Reference_v1.1.zip` (`b0cef29442a5269d...`): `44/44` manifest files MATCH, `0` mismatches, **`88` parity cases**.
  - Phase E & D summary sidecars: **5/5 MATCH** (`model1`, `model3`, `model4`, `rfm_recal_inference_params_v1.0.json`, `phase_d_app_validation_summary.json`).
  - `research_only_manifest.json`: SHA-256 **`440b1f840164f8ef...` MATCH**; `3/3` `.joblib` reload checks `0.0` diff.
  - `RFM_recal` arithmetic cross-check: `resid = 0.00e+00`.
- **Reused Passing App & DB Evidence (no Dart/Python app code altered in this execution):**
  - `133/133` Intelligence / Progress / Reports Flutter tests passed (including `88/88` Dart-vs-Python parity vectors, `engine_purity_test`, `gate_resolution_test`, `artifact_checksum_test`).
  - `54/54` targeted sync tests passed (incl. Codex circular-FK fix).
  - Pre-OD-10 scratch PG 17 rehearsal: `df07` (`214` confirmed, `11` held), `df06` (`+133` primary links → `986` total, `0` dups), `seed_skills_exercises.sql` (`0` added), 100% idempotent.
  - `D-F08` live read-only PG check: `profile_versions` v3 has DOB (`18–59`), `height_cm` (`<365 d`), `preferences.sex` (`M`/`F`); `body_measurements` has valid `weight` (`3` rows) & `waist` (`2` rows, latest `2026-12-27`), zero raw values logged.
- **Authoritative External Sources Evaluated:**
  - **Pelland et al. (2026, *Sports Medicine*, DOI `10.1007/s40279-025-02344-w`, OSF `https://osf.io/6z3xu/`):** 67 studies / 2,058 participants; `fractional` (`0.5`) indirect-set weighting had strongest relative evidence; continuous positive volume slope with diminishing returns (steeper for strength than hypertrophy); frequency positive for strength, small/negligible for hypertrophy at equated volume. Does **not** yield individualized optimal weekly set bands (`M16` stays blocked).
  - **Schoenfeld et al. (2019, *Sports* 7(7):177, CC BY 4.0):** Conceptual basis for `1.0` direct / `0.5` indirect separation.

---

## 7. Licensing Decisions & Unresolved Restrictions

| Dataset / Asset / Gate | Verified Licence | Personal App | Commercial / Redist. | Remaining Action |
|---|---|---|---|---|
| `OpenPowerlifting` (`openpowerlifting-2026-11-07`) | **Public Domain** (CC0-style waiver; local `LICENSE.txt`) | OK (`O3` excluded for *science*, not licence) | OK (attribution optional) | Update `DM1-12` wording: `O3` exclusion is scientific domain mismatch + runtime |
| `Greig_2023` | **CC BY-NC-SA 4.0** (local `README.txt`) | Ref-only | **Blocked (NC-SA)** | Keep research-only; never used in training |
| `Jukic_2023` | Article **CC BY 4.0**; OSF `3cnw8` file terms to pin | Ref-only | Verify OSF page (`M1-015`) | Retain `M1-014`/`M1-002` exclusion |
| `3-7RM_Strength_Test` | Zenodo `10.5281/zenodo.3253731` (local README lacks licence) | Ref-only | Verify Zenodo page (`M1-016`) | Do not redistribute |
| `PMData` (`D-E14_PMDATA`) | **CC BY-NC 4.0** (Simula official) | Legal review if ever used | **BLOCKED_COMMERCIAL** | Keep M2 baseline stub-only; replacement candidates identified (`MMASH` ODbL v1.0, or self-collected logs) |
| `SoccerMon` (`D-E14_SOCCERMON`) | **CC BY 4.0** (Simula & Zenodo official) | OK w/ attribution | OK w/ attribution | Archive official licence page snapshot locally + keep stub-only for `D-F09` |
| `REST` / `WEEE` | Unknown (`Zenodo 11218831` / no README) | Ref-only | Unverified | Never bundled |
| `Exercise_Muscle_Volume` (`M3-012`) | **MIT License** (`smyrdev` / Hasan Emir Yıldırım; SHA-256 `306eeb6a...`) | OK w/ MIT notice | OK w/ MIT notice | Pin upstream GitHub commit SHA if ever bundled (`© Gym visual` media NOT included) |
| `vulovix/body-muscles` (`assets/anatomy/NOTICE.md`) | **Apache License 2.0** | Required notice pending | Required notice pending | Copy upstream Apache 2.0 `LICENSE` + add About / Licenses UI (**Claude A**) |
| `OpenProgression` (Skills KB) | **MIT License** (bundled in `docs/skills/references/LICENSES/`) | Bundled | OK w/ notice | Surface in About / Licenses UI (**Claude A**) |
| `NHANES 2011–18` | **US Federal Public Domain** (CDC/NCHS) | OK w/ `M4-032/033` disclosures | OK w/ citation & disclosures | No South Asian correction factor |
| `Colombian BIA` / `UCS` / `Rancho` / `Northampton` / `Mendeley` | Unknown | Excluded / ref-only | Blocked / unverified | Never bundled |
| `M4-032/M4-033` | N/A (scientific disclosure) | Conditional Stage 4 | Disclose | Owner acceptance required |
| `M3-013` (Pelland `OSF 6z3xu`) | OSF terms to inspect on download | Blocked | Blocked | Manual download required |

---

## 8. Consolidated Owner-Required Actions, Downloads & Decisions

*(Everything genuinely requiring owner action is listed once here.)*

1. **OD-10 Off-Machine Backup (Blocks `df07` & `df06` persistent DB writes):**
   - Copy `D:\ShaktiKram_Backups\pfs_pre_df06_df07_20261227T062144Z.dump` (`1,030,890 B`) off this laptop, verify SHA-256 equals **`896948E0984044756AF32B958FB8CF814FA1EC0AD8F92993818BF82CCA1C4F1B`**, and authorize executing `df07_confirm_exercise_types.sql.draft` & `df06_reconcile_skills_multi_primary.sql.draft`.
2. **`Back extension` Historical Payload Conflict (`1` P1 exercise, `12` sets):**
   - Choose: (a) `weighted_bodyweight` (matches `9/12` sets having `weight_kg > 0`), (b) `bodyweight` (accepting M1 `f01_e1rm_kg` abstention on all `12` sets), or (c) edit historical `sets`.
3. **Optional Logging Policy (`10` held P2 catalogue rows):**
   - Decide whether to define logging conventions for `8` `resistance_bands` rows, `Farmer's carry` (`distance_m`), and `Walking lunges` (unilateral load/reps).
4. **Stage 4 `RFM_recal` Acceptance:**
   - Explicitly accept locked `M4-032/M4-033` disclosures (US-adult DXA, not validated for Indian/South Asian populations, no correction applied, `±5.7 pp`, `FFM ≠ skeletal muscle`, scale weight ≠ DXA mass, legacy Navy kept separate) to enable `m4RfmEstimates` post-rebuild.
5. **Human Anatomical Review (`D-F06_AUDIT`):**
   - Review the 9 open semantic items in [M3_Scientific_References_and_Attribution_v1.0.md](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/M3_Scientific_References_and_Attribution_v1.0.md#L73-L86) (especially `primary→direct` / `secondary→indirect`, `10` isometric triceps lockouts, `5` D4-preserved native reused exercises, `band_assisted_bar_muscle_up` `lower_chest`, and `abductors` group rollup).
6. **Manual Downloads / Licence Archival (Unblocks `M3-013`, `M3-012`, `M1-015/016`, `D-E14_SOCCERMON`):**
   - **Pelland et al. (2026):** Download `https://osf.io/6z3xu/` (and publisher full text `https://doi.org/10.1007/s40279-025-02344-w`) into `F:\Projects\ShaktiKram_ML\datasets\muscle_development\raw\Pelland_Meta_Regression\`. Unblocks auditing numeric meta-regression curves / deciding whether `M03` fractional sets should ever be added. *(Alternative: leave `M03`/`M16` permanently disabled and use M3 purely as a direct/indirect exposure tracker.)*
   - **`vulovix/body-muscles` Apache 2.0 `LICENSE`:** Save upstream `LICENSE` from `https://github.com/vulovix/body-muscles` for the Claude A About / Licenses task.
   - **Optional licence snapshots:** Archive `SoccerMon` Simula/Zenodo CC BY 4.0 page, `Jukic` `https://osf.io/3cnw8/`, and `3-7RM` `https://doi.org/10.5281/zenodo.3253731` if any redistribution is ever planned.
7. **M2 Future Direction (`D-F09_REDESIGN`):**
   - Confirm whether to keep M2 as `checkin_descriptive_summary` only (recommended for v1.1.1) or plan a future questionnaire redesign collecting longitudinal ShaktiKram check-ins with consistent readiness/fatigue items & `occurred_at`.
8. **Release & Version Bump Go-Ahead:**
   - When ready to resume release, approve bumping `application/pubspec.yaml` to `1.1.1+102`, completing the small Claude A / Codex items below, and building the signed APK.

---

## 9. Remaining Work Consolidated by Agent Responsibility

### Consolidated Claude A Handoff (Frontend / Compliance UI — 1 bounded task)
1. **Add `Settings → About & Licenses` screen** (linked from [settings_screen.dart](file:///f:/Projects/ShaktiKram/application/lib/features/settings/presentation/settings_screen.dart)) displaying:
   - Required **Apache 2.0** attribution for `vulovix/body-muscles` (`assets/anatomy/NOTICE.md`) + bundled upstream `LICENSE` text.
   - **OpenProgression MIT** notice (`docs/skills/references/LICENSES/OpenProgression_MIT_LICENSE`).
   - Conditional `Exercise_Muscle_Volume` **MIT** notice **only** if external catalogue data is ever bundled.
   - App version label synced dynamically (or updated to `1.1.1`).
2. *(Optional, only if requested by owner):* Per-exercise M1 Reports export selector + explicit `type_confirmed_at` review UI (never auto-confirm).

### Consolidated Codex Assignment (Accuracy-Critical / Numerical — 1 tiny bounded task)
1. In [m4_engine.dart](file:///f:/Projects/ShaktiKram/application/lib/features/intelligence/engine/m4_body/m4_engine.dart), propagate `HEIGHT_STALE` (`heightAgeDays > 365.0`) into `rfm_recal_bf_fm_ffm`'s `reasonCodesOut` (matching `bmi_whtr_weight_trends`) so stale-height caveats surface directly on RFM results too, and add 1 targeted unit test.
2. *(Optional, only after owner approves `OD-10` + `df07`/`df06`):* Promote `restriction_config_v1.3.json.draft` into `application/assets/intelligence/restriction_config_v1.3.json` with updated SHA-256 test expectations.

---

## 10. Application Integration Changes Actually Implemented

- **Modified in `F:\Projects\ShaktiKram` during this execution:** **None** (all previously implemented Intelligence integration — pure Dart M1–M4 engines, `IntelligenceComposer`, `IntelligenceFeatureFlags`, FastAPI validator, IST `currentIntelligenceAsOfUtc()` fix, causal `personal_targets` selection, `seed_skills_exercises.sql` single-primary fix, `df07`/`df06` SQL drafts, `restriction_config_v1.3.json.draft`, and Codex circular-FK sync fix — preserved intact without redundant edits).
- **Added in `F:\Projects\ShaktiKram_ML` during this execution:**
  - [research_only_manifest.json](file:///f:/Projects/ShaktiKram_ML/artifacts/model1_phase_e/run_v1.0/openpowerlifting/research_only_manifest.json) + `.sha256`
  - [M3_Scientific_References_and_Attribution_v1.0.md](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/M3_Scientific_References_and_Attribution_v1.0.md)
  - [SKX_ML_FINAL_DEVELOPMENT_COMPLETION.md](file:///f:/Projects/ShaktiKram_ML/SKX_ML_FINAL_DEVELOPMENT_COMPLETION.md) *(this report)*

---

## 11. Final Release Readiness & Activation Eligibility

- **Is the ML development lifecycle complete as far as legitimately possible without owner decisions / external downloads / `OD-10`?** **Yes.** Every trainable model, deterministic engine, formula artifact, parity suite (`88/88`), leakage audit, licence review, and scientific reference evaluation has been completed and verified.
- **Eligible for local opt-in immediately after rebuilding signed `1.1.1+102`:**
  - **Stage 1:** `m2/checkin_descriptive_summary` (`m2DescriptiveWellness`)
  - **Stage 2:** `m4/bmi_whtr_weight_trends` (`m4BodyMetrics`)
- **Eligible conditionally once owner clears gates (still local opt-in, `active: false` in registry until separate promotion):**
  - **Stage 3 (`m1StrengthAnalytics`):** After `OD-10` + `df07_confirm_exercise_types.sql.draft` + `Back extension` decision.
  - **Stage 4 (`m4RfmEstimates`):** After explicit `M4-032/M4-033` disclosure acknowledgement (inputs already verified!).
  - **Stage 5 (`m3ExposureAnalytics`):** After `OD-10` + `df06_reconcile_skills_multi_primary.sql.draft` + `D-F06_AUDIT` semantic review + `M3-012` attribution UI.
- **Must remain OFF / excluded:**
  - `m1/f14_plateau_and_o3_hgbt` (permanent app exclusion; `research_only` in `ShaktiKram_ML`)
  - `m2/b1_b2_recovery_baselines` (stub-only; `D-E14_PMDATA` / `M2-PMD-003` / `D-F09_REDESIGN`)
  - `m3/r1_r6_muscle_rules` recommendation activation (**`0/19` recommendations enabled**; `M3-013` / `D-F06_AUDIT`)
- **Official ML Progress:** **`20/24 (83.3%)`** *(all 4 Phase F milestones honestly remain OPEN until the gates above clear).*
