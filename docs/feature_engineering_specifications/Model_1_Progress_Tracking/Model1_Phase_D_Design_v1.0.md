# Model 1 (Progress Tracking) — Phase D Feature Engineering Design (D2)

**Model:** Model 1 — Progress Tracking · **Stage:** D2 Design Specification (v1.0) · **Date:** 2026-12-15  
**Basis:** `ShaktiKram_Model_1_Provisional_Phase_D_Plan_v1.0.docx`, `ShaktiKram_Model_1_Progress_Tracking_Handoff_v1_2.docx`, `ShaktiKram_Model_1_Issue_Register_v1_2.csv`, and D1 verification of Phase C releases.  
**Scope boundary:** Design specification only (D2). No D3 finalized specification or D4 implementation scripts are authorized here.

---

## 1. Architectural Separation and Core Principles

Model 1 uses a **hybrid architecture** with strict boundaries between:
1. **App-derived deterministic analytics & personal statistical trends (`O1`)**: Computed directly from user workout logs (`F01`–`F14`); no external training data required.
2. **Formula evaluation & within-session repetition research (`O2`, `F18`/`T6`)**: Evaluated on `Jukic_2023` (back squat only) to inform formula/rep-cap selection without generalizing directly to other exercises.
3. **Population-level competition progression prior & percentile context (`O3`/`T2`, `F15`–`F16`)**: Derived from `OpenPowerlifting` (`Raw` + `SBD` starting slice), explicitly labeled as competitive-powerlifter context rather than individual gym-training forecasts.
4. **Supplementary & reference-only context (`O4`)**: `3-7RM_Strength_Test` (descriptive cross-sectional reference, $n=28$) and `Greig_2023` (study-level load–velocity `SEE%` benchmark notes only; no feature script).

**Hard exclusions:**
- No supervised individual gym-strength forecaster (`T3` blocked; no suitable longitudinal gym-log dataset exists).
- No pooling or forced common feature matrix across `OpenPowerlifting`, `Jukic_2023`, `3-7RM_Strength_Test`, and `Greig_2023` (`F27` blocked).
- No cross-model features (e.g., Model 2 readiness) inside Model 1 releases.

---

## 2. Canonical App Feature Definitions & Input Contract (`O1`)

### 2.1 Required App Inputs & Graceful Degradation
| Input tier | Fields | Fallback / degradation rule |
|---|---|---|
| **Core minimum** | `user_id`, `exercise_id`, `equipment_type` (free-weight/barbell/machine/variation), `session_date`, `set_order`, `weight_kg`, `reps` | History is strictly partitioned by `(user_id, exercise_id, equipment_type)` — never aggregate across unlike machines or variations. |
| **Optional quality flags** | `is_warmup` (bool), `body_mass_kg` (dated), `rir` (or `rpe`), `break_deload_injury_flag` | Missing `is_warmup` marks session `F02`/`F07` low-confidence; missing `body_mass_kg` nulls `F04`; missing `rir` withholds `F01` RIR-adjusted & `F07` hard sets; missing break/deload flags withhold `F14` or flag unadjusted. |

