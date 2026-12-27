# Model 3 (Muscle Development) — Phase D Feature Engineering & Rules Engine Design (D2 v1.0)

**Model:** Model 3 — Muscle Development · **Stage:** D2 Design Specification · **Date:** 2026-12-15  
**Authoritative Basis:** `ShaktiKram_Model_3_Provisional_Phase_D_Plan_v1.0.docx.docx` *(filename preserved)*, `ShaktiKram_Model_3_Consolidated_Phase_B_Handoff_v1.1.docx`, `model3_open_issues_v1.1.csv`, Phase C processed manifests (`14f63d17-...`, `d2c96968-...`, `45fbe56d-...`, `d98d293f-...`), and D1 readiness findings.  
**Scope Boundary:** Design only (D2). No scripts, synthetic datasets, model training, or D3 specifications are authorized here.

---

## 1. Architecture & Concept Separation

Model 3 is a **deterministic stimulus-accounting and configurable rules engine** (`L0`–`L4`). No supervised muscle-growth or muscle-loss prediction target is supported.

| Layer | Role | Nature & Provenance |
|---|---|---|
| **L0 Mapping** | Catalogue lookup (`Exercise_Muscle_Volume`) + provisional app-region mapping layer + versioned overrides | Deterministic reference (`MIT`, `M3-012` open) |
| **L1 Accounting** | Muscle-week and muscle-history working-set counts, frequency, coverage, consistency (`M01`–`M08`, `M13`–`M14`) | Deterministic over observed app logs |
| **L2 Context** | History sufficiency, mapping coverage, working-set clarity, breaks/injuries, rating recency | Deterministic eligibility & quality gates |
| **L3 Rules** | Precedence-ordered rules with evidence tier, confidence, suppression, and abstention | Configurable rules (no growth claims) |
| **L4 Output** | Explainable messages separating **observed** logs, **source-declared** mappings, **user-configured** targets, and **subjective** ratings | Presentation contract |

---

## 2. L0 Muscle Mapping Architecture

### 2.1 Source Catalogue Preservation
Bind to Phase C run `14f63d17-5b9c-448a-b1d5-7d447444b324` (`datasets/muscle_development/processed/Exercise_Muscle_Volume/`):
- **Preserve all `1,324` catalogue exercises** (`exercise_master.csv`: `1,201` strength, `69` stretch, `34` cardio, `20` olympic), including the **`209` exercises without volume mappings** (`volume_mapped = false`).
- **Preserve all `37` involvement profiles** (`volume_profile_registry.csv`) and **`22` source muscle categories** (`muscle_taxonomy.csv`, `source_index` `0..21`).
- **Keep direct (`weight = 1.0`) and indirect (`weight = 0.5`) involvement separate** in `exercise_volume_mapping.csv` (`3,247` rows across `1,115` exercises). Preserve `1.0` and `0.5` strictly as **source-declared metadata** — never interpret `0.5` as a validated hypertrophy or fractional-set coefficient.
- **Stable identifiers:** `catalogue_exercise_id` (`id` from `exercise_master.csv`, e.g., `0007`), `source_muscle_id` (`source_index` + canonical name), `app_exercise_id`, and `app_region_id` (provisional contract key).

### 2.2 Source-to-App Muscle-Region Layer & Override Governance
- **Provisional contract status:** Because the actual Flutter/Supabase exercise and muscle taxonomy is unavailable in this repository, the `source_muscle -> app_region_id` lookup table is a **provisional contract**, not a verified production mapping.
- **No invented head-level splits:** Map only to regions supported by the `22` source categories (no unsupported biceps-head, triceps-head, or chest-region subdivisions without an explicit approved taxonomy).
- **Double-counting prevention rule (Set × App-Region uniqueness):** When multiple source muscles map onto one `app_region_id` for a single exercise (e.g., `Front Delts` + `Side Delts` $\to$ `shoulders`, or `Abs` + `Obliques` $\to$ `core`), aggregate at the **set** level before summing:
  - `direct` if **any** mapped source muscle for that exercise & `app_region_id` has source involvement `direct` (`1.0`);
  - else `indirect` if **any** mapped source muscle has source involvement `indirect` (`0.5`);
  - else unmapped for that region.
  Thus one performed working set contributes at most `1` to `M01` **or** `1` to `M02` per `app_region_id`, never `>1` and never both.
