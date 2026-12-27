# ShaktiKram — Final ML Phase F & Release Handoff

**Date:** 2026-12-27 *(Outcome B M3 Phase F closure approved; final combined signed `1.1.2+103` APK built & verified)*  
**Repositories:** `F:\Projects\ShaktiKram` & `F:\Projects\ShaktiKram_ML`  
**Final Release APK:** **`1.1.2+103` — BUILT & VERIFIED (NOT installed, committed, or pushed)** (`F:\Projects\ShaktiKram_Temp\Releases\v1.1.2-final\SKX-v1.1.2-release.apk`, `78,430,996` B [`74.8 MB`], SHA-256 `52c7503f7a4cf903c5ebb743e51cccf2a468851b5a1f76ce487398a8f264aa4e`, cert SHA-256 `c8b4827e16cee387e5776932447345677f07de6fcedbad287ccdd92b6ff4a17e`, `com.shaktikram.shaktikram`, SQLite `databaseVersion = 6`, Skills V7 reservation preserved)  
**Superseded Earlier APKs (DO NOT Install):** `F:\Projects\ShaktiKram_Temp\Releases\v1.1.1\SKX-v1.1.1-release.apk` (`67,652,656` B, `13:08`) and `F:\Projects\ShaktiKram_Temp\Releases\v1.1.2\SKX-v1.1.2-release.apk` (`67,652,656` B, `15:44`) **both predate the integrated Skills redesign (16 PNGs) and are superseded by `Releases\v1.1.2-final\SKX-v1.1.2-release.apk`.**  
**Official ML Progress:** **`24/24 (100% — restricted-scope development completion)`** *(Phases A–E closed across M1–M4; **M1, M2 & M4 Phase F closed in supported scope**; **M3 Phase F closed 2026-12-27 under owner-approved Outcome B restricted-scope exception** per [SKX_PHASE_F_FINAL_CLOSURE_READINESS.md §14.8](file:///f:/Projects/ShaktiKram_ML/SKX_PHASE_F_FINAL_CLOSURE_READINESS.md) — **`D-F06` remains recorded as UNVALIDATED, Stage 5 inactive, `M03` inactive candidate, `M16`/Stage 6 excluded, and `M3-012` accepted as `N/A` for app distribution** without altering frozen `v1.3`)*  
**Persistent PostgreSQL Writes Executed:** **YES (prior step: `df07` + `df06` committed after `OD-10`; `api_pull_changes` verified `next_rev=6039`; zero DB mutations in this step)**  
**Git Commits / Pushes:** **None**

---

## 1. Recorded F1–F8 Owner Approvals

All 8 owner decisions are frozen in promoted [method_registry_v1.3.json](file:///f:/Projects/ShaktiKram/application/assets/intelligence/method_registry_v1.3.json) and [restriction_config_v1.3.json](file:///f:/Projects/ShaktiKram/application/assets/intelligence/restriction_config_v1.3.json) (consumed identically by Flutter and FastAPI):

| ID | Owner Approval | Enforcement Recorded |
|---|---|---|
| **F1** | Finalize M1 on deterministic `O1`/`O2` (`f01`–`f11`); exclude `OpenPowerlifting` `O3` HGBT, `F14` plateau, `T3` gym, `Jukic` `O2` | `f14_plateau_and_o3_hgbt` marked `excluded_research_only_f1`; `DM1-12`, `M1-014/M1-002` marked `EXCLUDED_PER_F1`; research binaries archived in `research_only_manifest.json` |
| **F2** | Finalize M2 on descriptive wellness; exclude `PMData` artifacts, `SoccerMon` crosswalks, and active `B1`/`B2` baselines | `b1_b2_recovery_baselines` marked `excluded_future_self_collected_only_f2`; `D-E14_PMDATA` `EXCLUDED_BLOCKED_COMMERCIAL_F2`; `D-E14_SOCCERMON`/`M2-PMD-003`/`D-F09_REDESIGN` `EXCLUDED_PER_F2` |
| **F3** | Retain `M03 = M01 + 0.5 × M02` as inactive conditional descriptive candidate | `m03_fractional_exposure_candidate_v1.0.json` referenced in `v1.3` metadata only; **NOT** activated; gated by `D-F06_AUDIT` |
| **F4** | Exclude `M16` optimal-volume bands, MEV/MAV/MRV prescriptions, Pelland auto-volume rules, and hypertrophy scores | `M3-013` marked `EXCLUDED_PER_F4`; `0 / 19` recommendation-eligible outputs |
| **F5** | Accept `M4-032/M4-033` disclosures & approve optional local Stage 4 RFM activation | `M4-032/M4-033` `personal_active: true` (`OWNER_DISCLOSURE_ACCEPTED`); `D-F08_REAL_INPUTS` `personal_active: true` (`VERIFIED_LIVE_INPUTS`); all 6 `DIS_M4_*` disclosures mandatory; zero South Asian correction |
| **F6** | Resolve unsupported research branches as documented exclusions (not "unfinished" features) | Recorded via `scope_disposition` on registry outputs & gate statuses; no artificial `24/24` closure |
| **F7** | Keep 10 unused ambiguous P2 catalogue exercises unconfirmed (`8` `resistance_bands`, `Farmer's carry`, `Walking lunges`) | Excluded from `df07_confirm_exercise_types.sql.draft`; no new logging schema added |
| **F8** | Authorize `1.1.1+102` once remaining deployment requirements genuinely pass | Held strictly behind `OD-10` + DB execution so only one final APK is built |

---

## 2. Final Supported Model / Output Scope

- **Active / opt-in ready (default OFF in `IntelligenceFeatureFlags.allInactive`):**
  - **M2 (`Stage 1`):** `m2/checkin_descriptive_summary` (native `1–5` polarity, `DIS_M2_DESCRIPTIVE_ONLY`, causal `PriorDaysOnlyPolicy`).
  - **M4 (`Stage 2`):** `m4/bmi_whtr_weight_trends` (`BMI`, `WHtR`, descriptive weight trends, `DIS_M4_SCALE_VS_DXA`, `HEIGHT_STALE`).
  - **M4 (`Stage 4`):** `m4/rfm_recal_bf_fm_ffm` (calibrated `RFM_recal` JSON artifact SHA-256 `f8520f92...`, derived `FM`/`FFM`, `HEIGHT_STALE` warning propagation, all 6 `DIS_M4_*` disclosures, strictly separate from historical Navy/circumference records).
- **Conditional / Open (Stage 5 kept OFF; fail-closed in frozen `v1.3`):**
  - **M3 (`Stage 5`):** `m01_direct_m02_indirect_exposure`, `m05_m06_frequency_diversity`, `m07_m08_delta_consistency`, `m13_m14_context_sufficiency` — `df06` executed live (`225` exercises, `986` links, `0` dups); pending human `D-F06_AUDIT` semantic review (or formal owner restricted-scope exclusion proposal under Outcome B). `M3-012` provenance traced as **`NOT APPLICABLE` for app distribution** (kept `OPEN` in frozen `v1.3` pending versioned `v1.4` update).
- **Previously conditional M1 (`Stage 3`) now `ELIGIBLE` (opt-in):**
  - **M1 (`Stage 3`):** `f01`–`f11` (`8` explicit deterministic outputs + grouped compatibility alias) — `df07` executed live (`214/225` confirmed; `11` unconfirmed abstain per-exercise via `UNKNOWN_EXERCISE_TYPE`). Includes **bodyweight abstention fix** (`ZERO_WEIGHT_BODYWEIGHT` in `m1_engine.dart` / `intelligence_composer.dart`), **exposure-frequency fix** (`priorExposureSessions` in `m1_session_analytics.dart` so confirmed bodyweight/assisted/duration sessions still count in 7d/28d frequency), and **Strength four-item card prioritization** (`selectStrengthCardObservations` in `intelligence_widgets.dart`, wired in `progress_strength.dart`).

---

## 3. Documented Research Exclusions (Archived, NOT Bundled in APK)

- **M1:** `OpenPowerlifting` `O3` `hgbt` `.joblib` (3 files, domain/runtime mismatch; archived with provenance in `research_only_manifest.json`), `F14` plateau prediction, `T3` gym forecast, `Jukic` authoritative `O2` formula selection, `Greig` reference-only.
- **M2:** `PMData`-trained artifacts (`CC BY-NC 4.0`, `BLOCKED_COMMERCIAL`), `SoccerMon` external crosswalks, readiness % scores, active `B1`/`B2` baselines (future self-collected per-field median spec retained for reference only).
- **M3:** `M16` optimal-volume bands, MEV/MAV/MRV prescriptions, Pelland-derived auto-volume rules (`95%` PIs cross zero across all modeled volume doses `1–45` hypertrophy / `1–32` strength), hypertrophy/growth prediction scores, recommendation rules (`Stage 6`, `0/19`).
- **M4:** Rejected ML BF% candidates (`A1 < 0.50 pp`), South Asian population correction factors, `Deurenberg` (`[UNV]`), `Colombian BIA` (`G1–G5`), `UCS`, `Rancho Bernardo`, longitudinal body-comp forecasting.

---

## 4. All Nine `D-F06` Semantic Item Dispositions (Verified on 225 Exercises / 986 Links)

Database state (post-`OD-10` & `df06` commit): **`225` exercises**, **`986` live links** (`361` primary / `625` secondary / `0` indirect / `0` duplicates; `+133` primary links across `66` seeded Skills exercises). Full audit & concise unresolved decision sheet maintained in [M3_Scientific_References_and_Attribution_v1.0.md](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/M3_Scientific_References_and_Attribution_v1.0.md#L64-L89).

| # | Item | Verified Evidence & Disposition |
|---:|---|---|
| 1 | `primary→direct (M01)` / `secondary→indirect (M02)` | **Gate preserved (`D-F06_AUDIT CONDITIONAL`).** Described as logged catalogue-based exposure, not biological stimulus. Pelland has no exercise-by-muscle ledger; qualified anatomical review still required. |
| 2 | Multi-primary (`2` custom + `66` seeded Skills w/ `+133` links) | **Live & technically verified, zero set/volume inflation** (`m3_types.dart` / `progress_math.dart` dedupe per `(ex, region)` with `direct > indirect`). Anatomical agreement remains separate. |
| 3 | `10` flagged straight-arm / isometric triceps-lockout entries *(+ `26` total Skills `duration` holds)* | **Outside Pelland PICOS** (dynamic concentric+eccentric only): `Advanced tuck planche`, `Back-to-wall handstand hold`, `Chest-to-wall handstand hold`, `Elevated pike hold`, `Freestanding handstand hold`, `Full planche`, `Half-lay planche`, `Kick-up handstand` *(dynamic entry)*, `Straddle planche`, `Tuck planche`. Kept distinct from dynamic hypertrophy volume and excluded from `M03`. |
| 4 | `5` native exercises reused by Skills | **Preserved untouched per D4** (`Bodyweight squat`, `Dead hang`, `Hanging knee raise`, `Hanging leg raise`, `Lying leg raise`; `4` demoted + `1` omitted primary, `17` omitted secondary diffs documented in `SKX_MUSCLE_MAPPING_REVIEW.csv`). |
| 5 | `Band-assisted bar muscle-up` (`lower_chest`) | **Exact CSV correction:** `lower_chest` is **present in `secondary`** (omitted from **`primary`**), unlike the other 5 muscle-ups where `lower_chest` is in `primary`. Left unchanged; requires reviewer confirmation. |
| 6 | Missing vocabulary keys (`hip_flexors`, `serratus_anterior` / `scapular depressors`, `ankle_dorsiflexors`) | **Documented `substituted_informational` limitation** across `application/assets/skills/skills/*.json`. Substitutes are explicitly marked *not exact equivalents*. |
| 7 | `abductors` grouping (`16` links) | **Retained per D3:** DB vocab group `legs`, graphical body-map group `glutes` (`gluteus-medius` in `muscle_mapping.dart`). |
| 8 | `adductors` (`28` links, `11` working sets) | **Completed & enforced (`OD-06`):** exposure-only, no SVG shape, `DIS_M3_ADDUCTORS_NO_SHAPE`. |
| 9 | `7` custom provenance + `6` near-match pairs | **IDs & Skills links preserved untouched.** Zero merges or deletions (`Forearm dumbell curl` typo noted; `Pike push-up`/`s`, `Pull-up`/`s`, `Push-up`/`s`). |

### Unresolved Semantic Decision Sheet (Smallest List Blocking M3 Closure)
1. **Human anatomical sign-off** on `primary→direct (M01)` / `secondary→indirect (M02)` across the 225-exercise catalogue (**OR** owner sign-off on Outcome B restricted-scope exclusion keeping Stage 5 inactive).
2. **Isometric holds:** Confirm labeling the 10 flagged triceps-lockout entries *(and remaining 26 Skills `duration` rows)* as isometric exposure rather than dynamic hypertrophy sets.
3. **`Band-assisted bar muscle-up` `lower_chest`:** Confirm keeping `lower_chest` as `secondary` vs promoting to `primary` to match the other 5 muscle-ups.
4. **D4 legacy rows (`5`) & missing vocabulary keys (`3`):** Confirm retaining existing D4 mappings and documented nearest-substitute limitations for v1.x.
5. **`M3-012` registry update (future `v1.4` only):** Authorize closing `M3-012` as `NOT_APPLICABLE_NOT_DISTRIBUTED` based on §9 provenance evidence.

---

## 5. `M03` Final State

- **Candidate spec:** [m03_fractional_exposure_candidate_v1.0.json](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/m03_fractional_exposure_candidate_v1.0.json) (`.sha256`: `a105e0a1e8b7fc977ec359546f89cee18062f4dd07f644968b5137bb0020f09f`), **`8/8` exact IEEE-754 parity cases** (`M03 = M01 + 0.5 × M02`).
- **Runtime state:** **Inactive / disabled** in both `method_registry_v1.3.json` and `m3_types.dart` (approval to retain ≠ bypass `D-F06_AUDIT`). Separate `M01`/`M02` counts remain primary.
- **Pelland handling:** Zero downloaded R scripts or `.RData` files executed; zero copyrighted Pelland tables/PDFs bundled in app (reuse rights unverified); zero fabricated reproduction inputs.

---

## 6. Exercise Confirmation Results & Held Records (`D-F07`)

- **Prepared (`214 / 225`, `35 / 36` historical = `317 / 329` working sets `96.4%`):** Includes owner-confirmed `Hanging knee raise` (`21` sets, `weight_pos=0`) and `Chest dips` (`14` sets, `weight_pos=0`) as `bodyweight`, `Pull-ups` (`9` sets, `weight_pos=0`) as `bodyweight`, `32` clean `weighted` historical exercises, and `179` catalogue-only rows (incl. `Band-assisted pull-up`/`Band-assisted bar muscle-up` as `assisted`, `Wrist preparation` as `bodyweight`).
- **Intentionally held unconfirmed (`11 / 225`, `1` historical = `12 / 329` working sets `3.6%`):**
  - **`Back extension`** (`P1_HISTORICAL`, `12` sets): **`HOLD_PAYLOAD_CONFLICT`** (`9/12` sets have `weight_kg > 0`, `3` have `0`). All 12 historical sets preserved untouched; zero silent rewrite.
  - **`10` unused `P2_CATALOGUE_ONLY` rows (per F7):** `8` `weighted` `resistance_bands` exercises, `Farmer's carry`, `Walking lunges`.
- **Contract verification (`m1_engine.dart:138-146`):** Confirmed that the M1 engine **supports per-exercise abstention** (`UNKNOWN_EXERCISE_TYPE` when `effectiveType == ExerciseKind.unknown`). The global family gate `D-F07_TYPE_CONFIRM` stays **`personal_active: false`** until `OD-10` clears and `df07_confirm_exercise_types.sql.draft` executes against persistent PostgreSQL.

---

## 7. Backup & Database Execution Evidence

- **OD-10 off-machine backup:** **VERIFIED (`VERIFIED_OFF_MACHINE`).** Owner confirmed independent off-machine backup copy of `pfs_pre_df06_df07_20261227T062144Z.dump` (`1,030,890` B, SHA-256 `896948E0984044756AF32B958FB8CF814FA1EC0AD8F92993818BF82CCA1C4F1B`). Local copies also verified on `D:\ShaktiKram_Backups\` and `E:\ShaktiKram_Backups\`.
- **Pre-execution drift check (PASS):** `DB=postgres|MIG=20261224000200|EX=225|CONF=0|EM=853|SESS=21|SETS=342|GREV=5692` (zero drift).
- **Executed on persistent PostgreSQL (`ON_ERROR_STOP=1`, triggers & RLS active):**
  1. `df07_confirm_exercise_types.sql.draft` → **`214` exercises updated/confirmed** (`11` intentionally left unconfirmed; `audit_log` recorded `214` `exercises` rows).
  2. `df06_reconcile_skills_multi_primary.sql.draft` → **`133` primary muscle links added** (`0` deleted, `0` native exercises altered).
- **Post-commit integrity verification (PASS):**
  - `EX=225`, `CONF=214`, `UNCONF=11`, `EM=986` (`PRIM=361`, `SEC=625`, `IND=0`, `DUPS=0`).
  - User records untouched: `SESS=21`, `SE=138`, `SETS=342`, `SETS_W=329`, `PRS=90`, `SCHED=55`, `PROF=3`, `BM=6`, `CHKIN=4`.
  - Spot checks: `Back extension` = **`weighted | confirmed=false | 12 sets`** (preserved untouched!); `Chest dips` = `bodyweight | true | 14`; `Hanging knee raise` = `bodyweight | true | 21`; `Pull-ups` = `bodyweight | true | 9`.
  - Unconfirmed list (exact 11): `Back extension`, `Band pull-apart`, `Banded lateral walk`, `Farmer's carry`, `Resistance band chest press`, `Resistance band curl`, `Resistance band face pull`, `Resistance band lateral raise`, `Resistance band row`, `Resistance band triceps pushdown`, `Walking lunges`.
- **Synchronization pull visibility (`api_pull_changes`, owner JWT, since `rev 5692`):** **`NEXT_REV=6039 | HAS_MORE=false | EX=214 | EM=133`** (`347` total rows pulled cleanly).

---

## 8. Registry Version & Activation Matrix (`skx_method_registry_v1.3`)

- **Promoted runtime files (consumed by BOTH Flutter & FastAPI, finalized post-DB):**
  - [method_registry_v1.3.json](file:///f:/Projects/ShaktiKram/application/assets/intelligence/method_registry_v1.3.json) — SHA-256 `34b1cbe163ebd3e316e2929e5bd76abc2fe38d27ccda04ec33144117cf24e04c`
  - [restriction_config_v1.3.json](file:///f:/Projects/ShaktiKram/application/assets/intelligence/restriction_config_v1.3.json) — SHA-256 `fa609819cdde5e5e756d378d7f05b6be4e5fe893cc145468ecf0cfe734ee2e9a`
  - Archived `v1.0`, `v1.1`, `v1.2`, `disclosures_v1.0.json`, and `rfm_recal_inference_params_v1.0.json` preserved byte-for-byte with matching `.sha256` sidecars.
- **All 19 outputs keep `active: false` and `recommendation_eligible: false`.**

| Model / Output Group | Count | Gate Eval (`v1.3`) | Stage / Disposition |
|---|---:|---|---|
| `m2/checkin_descriptive_summary` | `1` | **`ELIGIBLE` (opt-in)** | Stage 1 — approved (`F2`) |
| `m4/bmi_whtr_weight_trends` | `1` | **`ELIGIBLE` (opt-in)** | Stage 2 — approved (`F5`) |
| `m4/rfm_recal_bf_fm_ffm` | `1` | **`ELIGIBLE` (opt-in)** | Stage 4 — `M4-032/M4-033` accepted (`F5`) + `D-F08` verified live |
| `m1/f01..f11` (incl. grouped alias) | `9` | **`ELIGIBLE` (opt-in)** | Stage 3 — `df07` executed (`214/225` confirmed; `11` abstain per-exercise via `UNKNOWN_EXERCISE_TYPE`) |
| `m1/f14_plateau_and_o3_hgbt` | `1` | `BLOCKED` | Permanently excluded (`F1`) |
| `m2/b1_b2_recovery_baselines` | `1` | `BLOCKED` | Permanently excluded; future self-collected only (`F2`) |
| `m3/m01..m14` | `4` | `BLOCKED` | Stage 5 — `df06` executed (`986` links); pending human `D-F06_AUDIT` semantic review + `M3-012` |
| `m3/r1_r6_muscle_rules` | `1` | `BLOCKED` | Stage 6 — recommendations excluded (`F4`) |

---

## 9. Licence Verification & `M3-012` Attribution Ruling

- **`body-muscles_LICENSE`** (`10,765 B`, Apache 2.0) — bundled & rendered verbatim.
- **`body-muscles_NOTICE`** (`142 B`, `Copyright 2024 Ivan Vulović`, Apache 2.0 §4(d)) — bundled & rendered via `noticeAsset`.
- **§4(b) modification statement** — rendered in `AboutLicensesPage`.
- **`OpenProgression_MIT_LICENSE`** (`1,093 B`, MIT) — bundled & rendered verbatim.
- **`Exercise_Muscle_Volume` MIT (`M3-012`) — Provenance Verified:**
  - **App distribution ruling:** **`NOT APPLICABLE` (not incorporated or distributed).** Exhaustive scan of `F:\Projects\ShaktiKram` confirms **zero** EMV files, derived CSV/JSON tables, volume profiles, or `© Gym visual` media exist in `application/assets/`, `backend/supabase/`, or `backend/fastapi/`. Only 2 references exist in the entire app repo (`restriction_config_v1.3.json` and `about_licenses_page.dart`, both recording non-use / `shipped: false`). Built-in `144` native rows use ShaktiKram's own 29-muscle taxonomy (`18/139` common English name overlap); all `79` Skills KB entries declare `muscle_basis: "independent_proposal"` (`7/74` common name overlap).
  - **ML research archive (`ShaktiKram_ML`):** Used strictly as a Phase C/D/IT-02 reference catalogue. MIT notice preserved at `datasets/muscle_development/processed/Exercise_Muscle_Volume/LICENSE` (`306eeb6a...`); upstream commit SHA remains `null` (unpinned).
  - **Frozen `v1.3` policy:** Kept `OPEN` / `personal_active: false` without silently altering frozen `v1.3` checksums; **accepted by owner (`2026-12-27`) as `NOT APPLICABLE` for app distribution** (no unnecessary `v1.4` bump required).
- **Unverified third-party media:** Zero third-party exercise GIFs/images (`© Gym visual` or otherwise) bundled. The **16 Skills PNG assets** (`8` icons + `8` illustrations) are ShaktiKram's integrated Skills redesign assets.
- **Version consistency:** `pubspec.yaml` (`1.1.2+103`) and `AppConfig.appVersion` (`'1.1.2'`) match.

---

## 10. Integrated Working Tree Status (Skills Redesign + M1/Strength Updates + M3 Closure Review)

- **Promoted Intelligence `v1.3` (preserved untouched, lockstep across Flutter & FastAPI):** `method_registry_v1.3.json` (`34b1cbe1...`), `restriction_config_v1.3.json` (`fa609819...`), `disclosures_v1.0.json` (`6a967fa2...`), `rfm_recal_inference_params_v1.0.json` (`f8520f92...`), archived `v1.0`/`v1.2`, `intelligence_repository.dart`, `intelligence.py`, `intelligence_flags_card.dart`, `artifact_checksum_test.dart`.
- **Integrated Skills frontend redesign (preserved untouched):** `application/assets/skills/icons/` (`8` PNGs), `application/assets/skills/illustrations/` (`8` PNGs — **`16` image assets total**), `skill_assets.dart`, `skill_assets_test.dart`, and updated `skills_screen.dart`, `skill_detail_screen.dart`, `skills_library_screen.dart`, `skill_mapping_sheet.dart`, `skills_recommendation_flow.dart`, `skills_format.dart`, `skills_widgets.dart`.
- **Integrated M1 bodyweight, exposure-frequency & Strength card updates (preserved untouched):** `m1_engine.dart`, `m1_session_analytics.dart` (`priorExposureSessions`), `intelligence_composer.dart` (`ZERO_WEIGHT_BODYWEIGHT`), `intelligence_widgets.dart` (`selectStrengthCardObservations`), `progress_strength.dart`, `intelligence_providers.dart`, `m1_strength_test.dart`, and `test/intelligence/presentation/`.
- **Documentation updated in this final M3 Phase F closure review (zero app code or DB edits):**
  - [M3_Scientific_References_and_Attribution_v1.0.md](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/M3_Scientific_References_and_Attribution_v1.0.md) (exact `D-F06` 9-item table, `band_assisted_bar_muscle_up` `secondary` correction, 10 flagged + 26 duration holds, unresolved decision sheet, and `M3-012` provenance ruling).
  - [SKX_FINAL_ML_AND_RELEASE_HANDOFF.md](file:///f:/Projects/ShaktiKram_ML/SKX_FINAL_ML_AND_RELEASE_HANDOFF.md) *(this report)*.

---

## 11. Combined Source Verification Results

- **Newly executed in this turn (combined `1.1.2+103` working tree):**
  - `flutter analyze --no-pub lib/features/intelligence lib/features/progress/presentation/progress_strength.dart lib/features/settings/presentation/about_licenses_page.dart lib/features/settings/presentation/intelligence_flags_card.dart lib/core/config/app_config.dart` → **`No issues found! (4.2s)`**.
  - `flutter test --no-pub test/intelligence/artifact_checksum_test.dart` → **`8/8 passed`** (verifies `v1.0`/`v1.2`/`v1.3` sidecars, RFM SHA-256, 44 IT-02 manifest files, M1–M4/real_data manifests, 0 cross-ref errors, exact 12 opt-in outputs, fail-closed M3 gates).
  - **FastAPI `v1.3` policy loader check (`load_authoritative_policy()`):** **`19` outputs, `13` gates, `12` disclosures, `ELIGIBLE_OPT_IN_COUNT: 12`, `M3_ELIGIBLE_ANY: False`**, all `active: false` & `recommendation_eligible: false`; `D-F06_AUDIT` (`CONDITIONAL`, `personal_active=False`), `M3-012` (`OPEN`, `personal_active=False`), `M3-013` (`EXCLUDED_PER_F4`, `personal_active=False`).
  - **All asset sidecars + `M03` candidate parity:** `8/8` intelligence sidecars `OK`, `m03_fractional_exposure_candidate_v1.0.json` sidecar `OK` (`a105e0a1...`), `8/8` IEEE-754 parity cases `OK`.
  - **Skills asset & release readiness checks:** `ICONS=8`, `ILLS=8`, **`TOTAL=16` PNG assets present**; `android/key.properties` present (`KEY_PROPS=True`); `databaseVersion = 6`; `pubspec.yaml = 1.1.2+103`; `AppConfig.appVersion = '1.1.2'`.
  - **EMV provenance scan across `F:\Projects\ShaktiKram`:** `EMV_HITS_IN_APP_REPO = 2` (non-use declarations only).
- **Reused prior verified results (unchanged components):** Skills redesign & M1 bodyweight/Strength card focused test passes (reported integrated prior to this step), `19/19` focused Flutter Intelligence tests, `5/5` FastAPI pytest report export tests, `133/133` Intelligence/Progress/Reports tests, `88/88` IT-02 parity vectors, `54/54` sync tests, `334` Skills vectors, live PG `df07`/`df06` post-commit integrity + `api_pull_changes` `next_rev=6039`.

---

## 12. Final Signed Release APK Details (`1.1.2+103`)

- **APK Build Status:** **BUILT & VERIFIED (NOT installed on phone, NOT committed/pushed)**
- **Artifact path:** `F:\Projects\ShaktiKram_Temp\Releases\v1.1.2-final\SKX-v1.1.2-release.apk`
- **Checksum file:** `F:\Projects\ShaktiKram_Temp\Releases\v1.1.2-final\SKX-v1.1.2-release.apk.sha256`
- **File size:** **`78,430,996` bytes** (`74.8 MB`)
- **APK SHA-256:** **`52c7503f7a4cf903c5ebb743e51cccf2a468851b5a1f76ce487398a8f264aa4e`**
- **Package / Version (`aapt2`):** `com.shaktikram.shaktikram` | `versionCode='103'` | `versionName='1.1.2'` | `targetSdkVersion='35'` | `compileSdkVersion='36'` | `application-label='ShaktiKram'`
- **Signing Certificate (`apksigner verify --print-certs`):**
  - DN: `CN=Shreyash Tambe, OU=Development, O=ShaktiKram, L=Pune, ST=Maharashtra, C=IN`
  - **SHA-256:** **`c8b4827e16cee387e5776932447345677f07de6fcedbad287ccdd92b6ff4a17e`** (**EXACT MATCH**)
- **Bundle contents verified (`576` total ZIP entries):**
  - **Skills redesign images:** **`16/16`** (`8` icons + `8` anatomical illustrations).
  - **Intelligence assets:** **`16/16`** (`disclosures_v1.0.json`, `method_registry_v1.0/v1.2/v1.3.json`, `restriction_config_v1.0/v1.2/v1.3.json`, `rfm_recal_inference_params_v1.0.json` + all 8 `.sha256` sidecars).
  - **Licence & notice assets:** **`3/3`** (`body-muscles_LICENSE`, `body-muscles_NOTICE`, `OpenProgression_MIT_LICENSE`).
  - **Excluded / forbidden entries:** **`0`** (zero `.joblib`, `.RData`, `.rds`, `pelland`, `Exercise_Muscle_Volume`, `Gym visual`, `dart_defines`, `key.properties`, `.jks`, `.keystore`, `.dump`, `datasets/`).
- **Superseded earlier APKs on disk (do NOT install):** `Releases\v1.1.1\SKX-v1.1.1-release.apk` (`67,652,656` B, `13:08`) and `Releases\v1.1.2\SKX-v1.1.2-release.apk` (`67,652,656` B, `15:44`).

---

## 13. Installation & Controlled Activation Instructions (After Final `1.1.2+103` Build)

1. Safe in-place update (never uninstall!; build the combined signed `1.1.2+103` APK first — do **not** install superseded `v1.1.1` or pre-redesign `v1.1.2` APKs):
   ```powershell
   adb install -r F:\Projects\ShaktiKram_Temp\Releases\v1.1.2-final\SKX-v1.1.2-release.apk
   ```
2. Verify baseline: `0` pending sync ops, all data preserved, Skills redesign (16 PNGs) present, `Settings → About & licenses` shows `v1.1.2` + Apache 2.0 `LICENSE`/`NOTICE` + `OpenProgression` MIT.
3. **Settings → Data & sync → Intelligence flags** (owner-controlled, local-only, instant rollback by toggling OFF):
   - **Stage 0 (optional):** `Shadow mode` (zero visible UI change).
   - **Stage 1 (approved):** `M2 descriptive wellness` → verify **Lifestyle → Recovery**.
   - **Stage 2 (approved):** `M4 body metrics` → verify **Progress → Body** (`BMI`/`WHtR`).
   - **Stage 3 (approved, `df07` executed):** `M1 strength analytics` → verify bodyweight abstention copy, exposure-frequency counts, Strength 4-item prioritization, and `Back extension` abstention.
   - **Stage 4 (approved under F5):** `M4 RFM estimates` → verify **Progress → Body** RFM separate from `2026-12-27` Navy reading + all 6 `DIS_M4_*` disclosures via info button.
   - **Stage 5 (`M3`):** keep **OFF** (`df06` executed, awaiting `D-F06_AUDIT` human semantic review or owner Outcome B decision; `M3-012` N/A for app distribution).
   - **Stage 6 (`M3` recommendations):** keep **OFF** (excluded per F4).

---

## 14. Physical-Phone Verification Reconciliation (`1.1.1+102`)

### Owner-confirmed & screenshot-supported (2026-12-27)
- [x] Signed `1.1.1+102` APK installed & synchronized on physical Android phone; Stages 0–4 enabled; app operating normally.
- [x] **M1 strength analytics:** estimated 1RM, session-best 1RM, PR context, relative strength, and low-confidence handling verified by screenshots.
- [x] **M2 descriptive wellness:** native `1–5` scale, correct polarity labels, and descriptive-only disclosure verified by screenshots.
- [x] **M4 body metrics:** `BMI` and `WHtR` verified by screenshots.
- [x] **M4 RFM:** provisional estimates, `FM` and `FFM`, displayed separately from the historical Navy/circumference estimate verified by screenshots.
- [x] **Home Intelligence summary**, **Progress Intelligence overview**, and **existing Skills navigation** verified by screenshots.

### Explicitly NOT evidenced by screenshots (residual smoke checks — NOT claimed passed)
- [ ] **Offline airplane-mode behavior** (not evidenced by screenshots).
- [ ] **Live Tailscale HTTPS Reports PDF/XLSX export** from device (backend contract verified via `5/5` pytest; on-device tap not evidenced).
- [ ] **Expanding all 6 `DIS_M4_*` disclosures dialog** on device (bundle & rendering code verified; not every disclosure line appeared in screenshots).
- [ ] **`Back extension` individual `UNKNOWN_EXERCISE_TYPE` abstention** on device (live DB preserved unconfirmed + unit-verified in `m1_engine.dart`; not evidenced by screenshot).
- [ ] **`Settings → About & licenses`** screen (`v1.1.2` in source, `body-muscles` `NOTICE` + Apache 2.0 `LICENSE`, `OpenProgression` MIT — bundle verified; on-device screenshot not supplied).
- [ ] **Stage 5 (`M3`):** kept **OFF** (`D-F06_AUDIT` open); **Stage 6 (`M3` recs)**, `O3`/`F14`, `B1`/`B2`, and `M03` kept **disabled**.

---

## 15. Evidence-Based Phase F Closure Status (Outcome B Approved 2026-12-27)

| Milestone | Status | Basis / Formal Scope Exception |
|---|---|---|
| **M1 Phase F** | **CLOSED (2026-12-27)** | `F1` scope finalized (`O3`/`F14`/`T3`/`Jukic` excluded), `OD-10` + `df07` live (`214/225` confirmed), bodyweight abstention + exposure-frequency + Strength card updates integrated & bundled in `1.1.2+103`, `41/41` parity, `5/5` FastAPI pytest. |
| **M2 Phase F** | **CLOSED (2026-12-27)** | `F2` descriptive-only finalized (`PMData`/crosswalks/`B1`–`B2` excluded), `13/13` parity, `5/5` FastAPI pytest. |
| **M3 Phase F** | **CLOSED — OUTCOME B RESTRICTED-SCOPE EXCEPTION (2026-12-27)** | Implementation & DB reconciliation complete (`df06` live, `225` ex, `986` links, `0` dups). **Owner approved Outcome B formal scope exception:** **`D-F06` anatomical semantic validation remains recorded as UNVALIDATED** (no qualified human review completed or claimed); **Stage 5 (`m3ExposureAnalytics`) stays INACTIVE**; **`M03` stays an inactive descriptive candidate (F3)**; **`M16`/hypertrophy/Stage 6 stay EXCLUDED (F4)**; **`M3-012` accepted by owner as `NOT APPLICABLE` for app distribution** (frozen `v1.3` unchanged to preserve checksums). |
| **M4 Phase F** | **CLOSED (2026-12-27)** | `F5` disclosures accepted, `D-F08` verified live, `HEIGHT_STALE` fixed/tested, `19/19` parity, `5/5` FastAPI pytest. |

**Official ML Progress:** **`24/24 (100% — restricted-scope development completion)`** *(per [SKX_PHASE_F_FINAL_CLOSURE_READINESS.md §14.8](file:///f:/Projects/ShaktiKram_ML/SKX_PHASE_F_FINAL_CLOSURE_READINESS.md), owner-approved closure/exclusion sign-off satisfies the documented development milestone closure process; **this does NOT claim scientific/anatomical validation of M3**).*

---

## 16. Remaining Optional Actions (Development & Release Build Complete)

1. **Install & smoke-check final signed `1.1.2+103` APK:** Install in place with `adb install -r` (see §13), confirm Skills redesign (16 images), M1 bodyweight/Strength card changes, `About & licenses` (`v1.1.2`), and optional residual device checks (`Back extension` abstention, full 6-line `DIS_M4_*` dialog, airplane-mode offline mode, live Tailscale PDF/XLSX export).
2. **Keep M3 Stage 5, Stage 6 & `M03` OFF** unless qualified human anatomical review (`D-F06_AUDIT`) and explicit owner promotion approval occur in a future cycle.
3. **Git commit & push:** Review §17 plan and execute when ready (not run automatically).

---

## 17. Final Git Commit & Staging Plan *(Do NOT Run Until Reviewed)*

### Must NEVER be committed
- **Credentials & signing:** `application/dart_defines.json`, `application/android/key.properties`, `*.jks`, `*.keystore`, `*.p12`, `*.pfx`, `*.lineage`, `backend/fastapi/.env`, `.env.*`, `.pgpass`.
- **Backups & databases:** `D:\ShaktiKram_Backups\*`, `E:\ShaktiKram_Backups\*`, `*.dump`, `*.db`, `*.sqlite*`, `F:\Projects\ShaktiKram_Temp\*`.
- **Private/raw datasets & copyrighted research:** `ShaktiKram_ML/datasets/*/raw/` (incl. Pelland PDFs/workbooks/R scripts/`.RData`), `datasets/app_validation/` (personal real-app exports — keep out of public/shared Git!), `datasets/_audit*`, `datasets/_inspection*`, `artifacts/model1_phase_e/run_v1.0/openpowerlifting/*.joblib` (large research binaries).
- **Generated build/cache artifacts:** `application/build/`, `.dart_tool/`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `SKX-v1.1.1-release.apk`.

### `F:\Projects\ShaktiKram` — explicit staging commands
```powershell
git -C F:\Projects\ShaktiKram add `
  application/pubspec.yaml `
  application/assets/anatomy/NOTICE.md `
  application/assets/licenses/ `
  application/assets/skills/icons/ `
  application/assets/skills/illustrations/ `
  application/assets/intelligence/method_registry_v1.3.json `
  application/assets/intelligence/method_registry_v1.3.json.sha256 `
  application/assets/intelligence/restriction_config_v1.3.json `
  application/assets/intelligence/restriction_config_v1.3.json.sha256 `
  application/lib/core/anatomy/NOTICE_README.md `
  application/lib/core/config/app_config.dart `
  application/lib/core/routing/app_router.dart `
  application/lib/features/intelligence/ `
  application/lib/features/progress/presentation/ `
  application/lib/features/reports/presentation/reports_screen.dart `
  application/lib/features/settings/presentation/about_licenses_page.dart `
  application/lib/features/settings/presentation/intelligence_flags_card.dart `
  application/lib/features/settings/presentation/settings_screen.dart `
  application/lib/features/skills/presentation/ `
  application/test/intelligence/ `
  application/test/skills/skill_assets_test.dart `
  backend/fastapi/app/reports/intelligence.py `
  backend/supabase/seed_skills_exercises.sql `
  docs/drafts/phase_f/df06_reconcile_skills_multi_primary.sql.draft `
  docs/drafts/phase_f/df07_confirm_exercise_types.sql.draft `
  docs/drafts/phase_f/restriction_config_v1.3.json.draft `
  docs/drafts/phase_f/restriction_config_v1.3.json.draft.sha256 `
  SKX_EXERCISE_TYPE_REVIEW.csv `
  SKX_MUSCLE_MAPPING_REVIEW.csv `
  SKX_INTELLIGENCE_INTEGRATION_FINAL_REPORT.md `
  SKX_INTELLIGENCE_ACTIVATION_READINESS.md `
  SKX_INTELLIGENCE_FINAL_RELEASE_READINESS.md
git -C F:\Projects\ShaktiKram diff --cached --stat
# After review:
git -C F:\Projects\ShaktiKram commit -m "release(v1.1.2+103): Skills redesign, M1/Strength fixes, Intelligence v1.3, licenses"
```
*(Optional: skip committing `SKX_EXERCISE_TYPE_REVIEW.csv` / `SKX_MUSCLE_MAPPING_REVIEW.csv` if repo is public, though neither contains personal measurement values.)*

### `F:\Projects\ShaktiKram_ML` — explicit staging commands
*(Do NOT use `git add -A` — `datasets/app_validation/` and `*.joblib` / raw Pelland data are present!)*
```powershell
git -C F:\Projects\ShaktiKram_ML add `
  requirements.txt `
  datasets/_registry/dataset_decision_table.csv `
  docs/feature_engineering_specifications/ `
  docs/integration_specifications/ `
  docs/model_development_specifications/ `
  docs/preprocessing_specifications/ `
  handoff/ `
  scripts/ `
  artifacts/model1_phase_e/run_v1.0/openpowerlifting/research_only_manifest.json `
  artifacts/model1_phase_e/run_v1.0/model1_phase_e_summary.json `
  artifacts/model1_phase_e/run_v1.0/model1_phase_e_summary.json.sha256 `
  artifacts/model2_phase_e/run_v1.0/e7_verification_ledger.json `
  artifacts/model2_phase_e/run_v1.0/phase_f_handoff_contracts.json `
  artifacts/model3_phase_e/run_v1.0/model3_phase_e_summary.json `
  artifacts/model3_phase_e/run_v1.0/model3_phase_e_summary.json.sha256 `
  artifacts/model4_phase_e/run_v1.0/model4_phase_e_summary.json `
  artifacts/model4_phase_e/run_v1.0/model4_phase_e_summary.json.sha256 `
  artifacts/model4_phase_e/run_v1.0/rfm_recal_inference_params_v1.0.json `
  artifacts/model4_phase_e/run_v1.0/rfm_recal_inference_params_v1.0.json.sha256 `
  artifacts/phase_d_app_validation/ `
  SKX_ML_FINAL_DEVELOPMENT_COMPLETION.md `
  SKX_PHASE_F_FINAL_CLOSURE_READINESS.md `
  SKX_FINAL_ML_AND_RELEASE_HANDOFF.md
git -C F:\Projects\ShaktiKram_ML diff --cached --stat
# After review:
git -C F:\Projects\ShaktiKram_ML commit -m "ml(phase-f): close M1/M2/M4 Phase F (23/24); keep M3 open pending D-F06"
```