### 2.2 Canonical App Features (`F01`–`F14`)
| ID | Definition / Formula | Grain | Provisional Parameters & Limits | Group |
|---|---|---|---|---|
| **F01** | **Set e1RM:** Candidate formulas: Epley $w(1 + r/30)$ (with $r=1 \implies w$), Brzycki $w \cdot 36/(37 - r)$ ($r < 37$), Lombardi $w \cdot r^{0.10}$, Mayhew $100w / (52.2 + 41.9 e^{-0.055r})$. | Set (`S`) | Default formula **undecided** pending `O2`; provisional configurable cap `r <= 10` (not universal; sets `>10` flagged low-confidence). RIR-adjusted $r_{\text{eff}} = r + \text{RIR}$ **deferred**. | **A** (standard `F01`); **D/Deferred** (RIR-adjusted) |
| **F02** | **Session-best e1RM:** $\max$ of `F01` over working sets in session $t$ for `(exercise_id, equipment_type)`. | Exercise-session (`X`) | Excludes `is_warmup=true`; flags if all sets `r > 10` or `is_warmup` unknown. | **A** |
| **F03** | **Best-to-date & rolling-best e1RM:** Cumulative max over $(-\infty, t]$ and rolling max over $(t - w, t]$ for $w \in \{28, 90\}$ days. | Lifter-exercise (`L`) | Separate prior-only variant $(-\infty, t)$ for non-circular comparison at session $t$. Cold start on initial sessions. | **A** |
| **F04** | **Relative strength:** `F02` / `body_mass_kg` (or `F03` / `body_mass_kg`); allometric variant `e1RM / BM^0.67`. | `X` / `L` | Uses latest `body_mass_kg` on or before `session_date`; flag staleness if age exceeds configurable window. Allometric exponent unvalidated (`B`). | **A** (ratio); **B** (allometric) |
| **F05** | **Absolute strength:** Rolling-best e1RM (`F03`, kg). | `L` | Not comparable across different equipment/machines. | **A** |
| **F06** | **Repetition performance:** Max reps at load $w$; rep-PR flag (new max reps at $\ge w$); max reps at $\ge x\%$ of prior `F03`. | `S` / `X` | Effort uncalibrated without `RIR`; evaluate against prior `F03` only. | **A** |
| **F07** | **Volume load & hard sets:** $\sum (w \cdot r)$ over working sets per `X` and per exercise-week (`W`); hard sets count **deferred**. | `X` / `W` | Exclude warm-ups; never sum across unlike exercises. Hard-set `RIR`/`%1RM` threshold deferred. | **A** (volume load); **D/Deferred** (hard sets) |
| **F08** | **Relative intensity:** `weight_kg / prior_F03` per working set; session mean/max; band shares (`<60%`, `60–75%`, `75–85%`, `>85%`). | `S` / `X` | Strictly uses prior `F03` ($< t$); null if no prior baseline. | **A** |
| **F09** | **Frequency & recency:** Working exposures in trailing 7/28 days; elapsed days since prior exposure. | `W` / `L` | Requires canonical `exercise_id` + `equipment_type`. | **A** |
| **F10** | **PR indicators:** e1RM PR flag (`F02 > prior_F03`), `%` gain over prior best, days since PR, PR count in trailing 8/12 weeks. | `L` | Uses strictly prior best ($< t$); small gains may reflect day-to-day noise. | **A** |
| **F11** | **Progression rate:** Theil–Sen slope of `F02` vs elapsed days (`%/month` normalized by window median `F02`) with bootstrap CI; optional trend class (`T4`). | `L` | Requires $\ge 4$ qualifying sessions spanning $\ge 21$ days. Trend-class thresholds provisional (`B`). | **A** (slope); **B** (classes `T4`) |
| **F12** | **Consistency:** Robust CV ($\text{MAD} / \text{median}$) of `F02` over trailing $N \ge 5$ sessions; plan adherence if prescribed schedule exists. | `L` | Gym-log noise floor uncalibrated. | **B** |
| **F13** | **Short-term fluctuation:** Robust $z$-score of `F02` vs trailing rolling median (excluding $t$). | `L` | Confounded by acute fatigue (Model 2 domain). | **B** |
| **F14** | **Plateau indicator (`T5`):** Rule: no PR $\ge \delta$ over $\ge N$ sessions and $\ge T$ weeks AND $|\text{F11}| < \varepsilon$, excluding break/deload/injury spans. | `L` | **Corrected to Group B.** All parameters ($\delta, N, T, \varepsilon$) are configurable and provisional; requires break/deload/injury input or explicit unadjusted flag. | **B** |