- **Matching & overrides:** Exact canonical ID/name lookup plus an explicit versioned `mapping_overrides` table (`app_exercise_id`, `catalogue_exercise_id` or custom region map, `mapping_version`, `override_source`, `author`, `effective_from`, `reason`). **Prohibit uncontrolled fuzzy matching** and silent assignment of unknown exercises.
- **Unmapped exercises & dual coverage metrics:** Retain unmapped logged exercises in workout history (`mapping_status in {'MAPPED_VOLUME', 'UNMAPPED_NO_VOLUME', 'UNMAPPED_UNKNOWN_EXERCISE'}`) and report separately:
  1. **Catalogue coverage:** `1,115 / 1,324` (`84.2%`) exercises with source volume data.
  2. **Logged working-set coverage:** `mapped_confirmed_working_sets / confirmed_working_sets` per user-week and overall.

---

## 3. Working-Set Classification & Feature Design

### 3.1 Explicit Working-Set Classification
Every logged set must classify `set_class` into:
1. `confirmed_working`: explicit `is_warmup == false` (or explicit working-set flag).
2. `confirmed_warmup`: explicit `is_warmup == true` (excluded from `M01`–`M08`).
3. `unclassified`: missing/null `is_warmup` flag. **Missing warm-up status must NEVER silently become a confirmed working set.** `unclassified` sets are excluded from `M01`/`M02` counts, counted in `unclassified_sets`, and surfaced by `M14`.

### 3.2 Group A — Deterministic Features
All features partition strictly by `(user_id, app_region_id, iso_week)` (grain `W`) or `(user_id, app_region_id, as_of_date)` (grain `L`).

| ID | Feature & Formula | Required Inputs | Window & Eligibility | Missing-Data Behavior |
|---|---|---|---|---|
| **M01** | **Weekly direct working sets:** $\sum \mathbb{I}(\text{confirmed\_working} \land \text{direct}(\text{ex}, r))$ | `user_id`, `exercise_id`, `session_date`, `set_class`, `L0` map | `1` ISO week; eligible from 1st eligible session (`partial_week_flag` if incomplete) | Unmapped & `unclassified` sets excluded and counted separately; zero inferred sets |
| **M02** | **Weekly indirect working sets:** $\sum \mathbb{I}(\text{confirmed\_working} \land \text{indirect}(\text{ex}, r))$ (strictly separate from `M01`) | Same as `M01` | Same as `M01` | Shown separately; never added to `M01` in Group A |
| **M05** | **Training frequency:** Count of distinct `session_date`s in ISO week with $\ge 1$ `confirmed_working` direct set (`freq_direct_w`) and optional any-stimulus (`freq_any_w`) | `M01` inputs | Observed period; mark `partial_window` when span $< 7$d or break overlaps | Missing session days are NOT inferred as rest days |
| **M06** | **Exercise coverage:** Count of distinct mapped `exercise_id`s contributing $\ge 1$ `confirmed_working` direct (and separate indirect) set in week | `M01` inputs | `1` ISO week | Unmapped exercises counted in `unmapped_distinct_exercises` |
| **M07** | **4-week vs prior 4-week volume:** `recent_4w_direct = sum(M01[w-3..w])`, `prev_4w_direct = sum(M01[w-7..w-4])`, `delta = recent - prev`, `pct_change` (when `prev > 0`) | `M01` history, `M13` break flags | `8` non-break ISO weeks (`[w-7..w]`) | Withheld (`INSUFFICIENT_HISTORY`) if `< 8` qualifying weeks; approved break weeks excluded, never interpolated |
| **M08** | **Consistency vs user target:** Share of qualifying non-break weeks in trailing window (`W_cons`, min `2` weeks) where `M01 >= user_target_direct_sets` | `M01`, `user_target_direct_sets`, `M13` break flags | Configurable min `2` weeks (provisional) | Withheld if `user_target_direct_sets` absent (`MISSING_USER_TARGET`); break weeks excluded from denominator |
| **M13** | **Injury, break & interruption context:** `days_since_last_direct_set`, `active_injury_flag`, `break_weeks_in_window`, `return_ramp_ratio` (`current_w_M01 / pre_break_4w_mean_M01` only when break logged) | `M01`, explicit `break_event` / `injury_event` logs | Available whenever recorded | Missing workout logs alone emit `unlogged_gap_days` — never labeled `confirmed_rest` or `confirmed_break` |
| **M14** | **Data sufficiency & coverage:** `logged_weeks_observed`, `calendar_span_weeks`, `confirmed_working_share`, `mapped_working_set_share`, `rating_fresh_flag`, `rir_known_share`, `sufficiency_tier` | All `L1`/`L2` inputs | Always computed (`any` history) | Always emitted; gates `L3` rules |

