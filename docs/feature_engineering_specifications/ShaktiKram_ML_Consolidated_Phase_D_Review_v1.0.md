# ShaktiKram ML — Consolidated Phase D Review and Technical Readiness Assessment v1.0

**Date:** 2026-12-16  
**Scope:** Consolidated cross-model technical review of Phase D across Models 1–4 (no Phase E implementation, model training, pipeline reruns, commits, or app changes).  
**Official Milestone Baseline:** **`54.2%` (`13/24` formally closed blocks)** — Phases A–C technically complete across Models 1–4 (`12/12`, pending formal owner sign-off) and **Model 2 Phase D formally complete (`20/20`)**. Models 1, 3, and 4 have completed **Phase D technical handoffs (D1–D5)** with **partial official Phase D status** pending real app export/schema verification, unresolved issues, formal approvals, and off-machine backup.

---

## 1. Consolidated Model Handoffs & Published Release Inventory

### 1.1 Model-Level Technical Status
| Model | Handoff / Docs | Published External Releases | App / Rules Scripts | Validation Evidence | Official Phase D Status |
|---|---|---|---|---|---|
| **1 — Progress Tracking** | [Model1_Phase_D_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_1_Progress_Tracking/Model1_Phase_D_Handoff_v1.0.md) | `3` (`3-7RM`, `Jukic_2023`, `OpenPowerlifting`) | `engineer_model1_app.py` (`v0.1.0`) | **`44/44` PASS** external + targeted app assertions PASS | **Partial** (real app export & schema pending; `M1-014` open) |
| **2 — Recovery & Performance** | `PMData`/`SoccerMon`/`REST`/`WEEE` Phase D specs | `4` (`PMData`, `SoccerMon`, `REST`, `WEEE`) | `—` | **`20/20` complete** (`PASS` w/ documented cohort limits) | **Complete (`20/20`)** |
| **3 — Muscle Development** | [Model3_Phase_D_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_3_Muscle_Development/Model3_Phase_D_Handoff_v1.0.md) | `1` (`Exercise_Muscle_Volume`) | `engineer_model3_app.py` (`v0.1.0`), `engineer_model3_rules.py` (`v0.1.0`) | **`16/16` PASS** catalogue + `15/15` rules scenarios PASS | **Partial** (real app export & Flutter/Supabase taxonomy pending) |
| **4 — Body Composition** | [Model4_Phase_D_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/Model_4_Body_Composition/Model4_Phase_D_Handoff_v1.0.md) | `1` (`NHANES`) | `engineer_model4_app.py` (`v0.1.0`) | **`14/14` PASS** NHANES + `V_APP_01–12` assertions PASS | **Partial** (real app export/schema & Colombian `G1–G5` pending) |

**No trained production ML model exists yet for any of the four models.**

### 1.2 All Nine Published External Feature Releases (`v1.0/`)

| # | Model | Release Root | Manifest / Report Identity & SHA-256 Prefix | Verified Scope & Key Counts |
|---|---|---|---|---|
| 1 | M1 | `datasets/progress_tracking/features/3-7RM_Strength_Test/v1.0/` | `5e16ae59-fe99-49b6-ad62-82f2ecd42aa4` · `78f5ac9b8664` | `420` rows / `28` IDs; `411` primary `T7`, `9` `reps=8` isolated, `383` Group C `F21` (`14/14 PASS`) |
| 2 | M1 | `datasets/progress_tracking/features/Jukic_2023/v1.0/` | `8d84bf06-0ac3-438a-9dd9-2d031840755a` · `f072094cc189` | `276` RTF candidate sets (`46` IDs; `138` D1 / `138` D2); `276` `formula_eval_blocked_sets` (`14/14 PASS`) |
| 3 | M1 | `datasets/progress_tracking/features/OpenPowerlifting/v1.0/` | `084bb049-73e3-49a2-9485-2d1ddfdf0e0b` · `5e38bf3cacef` | `1,201,640` Raw+SBD -> `1,124,185` anchors; `T2` S/B/D `417,786/415,485/415,671` (`16/16 PASS`) |
| 4 | M2 | `datasets/recovery_performance/features/PMData/v1.0/` | `8bcc956f-b652-4ad9-b705-b64185e5a905` · `01eb62b3eced` | `execution_report.json` (`0.1.0`, `PASS` w/ restrictions); `2,195` anchors, `2,168` baseline struct |
| 5 | M2 | `datasets/recovery_performance/features/SoccerMon/v1.0/` | `b639e958-9325-4bdc-9889-f2409755e868` · `1e955e6f8bd9` | `execution_report.json` (`0.1.0`, `PASS` w/ limitations); `36,500` anchors, `21,454` eligible |
| 6 | M2 | `datasets/recovery_performance/features/REST/v1.0/` | `9227c59a-d34b-4c08-b0ad-a1713151df43` · `7da4ecf4ad87` | `21` recordings, `1,018,080` observations (`PASS`) |
| 7 | M2 | `datasets/recovery_performance/features/WEEE/v1.0/` | `78e2b21b-a62f-489c-ab60-00348dcbb096` · `76a1591d823e` | `21` partitions (`PASS`: Fitbit/VO2/Questionnaires/Study allowlist) |
| 8 | M3 | `datasets/muscle_development/features/Exercise_Muscle_Volume/v1.0/` | `aa93938d-ad2c-413d-a66b-6bc5732f28a2` · `65a01b32ba72` | `1,324` exercises (`1,115` mapped, `209` unmapped), `37` profiles, `22` muscles, `3,247` links (`16/16 PASS`) |
| 9 | M4 | `datasets/body_composition/features/NHANES/v1.0/` | `c71bcdf3-dd03-487a-bf11-0ee90d1d1136` · `550b3ea268c9` | `16,839` linked -> `8,717` eligible `T1`, `8,707` available FFM (`10` missing BMC `NULL`), `58` flagged (`14/14 PASS`) |