*(Inconsistency corrections from D1: `F14` corrected from malformed `L`/unclassified to **Group B**; `F26 (Greig)` typo corrected to **`F22` (`Greig`)**; duplicate `F22` removed from Group C list; `F23` unit-dependent `Scal_dat` kept blocked/Group D for app and unit-dependent use.)*

---

## 3. Dataset-Specific Feature & Target Definitions

### 3.1 `Jukic_2023` (Primary Research — Back Squat Only)
- **Source & binding:** `datasets/progress_tracking/processed/Jukic_2023/jukic_repetition_data.csv` (Phase C run `3a5c1ff8-b2d5-4add-a711-13e231f50afd`, 2,601 rows, 46 IDs). Do **not** use `jukic_velocity_loss_analysis.csv` as primary input (it omits 27 sets: 26 `RTF90`, 1 `RTF80`, `max_rep` 2–8).
- **Candidate set grain:** `(ID, Day, Set.Type, Set, Trial)` $\to$ **276 sets** (`46 IDs × 2 Days × {RTF70, RTF80, RTF90}`, `last Rep == row count` in 276/276).
- **Pre-eligibility verification gate (before D3 eligibility lock):**
  - Observed in D1/D2: `Day.1RM` is constant across `Day 1` and `Day 2` for all 46/46 participants (`Weight / Day.1RM * 100 == Day.Perc.1RM` within `4.3e-14`), while `M1-014` (`Day` numbering and `Day.1RM` definition) remains `accepted_unknown` and `M1-002` (units) remains `accepted_unknown`.
  - Confirm `Protocol == 'RTF'` failure semantics and whether any `RTF70` sets (`Day.Perc.1RM` `62.67–70.59%`) or low-rep `RTF90` sets require sensitivity flags before locking eligibility.
- **Targets & Features:**
  - **`O2` (`T1` — e1RM Formula Evaluation):** Evaluate Epley, Brzycki, Lombardi, Mayhew on `(Weight, max_rep)` vs `Day.1RM` using **dimensionless metrics only**: relative error $(e1RM - \text{Day.1RM}) / \text{Day.1RM}$, ratio $e1RM / \text{Day.1RM}$, absolute percentage error (MAPE/MedAPE), and % limits of agreement, stratified by `Set.Type`, `Day` (`Day 1` vs `Day 2`), and rep-range bands (`<=10` vs `>10`). No kg-denominated MAE until `M1-002` is resolved.
  - **`F18` / `T6` (Reps-to-Failure vs `%1RM` Curve):** Quantiles (p10/p25/p50/p75/p90) of `max_rep` vs `Day.Perc.1RM` / `Set.Type` with participant-grouped uncertainty.
  - **`F19` / `F20` / `T9` (Group C Research-Only):** Velocity loss (`VL`), `RIGHT.GYM.MV/PV` descriptors kept separate for research only; excluded from app-oriented features.
  - **`F24` (Group D Blocked):** `QRIR`, `Qexp`, `Qreps`, `Qload` (`M1-003`/`M1-013`), `Conscientiousness`, `Emotional Stability`.

### 3.2 `3-7RM_Strength_Test` (Supplementary Cross-Sectional Reference)
- **Source & binding:** `datasets/progress_tracking/processed/3-7RM_Strength_Test/` (`exercise_performance.csv` 420 rows, `participant_profile.csv` 28 rows, `anthropometric_profile.csv` 28 rows; Phase C run `43cddb99-6b04-4213-97d6-560f98130aa2`, `v0.2.1`).
- **Scope & flagged-row rule:**
  - Preserve all 420 rows in staged output tables.
  - **Primary descriptive table (`T7`):** Compute per-exercise `F01` (candidate formulas pending `O2` default) and `F04` (`e1RM / body_mass_kg`) **excluding** the 9 `qa_flag == 'REPS_OUTSIDE_3_7'` (`reps == 8`) records; publish a **separate diagnostic summary** for those 9 flagged rows.
  - Report sample size ($n=28$: 21 male `sex_code=1`, 7 female `sex_code=2` per verified `README.txt`, `M1-017` closed) explicitly; **prohibit** population-wide normative claims.
  - **`F21` (Group C):** Descriptive cross-exercise e1RM ratios (e.g., ratio to bench press) on primary eligible rows only.
  - **`F23` / `F25` (Group D Blocked for Model 1):** `Scal_dat` 37 anthropometric fields (`M1-005` units undocumented) and `body_fat_pct` (`M1-021`, BMI-formula provenance).

