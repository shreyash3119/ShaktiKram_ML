# ShaktiKram Phase F — Architecture Reconciliation & Scientific Compatibility Addendum v1.0

**Date:** 2026-12-23  
**Status:** **Planning & Reconciliation Complete (Owner Preliminary Preferences Incorporated — Planning Approvals Only; Implementation NOT Authorized).** Official progress remains **20/24 milestones (83.3%)**; all 4 Phase F milestones remain open.  
**Reviewed Document:** `C:\Users\ASUS\Downloads\ShaktiKram_Phase_F_Architecture_Integration_and_Implementation_Review_v1.0.md` (Claude A, v1.0, prepared without the ML repo/docs).  
**Authoritative ML Sources:**
- [ShaktiKram_ML_Phase_F_Integration_Readiness_and_Requirements_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/integration_specifications/ShaktiKram_ML_Phase_F_Integration_Readiness_and_Requirements_v1.0.md)
- [ShaktiKram_ML_Consolidated_Phase_E_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/ShaktiKram_ML_Consolidated_Phase_E_Handoff_v1.0.md)
- [ShaktiKram_ML_Consolidated_Phase_D_App_Validation_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/ShaktiKram_ML_Consolidated_Phase_D_App_Validation_v1.0.md)
- [rfm_recal_inference_params_v1.0.json](file:///F:/Projects/ShaktiKram_ML/artifacts/model4_phase_e/run_v1.0/rfm_recal_inference_params_v1.0.json) (`SHA-256: f8520f924b88b6a39afd9b5124ac61de8ab9e8def4444b568d4425356ba0c9e3`)

---

## 1. Executive Summary

Claude A's proposed **Option C (application-native pure Dart engines + Python scientific reference, no FastAPI/inference server)** is **architecturally compatible** with all four Phase E scientific outcomes (pure-stdlib logic, zero accepted personal-use learned ML models). **Mandatory scientific corrections** are required before implementation on **7 items**: M1 e1RM rep cap (`10` low-conf flag vs hard `1–12`), M1 set ordering reconciliation, M2 non-universal `B1`/`B2` eligibility, M3 4-week→weekly target conversion & strict `groupSets` quarantine, M4 `RFM_recal` non-default restricted status & Navy separation, output-specific parity tolerances (rejecting universal `0.005`), and strict separation of legacy server rules (`plateau`, `deload`, exercise-naming weak-point suggestions, `pfs_readiness`). **Note [F]:** No Flutter web app currently exists (`D2`: web on hold); pure Dart satisfies future reuse without adding web scope now.

---

## 2. Architecture Compatibility Assessment

| Component (Claude Sec. 4, 7–9, 13–15) | Status | Required Correction / Condition |
|---|---|---|
| Option C pure Dart engines (no inference server / FastAPI) | **Compatible** | Matches verified pure-stdlib Phase D/E profile. Amends `TECHNICAL_CONTRACT.md` §11 rule 2 via `D-F02`. |
| `features/intelligence/` module + independent model engines | **Compatible** | Keep restrictions inside engines, zero cross-model required deps, zero universal scores. |
| `adapters/` + shared `exercise_type` / bodyweight helper w/ Skills | **Compatible with conditions** | Reconcile `set_order` tie-breaker (`warmup` before `working` vs `occurred_at`). |
| Typed `AnalyticResult` + closed-template insight composer | **Compatible with conditions** | Add explicit `output_class` (`measured` \| `deterministic_calc` \| `statistical_baseline` \| `formula_estimate` \| `rule_observation` \| `research_prediction`). |
| Local recompute + optional `insight_cache` (`intel:` prefix) | **Compatible** | No Supabase result tables; carry `inputs_hash`, `method_version`, `config_version` in payload. |
| Source-record-only sync + partial-sync provenance | **Compatible with conditions** | Display with `pending_changes` ONLY when existing scientific sufficiency/eligibility gates still pass; never treat incomplete history as sufficient. |
| Lazy `dataRevisionProvider` triggers + offline execution | **Compatible** | — |
| Future Flutter web reuse | **Compatible** | Pure Dart future-proofs web; no web dashboard exists yet (`D2`). |
| Python scientific reference & `shared/ml_parity/` | **Compatible with conditions** | Replace universal `0.005` tolerance with output-specific tolerances (Section 7). |

---

## 3. Mandatory Scientific Discrepancies & Corrections

| # | Area | Claude Proposal | Authoritative ML Contract | Mandatory Correction |
|---|---|---|---|---|
| **C1** | **M1 e1RM rep rule** | Hard `1–12` rep rule (matching SQL `pfs_e1rm`) | `model1_common.py`: `max_reps_cap = 10` **retains** `>10` reps with `f01_low_conf = True` (`REPS_EXCEED_PROVISIONAL_CAP`); `brzycki` undefined `reps ≥ 37`; explicit formula from `("epley", "brzycki", "lombardi", "mayhew")` (no default) | Align Dart cap to configurable `10` (low-conf flag, not silent drop unless owner explicitly requests `12` as display limit) + support all 4 formula IDs explicitly. |
| **C2** | **M1 set ordering** | Order by `occurred_at`, then `(set_type, set_number)` | Phase D adapter orders `(warmup before working, set_number, occurred_at, set_id)` → sequential `set_order` | Lock one canonical ordering rule shared between Python reference & Dart adapter (warmup-before-working matches Phase D validated fixtures). |
| **C3** | **M2 baseline scope** | `B1`/`B2` medians across `daily_checkins` | `B1`/`B2` (`b2_min_logged_outcomes=3`, `window_grid=[7,14,28]`, `staleness=7d`) evaluated ONLY on SoccerMon (`1–10`/`1–5`) & PMData (`0–10`/`0–5`) | Do NOT assume universal `B1`/`B2` eligibility for all 6 app fields. Keep `S0` abstention, inactive `S1`/`S2`, disabled `S3`, zero crosswalk. Confirm per-field eligibility & day-granularity vs `occurred_at` before M2 build. |
| **C4** | **M3 target window & `groupSets`** | `personal_targets.muscle_targets` = **4-week** set targets; keep weighted `groupSets` as display convenience | `engineer_model3_app.py` expects **weekly** `target_direct_sets_per_week`; `M01`/`M02` strictly separate (`M03` disabled) | Convert 4-week→weekly (`/ 4.0`) explicitly in adapter (preserving `mode`); label `groupSets` **"legacy display-only heuristic (NOT ML M01/M02)"** & block it from entering rules/exposure. Note `adductors` unmapped (`28/29`) on body map. |
| **C5** | **M4 `RFM_recal` default & Navy** | `RFM_recal` as default; keep Navy labelled (`D-F12`) | `RFM_recal` is **restricted provisional personal use** (requires `sex`, `waist_cm`, `height_cm`, `age ∈ [18,59]`, US-adult DXA disclosure); Navy unvalidated & `neck` unsupported | Do **NOT** make `RFM_recal` an unrestricted default; retain Navy only as a clearly separated legacy user-entered historical record (never an ML-endorsed estimator). Correct `"waist exists"` note: enum exists, **`0` real rows**. |
| **C6** | **Parity tolerance (`D-F18`)** | Universal `0.005` tolerance | Exact arithmetic + categorical/reason-code invariance | Use output-specific tolerances (Section 7); exact match for rule IDs, reason codes, availability, eligibility, disclosures. |
| **C7** | **Legacy rules (`D-F10`/`11`/`13`)** | Potentially keep as labelled reminders | `plateau`, `deload`, exercise-naming weak-point suggestions, `pfs_readiness` NOT ML-supported | Retire OR strictly quarantine outside `features/intelligence` (never under ML/Intelligence name). |

---

## 4. Model-Specific Compatibility Notes

- **M1:** Core weighted `e1RM`/PRs/vol/intensity/rel-strength/Theil-Sen (`min_sessions=4`, `min_span=21d`, `window=90d`) **compatible** after **C1/C2**. Server `personal_records` remain stored facts; Dart causal PR check must run in shadow parity. `exercise_type` missing on `151/151` legacy rows → confirmation marker (`D-F07`) mandatory; unknown never silently weighted. `O3` HGBT remains research-only.
- **M2:** **Blocked on questionnaire contract (`D-F09`) + `D-E14`.** `daily_checkins` has `local_date` only (`created_at` = first-sync server time). Confirm whether day-granularity suffices or additive `occurred_at` is desired. Preserve `M2-PMD-003`, `last_sleep_duration`/`_h` note, and `SoccerMon_day_fatigue` `"secondary"` metadata correction.
- **M3:** App-native `exercise_muscles` (`151/151`, `154` primary, `283` secondary, `0` indirect) is a **reasonable Phase F authority** (`D-F06`) **subject to semantic verification**: confirm `primary → direct`, `secondary → indirect`, `29` muscles → `13` body-map groups (`adductors` gap), partial-exposure retention, `1–5 → weak/average/strong` crosswalk, `R1>R2>R3>R4>R5>R6`, global break `affected_app_region_id=""`, and **C4**. External catalogue exact match remains `20/151`.
- **M4:** `BMI`/weight trends **compatible**. `RFM_recal` frozen artifact verified (`f8520f924b88b6a3...`: `intercept=2.9251833063596955`, `slope=0.8734811786805023`, `q_hat=5.66511082102776 pp`). **Blocked on `sex` (`D-F08`), real `waist_cm` (`0` rows), and `height_cm` `172→174 cm` verification** for live BF%/WHtR validation. Preserve `M4-032`/`M4-033`, `FFM ≠ muscle`, and abstention when any mandatory input is missing.

---

## 5. Insights Replacement Assessment

Shadow mode → per-family cutover → closed vetted templates → fixed priority order (safety → sufficiency → restrictions → observations) → deterministic dedupe → guarded failure isolation → non-ML briefing retention (plan, supplements, hydration, nutrition, steps, goals, streak) is **well-designed and proportional** — zero unnecessary overhead. Ensure **shadow comparison flags** any legacy server rule (`plateau`, `deload`, `pfs_weak_point_suggestions`, `pfs_readiness`) so none re-enter under the new `InsightCard` contract.

---

## 6. Architecture Decision Register Review (`D-F01`–`D-F20` — Owner Addendum Incorporated)

*All approvals below are **planning approvals only** and do **not** authorize implementation, override frozen scientific contracts (`C1–C7`), or waive unresolved licence/data-eligibility gates.*

### 6.1 Approved in Principle (15 Decisions — Scientifically Compatible w/ Noted Conditions)

| ID | Owner Preference | Scientific Compat. & Minimum Required Guardrail |
|---|---|---|
| `D-F01` | Shadow execution + gradual per-family Insights replacement | Compatible. Legacy unsupported rules must never re-enter new `InsightCard` templates (**C7**). |
| `D-F02` | Option C — pure Dart engines + Python reference (no FastAPI) | Compatible. Amends `TECHNICAL_CONTRACT.md` §11 rule 2. |
| `D-F03` | Shared `features/intelligence` module w/ independent pure Dart engines | Compatible. Include `output_class` field; zero universal scores. |
| `D-F04` | Reuse compatible calculations; retire duplicates post-validation | Compatible. Avoid parallel formula divergence during shadow. |
| `D-F05` | Local recompute + optional warm `insight_cache` (no Supabase result tables) | Compatible. Store `inputs_hash`, `method_version`, `config_version` inside JSON payload. |
| `D-F07` | Explicit `exercise_type` confirmation; unknown stays unknown | Compatible. Never treat legacy default `weighted` as verified. |
| `D-F10` | **Option B:** Replace automated readiness & deload insights; retain manual planning | Compatible. **Retire** `pfs_readiness` levels & `pfs_deload_signals` automated insights. **Preserve** manual deload scheduling (`deload_periods`), rest planning (`schedule_entries.is_rest_day`), and manual training adjustments. M2 emits historical recovery observations only when `D-F09` & sufficiency pass; zero readiness scores, medical advice, or injury predictions. |
| `D-F11` | Retire unsupported automatic weak-point exercise suggestions | Compatible (`pfs_weak_point_suggestions` removed from Insights). |
| `D-F12` | **Option A:** `RFM_recal` as sole new automatic BF% estimator (eligible only) | Compatible **with strict guards**: stop generating new automatic Navy estimates post-cutover; **preserve** historical Navy & manual BF% records with original `method`/provenance; **never merge different methods into one comparable trend**; preserve eligible derived `FM`/`FFM` (`FFM ≠ muscle`); keep frozen `RFM_recal` params, mandatory `sex`/`waist`/`height`/`age ∈ [18,59]` abstention, US-adult DXA/`M4-032`/`M4-033` disclosures. Owner preference does **not** enable `RFM_recal` while inputs/disclosures remain unresolved. |
| `D-F13` | Supported Theil–Sen trends; retire unsupported `plateau` label | Compatible. Apply **C1** (`max_reps_cap = 10` low-conf flag unless owner separately sets display cap `12`) & **C2** (canonical sequential `set_order`). |
| `D-F14` | Lazy, event-specific execution & invalidation | Compatible. |
| `D-F15` | Sync source records only (not derived results) by default | Compatible. Partial-sync provenance allowed only when eligibility gates still pass. |
| `D-F16` | Fixed priority classes; no arbitrary scores or combined probabilities | Compatible. |
| `D-F17` | Reuse existing app screens, components & approved designs | Compatible. Add disclosure info sheets & abstention states. |
| `D-F20` | Validate & approve each feature family before replacing legacy source | Compatible. |

### 6.2 Conditional Decisions (5 Decisions — Focused Remaining Analysis)

| ID | Conditional Approval | Exact Conflict / Open Requirement | Minimum Required Resolution Before Implementation |
|---|---|---|---|
| **`D-F06`** | Native app muscle mapping authority (`exercise_muscles`, `151/151`) | Schema has **4-week** `personal_targets.muscle_targets` vs ML weekly target; Dart `groupSets` merges `direct + 0.5*supporting` (`M03` disabled); `adductors` unmapped (`28/29`) on body map; `0` `indirect` rows in DB (`primary: 154`, `secondary: 283`). | Complete semantic audit: confirm `primary → direct` & `secondary → indirect`, explicit `/4.0` target conversion (preserving `mode`), strict quarantine of `groupSets` as legacy display-only heuristic (**C4**), `1–5 → 3-tier` rating crosswalk, global break `""`, and `adductors` text-only handling. |
| **`D-F08`** | Optional profile `sex` input for `RFM_recal` | `sex` absent in `profile_versions`; `RFM_recal` requires binary `M → 0, F → 1` (`age ∈ [18,59]`, `waist_cm > 0`, `height_cm > 0`). Also `height_cm` shifted `172.0 → 174.0 cm`. | Choose storage (`profile_versions.preferences` jsonb vs additive V7 column) allowing only `M`/`F`/null (never imputed), keep `waist_cm` logging optional, and verify `height_cm`. Real-data `RFM_recal` validation stays pending until real `sex` + `waist` exist. |
| **`D-F09`** | Recovery questionnaire compatibility | App `daily_checkins` uses `1–5` (mixed polarity), has no `readiness` field, and stores `local_date` only (`created_at` = first-sync server time) — incompatible with SoccerMon (`1–10`/`1–5`) & PMData (`0–10`/`0–5`). | Define per-field eligibility (do **not** assume universal `B1`/`B2` — **C3**), confirm day-granularity vs additive `occurred_at`/`tz_offset_minutes`, enforce `S0` abstention, inactive `S1`/`S2`, disabled `S3`, zero crosswalk, `D-E14` licence check, `last_sleep_duration`/`_h` note, & `SoccerMon_day_fatigue` `"secondary"` metadata note. |
| **`D-F18`** | Scientific parity strategy | Claude proposed universal `0.005` tolerance (**C6**). | Adopt **output-specific tolerances** (Section 7): `≤ 1e-6` exact arithmetic, `≤ 1e-4` Theil-Sen slopes, **exact match** for rule IDs, reason codes, availability, eligibility, disclosures & `SHA-256`; reuse `shaktikram_real_v1.0/` golden fixture. |
| **`D-F19`** | Agent responsibilities (`Claude A` / `Antigravity` / `Claude B` / `Codex`) | Shared `shared/ml_parity/**` & Skills V7 migration boundaries need non-overlap confirmation. | Confirm exclusive directory ownership (Antigravity: Python ref + `shared/ml_parity/**`; Claude A: `adapters/`, `insights/`, `data/`, `presentation/`, sync/schema/V7/router; Claude B: pure Dart `engine/**`; Codex: vector loader & config tests only) & final workload phasing. |

### 6.3 Legacy Source Separation Under `D-F10` (Retire vs Preserve)

- **Legacy automated insight sources to retire (post-shadow, `D-F20`):** `pfs_readiness` automated levels, `pfs_deload_signals` automated banners, `calc_trend` `plateau` label, `pfs_weak_point_suggestions` exercise naming, and automatic new Navy BF% generation (`D-F12`).
- **Unrelated manual / non-ML functionality to preserve:** `deload_periods` manual deload scheduling, `schedule_entries.is_rest_day` rest planning, manual workout planning/adjustments, non-ML daily briefing sections (plan, supplements, hydration, nutrition, steps, goals, streak), `personal_records` stored facts, and historical Navy/manual BF% entries (labelled separately, never pooled into `RFM_recal` trends).

---

## 7. Required Future Parity Deliverables *(Not Generated Yet)*

Future owner: **Antigravity** (Python exporter/vectors) + **Codex** (loader harness) → `shared/ml_parity/{m1,m2,m3,m4}/` using `{function, cases[{name, input, expect}]}` plus de-identified `datasets/app_validation/shaktikram_real_v1.0/` golden fixture:
- **Exact arithmetic (`≤ 1e-6` abs/rel):** `e1RM` (all 4 formulas + `brzycki` `<37`), `f04_rel_strength`, `f07`, `BMI`, `WHtR`, `RFM_recal` (full-precision coeffs + `±5.665111 pp`), `FM`/`FFM` (`FM+FFM == weight_kg`), `M2` `B1`/`B2` medians, `M01`/`M02` set counts.
- **Statistical slope (`≤ 1e-4`):** Theil-Sen slopes (`4` sess / `21d` / `90d`).
- **Exact match (zero tolerance):** rule IDs (`R1–R6`), `evidence_tier`, `recommendation_eligible`, `reason_codes`, `availability`, `f01_low_conf`, abstentions, disclosures, `SHA-256` artifact checksums (`f8520f924b88b6a3...`).
- **Operational cases:** warm-up separation, sequential `set_order`, multi-session same-date, unknown `exercise_type`, partial muscle map, global break `""`, offline zero-network run, partial-sync provenance.

---

## 8. Licensing & Deployment Gates (Unresolved — Owner Approval Alone Does NOT Waive Licences)

Distinguish **engineering readiness**, **scientific eligibility**, **licence permission**, **owner approval**, and **deployment readiness**:
- **Blocked / gated:** `DM1-12` (M1 `O3` research-only), `D-E14` (`PMData CC BY-NC 4.0` commercial block; `SoccerMon` confirmation pending), `M3-012` (catalogue MIT notice if used), `M4-032`/`M4-033` (US-adult DXA, `RIDRETH3=6`, `FFM ≠ muscle` disclosures), `M2-PMD-003`, `M1-014`/`M1-002`, `M3-013`, **off-machine backup confirmation**.
- **Never ship in app:** M1 competition `HGBT` `.joblib`, non-frozen artifacts, unresolved `CC BY-NC` assets in any public/commercial build.

---

## 9. Status of Original 16 Questions for Main Claude

| # | Topic | Status | Remaining Action for Claude |
|---|---|---|---|
| 1 | Overlap w/ existing `e1RM`/`readiness`/`MuscleExposureMapper` | Answered adequately | Apply **C1/C4/C5** |
| 2 | Execution option A/B/C | Answered adequately | Option C pending `D-F02` |
| 3 | Dart port location & parity | Answered adequately | Apply **C6** tolerances |
| 4 | Local SQLite cache vs recompute | Answered adequately | Confirm `inputs_hash` JSON payload key |
| 5 | Supabase storage / views | Answered adequately | — |
| 6 | Riverpod/repository attachment | Answered adequately | — |
| 7 | Event hooks / invalidation | Answered adequately | Confirm edit/delete invalidates downstream `4w`/`8w`/`90d` windows |
| 8 | Flutter web parity | Answered adequately | Web on hold (`D2`); pure Dart future-proofs |
| 9 | UI disclosure / abstention placement | Partially answered | Specify exact copy/placement for `RFM_recal` (`M4-032`/`033`), `O2` spread, `R2` suppression |
| 10 | Minimal migrations (V7) | Partially answered | Confirm `exercises.exercise_type` confirm marker + `profile_versions.sex` + optional `daily_checkins.occurred_at` w/ Skills V7 |
| 11 | M3 native vs catalogue | Answered adequately | Verify **C4** semantics (`primary/secondary`, `4w→1w`, `adductors`) |
| 12 | Conflicts w/ `api_readiness`/`MuscleExposureMapper` | Partially answered | Confirm `groupSets` quarantined from ML `M01`/`M02` + `api_readiness`/`deload` disposition |
| 13 | Offline conflict edit invalidation | Answered adequately | — |
| 14 | FastAPI necessity | Answered adequately | Omit FastAPI |
| 15 | Incremental sequence | Answered adequately | — |
| 16 | Agent file ownership | Answered adequately | Confirm `shared/ml_parity/**` + Skills V7 non-overlap |

**Documents to supply to Claude A to close §24:** (1) [ShaktiKram_ML_Phase_F_Integration_Readiness_and_Requirements_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/integration_specifications/ShaktiKram_ML_Phase_F_Integration_Readiness_and_Requirements_v1.0.md), (2) [rfm_recal_inference_params_v1.0.json](file:///F:/Projects/ShaktiKram_ML/artifacts/model4_phase_e/run_v1.0/rfm_recal_inference_params_v1.0.json) (path + SHA-256 above), and (3) this addendum.

---

## 10. Recommended Implementation Sequence & Agent Ownership *(Planning Only)*

1. Owner closes `D-F01`–`D-F20` + licence/backup review; supply 3 docs above to Claude A.
2. Antigravity exports `shared/ml_parity/**` golden vectors (M1/M4 first, then M3, M2).
3. **Claude A:** V7 coordination w/ Skills (`exercise_type` confirm marker, optional `sex`, optional `occurred_at`), `adapters/`, `insights/`, UI disclosures, shadow/cutover wiring, special-care files (sync/schema/router).
4. **Claude B:** pure Dart `features/intelligence/engine/**` (no Flutter imports), starting with **M1 & M4** in parallel → **M3** (post-`C4` audit) → **M2** (post-`C3` contract).
5. **Codex:** mechanical vector loader, JSON-to-const config loaders, fixture tests.
6. Shadow run on `reconciled.db` copy → parity pass → owner signs each family cutover (`D-F20`).

---

## 11. Remaining Requirements for Final Pre-Implementation Approval

*(Do not reopen the 15 decisions already approved in principle unless a verified scientific conflict arises.)*

1. Finalize the **5 conditional decisions**: **`D-F06`** (native muscle mapping semantic audit + **C4**), **`D-F08`** (`profile_versions.sex` storage & `M`/`F`/null contract), **`D-F09`** (per-field `daily_checkins` eligibility + day-granularity vs `occurred_at`), **`D-F18`** (output-specific parity tolerances — **C6**), and **`D-F19`** (exclusive file ownership + Skills V7 non-overlap).
2. Confirm **M1** `>10`-rep policy (`low_conf` retained under `max_reps_cap=10` vs display cap `12`), **M4** `height_cm` (`172.0` vs `174.0 cm`), and `RFM_recal`/M1/M2 UI disclosure copy.
3. Resolve **`DM1-12` / `D-E14` / `M3-012` licences** and verify **off-machine backup** before enabling gated features or beginning implementation.
4. Supply Claude A with `ShaktiKram_ML_Phase_F_Integration_Readiness_and_Requirements_v1.0.md`, `rfm_recal_inference_params_v1.0.json` metadata (`SHA-256` above), and this updated addendum to close Claude §24.


---

# 12. Final Pre-Implementation Contract Freeze (Revision R2 — `2026-12-23`)

> **Status:** **Pre-Implementation Contract Freeze — NOT Implementation Authorization.** Official progress remains **20/24 (83.3%)**. All 4 Phase F milestones remain open. Supersedes earlier R1 conflicts (`(1).md`, R.13/R.14 authoritative over earlier R sections; frozen ML scientific contracts authoritative over all drafts).

## 12.1 Final Owner Decision Register (`OD-01`–`OD-10`) & `D-F01`–`D-F20` Status

- **`D-F01`–`D-F05`, `D-F07`, `D-F10` (Option B), `D-F11`, `D-F12` (Option A), `D-F13`–`D-F17`, `D-F20`:** Preserved **Approved in Principle** (planning only; see §6.1).
- **`D-F06`:** **Conditional** (pending Antigravity semantic audit on fresh export — **T03**).
- **`D-F08`:** **Frozen (`OD-07`/`OD-08`/`OD-09`)** — `profile_versions.preferences.sex` (`"M"|"F"|null`, no imputation); current height `174 cm` (historical `172 cm` preserved causally); optional `waist_cm` logging enabled.
- **`D-F09`:** **Frozen for v1 scope (`OD-03`/`OD-04`/`OD-05`)** — descriptive-only check-ins, additive `occurred_at`+`tz_offset_minutes` for new rows only, readiness dial replaced by descriptive check-in summary; M2 baselines remain disabled/abstained.
- **`D-F18`:** **Frozen (`T05`)** — output-specific tolerances + sibling manifest format.
- **`D-F19`:** **Frozen (`T08`)** — exclusive ownership w/ new **`IT-03a`** split before parallel `IT-04`/`IT-05`.

| Owner ID | Frozen Decision | Key Scientific Guardrail |
|---|---|---|
| `OD-01` | Display eligible e1RM `>10` reps w/ `Low confidence` label | Keep `f01_low_conf=True`, Brzycki `<37`; **NO 12-rep cap** |
| `OD-02` | Epley = default **display** formula only | Explicit formula ID required in engine; never claim Epley is superior/authoritative |
| `OD-03` | Actual observation timestamp for future check-ins | Canonical `occurred_at` + `tz_offset_minutes` (**T01**); historical rows stay `null`, never backfilled |
| `OD-04` | Retain current check-in fields as **descriptive-only** | No questionnaire redesign now; M2 `B1`/`B2` disabled/abstained; `S0` abstain, `S1`/`S2` inactive, `S3` disabled |
| `OD-05` | Replace automated readiness dial w/ descriptive check-in summary | Zero readiness %, level, score, or auto-deload; manual rest/deload/planning unchanged |
| `OD-06` | Include `adductors` in authoritative exposure & coverage | Explicit `no_body_map_shape: true` (`exposure_only`); not drawn on body map, never dropped/unmapped |
| `OD-07` | Optional `profile_versions.preferences.sex` JSON | Allowed: `"M"`, `"F"`, or absent/`null`; zero migration; never defaulted/imputed |
| `OD-08` | Confirm `174 cm` as current height | Historical `172 cm` (`2026-09-01`) preserved untouched; causal profile selection (`174 cm` from `2026-12-09`) |
| `OD-09` | Enable optional `waist_cm` logging | Missing waist keeps `RFM_recal`/`WHtR` abstained; never fabricated |
| `OD-10` | **Off-machine backup UNVERIFIED (OPEN)** | **NO migration execution permitted until verified** |

## 12.2 Resolutions to Technical Contracts (`T01`–`T08`)

| ID | Status | Frozen Contract / Resolution |
|---|---|---|
| **`T01`** | **Resolved & Frozen** | **Canonical recovery timestamp:** `daily_checkins.occurred_at` (`timestamptz`, UTC ISO-8601, nullable) + `daily_checkins.tz_offset_minutes` (`smallint`, nullable). Matches `sets`/`workout_sessions`/`body_measurements`/`pain_entries`. **No duplicate `observed_at` column.** First-sync `created_at` is **never** observation time. Historical rows remain `null` (day-resolution via `local_date`, never backfilled). **`questionnaire_version` deferred** until future questionnaire redesign (`OD-04`). |
| **`T02`** | **Resolved & Frozen** | **Unified `AnalyticResult` envelope** (5 orthogonal axes — never collapsed): (1) **`availability_status`**: `available \| limited \| insufficient \| abstained \| disabled \| unavailable` (`unavailable`=checksum/runtime/NaN-Inf; `disabled`=policy off; `abstained`=missing mandatory input or out-of-range; `insufficient`=below history support; `limited`=valid w/ caveats e.g. `f01_low_conf`/aging/`pending_changes`); (2) **`output_class`**: `measured \| deterministic_calc \| statistical_baseline \| formula_estimate \| rule_observation \| research_prediction`; (3) **`scientific_eligibility`**: `personal_deterministic \| personal_provisional_restricted \| personal_baseline \| descriptive_only \| research_only`; (4) **`evidence_tier`** + **`recommendation_eligible`** (bool; `false` outside eligible M3 `R5`); (5) **`deployment_flags`**: `{implemented, eligible, licence_ok, active}` (4 separate booleans; UI renders value only when all required flags pass). Carries model-native **`uncertainty`** (never one score), `reason_codes[]`, `restriction_codes[]`, `disclosure_ids[]`, `method_id`/`method_version`/`config_version`, `provenance` (`inputs_hash`, `pending_changes`, `last_full_sync`, `artifact_sha256`). Partial-sync display allowed only if local sufficiency/eligibility gates pass. |
| **`T03`** | **Conditional (Audit Pending)** | Native `exercise_muscles` (`151/151`, `154` primary, `283` secondary, `0` indirect) remains **specified, NOT verified**. Gate requires Antigravity audit script on fresh export checking all 9 `R.6` criteria (`primary→M01 direct`, `secondary→M02 indirect`, `29` muscles/`13` body-map groups, duplicate-role absence, sub-head→group consistency, custom/override provenance, `abductors→glutes` review, `adductors` `exposure_only` per `OD-06`, `/4.0` target test, `groupSets` quarantined, `1–5→3-tier` crosswalk, global break `""`, `R1>R2>R3>R4>R5>R6`). |
| **`T04`** | **Resolved & Frozen** | **Shared contracts frozen before parallel engines (`IT-03a`):** normalized input structs, `AnalyticResult` envelope (`T02`), config interfaces, shared reason/disclosure enums, versioning, byte-based SHA-256 checksum verifier, pure date/window/median/Theil-Sen helpers (Dart imports limited to `dart:core/math/convert` + `package:crypto`). No Dart code written here. |
| **`T05`** | **Resolved & Frozen** | **Output-specific parity (`D-F18`):** `M1` e1RM/vol/intensity/rel-strength & `M4` BMI/WHtR/RFM/`FM`/`FFM`/`q_hat` & `M2` medians (when eligible): `max(1e-6, 1e-6 * \|expected\|)` (`FM+FFM == weight_kg` within `1e-9`); `M1` Theil-Sen: `abs_tol = 1e-4` (declared unit); `M3` `M01`/`M02` set counts: **exact int** (`/4.0` target: `1e-9`). **Exact match (zero tol):** rule IDs, `evidence_tier`, `recommendation_eligible`, `reason_codes`, `availability_status`, `output_class`, `scientific_eligibility`, `f01_low_conf`, abstentions, `disclosure_ids`, `SHA-256`, ints/bools/dates; zero `NaN`/`Infinity`. Fixtures: `shared/ml_parity/<model>/<output>.json` (`{function, cases:[{name,input,expect}]}`) + sibling `manifest.json` (`.sha256`: schema/model/output/method/config versions, `tolerance`, `source_script_sha256`, `generated_by:"python_reference"`). |
| **`T06`** | **Resolved & Frozen** | **Minimum additive Supabase changes (ZERO local schema bump; Intelligence does NOT claim Skills V7):** (1) `exercises.type_confirmed_at timestamptz` (nullable); (2) `daily_checkins.occurred_at timestamptz` + `tz_offset_minutes smallint` (nullable; **no** `questionnaire_version`). `profile_versions.preferences.sex` needs **no migration**. Pre-migration checks required from Claude A: live `migrations/` max timestamp (incl. `20261215000100_exercise_types` & Skills equipment migration), `pfs_attach` pull compatibility, old-app tolerance of missing/null columns, Skills V7 untouched. **Blocked from execution until `OD-10` backup verified.** |
| **`T07`** | **Resolved & Frozen (Copy Locked)** | **Corrected disclosure wording:** (a) **M1:** Epley = default display only; `Low confidence (>10 reps)` badge (`OD-01`); spread text: *"Different formulas give different estimates. The spread shows how much they disagree, not how accurate they are."* (b) **M4 `DIS-RFM`:** *"Provisional estimate from height, waist and sex using a recalibrated Relative Fat Mass formula built on US adults aged 18–59 measured by DXA. Not validated for Indian/South Asian populations; no correction applied. Personal tracking only."* **`DIS-RANGE`:** *"Nominal 90% range (~±5.7 percentage points) on US DXA calibration data. Actual accuracy may be lower for your body and population; this is not a guarantee."* State **scale weight ≠ DXA mass**, **`FM`/`FFM` estimated**, **`FFM` includes muscle, bone, organs & water — NOT skeletal muscle**. (c) **M2:** *"Summary of what you logged — not a readiness score, medical advice, or injury prediction."* (d) **M3 `R2`:** *"Not enough mapped or logged data for this muscle yet. No recommendation shown."* (`adductors`: *"Tracked for exposure — not shown on body map"*). |
| **`T08`** | **Resolved & Frozen** | **Revised `IT-00`–`IT-13`:** insert **`IT-03a`** (`engine/common/**` contracts/math, Claude B) *before* parallel **`IT-04` (M1)** & **`IT-05` (M4)** (separate bounded sessions to prevent token-limit failures). **`IT-08` (M2)** = **disabled/abstention stub contracts ONLY** (`OD-04`, low priority). Exclusive ownership preserved: Antigravity (`shared/ml_parity/**`, `assets/intelligence/*.json`, Python ref, `D-F06` audit), Claude A (`adapters/`, `data/`, `insights/`, `presentation/`, UI, `schema.dart`/`entities.dart`, migrations, sync/router), Claude B (pure Dart `engine/**`), Codex (`IT-06` harness/purity/checksum tests). |

## 12.3 Exact `IT-02` Deliverables (After Authorization Only — Not Generated Yet)

`shared/ml_parity/{m1,m2,m3,m4}/*.json` + sibling `manifest.json` (`.sha256`), `shared/ml_parity/real_data/` (de-identified `shaktikram_real_v1.0/` golden set), `assets/intelligence/rfm_recal_inference_params_v1.0.json` (`.sha256`: `f8520f924b88b6a3...`), `assets/intelligence/method_registry_v1.0.json`, `assets/intelligence/restriction_config_v1.0.json`, and the `D-F06` native muscle mapping audit script.

## 12.4 Consolidated Licensing & Deployment Gate Register

*(Owner acceptance never waives licence permission.)*

| Gate / ID | Component | Type | Eng. OK? | Personal Active? | Redist./Comm.? | Remaining Requirement |
|---|---|---|---|---|---|---|
| `DM1-12` | M1 `O3` HGBT `.joblib` | Licensing / Sci | No (research only) | **No** | **No** | Legal review; never ship in app |
| `M1-014`/`M1-002` | M1 `Jukic` `O2` | Scientific | N/A | **No** | **No** | Remains excluded |
| `D-E14` / `PMData` | M2 PMData-trained artifacts | Licensing | Stub only (`OD-04`) | **No** | **Blocked (`CC BY-NC 4.0`)** | Legal review |
| `D-E14` / `SoccerMon` | M2 SoccerMon-trained artifacts | Licensing | Stub only (`OD-04`) | **No** | **Pending** | Licence confirmation |
| `M2-PMD-003` | M2 PMData zero semantics | Scientific | Stub only | **No** | **No** | Unresolved |
| `M3-012` | M3 catalogue / MIT notice | Licensing | Yes | Conditional | Preserve notice | Include MIT notice if catalogue used |
| `M3-013` | M3 `M16` optimal volume | Scientific | **Blocked** | **No** | **No** | Pelland absent |
| `D-F06` audit | M3 native mapping authority | Data / Sci | Yes (after `IT-02`) | **Pending audit** | Pending | Run 9-check audit script |
| `M4-032`/`M4-033` | M4 `RFM_recal` | Sci / Disclosure | Yes | Conditional (needs `sex`, `waist`, disclosures) | Disclose | Real-data BF% check once `waist` logged |
| `OD-10` Backup | All migrations | Operational | **Blocks migrations** | — | — | Verify off-machine backup |

## 12.5 Final Dependency Sequence & First Authorized Tasks

`IT-00 (owner sign-offs) + IT-01 (Claude A contract doc) || IT-02 (Antigravity fixtures/registry/audit)` → **`IT-03a` (Claude B `engine/common`) || `IT-03` (Claude A adapters) || `IT-06` (Codex harness) || `IT-09` (Claude A migration drafts — NO execution until `OD-10`!)** → **`IT-04` (M1) || `IT-05` (M4)** → `IT-07` (M3, post-`D-F06` audit) || `IT-08` (M2 stub) → `IT-10` (composer + disclosures) → `IT-11` (shadow + per-family UI) → `IT-12` (shadow real-data verify) → `IT-13` (owner-approved legacy retirement).

## 12.6 Final Pre-Implementation Acceptance Checklist

- [x] `OD-01`–`OD-10` & `D-F01`–`D-F20` reconciled and frozen (planning-only).
- [x] `T01`, `T02`, `T04`, `T05`, `T06`, `T07`, `T08` resolved; `T03` explicitly **conditional** pending `D-F06` audit script.
- [x] `RFM_recal` artifact SHA-256 verified (`f8520f924b88b6a39afd9b5124ac61de8ab9e8def4444b568d4425356ba0c9e3`).
- [ ] **`OD-10` off-machine backup verified** (mandatory before any Supabase migration execution).
- [ ] **Explicit owner implementation authorization** issued per task ID (start with **`IT-01` + `IT-02`**).

---

# 13. IT-02 R1 Targeted Scientific Reference Corrections (`v1.1`, `2026-12-23`)

- **Package:** `handoff/SKX_Phase_F_IT02_Scientific_Reference_v1.1.zip` (`.sha256` verified; original `v1.0` preserved untouched; filename `method_registry_v1.0.json` kept with internal `schema_version: "skx_method_registry_v1.1"` for zero breaking change to `IT-03a`/`IT-06`).
- **Registry additions (`11 → 19` entries, additive only):** M1 `f02_session_best_e1rm_kg`, `f03_f05_f06_f10_personal_records`, `f07_session_volume_load_kg`, `f08_relative_intensity`, `f09_exposure_frequency` (grouped `f07_volume_f08_intensity_f09_freq` kept as alias); M3 `m05_m06_frequency_diversity`, `m07_m08_delta_consistency`, `m13_m14_context_sufficiency`.
- **Fixture additions (`67 → 88` cases):** M1 `35 → 41` (PRs/vol/intensity/freq, equipment isolation, negative Theil-Sen slope, 90d cutoff & insufficient post-filter); M2 `7 → 13` (all 6 check-in causality boundaries); M3 `9 → 15` (real `evaluate_model3_rules()` outputs for `R1`, `R2`, `R3` annotation, `R4`, `R5`, `R6`, `R1+R2+R3+R4` conflict — noting `R3` emits `BREAK_CONTEXT_ACTIVE`/`UNLOGGED_GAP_OBSERVED` while `primary_rule_id` selects `R1→R2→R4→R5→R6`); M4 `16 → 19` (explicit `WHtR` available when `sex=null`, abstains on missing `waist`/`height`, `RFM` independently abstains on missing `sex`).
- **Frozen historical check-in causality rule:** `occurred_at != null` → eligible iff `occurred_at <= as_of_utc` (`tz_offset_minutes` preserves local day); `occurred_at == null` → eligible iff `as_of_local_date > record.local_date` (strictly later local day; same-day & future excluded; `created_at` never used).
- **Age consistency (`21` vs `22`):** `real_profile_versions.csv` contains two actual DOB years (`pv_01` effective `2026-09-01`, `172.0 cm` = age `22` at `2026-12-09`, causally active for `2026-11-10` & `2026-11-17` logs; `pv_02` effective `2026-12-09T09:59:13Z`, `174.0 cm` = age `21`). Neither modified; valid age-22 unit cases kept.
- **Manifest-count reconciliation:** `package_manifest.json` excludes itself and its `.sha256` sidecar (`v1.0`: `43` listed + `2` = **`45`** ZIP entries; `v1.1`: `44` listed + `2` = **`46`** ZIP entries).
- **Remaining gates:** `D-F06` remains `CONDITIONAL_STRUCTURAL_PASS_SEMANTIC_REVIEW_REQUIRED`; `OD-10` backup, `DM1-12`/`D-E14`/`M3-012` licences, `M4-032`/`033`, `D-F07`/`D-F08` unchanged. Official progress: **20/24 (83.3%)**.