---

## 2. Cross-Model Compatibility & Application Integration Dependencies

- **Common App Dependencies (Models 1, 3, 4):** None of `engineer_model1_app.py`, `engineer_model3_app.py`, `engineer_model3_rules.py`, or `engineer_model4_app.py` has been verified against an authoritative Flutter/Supabase schema or real user export. Production integration requires:
  1. Confirmed working-set vs warm-up vs unclassified flags (shared prerequisite for **Models 1 & 3**).
  2. Verified Supabase/Flutter exercise taxonomy mapping to canonical IDs and `app_region_id` (**Model 3** `provisional_unverified`; **Model 1** lift matching).
  3. Consistent `user_id`, `observed_at_utc`, and `available_at_utc` ingestion semantics across all models.
  4. **Model 1 ↔ Model 3 (`M12`):** Overload progression signals from Model 1 into Model 3 rules remain **deferred** until both app contracts run on verified exports.
  5. **Model 4 Phase E Inference Adapter:** `NHANES v1.0` trains with `sex_binary` (`0`/`1`) and `height_cm`, whereas `engineer_model4_app.py` outputs `sex_code` (`M`/`F`) and `height_effective_cm`; Phase E inference wrappers must translate deterministically (`M->0, F->1`; `height_effective_cm -> height_cm`).
- **Cross-Dataset Separation:** Zero cross-dataset pooling or cross-participant linkage exists or is permitted across external cohorts (`M1` 3-7RM/Jukic/OPL/Greig, `M2` PMData/SoccerMon/REST/WEEE, `M3` Northampton/Mendeley/Catalogue, `M4` NHANES/Colombian/UCS/Rancho).

---

## 3. Hard Blockers vs Conditional Scientific Restrictions & Issue Registers

| Issue Register | Total | Open | Verified / Closed | Accepted Unknown |
|---|---|---|---|---|
| [ShaktiKram_Model_1_Issue_Register_v1_2.csv](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_1_Progress_Tracking/ShaktiKram_Model_1_Issue_Register_v1_2.csv) | `21` | `5` | `8` verified | `8` |
| [model2_open_issues_unified_v1.0.csv](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_2_Recovery_Performance/model2_open_issues_unified_v1.0.csv) | `26` | `19` | `7` closed | `0` |
| [model3_open_issues_v1.1.csv](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_3_Muscle_Development/model3_open_issues_v1.1.csv) | `14` | `13` | `1` verified | `0` |
| [Model4_Master_Open_Issues_Register_v1.2.csv](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_4_Body_Composition/Model4_Master_Open_Issues_Register_v1.2.csv) | `35` | `30` | `4` verified | `1` |
| **Combined Across Models 1–4** | **`96`** | **`67`** | **`20`** | **`9`** |

- **Hard Blockers (Stop-Gates):**
  1. **Real app data & Flutter/Supabase schema missing:** Blocks official Phase D closure & production integration for **Models 1, 3, and 4**.
  2. **Missing Phase E scientific plans (`Models 1, 3, 4`):** Only Model 2 has Claude's Phase E plan on disk (`docs/model_development_specifications/`).
  3. **Scientific dataset gates:** `M1-014` (`Jukic` `Day.1RM`/failure semantics blocking `O2` formula eval); `M3-013` (`Pelland` absent, blocking `M16` & `M03`) + provisional `Model 3` region taxonomy; `Colombian R4-B` release gates `G1–G5` (`M4-007`–`013`, `M4-033`, `M4-035`, licence).
  4. **Formal owner sign-offs & off-machine backup:** Pending across Phases C and D.