### 3.3 `OpenPowerlifting` (Primary External Competition Reference)
- **Source & binding:** `datasets/progress_tracking/processed/OpenPowerlifting/` (`competition_results.csv` 4,063,068 rows; `lift_attempts.csv.gz` 14,125,985 rows; Phase C run `40f0f8a5-9def-486d-a699-c5766e20950a`, `v0.1.1`).
- **Starting slice & targets (`O3` / `T2`):**
  - Begin with **`Equipment == 'Raw'` and `Event == 'SBD'`** (`1,201,640` rows, `435,951` distinct `lifter_id`; `220,322` with $\ge 2$ distinct dates; `190,728` with $\ge 2$ dates and non-missing `Age`).
  - **Separate lift-specific targets (`T2_squat`, `T2_bench`, `T2_deadlift`):** For consecutive eligible meets $(m_t, m_{t+1})$ of the same `lifter_id` within provisional horizon $\Delta t \in [90, 548]$ days (`~3–18 months`), define $y_{\text{lift}} = \ln(\text{Best3LiftKg}_{t+1} / \text{Best3LiftKg}_t)$ where both $\text{Best3LiftKg}_t > 0$ and $\text{Best3LiftKg}_{t+1} > 0$. (`TotalKg` target deferred or secondary only).
  - **Strictly earlier-history features (`F16` at meet $t$):** Computed strictly from meets $\le t$ (never $t+1$): `Sex` (all original categories preserved, including `M`, `F`, `Mx`, without forced recoding), `Age` / `AgeClass` (evaluate age-missingness impact across strata before making `Age` mandatory), `BodyweightKg`, current `Best3*Kg`, `Best3*Kg / BodyweightKg`, prior-meet count ($\ge 0$ strictly before $t$), days since meet $t-1$ (if $\ge 1$ prior meet; null at first meet), prior lift log-change from $t-1 \to t$, prior bodyweight change, and weight-class change flag. **Never** use actual future interval $\Delta t = \text{Date}_{t+1} - \text{Date}_t$ as an input feature in production inference — if horizon conditioning is modeled in D3/Phase E, specify horizon explicitly as a query-time condition vs evaluated covariate and document it separately.
  - **Descriptive percentile context (`F15`, Group B):** Within `(Sex, Equipment, Event, AgeBand, WeightClassKg)` reference distributions for `Raw` `SBD`, reporting stratum counts and suppressing/flagging thin cells (e.g., `Sex='Mx'`).
  - **Attempt behaviour (`F17`/`T8`, Group C):** Deferred to optional research release from `lift_attempts.csv.gz`; excluded from `T2`.

### 3.4 `Greig_2023` (Reference-Only)
- **No feature script or dataset release.** Retain `F22` (`SEE%` load–velocity meta-analysis summary) strictly as descriptive documentation noting that load–velocity `SEE%` does not validate rep-based `F01` formulas (`M1-006`, `M1-007`, `M1-012`, `M1-020` preserved).

---

## 4. Consolidated Group A–D Classification