**Output lineage per muscle-week:** Retain `(user_id, app_region_id, iso_week, mapping_version, contributing_session_ids, source_set_count, confirmed_working_count, unclassified_count, unmapped_count, disposition)`.

### 3.3 Conditional, Deferred, and Blocked Scope (Groups B–D)

| ID / Item | Group | Design Disposition |
|---|---|---|
| **M03** Fractional weekly sets | **B** | **Disabled by default** (`enable_fractional=false`); `0.5` is unvalidated; requires `Pelland` (`M3-013`) or explicit owner coefficient |
| **M04** RIR-qualified sets | **B (Deferred)** | Deferred (`rir_known_share` tracked in `M14`); never impute missing `RIR` |
| **M09** Muscle-group balance ratios | **B** | Descriptive ratio display only (min `4` weeks); zero universal ideal ratios |
| **M10** Undertrained-muscle flag | **B** | Conditional on **user-configured** floor + `4` weeks history + `not active_injury` |
| **M11** Weak-muscle priority gap | **B** | Conditional on categorical `weak` rating (fresh) + `>= 4` weeks history + (`M01 < user_target` or lower within-user rank) |
| **M12** Model 1 overload indicator | **B (Deferred)** | Deferred until Model 1 real-data app integration is verified |
| **M15** Rating reassessment trend | **B** | Subjective rating change paired beside `M01` change over interval; explicitly **not** measured growth |
| **M16** Optimal-volume bands | **D (Blocked)** | **Blocked** pending `Pelland` (`M3-013`) citation & extraction; never invent thresholds |
| **ML growth/loss/activation/head scores** | **D (Blocked)** | Prohibited: no supervised growth/loss prediction, hypertrophy score, activation coefficient, or pooled research model |

---

## 4. Personal Muscle Rating Design

- **Allowed categories:** Strictly **`weak`**, **`average`**, **`strong`** (never `1–5` numeric scales; reject out-of-vocabulary codes).
- **Schema:** `(rating_id, user_id, app_region_id, rating_category, rated_at_utc, optional_note)`.
- **Audit cadence & missingness:** Intended ~`14`-day (`2`-week) audit cadence with configurable staleness horizon (e.g., `28` days for priority use). Missing audits emit `rating_status = 'MISSING'` or `'STALE'` — **never fabricate or auto-extend expired ratings**.
- **Semantic boundary:** `weak` triggers training-attention review (`M11`) only; outputs must never claim small muscle size, strength deficit, or hypertrophy failure.

---

## 5. History, Coverage & Eligibility Gates (Provisional Engineering Gates)

Distinguish three independent coverage indicators per user/muscle:
1. `calendar_span_weeks`: elapsed weeks from first logged app date to `as_of_date`.
2. `logged_session_weeks`: distinct weeks containing $\ge 1$ logged workout session.
3. `confirmed_qualifying_weeks`: non-break weeks with valid working-set classification and sufficient mapping coverage.

| Feature / Rule Scope | Provisional Minimum Gate | Fallback When Below Gate |
|---|---|---|
| `M01`, `M02`, `M06`, mapping coverage | First eligible session ($\ge 1$ confirmed working set) | Emit zero/empty counts with `M14` notice |
| `M05` weekly frequency | Observed period (`partial_window = true` if $< 7$d) | Emit observed frequency + `partial_window` flag |
| `M08` consistency | `2` qualifying non-break weeks + `user_target` | Descriptive `M01`/`M02` counts only |
| `4`-week volume summary, `M10`, `M11` | `4` qualifying weeks (`+` `weak` rating for `M11`) | Descriptive counts only; suppress priority flags |
| `M07` 4w vs previous 4w comparison | `8` qualifying non-break weeks | Withhold comparison (`INSUFFICIENT_HISTORY`) |
| `M13` injury / break context | Whenever recorded | Emit `unlogged_gap_days` only; never infer rest |

*Note: These 2/4/8-week gates are provisional engineering thresholds, not scientifically validated biological rules.*

---

## 6. Rules Engine Structure & Precedence (`L2`–`L4`)

Every rule evaluation outputs `{rule_id, app_region_id, status, confidence, evidence_tier, reason_codes, explanation_text}` and strictly bans growth-prediction wording.

