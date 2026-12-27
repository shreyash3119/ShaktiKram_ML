# ShaktiKram ML — Consolidated Phase E Handoff & System Verification v1.0

**Date:** 2026-12-22  
**Status:** **All 4 Models Phase E Formally Closed (Owner Approved) — Consolidated System Verification Complete.**  
**Official Project Progress:** **17/24 (70.8%)** *(Model 2: 14/24, Model 1: 15/24, Model 3: 16/24, Model 4: 17/24. Consolidated verification adds zero new milestones under the 24-milestone accounting).*  
**Combined Architecture Spec Note:** No separate Claude combined ML system architecture specification file was found under `docs/model_development_specifications/`; recorded as **pending** and reconciled directly from the four verified Phase E handoffs.

**Source Phase E Handoffs (preserved untouched):**
- [Model1_Phase_E_Consolidated_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_1_Progress_Tracking/Model1_Phase_E_Consolidated_Handoff_v1.0.md)
- [Model2_Phase_E_Consolidated_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/Model2_Phase_E_Consolidated_Handoff_v1.0.md)
- [Model3_Phase_E_Consolidated_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/Model3_Phase_E_Consolidated_Handoff_v1.0.md)
- [Model4_Phase_E_Consolidated_Handoff_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_4_Body_Composition/Model4_Phase_E_Consolidated_Handoff_v1.0.md)

---

## 1. Final Model Responsibility Matrix

| Dimension | Model 1 — Progress Tracking | Model 2 — Recovery & Performance | Model 3 — Muscle Development | Model 4 — Body Composition |
|---|---|---|---|---|
| **Supported Objectives** | Personal strength/volume/trend analytics (`O1`); explicit e1RM formula (`O2`); external competition progression research (`O3`) | Personal next-day readiness (`O1`, confirmatory) & fatigue (`O2`, secondary) statistical baselines | Deterministic direct/indirect muscle exposure & restricted rule-based observations | Deterministic anthropometric analytics (`BMI`, `WHtR`, trends, derived `FM`/`FFM`); `RFM_recal` estimator |
| **Final Selected Methodology** | `O1`: deterministic (`engineer_model1_app.py`); `O2`: configurable explicit formula (no authoritative winner); `O3`: `hgbt` (`V1`/`V2` `M1–M7` PASS) | Baseline-only: `B2_median` (28d) for `SoccerMon O1`; `B1_median` (expanding) for `SoccerMon O2` & `PMData O1/O2`. `16/16` Tier 1 ML rejected | Deterministic exposure accounting + rules engine (`R1 > R2 > R3 > R4 > R5 > R6`). Not supervised ML | `RFM_recal` (`formula_baseline_retained`; won every LOCO fold). All ML candidates failed `A1` (`0.128 < 0.50 pp`) |
| **Required Inputs** | `user_id`, `exercise_id`, `equipment_type`, `session_date`, `set_order`, `weight_kg`, `reps` | Causally available personal `day_readiness` / `day_fatigue` history (`≤ D−1`) on native scale | Workout rows (`+session_id`, `set_id`, UTC timestamps), exercise-to-catalogue mapping, `Exercise_Muscle_Volume/v1.0` | `measurement_id`, `user_id`, `observed_at_utc`, `unit_provenance`; `sex_binary`, `height_cm`, `waist_cm`, `age_years` (`18–59`) |
| **Optional Inputs** | `body_mass_kg` (`measured_date`), warm-up flag, explicit e1RM formula choice | Up to 16 Group A wellness/sleep/recency features (descriptive context; did not beat baselines) | Subjective muscle ratings, user weekly targets, interruption/injury events | `weight_kg` (scale weight for trends & `FM`/`FFM` derivation) |
| **Supported Outputs** | e1RM + spread, PRs, relative strength, volume/frequency/consistency, Theil-Sen trends; `O3` research log-ratio prediction | Next-day median point baseline + outward-rounded split-conformal integer interval, or `S0` abstention (`B3` descriptive-only) | Separate `M01` direct / `M02` indirect sets, frequency, trends, coverage, single primary rule + reason codes | `BMI`, `WHtR`, weight/waist trends, `BF%` (`RFM_recal`) + `90%` interval, `FM`/`FFM` (scale-mass consistent) |
| **Execution Tier** | `O1`/`O2`: offline deterministic/formula; `O3`: laptop/research-only `.joblib` | Lightweight historical statistical baseline (offline-capable) | Lightweight deterministic + rules engine (offline-capable) | Lightweight deterministic + 2-parameter formula (offline-capable) |
| **Data Sufficiency** | Trends: `≥4` sessions / `21d`; `>10` reps flagged low-confidence | `S0` abstains below evaluated history support; `7d` provisional staleness check | `≥95%` working-set classification, `≥90%` mapping (provisional `[ENG]`), `4w` rec history, rating `0–14/15–28/>28d` | Trends: `≥4` obs / `21d`; height freshness `365d` (provisional `[ENG]`); `RFM_recal`: ages `18–59` only |
| **Confidence / Uncertainty** | `O2`: inter-formula spread (NOT validated uncertainty); `O3`: split-conformal `90%` (research only, no exchangeability guarantee) | Outward-rounded split-conformal (`≥85%` macro/micro empirical floor; no exchangeability guarantee) | Weakest-component non-probabilistic state: `sufficient` / `limited` / `insufficient` | `RFM_recal` symmetric split-conformal `±5.665 pp` (`90%` nominal on US DXA; shift reduces coverage, e.g., `87.7%` Asian) |
| **App Eligibility** | `O1`/`O2`: eligible pending `APP-SCHEMA-CONTRACT`; `O3`: research-only (NOT gym forecasting) | Restricted baseline personal logging pending questionnaire alignment & `D-E14` | Eligible pending `APP-SCHEMA-CONTRACT` & taxonomy mapping | `BMI`/`WHtR`/trends eligible pending `APP-SCHEMA-CONTRACT`; `RFM_recal` **restricted provisional personal use** with US-adult disclosure |
| **Disabled / Blocked / Deferred** | `F14` plateau (disabled), `F01_rir`, `F07_hard_sets`, `T3` gym forecast, `F25`, `Jukic` authoritative `O2` (`M1-014`/`M1-002`) | `S1`/`S2` (not activated), `S3` (disabled), `O3` (research-only), `REST`/`WEEE` (descriptive), clinical/injury claims | `M03` fractional (disabled), `M04`/`M12` (deferred), `M16` optimal bands (`M3-013`, blocked), hypertrophy/growth/auto-programming | Learned ML BF% (`A1` rejected), `Deurenberg` (`[UNV]`), South Asian correction (prohibited), `Colombian BIA` (`G1–G5`), `UCS`, `Rancho Bernardo`, forecasting |
| **Remaining Deployment Gates** | `APP-SCHEMA-CONTRACT`, `DM1-12`, Phase D app validation | `D-E14` (`PMData CC BY-NC 4.0` & `SoccerMon` licence), questionnaire alignment, `M2-PMD-003` | `APP-SCHEMA-CONTRACT`, `M3-012` MIT/provenance notice, Phase D app validation | `APP-SCHEMA-CONTRACT`, disclosure copy (`M4-032`/`M4-033`, DXA limits), Phase D app validation |