| Group | Features | Targets | Handling in D3/D4 |
|---|---|---|---|
| **Group A (Approved minimum)** | `F01` (standard formulas, cap 10 provisional), `F02`, `F03`, `F04` (ratio), `F05`, `F06`, `F07` (volume load), `F08`, `F09`, `F10`, `F11` (slope) | `T1` (`O2` eval on Jukic), `T7` (3-7RM descriptive norms) | Implement canonical app spec + Jukic `O2` + 3-7RM descriptive release |
| **Group B (Conditional / optional)** | `F04` (allometric), `F11` (classes), `F12`, `F13`, `F14` (plateau rule), `F15` (OPL percentiles), `F16` (OPL prior history), `F18` (Jukic RTF curve) | `T2` (`O3` OPL per-lift progression), `T4`/`T5` (rules), `T6` (Jukic RTF quantiles) | Implement conditioned on D3 parameter/eligibility sign-off |
| **Group C (Research / reference)** | `F17` (OPL attempt behaviour), `F19`–`F20` (Jukic velocity/RIR), `F21` (3-7RM cross-exercise ratios), `F22` (Greig `SEE%` notes) | `T8` (attempt success), `T9` (velocity loss) | Reference/research-only; excluded from app model inputs |
| **Group D (Blocked / deferred)** | `F01` RIR-adjusted (deferred), `F07` hard sets (deferred), `F23` (`Scal_dat` unit-dependent), `F24` (Jukic questionnaires/personality), `F25` (`3-7RM` `body_fat_pct`), `F26` (warm-up/rest/duration), `F27` (cross-dataset pooling) | `T3` (individual gym-strength forecast) | Strictly excluded from all feature tables & model targets |

---

## 5. Missingness, Duplicate, and Ambiguity Handling

1. **No silent imputation:** Preserve missing values as `NULL` with explicit coverage/missingness indicators (`Age`, `BodyweightKg`, `Best3*Kg`, app `is_warmup`, `body_mass_kg`).
2. **OpenPowerlifting exact & candidate duplicates:**
   - **Step 1 (Exact duplicates):** Collapse rows identical across all columns except `source_record_id` (`3,753` groups / `4,239` excess globally) into one canonical record, retaining all contributing `source_record_id` values in lineage.
   - **Step 2 (Same-date multi-record / candidate duplicates):** Group remaining records by `(lifter_id, Date, Equipment, Event)` (and separately check same `lifter_id, Date` across events). **Never** pick arbitrarily by row order. If multiple distinct rows exist on the same `Date` (e.g., multi-division entries or conflicting `Best3*Kg`/`BodyweightKg` on `193,204` candidate groups globally), mark the `(lifter_id, Date)` anchor **ambiguous/conflicted** and **withhold** it from `T2` consecutive-pair construction (while logging all raw locators and counts in `coverage_eligibility`/`lineage`).
   - **Step 3 (`Age` coverage check):** Before requiring `Age` in `T2`, D3 must verify stratum-level retention (Raw+SBD `>=2` dates drops from `220,322` to `190,728` lifters, `-13.4%`) and check whether `Age` missingness concentrates in specific years/federations.
3. **Jukic:** Preserve `Day 1` and `Day 2` separately (`M1-014`); do not drop the 27 low-rep/high-load sets absent from `correlations`.
4. **3-7RM:** Retain all 420 rows; flag and isolate the 9 `reps=8` rows (`REPS_OUTSIDE_3_7`) from primary descriptive aggregates.

---

## 6. Leakage Prevention & Source Lineage

- **Leakage controls:**
  - All rolling/historical features (`F03`, `F08`, `F10`, `F16`) use strictly prior records (`date < t`).
  - **OpenPowerlifting `T2`:** Exclude all same-meet outcome-derived fields (`TotalKg` when predicting a single lift, `Place`, `Dots`, `Wilks`, `Glossbrenner`, `Goodlift`) and all meet $t+1$ fields from predictors. Use **group-by-`lifter_id` splits** PLUS a **temporal hold-out** (earlier meet years train, later years test), noting residual `M1-019` spelling-variant risk.
  - **Jukic `O2` / `T6`:** Participant-grouped validation (`ID`) so repeated sets/days of the same participant never span train/test folds; never feed `Day.1RM` or `Day.Perc.1RM` as inputs to `F01`.
  - **App `T4`/`T5`:** Deterministic rule outputs; never train supervised models predicting rule labels from their own input series.