### Deterministic Precedence Order (Highest to Lowest)
1. **`R1_INJURY_GUARD` (Safety Suppression):** If `active_injury_flag == true` on `app_region_id`, set `status = 'SUPPRESSED'`, suppress `M10`/`M11` attention flags, output descriptive counts only (`SUPPRESSED_INJURY_GUARD`). **Prohibited:** medical diagnoses or recovery-timeline estimates.
2. **`R2_DATA_SUFFICIENCY` (`M14` Quality / Abstention):** If `logged_weeks < gate` OR `unclassified_share > max_unclassified` OR `unmapped_share > max_unmapped`, downgrade recommendation rules to `DESCRIPTIVE_ONLY` or `ABSTAIN` (`INSUFFICIENT_HISTORY` / `LOW_MAPPING_COVERAGE` / `UNCLASSIFIED_SETS_PRESENT`).
3. **`R3_INTERRUPTION_CONTEXT` (`M13` Break Handling):** Exclude explicit `break_event`/`deload_event` weeks from `M07`/`M08` denominators; emit neutral return-ramp context when `return_ramp_ratio` is defined. Unlogged gaps remain neutral (`UNLOGGED_GAP`).
4. **`R4_CONFIG_PREREQUISITE` (Target Guard):** If `user_target_direct_sets` is missing, withhold `M08`/`M10` (`MISSING_USER_TARGET`) and fall back to descriptive counts.
5. **`R5_WEAK_MUSCLE_PRIORITY` (`M11`):** If `rating_category == 'weak'` (fresh) AND `>= 4` weeks history AND (`M01 < user_target` or lower within-user rank) AND not suppressed by `R1`–`R3`, emit `TRIGGERED` (`PRIORITY_ATTENTION_GAP`, evidence tier `SUBJECTIVE_RATING + OBSERVED`).
6. **`R6_CONSISTENCY_AND_DESCRIPTIVE_FALLBACK` (`M08` / `L4`):** Report `M08` consistency (if `>= 2` weeks + user target) and always expose descriptive `M01`/`M02`/`M05`/`M06` counts (`DESCRIPTIVE_ONLY` fallback).
- **Conflicting rules:** When multiple informational rules apply (e.g., `CONSISTENT_AT_TARGET` vs `PRIORITY_ATTENTION_GAP` due to subjective `weak` rating), `R1 > R2 > R3 > R4` govern suppression, while non-suppressed descriptive flags emit side-by-side with explicit conflict/priority note (`CONFLICT_RESOLVED_BY_PRECEDENCE`).

---

## 7. Research Dataset Disposition (Group C Only)

- **`Northampton_12_Week` (`d2c96968-...`, `36` IDs):** Group C directional context only (`M3-001`–`004` preserved: unpinned `G1X`/`G2X`, unknown `RPE` scale, `VL FL`/`VL PA` conflict, `I74:J108` formulas).
- **`Northampton_Detraining` (`45fbe56d-...`, `21` IDs):** Group C detraining context only (`M3-001`, `M3-005` log formulas, `M3-006` disputed `MVIC`/`MVEC` aliases/units, unknown cohort age).
- **`Mendeley_Resistance_Study` (`d98d293f-...`, `40` all-subject / `9` biopsy):** Group C mechanistic context only (`M3-007`–`010`, `M3-014` unresolved cross-sheet IDs, `119/123` distribution row sums outside `100%`). Zero cross-sheet or cross-study pooling.
- **`Pelland` (`M3-013`):** Absent and open; no literature search conducted and no optimal-volume thresholds invented.

---

## 8. Provisional App Input Contract

Compatible in principle with `Model1_App_Analytics_Spec_v1.0.md` (`user_id`, `exercise_id`, `equipment_type`, `session_date`, `set_order`, `is_warmup`), without assuming verified Flutter/Supabase table names:

1. **`workout_sets`:** `user_id`, `session_id`, `session_timestamp_utc` (plus local `session_date`), `set_id`, `set_order`, `exercise_id`, `equipment_type`, `is_warmup` (`bool` nullable $\to$ `unclassified` when null), optional `rir` (`float` nullable), `recorded_at_utc` (for causal ordering).
2. **`exercise_mapping_config`:** `mapping_version`, `app_exercise_id`, `catalogue_exercise_id` (nullable), optional `override_id`.
3. **`muscle_ratings`:** `rating_id`, `user_id`, `app_region_id`, `rating_category` (`{'weak', 'average', 'strong'}`), `rated_at_utc`, `optional_note`.
4. **`user_muscle_targets`:** `user_id`, `app_region_id`, `target_direct_sets_per_week` (nullable), `effective_from_date`.
5. **`interruption_events`:** `event_id`, `user_id`, `event_type` (`{'injury', 'break', 'deload'}`), `affected_app_region_id` (nullable for systemic breaks), `start_date`, `end_date` (nullable if ongoing).