---

## 2. Shared Feature & Input Contract Verification

Verified directly against `engineer_model1_app.py`, `engineer_model3_app.py`, `engineer_model3_rules.py`, `engineer_model4_app.py`, `run_model4_phase_e.py`, and `phase_f_handoff_contracts.json`. *Note: cross-script contract compatibility is verified; compatibility against the real Flutter/Supabase schema remains **pending `APP-SCHEMA-CONTRACT`**.*

| Shared Domain | Verified Status | Exact Finding / Adapter Requirement |
|---|---|---|
| **Workout & set identifiers (M1 ↔ M3)** | **Adapter required** | Shared core keys match (`user_id`, `exercise_id`, `equipment_type`, `session_date`, `set_order`). Model 3 additionally requires `session_id`, `set_id`, `session_timestamp_utc`, `recorded_at_utc`. Preserve identical warm-up/working-set flags. |
| **Exercise & equipment classification** | **Verified (code) / Pending (app)** | M1 isolates equipment per exercise; M3 joins `app_exercise_id → catalogue_exercise_id` (`Exercise_Muscle_Volume/v1.0`, `1,324` exercises). Real app taxonomy mapping pending. |
| **Bodyweight & assisted exercises (M1/M3)** | **Restricted / Pending (app)** | M1 separates external load vs `body_mass_kg` (abstains relative strength if missing). Real app sign/assistance encoding requires export check. |
| **Body-mass semantics (M1 ↔ M4)** | **Adapter required** | M1 uses `measured_date`, `body_mass_kg`; M4 uses `measurement_id`, `observed_at_utc`, `unit_provenance`, `weight_kg`. Map scale weight only (`body_mass_kg ↔ weight_kg`); never substitute `dxa_total_mass_kg`. |
| **Recovery scales & names (M2)** | **Discrepancy documented** | `SoccerMon`: readiness `[1,10]`, fatigue `[1,5]`, `last_sleep_duration`/`age_sleep_duration`. `PMData`: readiness `[0,10]`, fatigue `[0,5]` (`M2-PMD-003` unresolved), `last_sleep_duration_h`/`age_sleep_duration_h`. **Metadata note:** `phase_f_handoff_contracts.json` labels `SoccerMon_day_fatigue` as `"confirmatory"` rather than `"secondary"`; reconcile during Phase F contract ingestion (artifact left untouched to preserve hash). |
| **Global interruption events (M3)** | **Verified contract** | Global breaks/injuries require `affected_app_region_id = ""` (`None`), **not** `"all"`. Confirmed rest remains distinct from unlogged days. |
| **Model 4 input adapters** | **Verified (`PASS`)** | `sex_code → sex_binary` (`M→0, F→1`) and `height_effective_cm → height_cm` verified. |
| **Units, missingness, freshness & causality** | **Verified (code)** | All four enforce kg/cm/UTC/ISO-date provenance, explicit missing/abstention flags, configurable freshness checks, and causal history (`≤ D−1` or `≤ observed_at_utc`). No database schema finalized pending real app exports. |