- **Lineage contract (aligned with Model 2 `v1.0` pattern):** Every output release records `source_run_id` (Phase C `run_id`), before/after SHA-256 of Phase C inputs, `source_record_id` / `(source_file, source_row)` locators, disposition (`retained`, `excluded_flagged`, `withheld_ambiguous`), `feature_definitions.csv`, `unresolved_issues.csv`, `transformation_log.csv`, and `release_manifest.json`.

---

## 7. Expected Output Artifacts & Mandatory Validation Criteria

### 7.1 Output Layout
- App specification artifact: `docs/feature_engineering_specifications/Model_1_Progress_Tracking/` (deterministic schema & test-vector contract).
- Dataset releases (separate directories; staged atomic write with overwrite protection):
  - `datasets/progress_tracking/features/Jukic_2023/v1.0/` (`jukic_set_e1rm_eval.csv`, `jukic_rtf_quantiles.csv`, `coverage_eligibility.csv`, `lineage.csv`, `feature_definitions.csv`, `validation_results.csv`, `unresolved_issues.csv`, `transformation_log.csv`, `release_manifest.json`)
  - `datasets/progress_tracking/features/3-7RM_Strength_Test/v1.0/` (`strength_3_7rm_features.csv`, `descriptive_norms_primary.csv`, `flagged_reps_summary.csv`, metadata/validation/manifest files)
  - `datasets/progress_tracking/features/OpenPowerlifting/v1.0/` (`opl_raw_sbd_lifter_meets.parquet` or `.csv.gz`, `opl_t2_pairs_squat.csv.gz` / `bench` / `deadlift`, `opl_percentile_reference.csv`, `coverage_eligibility.csv`, metadata/validation/manifest files)

### 7.2 Mandatory Validation Gates (D4/D5)
- `V01`: Phase C `run_id` and input SHA-256 fingerprints unchanged before and after execution.
- `V02`: Schema, data types, and exact primary-key uniqueness verified for every output table.
- `V03`: Full input-to-output record reconciliation (`retained + withheld_ambiguous + excluded_flagged == Phase C source count`).
- `V04`: Leakage & split invariants: zero `date >= t+1` predictors, zero outcome-derived fields in `T2` allowlist, zero `lifter_id`/`ID` overlap across splits.
- `V05`: Unit & provenance guards: zero kg-denominated claims on Jukic (`M1-002`), zero `body_fat_pct` or `Scal_dat` unit-dependent features (`M1-005`/`M1-021`), zero `F24`–`F27` fields.
- `V06`: Bounded manual/spot-check verification against Phase C source rows and SHA-256 manifest completeness.

---

## 8. Remaining Decisions Required Before D3

1. **Jukic `O2` pre-D3 verification check:** Confirm `RTF` failure/termination parity across all 276 sets and approve `Day 1` vs `Day 2` handling (paired repeatability vs pooled set-level table with cluster-grouped SEs) under `M1-014`.
2. **OpenPowerlifting `T2` horizon & `Age` gate:** Confirm whether `Age` will be required in the primary `Raw+SBD` `T2` release (after inspecting `Age` missingness by year/federation in D3) or retained as nullable with an `Age`-complete sensitivity slice, and confirm how `horizon_days` is handled as a query parameter vs excluded future datum.
3. **App Group B parameter defaults:** Provide provisional values (or explicit `TBD` config schema) for `F14` plateau thresholds (`δ, N, T, ε`), `F04` bodyweight staleness window, and `F11` trend-class boundaries.
4. **D3 sequencing confirmation:** Approve starting D3 with the **App Deterministic Spec + Jukic `v1.0`** (so `O2` informs `F01` default formula selection), followed by `3-7RM v1.0` and `OpenPowerlifting v1.0`.
