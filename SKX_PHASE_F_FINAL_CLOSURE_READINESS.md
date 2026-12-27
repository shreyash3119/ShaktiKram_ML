# ShaktiKram — Phase F Final Closure Readiness & Consolidated Scientific Decision Report

**Date:** 2026-12-27  
**Scope:** `F:\Projects\ShaktiKram_ML` and `F:\Projects\ShaktiKram`  
**Installed Phone Version:** `1.1.0+101` (`com.shaktikram.shaktikram`, SQLite `databaseVersion = 6`, Skills V7 reservation preserved; **v1.1.1 APK NOT built or installed**)  
**Official ML Progress:** **`20/24 (83.3%)`** *(Phases A–E formally closed across M1–M4; all 4 Phase F milestones remain honestly OPEN until owner approvals, `OD-10` off-machine backup, DB execution, and final release decisions complete — no artificial closures)*  
**Persistent PostgreSQL Writes Executed:** **None** (`OD-10` off-machine backup deferred; two checksum-verified local copies do **not** satisfy `OD-10`)  
**Git Commits / Pushes:** **None**

---

## Executive Summary

This report permanently finalizes the supported ShaktiKram ML/Intelligence scope across M1–M4 and isolates every remaining item to a genuine owner decision, external permission, or execution step:

- **Pelland et al. (2025/2026) evaluated from primary local files:** Direct (`1.0`) vs indirect (`0.5` fractional) counting is qualitatively supported, and AIC/BIC indirect-weight curves peak at **`~38%` (hypertrophy volume)**, **`~39%` (strength volume)**, **`~34–35%` (strength frequency)**, and **`~71%` flat (hypertrophy frequency)**. However, **every single weekly-volume dose from 1–45 fractional sets (hypertrophy) and 1–32 fractional sets (strength) has a 95% prediction interval crossing zero** (e.g., hypertrophy 10 sets: `+4.18%`, 95% PI `[-6.12%, +15.62%]`; strength 10 sets: `+14.23%`, 95% PI `[-4.37%, +36.64%]`). Furthermore, Pelland's PICOS explicitly covers **dynamic RT only** (no static/isometric holds), and its workbook contains **no exercise-by-muscle assignment ledger**. Therefore: **`M16` optimal-volume bands remain permanently blocked**, personalized volume prescriptions remain **prohibited (`0/19` recommendations)**, and **`M03` is prepared only as an inactive, descriptive-only candidate contract** (`m03_fractional_exposure_candidate_v1.0.json`, 8 verified exact parity vectors) pending owner sign-off + `D-F06_AUDIT`.
- **M1 Final Scope:** Formally **exclude** the 3 `OpenPowerlifting` `O3` `hgbt` `.joblib` artifacts from the mobile app (`research_only`, domain & runtime mismatch — *not* licence contamination). Preserve validated deterministic strength analytics (`f01`–`f11`). Replacement-model training proposal documented for future owner-approved work only.
- **M2 Final Scope:** Preserve descriptive check-in summary (**Stage 1 eligible post-rebuild**). Formally **exclude** `PMData`-trained artifacts (`CC BY-NC 4.0`, `BLOCKED_COMMERCIAL`) and keep `B1`/`B2` baselines disabled under `D-F09_REDESIGN` until sufficient compatible **self-collected ShaktiKram check-in history** exists (no crosswalk, no readiness score).
- **M3 Semantic Review:** All 9 `D-F06_AUDIT` items evaluated against `SKX_MUSCLE_MAPPING_REVIEW.csv`, `exercises.json`, approved muscle vocabulary, and Pelland's PICOS. Technical reconciliation (`+133` primary links across `66` Skills exercises; `853 → 986` total) remains staged behind `OD-10`.
- **M4 Final Readiness:** Verified Codex's `HEIGHT_STALE` propagation in [m4_engine.dart](file:///f:/Projects/ShaktiKram/application/lib/features/intelligence/engine/m4_body/m4_engine.dart#L277-L281) and its focused regression test in [m4_body_test.dart](file:///f:/Projects/ShaktiKram/application/test/intelligence/engine/m4_body/m4_body_test.dart#L18-L55). Live `D-F08` inputs are verified; **Stage 2 (`BMI`/`WHtR`/trends)** is ready post-rebuild, and **Stage 4 (`RFM_recal`)** is ready conditional on owner `M4-032/M4-033` acceptance.
- **Licence Compliance Patch Complete:** Fixed stale hardcoded **`v1.0.0`** in [about_licenses_page.dart](file:///f:/Projects/ShaktiKram/application/lib/features/settings/presentation/about_licenses_page.dart) and unified with [settings_screen.dart](file:///f:/Projects/ShaktiKram/application/lib/features/settings/presentation/settings_screen.dart) via a single dependency-free constant `AppConfig.appVersion = '1.1.0'` ([app_config.dart](file:///f:/Projects/ShaktiKram/application/lib/core/config/app_config.dart#L8-L9)). Added `noticeAsset` display so upstream **`body-muscles_NOTICE`** (`Copyright 2024 Ivan Vulović`, Apache 2.0 §4(d)) renders alongside **`body-muscles_LICENSE`** (Apache 2.0) and the §4(b) modification statement. Updated stale `NOTICE_README.md` / `NOTICE.md`. `OpenProgression` MIT renders cleanly; `Exercise_Muscle_Volume` MIT remains correctly hidden (`shipped: false`).

---

## 1. Pelland et al. (2025/2026) Scientific Evaluation Conclusions

**Authoritative source evaluated:** Pelland, J. C., Remmert, J. F., Robinson, Z. P., Hinson, S. R., & Zourdos, M. C., *The Resistance Training Dose Response: Meta-Regressions Exploring the Effects of Weekly Volume and Frequency on Muscle Hypertrophy and Strength Gains*, *Sports Medicine*, DOI `10.1007/s40279-025-02344-w` (accepted 14 Oct 2025; copyright notice 2025; PDF filename uses `2026`), using [PELLAND_DATA_INSPECTION.md](file:///f:/Projects/ShaktiKram_ML/datasets/muscle_development/raw/Pelland_Meta_Regression/PELLAND_DATA_INSPECTION.md), [pelland_file_manifest.json](file:///f:/Projects/ShaktiKram_ML/datasets/muscle_development/raw/Pelland_Meta_Regression/pelland_file_manifest.json), primary table PNGs, indirect-set AIC/BIC PDFs, PICOS PDF, `1.Setup.R`, `5.Sets.Week.Fractional.R`, `Control.Group.Steele.2023.R`, and `Pairwise.Comparision.Tables.R`. *(No downloaded R script or `.RData` object was executed or loaded.)*

### 1.1 Direct vs Indirect Classification & Outcome-Dependence

- **Hypertrophy:** A set is **direct** (`1.0`) when the measured muscle is likely the primary force generator, and **indirect** (`0.0` / `0.5` / `1.0`) when it is a meaningfully trained synergist.
- **Strength:** The reference is the **tested movement**, not an isolated muscle. Training that movement is direct; another movement meaningfully training the involved musculature may be indirect.
- **PICOS scope limitation (`Inclusion and Exclusion Criteria (PICOS FRAMEWORK).pdf`):** Includes healthy adults `≤70 yrs` performing **dynamic RT (concentric + eccentric), ≥4 weeks**; excludes static/isometric-only protocols, eccentric-only, aerobic, `<4 weeks`, indirect hypertrophy estimates, and `>10RM` strength tests.

### 1.2 Indirect-Set Weighting Evidence (`sets.week.indirect.set.analysis.pdf` & `frequency.indirect.set.analysis.pdf`)

| Predictor & Outcome | Optimal Indirect Weight (AIC/BIC Peak) | Curve Shape / Evidence Strength | Comparison vs `0%`, `50%`, `100%` |
|---|---:|---|---|
| **Weekly Volume — Hypertrophy** | **`~38%`** (`0.38`) | Clear curved peak; flat band ~`30–50%` | `0.50` (`~99.9%`) beats `0.00` (`~99.2%`) and clearly beats `1.00` (`~98.7%`) |
| **Weekly Volume — Strength** | **`~39%`** (`0.39`) | Very flat plateau from `~30–100%` (`≥99.8%`) | `0.50` (`~100%`) strongly beats `0.00` (`~97.5%`) |
| **Weekly Frequency — Hypertrophy** | **`~71%`** (`0.71`) | Ultra-flat across `0–100%` (`99.7–100.0%`) | Indirect weight barely affects volume-equated hypertrophy frequency |
| **Weekly Frequency — Strength** | **`~34–35%`** (`0.35`) | Sharp peak | `0.35–0.50` clearly beats `0.00` (`~95.1%`) and `1.00` (`~97.0%`) |

**Scientific takeaway:** `0.5` fractional weighting is a **robust, practical, literature-anchored average approximation** (consistent with Schoenfeld et al., 2019, *Sports* 7(7):177, CC BY 4.0) — **not** an exact, invariant biological constant for every muscle or exercise.

### 1.3 Primary Dose-Response Estimates & Uncertainty (`*.sets.week.fractional.table.png` & `*.frequency.fractional.table.png`)

| Outcome & Predictor | Dose | Estimate (% Δ) | 95% Credible Interval (Group Mean) | 95% Prediction Interval (Individual / New Study) |
|---|---:|---:|---:|---:|
| **Hypertrophy — Weekly Volume** (`sqrt(sets+1)`) | `0` | `0.00%` | `[0.00, 0.00]` | `NA` |
| | `4` *(MED, SDES 2.05%)* | `+2.21%` | `[+1.32, +3.06]` | **`[-7.81, +13.33]`** |
| | `10` *(top of "Higher")* | `+4.18%` | `[+2.49, +5.81]` | **`[-6.12, +15.62]`** |
| | `20` *(Lower)* | `+6.54%` | `[+3.87, +9.12]` | **`[-4.10, +18.49]`** |
| | `45` *(max modeled)* | `+10.77%` | `[+6.32, +15.13]` | **`[-0.76, +23.74]`** |
| **Strength — Weekly Volume** (`1/(sets+1)`) | `0` | `0.00%` | `[0.00, 0.00]` | `NA` |
| | `1` *(MED, SDES 3.96%)* | `+7.59%` | `[+5.73, +9.40]` | **`[-9.85, +28.35]`** |
| | `5` *(Lower)* | `+12.97%` | `[+9.74, +16.16]` | **`[-5.43, +34.84]`** |
| | `10` | `+14.23%` | `[+10.67, +17.75]` | **`[-4.37, +36.64]`** |
| | `32` *(max modeled)* | `+15.25%` | `[+11.42, +19.04]` | **`[-3.53, +37.77]`** |
| **Hypertrophy — Weekly Frequency** (`1/(freq+1)`) | `1` | `+1.61%` | **`[-0.68, +4.20]`** | **`[-8.66, +13.01]`** |
| | `6` | `+2.77%` | **`[-1.16, +7.30]`** | **`[-8.01, +14.93]`** |
| **Strength — Weekly Frequency** (`1/(freq+1)`) | `1` | `+12.72%` | `[+10.57, +15.05]` | **`[-5.37, +34.19]`** |
| | `2` | `+17.32%` | `[+14.34, +20.56]` | **`[-1.67, +39.97]`** |
| | `3` | `+19.68%` | `[+16.27, +23.41]` | `[+0.39, +42.68]` |
| | `6` | `+22.79%` | `[+18.80, +27.17]` | `[+3.00, +46.68]` |

### 1.4 Published Efficiency Tiers (Group-Level Only — Tables 3 & 4)

- **Hypertrophy (SDES `2.05%`, fractional sets/week):** MED `4`, Higher `5–10`, Intermediate `11–18`, Lower `19–29`, Lowest `30–42`, Unclear `43+`.
- **Strength (SDES `3.96%`, fractional sets/week):** MED `1`, Higher `2`, Intermediate `3–4`, Lower `5–?` (open upper bound reproducing paper uncertainty).
- **Critical interpretation:** These describe *group-level marginal diminishing returns* on average response ratios (relative to a modeled zero-set baseline) across 67 studies (mean age ~25 y, 79% male). They **do NOT** define an individual's recovery limit (`MRV`/`MAV`), do **NOT** guarantee positive gains (all volume 95% PIs include negative values!), and do **NOT** establish a universal personalized prescription.

---

## 2. Exact Implications of Missing Research Artifacts & Reproduction Gaps

| Gap Identified by Codex | Verified Effect / Evidence | Impact on SKX Outputs |
|---|---|---|
| `1.Setup.R` expects two-sheet `Final.Volume.Data.xlsx`; only single-sheet `Extracted Data.xlsx` supplied | Confirmed (`1.Setup.R:15-17`): Sheet 2 supplies wide pairwise contrast columns (`sets.week.fractional.2`, direction flags) | **Blocks full contrast/two-stage reproduction.** Does **not** affect evaluating published arm-model tables or defining an independent deterministic `M03` index. |
| `Polito et al. RT Extracted Data.csv` & `Steele.Control.Estimates.RData` missing | Confirmed (`Control.Group.Steele.2023.R:12-13`; `Pairwise.Comparision.Tables.R:16`): needed to compute `SDES` (`2.05%` / `3.96%`) & pairwise `p.sdes` | **Blocks independent re-derivation of `SDES` thresholds** and exact efficiency-tier cutoffs. Printed `SDES.Analysis.Plot.pdf` and Tables 3–4 remain auditable as *published* values only. |
| Fitted `.RData` arm models & posterior draws absent; 4 supplied `.RData` data files unverified | Internal contents/safety unchecked (correctly NOT loaded) | **Blocks re-running Bayesian `emmeans` / posterior contrasts** and verifying equivalence between `.RData` workspaces and `Extracted Data.xlsx`. |
| Mislabeled caption in `pairwise.comparisons.frequency.fractional.str.doc` | Confirmed verbatim (`Pairwise.Comparision.Tables.R:159-162`): writes `freq.str` (strength!) with copy-pasted caption `"Fractional + Hypertrophy"` | **Benign caption bug only** — upstream files preserved untouched (SHA-256 intact). Always label strength frequency exports correctly if cited. |
| `Extracted Data.xlsx` (`710` arm rows) has **no exercise-by-muscle assignment ledger** | Contains aggregate `sets.week.*` & `frequency.*` only | **Pelland cannot validate individual ShaktiKram exercise mappings (`D-F06_AUDIT`).** Anatomical review stays a separate requirement. |
| Supplementary material reuse permission unverified | Paper PDF carries Springer Nature copyright; no OSF file-level licence included locally | **Do NOT redistribute or bundle Pelland tables/PDFs/workbooks/plots inside the ShaktiKram app.** Referencing published *scientific methodology/ideas* in documentation is distinct from bundling copyrighted tables. |

**Separation of epistemic levels:**
- **Evaluating published results:** **Supported & completed** (above).
- **Independently reproducing numerical results:** **Blocked** by missing Sheet 2, `Polito` CSV, `function.list.RData`, and fitted models (and unnecessary for approved SKX deterministic outputs).
- **Refitting a Bayesian meta-regression:** **Not required & not authorized.**
- **Building a personalized volume recommender:** **Scientifically unsupported** (95% PIs cross zero across all modeled volume doses).

---

## 3. `M03` Fractional Exposure Eligibility & Required Restrictions

- **Can `M03` be supported as a separate descriptive exposure calculation?** **Yes — conditionally, as a narrow, independently specified deterministic index (`m03_fractional_exposure_sets = m01_direct_working_sets + 0.5 * m02_indirect_working_sets`).**
- **Production state preserved:** `M03` stays **`disabled`** in frozen `method_registry_v1.2.json` and [m3_types.dart](file:///f:/Projects/ShaktiKram/application/lib/features/intelligence/engine/m3_muscle/m3_types.dart#L27-L32) so no frozen checksums or tests are altered without owner sign-off.
- **Prepared candidate deliverable (ready for owner approval):**
  - **[m03_fractional_exposure_candidate_v1.0.json](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/m03_fractional_exposure_candidate_v1.0.json)** (+ `.sha256`: `a105e0a1e8b7fc977ec359546f89cee18062f4dd07f644968b5137bb0020f09f`)
  - `8` verified exact parity vectors (`abs_tol = 0.0`, exact IEEE-754 binary64 arithmetic for `0.5`).
- **Mandatory guardrails if ever approved:**
  1. Never overwrite or hide separate `M01` (direct) and `M02` (indirect) counts.
  2. Never feed `M03` into `M16` optimal-volume bands, hypertrophy scores, or recommendations.
  3. Never silently apply `M03` to the **10 isometric straight-arm holds** without semantic review (Pelland's PICOS covers dynamic RT only).
  4. Never silently conflate `M03` with legacy display-only `MuscleExposureMapper` / `groupSets` (which blends `direct + 0.5*supporting` against unvalidated `targetSets4Wk` targets).
  5. Display required disclosure: *"0.5 is NOT a muscle-specific hypertrophy coefficient, does NOT validate individual exercise mappings, and is NOT a volume prescription or growth prediction."*
  6. Blocked behind: explicit owner approval + `D-F06_AUDIT` + `method_registry_v1.3` promotion.

---

## 4. `M16` Optimal-Volume Bands & Recommendation Eligibility

- **`M16` Status:** **PERMANENTLY BLOCKED / EXCLUDED** for ShaktiKram v1.x.
  - Even with the full Pelland PDF and pairwise exports inspected, **95% prediction intervals cross zero for every modeled volume dose** (`1–45` hypertrophy, `1–32` strength), individual recovery limits are absent, `SDES` cannot be independently reproduced without `Polito et al. RT Extracted Data.csv`, and Pelland supplementary tables lack a local redistribution licence.
  - **No fabricated MEV/MAV/MRV or "optimal weekly set bands" are permitted.**
- **Recommendation Eligibility (`skx_method_registry_v1.2`):** **`0 / 19` outputs eligible.** `m3/r1_r6_muscle_rules` remains non-recommendable (`recommendation_eligible: false`). Any future rule priority (`R5`) requires user-configured targets (`R4`), clean injury/break logs (`R1`/`R3`), `D-F06_AUDIT`, and `OD-10` DB execution — and even then reflects *user-configured goals*, **never** Pelland-prescribed optimal sets.

---

## 5. M1 Final Deployment or Exclusion Decision

- **Preserved / Approved for Personal App (`O1` / `O2`):** Deterministic `f01_e1rm_kg` (explicit 4 formulas, `>10` rep `low_conf`, `brzycki < 37`, spread disclosure — no single winner), `f02`, causal `f03/f05/f06/f10` PRs, `f04_rel_strength`, `f07` volume load, `f08` relative intensity, `f09` frequency, and `f11_theil_sen_trend` (`≥4` sessions, `≥21 d`, `90 d` window). **Gate:** `OD-10` + `df07` + `Back extension` decision + `1.1.1+102`.
- **Formally Excluded Research Outputs (Documented Phase F Disposition — Close as Excluded, Not "Unfinished"):**
  - **`O3` `OpenPowerlifting` `hgbt` (3 `.joblib` files, `research_only_manifest.json`):** Trained exclusively on **Public Domain** `OpenPowerlifting` (`0` Greig/Jukic/3-7RM contamination). Excluded **permanently from personal app** due to **domain mismatch** (Raw+SBD competitive meet pairs, `90–548 d`, name-hash pseudonymity `M1-019`) and **runtime mismatch** (unwrapped `HistGradientBoostingRegressor` lacking embedded fold scalers; `scikit-learn`/`joblib` unsuitable for offline Flutter Dart).
  - **`F14` plateau label / `T3` gym forecast / `Jukic` authoritative `O2`:** Permanently excluded (`D-F13` retired unsupported `plateau`; `M1-014`/`M1-002` block `Jukic`; `Greig` stays reference-only).
- **Future Replacement ML Proposal *(NOT started; requires separate owner approval + prospective data)*:**
  - **Dataset:** Owner's own longitudinal ShaktiKram workout logs (once `≥12–18` months & `≥100–150` sessions/exercise accumulate; or a future permissively licensed gym-log dataset with verified set-level timestamps, RIR/RPE, and confirmed `exercise_type`).
  - **Target:** Next-4-week rolling `f02_session_best_e1rm_kg` log-ratio per `(exercise_id, equipment_type)` — **strictly compared against `f11_theil_sen_trend` and persistence baselines**.
  - **Eval requirements:** Strictly causal walk-forward temporal splits, split-conformal calibration, practical margin `δ` frozen pre-run, zero cross-equipment pooling.
  - **Deployment limits:** Personal-only, never marketed as injury/plateau diagnosis, Dart-exportable linear/GBDT or laptop-side only if it actually beats `f11` by a meaningful margin.

---

## 6. M2 Final Deployment or Exclusion Decision

- **Phase E Outcome Reconciled:** **`16/16` Tier 1 ML candidates underperformed personal medians** (`-11.9%` to `-25.6%` skill vs `B1_median`/`B2_median`) across both `SoccerMon` and `PMData`. **No learned ML model is justified or serialized.**
- **Preserved / Approved for Personal App (`Stage 1`):** `m2/checkin_descriptive_summary` (native `1–5` polarity, explicit `DIS_M2_DESCRIPTIVE_ONLY`, zero readiness %, zero injury/medical claims, strict `PriorDaysOnlyPolicy` for historical `local_date`-only rows). **Gate-clear post `1.1.1+102`.**
- **Formally Excluded:**
  - **`PMData`-trained artifacts:** Permanently excluded (**CC BY-NC 4.0**, `BLOCKED_COMMERCIAL`; `M2-PMD-003` zero semantics unresolved; no crosswalk).
  - **`SoccerMon` external crosswalk / readiness scores:** Excluded from app (different cohort: 50 elite female footballers; incompatible `1–10`/`1–5` scale vs ShaktiKram `1–5` 6-item prompt).
- **Can a personal longitudinal baseline be supported on *existing* ShaktiKram `daily_checkins`?**
  - **Scientifically & technically: NOT YET (`insufficient history` — only `4` live check-in rows exist, without a single overall `readiness` item).**
  - **Future Self-Collected Baseline Spec (No External Dataset, No Crosswalk, No Readiness Score!):**
    - *Eligible fields (native 1–5 independently — NEVER blended into a score!):* `energy`, `sleep_quality`, `motivation`, `soreness`, `fatigue`, `stress`.
    - *Method:* Per-field trailing `28-day` median (`B2_median`) or expanding median (`B1_median`) using strictly `occurred_at <= as_of` (or `local_date < as_of_local_date` for historical rows without `occurred_at`), outward-rounded integer range, `7-day` staleness flag.
    - *Minimum support:* **`≥ 14` distinct logged days** across **`≥ 21` calendar days** per field before leaving `S0` abstention (descriptive display only: *"Your typical recent value for [field]: X/5"* — never *"Readiness: 78%"* or *"Deload recommended"*).
    - *Validation gate:* Owner opt-in under future `D-F09` spec update + prospective accumulation (`≥ 60` days recommended to evaluate naive MAE vs trailing median). Until then, **`m2/b1_b2_recovery_baselines` remains cleanly disabled as an explicit future-data scope exclusion**, not an unexplained incomplete stub.

---

## 7. M3 Semantic Review & Mapping Resolution Status (`D-F06_AUDIT`)

All **9 open `D-F06_AUDIT` items** evaluated against [SKX_MUSCLE_MAPPING_REVIEW.csv](file:///f:/Projects/ShaktiKram/SKX_MUSCLE_MAPPING_REVIEW.csv), [exercises.json](file:///f:/Projects/ShaktiKram/application/assets/skills/exercises.json), canonical `29`-muscle vocabulary, [M3_Scientific_References_and_Attribution_v1.0.md](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/M3_Scientific_References_and_Attribution_v1.0.md), and **Pelland's PICOS**:

| # | Item | Scope | Assessment & Status | Required Action |
|---:|---|---|---|---|
| 1 | `primary → direct (M01)` & `secondary → indirect (M02)` equivalence | All `225` ex (`0` DB `indirect` rows) | **UNVERIFIED semantically.** Pelland has no exercise-by-muscle ledger and cannot validate individual mappings. | Qualified human anatomical review before removing `D-F06_AUDIT` conditional status. |
| 2 | Multi-primary exercises (`2` custom + `66` seeded Skills w/ `+133` prepared links) | `68` ex (`853 → 986` projected) | **Technically sound, zero set inflation** (`m3_types.dart` / `progress_math.dart` dedupe per `(ex, region)` with `direct > indirect`). Anatomical agreement still unverified. | Execute `df06_reconcile_skills_multi_primary.sql.draft` post `OD-10`; include in semantic review. |
| 3 | **10 straight-arm / isometric handstand & planche holds** (3× triceps heads = `primary`) | `10` Skills holds | **Scientific mismatch with Pelland PICOS** (dynamic concentric+eccentric only!). Isometric lockout ≠ dynamic elbow-extension hypertrophy stimulus. | Label/review as **isometric lockout exposure**; keep excluded from `M03` / hypertrophy comparisons until reviewed. |
| 4 | `5` `native_reused_by_skills_kb` exercises | `Bodyweight squat`, `Dead hang`, `Hanging knee/leg raise`, `Lying leg raise` | Preserved untouched per `D4` (`1` missing primary `upper_abs` on `Lying leg raise`, `4` demoted to secondary, `17` omitted secondary links). | Owner/reviewer confirms retaining legacy native mapping vs adopting KB multi-primary. |
| 5 | `band_assisted_bar_muscle_up` omits `lower_chest` | `1` Skills row | Inconsistent with other muscle-up variants in Skills KB (left unedited — no unapproved anatomy invention). | Anatomical reviewer confirms adding `lower_chest` vs keeping omitted. |
| 6 | `76` Skills KB `independent_proposal` nearest-substitute keys | `hip flexors`, `serratus anterior`, `ankle dorsiflexors` | Vocabulary lacks these 3 keys; substitutes are documented in `exercises.json`. | Accept documented limitation OR approve vocabulary extension in a future version. |
| 7 | `abductors` coarse-group rollup | `16` links | DB vocab group = **`legs`**; body-map rendering = **`glutes`** (`gluteus-medius` in `muscle_mapping.dart`). | Confirm presentation-only alias vs DB group consistency note. |
| 8 | `adductors` exposure-only (`OD-06`) | `28` links, `11` working sets | **Resolved & enforced:** tracked in `M01`/`M02`/coverage, never dropped, no SVG shape, `DIS_M3_ADDUCTORS_NO_SHAPE`. | None (already implemented). |
| 9 | `7` custom provenance + `6` near-match pairs | `Forearm dumbell curl` typo; `Pike push-up`/`s`, `Pull-up`/`s`, `Push-up`/`s` | Structural pass; spelling/dedupe awareness only (IDs preserved for history safety). | Optional cosmetic label cleanup later; never merge IDs destructively. |

**Supported scope summary:**
- **`M01`/`M02`/`M05`–`M08`/`M13`–`M14`:** Sound **deterministic logged-exposure analytics** (once `OD-10` + `df06` + `D-F06_AUDIT` complete).
- **`M03`:** Inactive descriptive-only candidate contract ready (`m03_fractional_exposure_candidate_v1.0.json`).
- **`M16` / recommendations:** Permanently blocked (`0/19`).

---

## 8. M4 Final Activation Readiness

- **Codex `HEIGHT_STALE` patch verified directly in source:**
  - [m4_engine.dart](file:///f:/Projects/ShaktiKram/application/lib/features/intelligence/engine/m4_body/m4_engine.dart#L277-L281) appends `'HEIGHT_STALE'` to `rfm_recal_bf_fm_ffm`'s `reasonCodesOut` when `heightCm != null && anthroReasons.contains('HEIGHT_STALE') && rfm.reasonCode != 'HEIGHT_STALE'`.
  - [m4_body_test.dart](file:///f:/Projects/ShaktiKram/application/test/intelligence/engine/m4_body/m4_body_test.dart#L18-L55) tests both `365` days (`reasonCodes` empty) and `366` days (`['HEIGHT_STALE']`, identical RFM value preserved).
  - *(Note: `availabilityStatus` remains `available` with `'HEIGHT_STALE'` warning code — matches Codex's explicit contract so the estimate is disclosed, not silently dropped.)*
- **Calibrated RFM artifact preserved intact:** `rfm_recal_inference_params_v1.0.json` (`f8520f924b88b6a3...`, exact match across both repos; `intercept = 2.9251833063596955`, `slope = 0.8734811786805023`, `q_hat = 5.66511082102776 pp`; `FM+FFM` residual `0.00e+00`).
- **Real-input verification (`D-F08`):** Already PASSED on live PostgreSQL (`profile_versions` v3 has DOB `18–59`, `height_cm < 365 d`, `preferences.sex` `M`/`F`; `body_measurements` has valid `weight` + `waist` latest `2026-12-27`).
- **Population limitations & locked R2 disclosures preserved:** US-adult DXA (`18–59`), NOT validated for Indian/South Asian populations, **zero South Asian correction applied**, `~±5.7 pp` nominal 90% range, `FFM ≠ skeletal muscle`, scale weight ≠ DXA mass, legacy Navy (`2026-12-27` `circumference_estimate`) strictly isolated (`DIS_M4_LEGACY_BF`).
- **Final Stage 4 Activation Procedure (Conditional on Owner `M4-032/M4-033` Acceptance + `1.1.1+102`):**
  1. Owner explicitly accepts all 6 locked `DIS_M4_*` disclosures.
  2. Install signed `1.1.1+102` APK (carries IST `asOf` fix + `HEIGHT_STALE` RFM code + updated About & Licenses).
  3. Open **Settings → Data & sync → Intelligence flags** → enable **Stage 2 (`m4BodyMetrics`)** and **Stage 4 (`m4RfmEstimates`)**.
  4. Verify **Progress → Body** displays `BMI`/`WHtR`/`RFM_recal` **strictly separately** from the `2026-12-27` Navy reading, with all `DIS_M4_*` disclosures visible.
  5. **Rollback:** toggle `m4RfmEstimates` OFF (immediate, local-only, zero DB mutation).

---

## 9. Licence Compliance Integration Verification

| Component | Bundled Files Verified | UI Display in `AboutLicensesPage` | Status |
|---|---|---|---|
| **`vulovix/body-muscles`** (`Apache License 2.0`) | [body-muscles_LICENSE](file:///f:/Projects/ShaktiKram/application/assets/licenses/body-muscles_LICENSE) (`10,765 B`, authentic Apache 2.0) + [body-muscles_NOTICE](file:///f:/Projects/ShaktiKram/application/assets/licenses/body-muscles_NOTICE) (`142 B`, `Copyright 2024 Ivan Vulović`) | Shows license name, §4(b) modification statement, URL, **verbatim `NOTICE` (`noticeAsset`, §4(d) — added in this turn)**, and expandable verbatim Apache 2.0 `LICENSE` text. | **PASS** |
| **`OpenProgression`** (`MIT License`) | [OpenProgression_MIT_LICENSE](file:///f:/Projects/ShaktiKram/application/assets/licenses/OpenProgression_MIT_LICENSE) (`1,093 B`, `Copyright (c) 2026 OpenProgression`) | Shows license name, single-value usage note (`air squat, 20 reps`), URL, and expandable verbatim MIT text. | **PASS** |
| **`Exercise_Muscle_Volume`** (`MIT License`) | Kept in `ShaktiKram_ML` only (`sha256=306eeb6a...`) | **`shipped: false` (correctly hidden — zero repo code/asset incorporates it; `© Gym visual` excluded).** | **PASS** |
| **App version label** | `pubspec.yaml:4` (`1.1.0+101`) ↔ **`AppConfig.appVersion = '1.1.0'`** | **FIXED:** replaced stale hardcoded `'Personal Fitness Manager v1.0.0'` in `about_licenses_page.dart` and unified `settings_screen.dart` to `AppConfig.appVersion` (**zero new dependencies**). | **FIXED** |
| **Pelland supplementary materials** | Local research package (`73` files; Springer Nature copyright; no local reuse licence) | **NOT bundled in app.** Only scientific findings/citations referenced in docs. Reuse/redistribution permission remains **unverified**. | **COMPLIANT (unverified rights kept out of app)** |
| **Stale anatomy notice notes** | `assets/anatomy/NOTICE.md` & `lib/core/anatomy/NOTICE_README.md` | **UPDATED:** no longer claims upstream `LICENSE` needs adding. | **FIXED** |

---

## 10. Exact Status & Closure Requirements for All Four Phase F Milestones

| Milestone | Completed Technical Work | Approved Functionality | Deliberately Excluded Outputs | Required Owner Approval | Required DB Execution | Required Device Check (`1.1.1+102`) |
|---|---|---|---|---|---|---|
| **`M1 Phase F`** *(OPEN)* | Pure Dart `f01`–`f11`, `41/41` parity, IST `asOf` fix, `df07` SQL rehearsed (`214/225`), `research_only_manifest.json` | Deterministic `O1`/`O2` (`f01`–`f11`, spread disclosure) | `O3` `hgbt` `.joblib`, `F14` plateau, `T3` gym, `Jukic` `O2`, `Greig` | Formal `O3`/`F14` exclusion approval; `Back extension` decision; 10 held P2 rows; Stage 3 opt-in | `OD-10` → `df07_confirm_exercise_types.sql.draft` | Verify `35/36` historical sets compute e1RM, `Back extension` abstains |
| **`M2 Phase F`** *(OPEN)* | Pure Dart descriptive summary + disabled stub, `13/13` parity, IST `asOf` fix, licences verified | `m2/checkin_descriptive_summary` (Stage 1) | `PMData`-trained artifacts (`BLOCKED_COMMERCIAL`), `SoccerMon` crosswalk, readiness %, `B1`/`B2` until self-collected history | Stage 1 opt-in; confirm keeping M2 descriptive-only vs future self-collected baseline spec (`D-F09`) | None required | Verify `DescriptiveWellnessCard` 1–5 polarity & IST same-day causality |
| **`M3 Phase F`** *(OPEN)* | Pure Dart `M01`/`M02`/`M05`–`M08`/`M13`–`M14` + `R1`–`R6`, `15/15` parity, `seed_skills_exercises.sql` fixed, `df06` rehearsed (`+133` links), Pelland evaluated, `M03` candidate spec & 8 vectors | Deterministic exposure tracking (conditional on `D-F06_AUDIT`) | **`M16` optimal-volume bands**, recommendations (`0/19`), hypertrophy scores, `M03` (until approved) | `D-F06_AUDIT` 9-item review; approve/defer `M03` descriptive candidate; confirm `M16` permanent exclusion; Stage 5 opt-in | `OD-10` → `df06_reconcile_skills_multi_primary.sql.draft` | Verify multi-primary non-inflation & `adductors` disclosure (`DIS_M3_ADDUCTORS_NO_SHAPE`) |
| **`M4 Phase F`** *(OPEN)* | Pure Dart `BMI`/`WHtR`/trends + `RFM_recal` (`19/19` parity, `f8520f92...`), `D-F08` live inputs verified, `HEIGHT_STALE` propagated + tested | `BMI`/`WHtR`/trends (Stage 2); `RFM_recal` (Stage 4 conditional) | Learned ML BF% (`A1` rejected), South Asian correction, `Deurenberg`, `Colombian BIA`, `UCS`, `Rancho`, forecasting | Explicit `M4-032/M4-033` disclosure acceptance; Stage 2/4 opt-in | None required | Verify `BMI`/`WHtR`/`RFM` separate from `2026-12-27` Navy reading + all `DIS_M4_*` visible |

**Official ML Progress:** **`20/24 (83.3%)`** *(none of the 4 Phase F milestones artificially closed).*

---

## 11. All Source Changes Actually Implemented in This Assignment

### Modified in `F:\Projects\ShaktiKram` (Minimal Compliance + Version Consistency Fix)
- [app_config.dart](file:///f:/Projects/ShaktiKram/application/lib/core/config/app_config.dart) — added `AppConfig.appVersion = '1.1.0'` (matches `pubspec.yaml:4`, zero new dependencies).
- [about_licenses_page.dart](file:///f:/Projects/ShaktiKram/application/lib/features/settings/presentation/about_licenses_page.dart) — fixed stale `'v1.0.0'` → `'v${AppConfig.appVersion}'`; added optional `noticeAsset` field and rendered `body-muscles_NOTICE` (Apache 2.0 §4(d)).
- [settings_screen.dart](file:///f:/Projects/ShaktiKram/application/lib/features/settings/presentation/settings_screen.dart) — unified version footer to `'v${AppConfig.appVersion}'`.
- [NOTICE_README.md](file:///f:/Projects/ShaktiKram/application/lib/core/anatomy/NOTICE_README.md) & [NOTICE.md](file:///f:/Projects/ShaktiKram/application/assets/anatomy/NOTICE.md) — updated stale `"still needs to be added"` text to match bundled `assets/licenses/` files.

### Added in `F:\Projects\ShaktiKram_ML`
- [m03_fractional_exposure_candidate_v1.0.json](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/m03_fractional_exposure_candidate_v1.0.json) + `.sha256` (`a105e0a1e8b7fc977ec359546f89cee18062f4dd07f644968b5137bb0020f09f`, 8 verified exact parity vectors).
- [SKX_PHASE_F_FINAL_CLOSURE_READINESS.md](file:///f:/Projects/ShaktiKram_ML/SKX_PHASE_F_FINAL_CLOSURE_READINESS.md) *(this report)*.

*(All frozen Phase A–E artifacts, `method_registry_v1.2.json`, `restriction_config_v1.2.json`, SQL drafts, `databaseVersion = 6`, Skills V7 reservation, and Codex's `m4_engine.dart` patch preserved untouched.)*

---

## 12. All Checks Actually Performed

- **Pelland primary artifacts read (no execution):** `PELLAND_DATA_INSPECTION.md`, `pelland_file_manifest.json`, 4 primary fractional PNG tables (volume & frequency × hypertrophy & strength), 2 indirect-weight AIC/BIC PDFs, `SDES.Analysis.Plot.pdf`, `Inclusion and Exclusion Criteria (PICOS FRAMEWORK).pdf`, `1.Setup.R`, `5.Sets.Week.Fractional.R`, `Control.Group.Steele.2023.R`, and `Pairwise.Comparision.Tables.R` (caption bug confirmed verbatim at lines 159–162).
- **Codex M4 `HEIGHT_STALE` inspection:** Directly read `m4_engine.dart:277-281` and `m4_body_test.dart:18-55` (exact `365` vs `366` day assertion confirmed).
- **License assets inspection:** Verified `body-muscles_LICENSE` (Apache 2.0, `10,765 B`), `body-muscles_NOTICE` (`142 B`), `OpenProgression_MIT_LICENSE` (`1,093 B`), `about_licenses_page.dart`, `settings_screen.dart`, and `pubspec.yaml:4`.
- **`M03` candidate arithmetic verification:** `8/8` parity cases asserted exact in IEEE-754 binary64 (`abs_tol = 0.0`), SHA-256 sidecar written (`a105e0a1...`).
- **Static analysis on edited Dart files:** `flutter analyze --no-pub lib/core/config/app_config.dart lib/features/settings/presentation/about_licenses_page.dart lib/features/settings/presentation/settings_screen.dart` — **`No issues found! (ran in 4.5s)`**.
- **Reused prior verified suites (untouched):** `133/133` Intelligence/Progress/Reports tests (`88/88` IT-02 v1.1 parity), `54/54` sync tests, scratch PG 17 rehearsals of `df07`/`df06`/`seed_skills_exercises.sql`, `research_only_manifest.json` (`3/3` HGBT reload diff `0.0`).

---

## 13. Consolidated Owner Approvals, External Permissions & Resources Required

1. **Scope Exclusion Approvals (Closes Research Branches Cleanly):**
   - Approve permanent exclusion of **M1 `O3` `hgbt` `.joblib`**, **`F14` plateau**, **`T3` gym**, **`Jukic` `O2`**.
   - Approve permanent exclusion of **M2 `PMData`-trained artifacts** (`CC BY-NC 4.0`) and **`SoccerMon` crosswalks**, keeping M2 descriptive-only until future self-collected check-ins meet the §6 baseline spec.
   - Approve permanent exclusion of **M3 `M16` optimal-volume bands** and automatic volume prescriptions (`0/19` recommendations).
2. **Feature Approval Decisions:**
   - Decide whether to promote **`M03` descriptive-only candidate** (`m03_fractional_exposure_candidate_v1.0.json`) in a future `method_registry_v1.3` (after `D-F06_AUDIT`) or leave `M03` permanently disabled.
   - Explicitly accept locked **`M4-032/M4-033`** disclosures if activating Stage 4 (`m4RfmEstimates`).
3. **`D-F06_AUDIT` & `D-F07` Data Decisions:**
   - Complete qualified human review of the **9 `D-F06_AUDIT` semantic items** (§7, notably `primary→direct` / `secondary→indirect`, `10` isometric holds, `5` D4-preserved native reused exercises, `band_assisted_bar_muscle_up` `lower_chest`, `abductors` rollup).
   - Resolve **`Back extension`** payload conflict (`9/12` sets `weight_kg > 0` → `weighted_bodyweight` vs `bodyweight` abstention vs fixing sets).
   - Decide logging conventions (or keep unconfirmed) for the **`10` held P2 rows** (`8` `resistance_bands`, `Farmer's carry`, `Walking lunges`).
4. **Operational Gate (`OD-10`):**
   - Copy `D:\ShaktiKram_Backups\pfs_pre_df06_df07_20261227T062144Z.dump` (`1,030,890 B`) off-machine and verify SHA-256 = **`896948E0984044756AF32B958FB8CF814FA1EC0AD8F92993818BF82CCA1C4F1B`** (two local copies do not satisfy `OD-10`).
5. **External Rights / Optional Archives (No Blocking Effect While Excluded):**
   - Pelland supplementary material reuse licence remains **unverified** (keep out of app).
   - `3-7RM` Zenodo (`10.5281/zenodo.3253731`) & `Jukic` OSF (`3cnw8`) licence pages remain unarchived (keep research-only).
   - `SoccerMon` official CC BY 4.0 page snapshot optional to pin locally.
6. **Release Go-Ahead:**
   - Approve bumping `pubspec.yaml` + `AppConfig.appVersion` to **`1.1.1+102`** (and signing/building/installing the APK).

---

## 14. Final Database, Activation & APK Execution Order

1. **Before `1.1.1+102` build (optional quick check):** Run targeted widget/unit check for `about_licenses_page.dart` + `settings_screen.dart` if `flutter analyze`/test couldn't run inside sandbox.
2. **Bump & build signed `1.1.1+102` APK** *(only when owner authorizes)*: update `application/pubspec.yaml` (`1.1.1+102`) **and** `AppConfig.appVersion` (`'1.1.1'`); preserve `com.shaktikram.shaktikram`, release keystore, and SQLite `databaseVersion = 6`.
3. **Install & verify baseline on phone:** confirm upgrade preserves all data, `0` pending sync ops, **Settings → About & licenses** shows `v1.1.1`, `vulovix/body-muscles` `NOTICE` + Apache 2.0 `LICENSE`, and `OpenProgression` MIT.
4. **Immediate gate-clear local activations (owner opt-in):**
   - **Stage 1:** `m2DescriptiveWellness = true` (Lifestyle → Recovery).
   - **Stage 2:** `m4BodyMetrics = true` (Progress → Body).
5. **When owner accepts `M4-032/M4-033`:** enable **Stage 4** (`m4RfmEstimates = true`) and verify strict separation from `2026-12-27` Navy reading + `HEIGHT_STALE` behavior.
6. **When `OD-10` off-machine backup clears:**
   - Execute `df07_confirm_exercise_types.sql.draft` (`214` confirmed, `11` held; apply `Back extension` resolution separately if chosen).
   - Execute `df06_reconcile_skills_multi_primary.sql.draft` (`+133` primary links → `986` total).
   - Promote `restriction_config_v1.3.json.draft` → `application/assets/intelligence/restriction_config_v1.3.json` (with updated SHA-256 test).
   - Sync phone → enable **Stage 3 (`m1StrengthAnalytics = true`)**.
7. **When `D-F06_AUDIT` semantic review clears:** enable **Stage 5 (`m3ExposureAnalytics = true`)** (and `M03` only if separately approved in `method_registry_v1.3`). Keep **Stage 6 (`m3Recommendations`)**, `f14`/`O3`, and `b1_b2` **OFF**.
8. **Formal Phase F closure:** Update official tracker from `20/24` to `24/24` **only after** owner signs off each milestone's closure/exclusion decisions and verified evidence.