---

## 3. Cross-Model Dependencies & Independence

- **Required cross-model dependencies:** **None.** Every model executes completely independently:
  - M1 computes `O1`/`O2` from workout logs (+ optional `body_mass_kg`).
  - M2 computes `B1`/`B2` baselines from personal recovery logs alone.
  - M3 computes exposure and rules with M1, M2, and M4 offline.
  - M4 computes `BMI`, `WHtR`, trends, and `RFM_recal` from anthropometric logs alone.
- **Optional contextual dependencies:** M1 `body_mass_kg` may read scale weight recorded for M4 (one-way, optional); M3 `M12` overload context from M1 is **deferred**; M2 recovery context alongside M3/M1 is **display-only**. Missing optional outputs never block unrelated functionality.
- **Circular dependencies:** **Zero.**
- **Prohibited dependencies / combinations:** No universal fitness score; no multiplication/averaging of independent model confidence/interval values into a joint probability; no automatic workout, recovery, or dietary prescriptions derived from combined outputs; no cross-dataset identity/temporal joins.

---

## 4. Minimal Conceptual Shared Output Envelope

Conceptual integration contract only (not a final API or DB schema):

| Field | Semantics |
|---|---|
| `model_id`, `output_id`, `method_id`, `method_version` | e.g., `model4`, `bf_pct_est`, `RFM_recal`, `v1.0` |
| `output_class` | One of: `measured`, `deterministic_calc`, `formula_estimate`, `statistical_baseline`, `rule_observation`, `research_prediction` |
| `value`, `unit` | Native value & explicit unit (`kg`, `cm`, `pct`, `ratio`, `sets`, `native_1_10`, `native_0_5`, `log_ratio`, etc.); `null` when abstained |
| `observation_timestamp`, `calculated_at_utc`, `history_window` | Causal anchor cutoff, computation time, and window spec (e.g., `28d`, `4w`, `expanding`) |
| `data_sufficiency`, `availability_status` | Support counts + state (`available`, `limited`, `insufficient`, `abstained`, `disabled`) |
| `uncertainty` | Model-native object (e.g., `{type: "conformal_90", lo, hi, guarantee: false}` or `{type: "formula_spread", range}` or `{type: "categorical_confidence", state}`) — never coerced into a single score |
| `scientific_eligibility` | `personal_deterministic`, `personal_provisional_restricted`, `personal_baseline`, `descriptive_only`, `research_only` |
| `reason_codes`, `fallback_or_abstention`, `restrictions`, `input_provenance` | Machine codes, explicit abstention reason, disclosure flags, source dataset/protocol SHA-256 prefix |

---

## 5. Runtime & Resource Classification

| Component | Method Class | Target Execution Tier | Always-On ML Service Needed? |
|---|---|---|---|
| **M1 `O1`/`O2`** | Lightweight deterministic + explicit formula | Offline-first **Flutter** + Web dashboard (SQL/Dart/JS) | No |
| **M1 `O3` (`hgbt`)** | Learned inference (3 `.joblib`, `~1.0 MB` total) | **Laptop / external research-only** (not deployed in personal app flow) | No |
| **M2 `B1`/`B2`/`S0`** | Historical statistical median + conformal lookup | Offline-first **Flutter** / Supabase SQL view | No |
| **M3 Analytics + Rules** | Deterministic exposure + rules engine | Offline-first **Flutter** / Web (optional Supabase RPC) | No |
| **M4 Analytics + `RFM_recal`** | Deterministic + 2-param linear formula (`2.925183 + 0.873481*RFM_raw`) | Offline-first **Flutter** / Web | No |

