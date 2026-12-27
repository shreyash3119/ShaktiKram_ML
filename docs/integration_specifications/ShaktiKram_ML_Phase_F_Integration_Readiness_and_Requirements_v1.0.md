# ShaktiKram ML — Phase F Integration Readiness & Requirements v1.0

**Date:** 2026-12-23  
**Status:** **ML-Side Phase F Planning & Integration Readiness Complete — Architecture Review Pending (Main Claude Account). Integration Implementation NOT Started.**  
**Official Project Progress:** **20/24 milestones (83.3%)** *(Phases A–E formally closed across Models 1–4. Phase F planning adds zero milestones; all 4 Phase F milestones remain open).*  
**Combined ML Architecture Spec:** No separate Claude combined ML architecture file exists under `docs/model_development_specifications/` (recorded as **pending**; reconciled directly from verified Phase D/E handoffs).

**Primary Authority Sources (preserved untouched):**
- [ShaktiKram_ML_Consolidated_Phase_E_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/ShaktiKram_ML_Consolidated_Phase_E_Handoff_v1.0.md)
- [ShaktiKram_ML_Consolidated_Phase_D_App_Validation_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/ShaktiKram_ML_Consolidated_Phase_D_App_Validation_v1.0.md)
- [phase_d_app_validation_summary.json](file:///F:/Projects/ShaktiKram_ML/artifacts/phase_d_app_validation/run_v1.0/phase_d_app_validation_summary.json) (`.sha256` MATCH)
- Model-specific Phase D & E handoffs (`M1`–`M4`), frozen protocols, and issue registers (`96` tracked items across `M1`–`M4`).

**Strict Boundary:** This document specifies **ML-side requirements, constraints, dependencies, and alternatives only**. It does **not** finalize Flutter/web/Supabase architecture, Dart classes, database schemas, APIs, or deployment decisions.

---

## 1. Complete Integration Feature Inventory

Labels: `READY` (ready for supported integration), `READY_RESTRICTED` (ready with restrictions), `APP_DATA_REQ` (requires application data changes), `MAPPING_REQ` (requires mapping/semantic reconciliation), `RESEARCH_ONLY`, `DESCRIPTIVE_ONLY`, `DISABLED`, `DEFERRED`, `BLOCKED`.

| Model | Feature / Output ID | Purpose & Selected Method | Source Location | Required / Optional Inputs & History | Output & Unit | Uncertainty / Missing-Data Semantics | Scientific Restrictions | Classification & Prereqs |
|---|---|---|---|---|---|---|---|---|
| **M1** | `F01`–`F02` e1RM | Explicit configurable formula (`epley`/`brzycki`/`lombardi`/`mayhew`); no authoritative winner | `engineer_model1_app.py` | Req: `exercise_id`, `equipment_type`, `session_date`, `set_order`, `weight_kg`, `reps`, explicit `formula`; Opt: `is_warmup` | `f01_e1rm_kg`, `f02_session_best_e1rm_kg` (`kg`), `f01_low_conf` | Inter-formula spread (NOT validated uncertainty); `>10` reps flagged low-conf; warm-ups excluded; zero-weight excluded | Missing legacy `exercise_type` (`225/225` sets) NOT verified weighted | `READY_RESTRICTED` (needs `exercise_type` backfill for BW/assisted) |
| **M1** | `F03`–`F08` PRs, vol, intensity, rel strength | Deterministic aggregates + PR flags; `weight×reps`; `e1rm / body_mass_kg` | `engineer_model1_app.py` | Same as above; Opt: `body_mass_kg` (`measured_date`) | `kg`, ratio, flags (`f06_rep_pr_flag`, `f07_session_volume_load_kg`, `f08_*`, `f04_rel_strength`) | Abstains `f04` when `body_mass_kg` missing; no cross-equipment mixing | Scale weight only; no BW mass assumption | `READY` (core weighted) / `APP_DATA_REQ` (BW/assisted) |
| **M1** | `F09`–`F11` Freq & trends | Theil-Sen slope over `≥4` sessions / `≥21d` (90d window) | `engineer_model1_app.py` | Working-set history (`≥4` sessions, `≥21d`) | Slope (`kg/day` or `%/wk`), freq | Abstains below support (`0/69` eligible in real sample) | Descriptive trend, not forecast | `READY` |
| **M1** | `O3` `hgbt` progression | Next-competition `y_log_ratio` (`Raw+SBD`, `90–548d`) | `opl_{squat,bench,deadlift}_hgbt_V1.joblib` | Competition pairs (`OpenPowerlifting`) | `log_ratio` + `90%` conformal | No exchangeability guarantee | Competition-only; NEVER gym forecast; `DM1-12` | `RESEARCH_ONLY` |
| **M1** | `F14` plateau / `F01_rir` / `F07_hard_sets` / `T3` / `F25` / `Jukic O2` | Plateau, RIR-e1RM, hard sets, gym forecast, 3-7RM BF%, Jukic eval | Spec/register | — | — | — | Disabled/deferred/blocked (`M1-014`/`M1-002`) | `DISABLED` / `DEFERRED` / `BLOCKED` |
| **M2** | `B2_median` (28d) / `B1_median` (exp) | Next-day personal readiness (`O1`, confirmatory) & fatigue (`O2`, secondary) baseline | `model2/baselines.py` + `phase_f_handoff_contracts.json` | Personal native-scale history (`≤ D−1`; `7d` provisional staleness) | Native scale integer/midpoint + outward-rounded `90%` conformal | `S0` abstains below support; `B3` descriptive-only; `≥85%` floor, no exchangeability guarantee | `M2-PMD-003` zero semantics unresolved; no clinical/injury claims; `D-E14` | `APP_DATA_REQ` + `MAPPING_REQ` (app check-in `1–5` ≠ SoccerMon/PMData; no crosswalk) |
| **M2** | `S1`/`S2` personalization, `S3` online, `O3`, `REST`/`WEEE` | Learned personalization, online adaptation, descriptive context | `model2/` | Prospective app data | — | — | Not activated (`S1`/`S2`); `S3` disabled; `REST`/`WEEE` descriptive | `DISABLED` / `DEFERRED` / `DESCRIPTIVE_ONLY` |
| **M3** | `M01`/`M02`, `M05`–`M08`, `M13`–`M14` | Separate direct/indirect sets, freq, diversity, 8w delta, 2w consistency, gates | `engineer_model3_app.py` | Workout sets (`+session_id`, `set_id`, UTC ts), mapping, catalogue | Separate `m01_direct_working_sets`, `m02_indirect_working_sets`, ratios, coverage | Missing/partial maps retain known exposure & degrade worst-case coverage (`reg_mapped / (reg_mapped + glob_unmapped)`) | No direct+indirect growth-equivalent sum; provisional `[ENG]` thresholds | `MAPPING_REQ` (`20/151` exact match vs `151/151` native `exercise_muscles`) |
| **M3** | `R1`–`R6` rules (`R1>R2>R3>R4>R5>R6`) | Restricted observations & suppression (`R5` needs `≥4w`, `M10`/`M11`) | `engineer_model3_rules.py` | History summary, optional ratings/targets/events | Primary rule, `evidence_tier`, `recommendation_eligible`, reason codes | Weakest-component non-probabilistic state; `R1` wins conflicts; unknown injury stays unknown; unlogged ≠ rest | Zero hypertrophy/prescription/medical claims; `0` real-data rec-eligible | `MAPPING_REQ` + `APP_DATA_REQ` (`muscle_targets`, `injuries`/`breaks`, `1–5` ratings) |
| **M3** | `M09`/`M15` balance & rating deltas | Descriptive comparisons | `engineer_model3_app.py` | Exposure / rating history | Ratios, deltas | Descriptive only | Non-prescriptive | `DESCRIPTIVE_ONLY` |
| **M3** | `M03`, `M04`/`M12`, `M16` | Fractional sets, RIR sets, M1 overload, optimal-volume bands | Spec/register | — | — | — | `M3-013` (Pelland absent); no growth prediction | `DISABLED` (`M03`) / `DEFERRED` (`M04`/`M12`) / `BLOCKED` (`M16`) |
| **M4** | `BMI`, `WHtR`, weight/waist trends | Deterministic anthropometrics (`≥4` obs / `≥21d`; `365d` height carry) | `engineer_model4_app.py`, `model4_common.py` | `weight_kg`, causal `height_cm` (`BMI`); `waist_cm` (`WHtR`); `unit_provenance='metric_kg_cm'` | `kg/m²`, ratio, slopes | Abstains missing inputs; `height_cm` `172→174 cm` flagged for verification | Scale weight ≠ DXA mass; weight drop ≠ fat loss | `READY` (`BMI`/weight) / `APP_DATA_REQ` (`WHtR` needs `waist_cm`) |
| **M4** | `RFM_recal` `BF%`, derived `FM`/`FFM` | `2.9251833063596955 + 0.8734811786805023 * RFM_raw`; `FM = wt*BF/100`, `FFM = wt - FM` | `rfm_recal_inference_params_v1.0.json` | `sex_binary` (`M→0,F→1`), `height_cm`, `waist_cm`, `age_years ∈ [18,59]`; Opt `weight_kg` | `%` (`±5.665111 pp` `90%` nominal), `kg` | Cleanly abstains without `sex`/`waist`; **NOT validated on real app data**; shift reduces coverage (`87.7%` `RIDRETH3=6`) | Provisional US-adult DXA ref; NO South Asian correction; `FFM ≠ muscle` (`M4-032`/`033`) | `APP_DATA_REQ` + `READY_RESTRICTED` (needs `sex` & `waist_cm` + disclosure UI) |
| **M4** | ML BF%, `Deurenberg`, `BIA`, `UCS`, `Rancho`, forecasting | Rejected/unverified/excluded | Phase E handoff | — | — | — | `A1` rejected (`0.128 < 0.50 pp`); `BIA` `G1–G5` | `DISABLED` / `BLOCKED` |

---

## 2. Shared Input Contract Specification

Grounded in real ShaktiKram SQLite v6 (`records` generic JSON table + `record_refs`, `reconciled.db`, `2026-12-10`, SHA-256 unchanged). Do **not** invent a new DB schema here.

| App Entity / Source Field | Normalized ML Field | Type / Unit | Req / Opt | Key / Nullability & Transformation | Historical / Missing Behavior & Evidence |
|---|---|---|---|---|---|
| `workout_sessions.{id, local_date, occurred_at, status}` | `session_id`, `session_date`, `session_timestamp_utc` | str / ISO date / UTC ts | Req (M3), ID (M1) | `14` live total; `12` with sets; `69` exercise-session aggregates (distinct!). Never merge same-date sessions | Real multi-session same-date = `0` (unavailable) |
| `sets.{id, session_exercise_id, set_number, set_type, completed, weight_kg, reps, occurred_at}` + `session_exercises.{session_id, exercise_id}` | `set_id`, `session_id`, `exercise_id`, `set_order`, `is_warmup`, `weight_kg`, `reps`, `recorded_at_utc` | str / int / bool / `kg` | Req | Join via `session_exercise_id`. **Sequential `set_order` adapter (`1..k+m`, warmup before working)** fixes separate app numbering (eliminated `12` false conflicts). `set_type` → `is_warmup` | `225` live sets (`6` warmup, `199` weighted working, `20` zero-wt BW excluded cleanly) |
| `exercises.{id, name, category, equipment_id, exercise_type}` + `equipment.key` | `exercise_id`, `equipment_type`, `exercise_type` | str / enum | Req | `equipment_id → equipment.key`. **`exercise_type` absent on all `151/151` legacy rows** (`weighted` fallback forbidden to claim verified BW/weighted) | Legacy BW sets (`Chest dips`, `Pull-ups`, `Hanging knee raise`) flagged |
| `exercise_muscles.{exercise_id, muscle_id, role}` + `muscles.{key, group_key}` | App-native muscle graph vs `catalogue_exercise_id` | str / `primary\|secondary` | M3 | App has **`151/151`** mapped (`154` primary, `283` secondary, `0` indirect); external catalogue exact match = **`20/151` (`13/225` sets)** | Never silently fuzzy-map names; reconcile in Phase F |
| `muscle_assessment_items.level` + `muscle_assessments.occurred_at` | `rating_category`, `rated_at_utc` | `1–5` int → enum / UTC | Opt (M3) | Documented provisional crosswalk from `scales.json` (`1–2→weak`, `3→average`, `4–5→strong`) | `1` real assessment (`29` items, `2026-11-19`); `0–14/15–28/>28d` freshness |
| `personal_targets.muscle_targets` | `target_direct_sets_per_week` | jsonb / float | Opt (M3) | Absent on real `1` live row | Missing target allows neutral descriptive `R4` fallback |
| `injuries` / `planned_breaks` / `break_events` / `pain_entries` | `event_type`, `affected_app_region_id`, `start_date`, `end_date` | str / ISO date | Opt (M3) | Global break requires **`affected_app_region_id = ""`**, NOT `"all"`. `pain_entries`: `1` row (`level=0`) | **`0` injuries/breaks in real DB**; unknown stays unknown |
| `daily_checkins.{local_date, energy, sleep_quality, soreness, fatigue, motivation, stress, pain_flag}` | M2 check-in inputs | `1–5` int (no ts) | M2 | Higher=better (`energy`, `sleep_quality`, `motivation`); higher=worse (`soreness`, `fatigue`, `stress`). No `readiness`, no `occurred_at` | `2` real rows (`1` blank). **No crosswalk** to SoccerMon/PMData |
| `body_measurements.{id, measurement_type, value, source, local_date, occurred_at}` | `measurement_id`, `weight_kg` (or `waist_cm`), `observed_at_utc`, `unit_provenance` | float `kg`/`cm` / UTC | M1 opt / M4 req | Actual keys: `measurement_type` (not `type`), `source` (not `data_source`). Canonical `metric_kg_cm` (`units.json`) | `2` weight rows (`78.0`, `73.0 kg`); **`0` waist rows** |
| `profile_versions.{effective_from, height_cm, date_of_birth, body_weight_kg}` | `height_cm`, `age_years`, `sex_code` | float `cm` / int / `M\|F` | M4 | Causal version lookup (`<= observed_at_utc`). **`sex` field absent** | `height_cm`: `172.0` → `174.0 cm` (verify!); age `22` |
| `schedule_entries.{local_date, status, is_rest_day}` | Confirmed rest vs unlogged | bool / enum | Opt (M3) | `35` live rows (`1` confirmed rest day). Unlogged ≠ confirmed rest | Verified |

---

## 3. Shared Logical Output Contract

Conceptual contract only (NOT final Dart classes, REST schema, or DB tables). Every output carries: `model_id`, `output_id`, `method_id`, `method_version`, `output_class` (`measured` \| `deterministic_calc` \| `statistical_baseline` \| `formula_estimate` \| `rule_observation` \| `research_prediction`), `value`, `unit`, `observation_timestamp`, `calculated_at_utc`, `history_window`, `input_provenance` (dataset/protocol SHA-256 prefix), `data_sufficiency`, `availability_status`, `uncertainty` (model-native object — never coerced into one universal score), `scientific_eligibility`, `reason_codes`, `fallback_or_abstention`, and `restrictions`.

**Concise examples:**
- **M1 (`deterministic_calc`):** `{model_id:"m1", output_id:"f01_e1rm_kg", method_id:"epley", value:20.0, unit:"kg", uncertainty:{type:"formula_spread", validated:false}, availability:"available", reason_codes:[]}`
- **M2 (`statistical_baseline`):** `{model_id:"m2", output_id:"day_readiness", method_id:"B2_median_28d", value:null, unit:"native", availability:"abstained", fallback_or_abstention:"S0_insufficient_history", restrictions:["no_external_crosswalk"]}`
- **M3 (`rule_observation`):** `{model_id:"m3", output_id:"region_rule", method_id:"rules_v0.1.0", value:"R2_DATA_SUFFICIENCY", unit:null, uncertainty:{type:"evidence_tier", state:"OBSERVED"}, eligibility:"descriptive_only", reason_codes:["MAPPING_BELOW_90PCT"]}`
- **M4 (`formula_estimate`):** `{model_id:"m4", output_id:"bf_pct", method_id:"RFM_recal", value:null, unit:"pct", availability:"abstained", fallback_or_abstention:"MISSING_SEX_OR_WAIST", restrictions:["us_adult_dxa_only","no_south_asian_correction"]}`

---

## 4. Artifact, Runtime & Dependency Inventory

**Key Verified Portability Finding (AST-checked):** **ALL 6 Phase D/validation scripts use 100% pure Python stdlib ONLY** (zero NumPy/pandas/sklearn/scipy!).

| Artifact Path (version / SHA-256 prefix) | Status | Runtime Deps | Purpose & Deployment Tier | Licence / Restriction |
|---|---|---|---|---|
| `scripts/feature_engineering/engineer_model1_app.py` (`884L`, `v0.1.0`) | Required (M1) | Python stdlib only | Deterministic `O1`/`O2` reference → **port to Dart or run on laptop** | Internal ML repo |
| `scripts/feature_engineering/engineer_model3_app.py` (`1192L`) + `engineer_model3_rules.py` (`758L`) | Required (M3) | Python stdlib only | Exposure + `R1–R6` rules reference → **port to Dart or run on laptop** | Internal ML repo (`M3-012` catalogue notice) |
| `scripts/feature_engineering/engineer_model4_app.py` (`839L`) + `model4_common.py` (`268L`) | Required (M4) | Python stdlib only | `BMI`/`WHtR`/trends/`FM`/`FFM` → **port to Dart or run on laptop** | Internal ML repo |
| `scripts/feature_engineering/validate_phase_d_app_real.py` (`460L`) | Reference | Python stdlib only | Shared adapter (`set_order` fix) + parity test harness → **ML repo only** | Internal |
| `scripts/model_development/model2/baselines.py` (`122L`) | Required (M2) | Research uses `numpy`/`pandas`; runtime `B1`/`B2` is ~15L pure arithmetic | Expanding & 28d median baseline → **port arithmetic directly** | `D-E14` |
| `artifacts/model4_phase_e/run_v1.0/rfm_recal_inference_params_v1.0.json` (`f8520f924b88b6a3`, sidecar MATCH) | Required (M4) | JSON (2 floats + `q_hat`) | `2.9251833063596955 + 0.8734811786805023*RFM_raw`, `±5.665111 pp` → **bundle constants** | NHANES public domain + disclosures |
| `artifacts/model1_phase_e/run_v1.0/openpowerlifting/opl_{squat,bench,deadlift}_hgbt_V1.joblib` (`277–447 KB`) | Research only | `scikit-learn`/`joblib` | `O3` competition research → **keep exclusively in ML repo** | `DM1-12` |
| `datasets/muscle_development/features/Exercise_Muscle_Volume/v1.0/` (`aa93938d-...`) | Conditional (M3) | CSV/JSON | External catalogue (`1,324` ex); keep in ML repo pending mapping decision | `M3-012` MIT notice |
| Frozen Phase E protocols (`model{1..4}_phase_e_protocol_v1.0*.yaml`) & `phase_f_handoff_contracts.json` (`c8567f27...`) | Reference | YAML/JSON | Governance & parity baselines → **keep in ML repo** | Preserved untouched |

*Nothing copied, moved, packaged, or ported during this assignment.*

---

## 5. Architecture Alternatives *(Proposals Only — NOT Final Decisions)*

Constraints: personal-use **Flutter mobile + web (analytical dashboard)**, **Supabase/PostgreSQL**, **offline-first logging**, laptop only intermittently online during sync, avoid always-on ML services (`FastAPI` optional only if justified).

| Criterion | A. App-Native (Dart/SQL) | B. Laptop Python + Sync | C. Hybrid (App-Native + Laptop Research) |
|---|---|---|---|
| **Offline availability (mobile)** | Full (immediate) | Stale/absent until laptop sync | Full for all personal analytics |
| **Laptop dependency** | None | Hard dependency for updates | None for personal use; laptop only for `M1 O3` / parity audits |
| **Flutter mobile & web parity** | Single Dart package (mobile+web) | Depends on synced DB tables | Single Dart package for personal; web optional research view |
| **Python reuse vs port effort** | Medium upfront Dart port (pure stdlib logic, ~2.8kL ref) | Highest reuse (zero port) | Medium upfront port; full Python kept as golden parity oracle |
| **Calc consistency & maintenance** | Test vectors keep Dart==Python | Single Python source | Python golden parity tests guard Dart |
| **Sync & infra complexity** | Low (source records only or cached views) | High (stale-result tracking, conflict/retry queue) | Low (same as A; no always-on FastAPI) |
| **Scientific fit** | Ideal: ALL personal-use outputs are deterministic/formula/median/rules! | Overkill for 2-param RFM & medians | Best match to Phase E baseline/deterministic outcomes |

**ML-Side Preferred Direction (for Claude's review, NOT approved yet):** **Alternative C (effectively A for all personal-use app features + Python retained on laptop as golden parity verifier & `M1 O3` research runner).** Because Phase E produced **zero accepted personal-use learned ML models**, porting the pure-arithmetic deterministic/formula/baseline/rules logic avoids laptop-sync fragility and eliminates any always-on ML/FastAPI service. **Trade-off:** moderate one-time Dart port effort, mitigated by existing Python golden outputs.

---

## 6. Execution Triggers, Offline Behavior & Synchronization

| Event Trigger | Affected Models | Refresh Mode | Invalidation / Stale Condition |
|---|---|---|---|
| Workout completed / edited / deleted | M1, M3 | Immediate (local) / incremental per `(exercise_id)` or `(region, week)` | Affected session + downstream trends (`F11`) & `4w`/`8w` windows |
| `exercise_type` / mapping / catalogue update | M1, M3 | Historical recalculation (scoped to affected exercise) | All prior e1RM/volume/exposure rows for that exercise |
| Body measurement / profile (`height`/`sex`/`waist`) | M1 (`f04`), M4 | Immediate (local) | Latest measurement + dependent `BMI`/`WHtR`/`RFM_recal`/trends |
| Recovery check-in | M2 | On-demand / immediate (when `M2` enabled) | Anchor date + `7d` staleness boundary |
| Muscle assessment / target / injury / break | M3 | Immediate (local) | Affected region rules + global break (`affected_app_region_id=""`) |
| Historical record sync / method version bump | All | Post-sync check | Re-evaluate if `source_updated_at > calculated_at` or `method_version` changed |

**Offline & Sync Rules:** Locally available history drives immediate offline analytics; missing history yields explicit `abstained`/`insufficient_history` (never fake fill). **Source-only sync vs source+results sync:** Syncing **source records only** keeps mobile & web 100% consistent when both run identical deterministic logic (zero stale-row divergence); persisting **cached/materialized summaries** is beneficial only for slow historical dashboards or audit snapshots with `(method_version, source_hash, calculated_at_utc)` provenance and duplicate-run guards.

---

## 7. Cross-Model Dependencies & Combined Insights

- **Required dependencies:** **None** (every model runs independently).
- **Optional one-way context:** M4 scale `weight_kg` → M1 `body_mass_kg` (`f04_rel_strength`); M2 check-in displayed alongside M1/M3.
- **Deferred:** M1 overload → M3 `M12`.
- **Prohibited:** Universal fitness score, combined probabilities across independent models, causal claims, automatic workout/diet/recovery prescriptions, cross-dataset identity/temporal joins.

---

## 8. Application Readiness Gap Register

| ID / Model | Gap & Observed Evidence | Required Resolution | App / ML Change | Scope | Owner / Acceptance Evidence |
|---|---|---|---|---|---|
| **G1 (M1/Shared)** | Legacy `exercises.exercise_type` absent (`151/151` ex, `225/225` sets); `20` zero-wt BW sets | Backfill `weighted`/`bodyweight`/`weighted_bodyweight`/`assisted`/`duration`; confirm sign conventions | App (data) + ML (confirm rules) | BW/assisted/timed only | Owner + App; re-validate `M1` |
| **G2 (M1)** | `0` real multi-session same-date examples; `set_number` separate warmup/working | Preserve `session_id` + sequential `set_order` adapter in ingestion | App adapter / ML parity | Multi-session & PR/e1RM | App + ML; parity test |
| **G3 (M2)** | Real `daily_checkins` (`1–5`, mixed polarity, no `readiness`, no `occurred_at`) ≠ SoccerMon/PMData | Confirm native app check-in semantics; add `occurred_at`/`tz_offset_minutes`; keep `S0–S3` rules; reconcile `last_sleep_duration`/`_h` & `SoccerMon_day_fatigue` `"secondary"` metadata | App (ts/spec) + ML (contract consumer) | Blocks M2 integration | Owner + App; updated questionnaire spec |
| **G4 (M3)** | Exact catalogue match `20/151` (`13/225` sets) vs app-native `151/151` `exercise_muscles` | Choose: curated `app_exercise_id → catalogue_exercise_id` OR adopt app-native graph with `M3` coverage policy | App + ML decision | Blocks validated M3 rec eligibility | Owner + Claude + ML |
| **G5 (M3)** | `0` `muscle_targets`, `0` `injuries`/`breaks`/`restrictions`, `1–5` ratings | Confirm `muscle_targets` jsonb schema, `affected_app_region_id=""` global break, and `1–5 → 3-tier` mapping | App (schema/UI) | Optional rec rules (`R1`/`R4`/`R5`) | App + Owner; real-event test when logged |
| **G6 (M4)** | `sex` absent in `profile_versions`; `0` `waist` logs; `height_cm` `172→174 cm` | Add optional `sex` & waist logging; verify `height_cm`; run real-data `RFM_recal` validation once logged | App (profile/log) + ML (post-data check) | Blocks `WHtR`/`RFM_recal` (`BMI` ready) | Owner + App; verified non-abstained output |

---

## 9. Licensing, Disclosure & Deployment Gates

| Gate | Research | Personal App | Redistribution / Public / Commercial | Required Action |
|---|---|---|---|---|
| **M1 `DM1-12`** (`OPL`, `3-7RM`, `Jukic`, `Greig CC BY-NC-SA 4.0`) | Allowed | `O1`/`O2` user logs OK | **Review required** before `O3`/redistribution | Legal check; keep `O3` research-only |
| **M2 `D-E14` — `PMData` (`CC BY-NC 4.0`)** | Allowed | NC-scope check | **Blocked** for commercial PMData-trained artifacts | Legal review |
| **M2 `D-E14` — `SoccerMon` (rep. `CC BY 4.0`)** | Allowed | Confirmation pending | **Confirmation pending** | Confirm licence terms |
| **M3 `M3-012`** (catalogue MIT notice) | Allowed | Allowed w/ notice | Preserve MIT notice & media provenance | Include attribution |
| **M4 (`NHANES` PD + `M4-032`/`M4-033`)** | Allowed | Restricted provisional | Disclose US-adult DXA, `RIDRETH3=6` shift, `FFM ≠ muscle` | Owner-approved UI copy |
| **Off-machine backup** | — | Required | Required | Verify dirty worktree + artifacts backed up |

*All unresolved licences remain explicitly unapproved. Scientific exclusions remain enforced.*

---

## 10. Future Integration Verification & Parity Checklist

Reuse existing outputs (`phase_d_app_validation_summary.json`, `shaktikram_real_v1.0/`, `model{1..4}_phase_e_summary.json`, `rfm_recal_inference_params_v1.0.json`) as golden parity fixtures once architecture is approved:
1. Input adapter (`session_id`, sequential `set_order`, `measurement_type`, `metric_kg_cm`, `sex_code→sex_binary`, `affected_app_region_id=""`).
2. Data types, units, explicit `formula` requirement, and `>10`-rep `low_conf` flags.
3. Exact numerical parity: `M1` (`f01_e1rm_kg`, `f04_rel_strength`, `f07`, Theil-Sen), `M2` (`B1`/`B2` median, `S0` abstention), `M3` (`M01`/`M02` separate, `R1>R2>R3>R4>R5>R6`, prohibited-claim scan), `M4` (`BMI`, `WHtR`, `RFM_recal` coeff precision, `FM+FFM=weight_kg`).
4. Missing-data abstentions, offline-only execution, post-sync recalculation, edit/delete invalidation, mobile-vs-web parity, latency suitability on phone/web, and real-record verification for any newly populated `exercise_type`/`waist`/`sex`/`injuries`/`breaks`.

---

## 11. Main Claude Architecture Review Handoff

Transfer this document directly to the main Claude account. All ML-side inputs, outputs, verified real-DB findings, pure-stdlib runtime profiles, gaps (`G1–G6`), licence gates, and parity fixtures are consolidated above without repeating Phase A–E work.

**Specific Architecture Questions for Main Claude (do NOT answer from ML repo alone):**
1. How do the proposed Phase F features fit existing Flutter/backend module boundaries and `shared/calculation_specs/` (especially existing app-side `e1RM`, `readiness`, and `MuscleExposureMapper` logic — avoid duplicate/conflicting formulas)?
2. Which execution option (A, B, or C) best fits the existing ShaktiKram codebase and owner workflow?
3. Where should the pure-arithmetic Dart ports live (shared package vs `application/lib/core/` vs SQL views), and how should they stay synced with Python golden fixtures?
4. Should any analytical results be cached/stored in SQLite v6 (`insight_cache` or new table) versus computed on-the-fly?
5. Should Supabase store derived outputs, compute SQL views, or sync source records only?
6. How do Riverpod/repository layers currently consume `records` & `insight_cache`, and where should ML outputs attach?
7. What are the exact event hooks for local recalculation/invalidation (workout completion/edit/delete, profile/body updates, sync)?
8. How should Flutter web's analytical dashboard share logic and stay numerically identical to mobile?
9. What exact UI surfaces display abstentions, formula spread (`M1 O2`), `R2` suppression (`M3`), and US-adult/`FFM ≠ muscle` disclosures (`M4`)?
10. Which Supabase/SQLite migrations are minimally required (`exercises.exercise_type` backfill, optional `profile_versions.sex`, `daily_checkins.occurred_at`, `muscle_targets`)?
11. Should M3 adopt the app's native `151/151` `exercise_muscles` graph or maintain a curated `app_exercise_id → catalogue_exercise_id` bridge?
12. Are there any conflicts between existing `api_readiness` / `MuscleExposureMapper` rules (`direct + 0.5*supporting`) and ML scientific restrictions (`M01`/`M02` strictly separate, `M03` disabled, `S0` abstention)?
13. How should offline conflict/edit resolution trigger stale-result invalidation across devices?
14. Is there any concrete requirement that justifies running FastAPI, or can Phase F v1 omit it?
15. What is the safest incremental implementation sequence (e.g., `M4 BMI/RFM` → `M1 O1/O2` → `M3` → `M2`)?
16. What file ownership split between Claude (app/Supabase/Flutter) and Antigravity (ML parity/verification) avoids conflicting edits?