- **Conditional Scientific Restrictions (Non-Blocking for Authorized Phase E Research if Enforced):**
  - **Model 1:** `OPL` name-hash pseudonymity (`M1-019`), competition-to-gym bias, `< split_start` recomputation of pre-2024 `F15`, no supervised gym-strength forecasting (`T3`), `3-7RM` small-sample `n=28` & `F21` research-only, `Greig` `CC BY-NC-SA 4.0` benchmark-only.
  - **Model 2:** Elite/small cohort generalizability (`SoccerMon`/`REST`/`WEEE`) and documented self-reported missingness abstentions.
  - **Model 3:** `1.0`/`0.5` source weights strictly metadata (`M03` off), `M3-012` MIT notice, Group C cohorts (`Northampton`/`Mendeley`) non-predictive, zero medical/hypertrophy/growth claims.
  - **Model 4:** `NHANES` `APEX 4.0 BCA +5%` offset (`M4-031`, no extra correction), `WTMEC2YR / 3` nonconsecutive eval-only limits (`M4-005`), `DXA_FFM = LE+BMC` (`10` BMC-missing `NULL`), `M4-032` South Asian caveat (`accepted_unknown`), zero cross-sectional->longitudinal body-change claims.

---

## 4. Consolidated Provisional Engineering Parameters Requiring Approval

- **Model 1:** Default `F01` e1RM formula (**undecided**); `10`-rep e1RM cap (`F01`); `F11` trend min `4` sessions / `21` days; `OPL T2` `90–548` day horizon; `F14` plateau thresholds (`disabled by default`).
- **Model 3:** `>= 95%` set classification coverage & `>= 90%` working-set mapping coverage (`R2`); `2w`/`4w`/`8w` history gates; rating staleness (`0–14d` current, `15–28d` aging, `>28d` stale); `R1 > R2 > R3 > R4 > R5 > R6` precedence; provisional `app_region_id` mapping.
- **Model 4:** `18–59` BF% model age scope (`descriptive logging preserved outside 18–59`); `>= 4` comparable logs / `>= 21` days for `F08_APP` trends; `365`-day causal height carry-forward limit; retention of `58` `BMIWT/HT` comment-flagged `NHANES` rows; provisional `WTMEC2YR / 3` evaluation weight.

---

## 5. Phase E Plan Availability & Model-Wise Entry-Readiness Matrix

Inspection of `docs/model_development_specifications/` confirms only **Model 2** currently has Claude's Phase E scientific plan:
- [ShaktiKram_Model_2_Phase_E_Scientific_Plan_v1.0.docx](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/ShaktiKram_Model_2_Phase_E_Scientific_Plan_v1.0.docx) (**Present**)
- Models 1, 3, and 4 Phase E scientific plan documents (**Absent**)

| Model | Phase E Plan Present? | Candidate Phase E Data Ready? | Operational Entry Condition |
|---|---|---|---|
| **Model 2 — Recovery** | **Yes** | **Yes** (`PMData`, `SoccerMon`, `REST`, `WEEE` `v1.0`) | **Ready for immediate Phase E entry** once separately authorized. |
| **Model 1 — Progress** | **No** | **Yes for `O3`** (`OPL v1.0` eval pairs); **`O2` blocked (`M1-014`)** | Awaits Claude's Model 1 Phase E plan, `M1-014`/default `F01` disposition, and real app export for `O1`. |
| **Model 3 — Muscle** | **No** | **N/A (Deterministic rules/catalogue; no ML target)** | Awaits verified Flutter/Supabase taxonomy & workout export for end-to-end rules verification (and `Pelland`/`M3-013` if `M03`/`M16` ever revisit). |
| **Model 4 — Body Comp** | **No** | **Yes for `R4-A`** (`NHANES v1.0`, `8,717` rows); **`R4-B` blocked** | Awaits Claude's Model 4 Phase E plan (cycle-held-out, `{F01–F05}` vs `{F01–F07}` ablation, weighted/unweighted eval, flag sensitivity) and real app export. |

---

## 6. Reproducibility, Git Status & Off-Machine Backup Assessment

- **Reproducibility:** All Phase D feature scripts implement deterministic ordering, explicit UTF-8-BOM schema validation, SHA-256 input/output pinning, `release_manifest.json` + `.sha256` sidecars, `.lock` + `.staging` atomic publication, and overwrite protection.
- **Git Worktree (`git status --porcelain`, read-only):** **`40` active entries (`11` modified tracked files, `29` untracked items)** across `scripts/` (`20`), `docs/` (`9`), `datasets/` (`6`), `archive/` (`1`), `notebooks/` (`1`), `requirements.txt` (`1`), and root utilities (`2`), alongside Git-ignored processed/feature data releases and external plan copies.
- **Backup Requirement (Critical Pre-Phase E Action):** Perform a complete off-machine backup of the entire workspace (including uncommitted modifications, untracked docs/scripts, `ShaktiKram_ML_Master_Tracker.xlsx`, ignored raw/processed/feature directories, and externalDownloads docs) before any Phase E execution or Git cleanup.