*Architecture alignment:* **Flutter (offline-first)** + **Web dashboard** + **Supabase/PostgreSQL** handle all personal-use features cleanly without an always-running ML backend. **Optional FastAPI** is needed only if future laptop-side research synchronization or validated learned models are later added.

---

## 6. Artifact & Reproducibility Inventory

Verified on disk (`2026-12-22`):

| Artifact | Size | SHA-256 (prefix) | Sidecar |
|---|---:|---|---|
| `scripts/model_development/configs/model1_phase_e_protocol_v1.0.yaml` | `5,597 B` | `d7d21a0b339c1e9b` | — |
| `scripts/model_development/configs/model2_phase_e_protocol_v1.0_frozen.yaml` | `18,216 B` | `9fc8fea1709368fc` | — |
| `scripts/model_development/configs/model3_phase_e_protocol_v1.0.yaml` | `3,913 B` | `e822a8a441bd8b8f` | — |
| `scripts/model_development/configs/model4_phase_e_protocol_v1.0.yaml` | `4,682 B` | `3d43c23a0fed2b40` | — |
| `artifacts/model1_phase_e/run_v1.0/model1_phase_e_summary.json` | `91,973 B` | `360dee631c13bdee` | `MATCH` |
| `artifacts/model1_phase_e/run_v1.0/openpowerlifting/opl_{squat,bench,deadlift}_hgbt_V1.joblib` | `277–447 KB` | `278780e6` / `ff0d7afe` / `3dd17efd` | — |
| `artifacts/model2_phase_e/run_v1.0/e7_verification_ledger.json` | `2,900 B` | `c40be3243219a26c` | — |
| `artifacts/model2_phase_e/run_v1.0/phase_f_handoff_contracts.json` | `8,325 B` | `c8567f271f13d71f` | — |
| `artifacts/model3_phase_e/run_v1.0/model3_phase_e_summary.json` | `3,005 B` | `ff1e67c1b3a7ddb7` | `MATCH` |
| `artifacts/model4_phase_e/run_v1.0/model4_phase_e_summary.json` | `101,839 B` | `485e8619880e1ca8` | `MATCH` |
| `artifacts/model4_phase_e/run_v1.0/rfm_recal_inference_params_v1.0.json` | exported | `f8520f924b88b6a3` | `MATCH` |

---

## 7. Consolidated Real Application Export Request (`APP-SCHEMA-CONTRACT`)

Minimum bounded, de-identified export needed to close **Models 1, 3, and 4 Phase D** validation and confirm Model 2 questionnaire compatibility (no credentials, secrets, unrelated PII, or full DB dump required):

1. **Schema / migration extract (DDL or JSON column spec):** Exact table/column names, types, units, nullable flags, and foreign keys for workouts, sets, exercises, body measurements, muscle ratings, targets, injuries/breaks, and recovery check-ins.
2. **Workouts & sets sample (M1 & M3):** `~50–100` representative real rows spanning barbell, dumbbell, machine, bodyweight, and assisted exercises + warm-ups: `user_id` (pseudonym), `session_id`, `session_timestamp_utc`, `session_date`, `recorded_at_utc`, `set_id`, `set_order`, `exercise_id`, `equipment_type`, `weight_kg` (or unit flag), `reps`, warm-up/working-set indicator, and bodyweight/assisted load convention.
3. **Exercise catalogue mapping (M3):** Representative `app_exercise_id → catalogue_exercise_id` rows, `app_region_id` taxonomy list, and `mapping_version` / `effective_from_utc`.
4. **Ratings, targets & events (M3):** Representative rows for `rating_category`, `rated_at_utc`, `target_direct_sets_per_week`, `effective_from_date`, `event_type`, `affected_app_region_id` (confirming `""` for global breaks), `start_date`, `end_date`, and how confirmed rest vs unlogged days are represented.
5. **Body measurements sample (M4 & M1):** Representative rows with `measurement_id`, `user_id` (pseudonym), `observed_at_utc`, `unit_provenance`, `sex_code`, `age_years` (or band), `weight_kg`, `height_effective_cm`, `waist_cm`.
6. **Recovery questionnaire spec (M2):** Exact prompt wording, scale bounds (`0–5`/`1–5`/`0–10`/`1–10`), meaning of `0`, and reporting timestamp semantics.

---

## 8. Consolidated Licensing & Deployment Gates

| Gate / Dataset | Research | Personal App Use | Redistribution / Commercial | Output-Specific Restriction |
|---|---|---|---|---|
| **M1 `DM1-12` (`OpenPowerlifting`, `3-7RM`, `Jukic`, `Greig CC BY-NC-SA 4.0`)** | Allowed | Allowed (`O1`/`O2` user logs) | **Review required** before shipping `O3` or redistributed data | `O3` competition research only; `Greig` reference-only |
| **M2 `D-E14` — `PMData` (`CC BY-NC 4.0`)** | Allowed | Legal review required if NC-tainted | **Blocked** for commercial deployment of PMData-trained artifacts | Baseline-only retained; `M2-PMD-003` zero semantics unresolved |
| **M2 `D-E14` — `SoccerMon` (reported `CC BY 4.0`)** | Allowed | Confirmation pending | **Confirmation pending** before redistribution/deployment | Baseline-only retained; 50-player 2-team scope |
| **M3 `M3-012` (Exercise catalogue / MIT notice) & contextual studies** | Allowed | Allowed with attribution/MIT notice | Preserve notice; check third-party media | `M16` blocked (`M3-013` Pelland absent) |
| **M4 `NHANES` (public domain) & `RFM` / `CUN-BAE` citations** | Allowed | Allowed with US-adult disclosure | Attribute formulas; preserve limitations | `RFM_recal` restricted provisional; no South Asian validation claim; `Colombian BIA` (`G1–G5`) blocked |

---

## 9. Phase F Readiness Matrix

| Component | Phase F Classification | Minimum Remaining Prerequisite |
|---|---|---|
| **M1 `O1` deterministic analytics** | **Awaiting real app validation** *(ready for integration planning)* | `APP-SCHEMA-CONTRACT` export & DDL |
| **M1 `O2` explicit e1RM formula** | **Awaiting real app validation** *(ready for restricted implementation)* | `APP-SCHEMA-CONTRACT` + UI formula-spread disclosure |
| **M1 `O3` `hgbt` competition progression** | **Research only** | `DM1-12` licence review; never surface as gym forecast |
| **M1 `F14` plateau / `T3` gym forecast / `Jukic` `O2`** | **Disabled / deferred / blocked** | Out of Phase F v1 scope |
| **M2 `B1`/`B2` personal recovery baselines** | **Awaiting licensing resolution & questionnaire alignment** | `D-E14` + recovery questionnaire scale spec |
| **M2 `S1`/`S2`/`S3` & `O3`** | **Disabled / deferred / research only** | Prospective app data required |
| **M3 `M01`/`M02`/`M05–M08`/`M13–M14` & `R1–R6`** | **Awaiting real app validation** *(ready for integration planning)* | `APP-SCHEMA-CONTRACT`, `app_region_id` taxonomy, `M3-012` notice |
| **M3 `M03`, `M04`/`M12`, `M16`, hypertrophy** | **Disabled / deferred / blocked** | Out of Phase F v1 scope |
| **M4 `BMI`/`WHtR`/trends/`FM`/`FFM`** | **Awaiting real app validation** *(ready for integration planning)* | `APP-SCHEMA-CONTRACT` & unit provenance |
| **M4 `RFM_recal` (`±5.665 pp`)** | **Ready for restricted implementation** *(provisional personal use)* | Prominent US-adult / `M4-032` / `M4-033` disclosures + `APP-SCHEMA-CONTRACT` |
| **M4 ML BF%, `Deurenberg`, `Colombian BIA`, `UCS`, `Rancho Bernardo`** | **Rejected / unverified / blocked / excluded** | Out of Phase F v1 scope |

---

## 10. Required Owner Actions Before Phase F

1. Provide the bounded de-identified export package in Section 7 (`APP-SCHEMA-CONTRACT`) to close Models 1, 3, and 4 Phase D validation and confirm Model 2 questionnaire scale semantics.
2. Complete licensing/legal reviews (`DM1-12`, `D-E14`, `M3-012` notice) before any public or commercial deployment.
3. Confirm Phase F v1 UI disclosure copy for `RFM_recal` (US-adult DXA, `RIDRETH3=6` shift, `FFM ≠ muscle`), `O2` formula spread, and `M2` baseline/abstention states.
4. Reconcile `SoccerMon_day_fatigue` `evidence_class` metadata (`"secondary"`) in the Phase F contract consumer (without altering the frozen Phase E artifact).
5. Verify off-machine backup of the repository worktree, specs, manifests, protocols, and Phase E artifact directories.
