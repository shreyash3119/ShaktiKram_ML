# Model 3 — Deterministic App Analytics & Input Contract Specification (D3 v1.0)

**Component:** `L1`–`L2` App Training-Stimulus Analytics · **Stage:** D3 Finalized Specification · **Date:** 2026-12-15  
**Design Basis:** `Model3_Phase_D_Design_v1.0.md` §§3–5, 8; compatible in principle with `Model1_App_Analytics_Spec_v1.0.md`.  
**Integration Gate:** No real workout export or Flutter/Supabase schema exists in this repository. Do **not** assume production schema compatibility or modify the main application.

---

## 1. Provisional App Input Contract (5 Tables)

Causal ordering invariant: every evaluation at timestamp `as_of_utc` (and local date `as_of_date`) filters `available_at_utc <= as_of_utc` and `effective_from_date <= as_of_date` so future targets, mapping overrides, or ratings never leak into historical windows.

1. **`workout_sets`:**
   - Required: `user_id` (`string`), `session_id` (`string`), `session_timestamp_utc` (`ISO-8601 UTC`), `session_date` (`YYYY-MM-DD` local), `set_id` (`string`), `set_order` (`int >= 1`), `exercise_id` (`string`), `equipment_type` (`string`), `recorded_at_utc` (`ISO-8601 UTC`).
   - Optional/Nullable: `is_warmup` (`bool | null` $\to$ `confirmed_warmup` if `true`, `confirmed_working` if `false`, **`unclassified`** if `null`), `weight_kg` (`float > 0 | null`), `reps` (`int > 0 | null`), `rir` (`float | null`, audit-only; `M04` deferred).
   - Duplicate handling: Collapse exact duplicate `(user_id, session_id, set_id, set_order, exercise_id, is_warmup, weight_kg, reps)` rows; withhold conflicting duplicate `set_id`/`set_order` rows (`CONFLICTING_DUPLICATE_SET`).
2. **`exercise_mapping_config`:** `mapping_version` (`string`), `app_exercise_id` (`string`), `catalogue_exercise_id` (`string | null`), `override_id` (`string | null`), `effective_from_utc` (`ISO-8601 UTC`). Unmapped exercises remain in history (`UNMAPPED_EXERCISE`).
3. **`muscle_ratings`:** `rating_id` (`string`), `user_id` (`string`), `app_region_id` (`string`), `rating_category` (`enum{'weak', 'average', 'strong'}` — reject numeric `1–5`), `rated_at_utc` (`ISO-8601 UTC`), `optional_note` (`string | null`).
   - Causal staleness at `as_of_date` (`age_days = (as_of_date - rated_date).days` for latest rating with `rated_at_utc <= as_of_utc`): `0–14`d = **`current`**; `15–28`d = **`aging`** (emit reminder indicator); `> 28`d = **`stale`** (suppress rating-dependent recommendations); none = **`unknown`**.
4. **`user_muscle_targets`:** `user_id` (`string`), `app_region_id` (`string`), `target_direct_sets_per_week` (`int > 0 | null`), `effective_from_date` (`YYYY-MM-DD`).
5. **`interruption_events`:** `event_id` (`string`), `user_id` (`string`), `event_type` (`enum{'injury', 'break', 'deload'}`), `affected_app_region_id` (`string | null` for systemic break/deload), `start_date` (`YYYY-MM-DD`), `end_date` (`YYYY-MM-DD | null` if ongoing).

---

## 2. Exact Data-Quality Indicators & Coverage Gates (`M14`)

Use separate quality indicators — **never** an arbitrary composite confidence score. All indicators below are **provisional engineering safeguards** (not scientifically validated thresholds):

| Indicator | Exact Numerator / Denominator (over evaluation window `W`) | Zero-Denominator Behavior | Provisional Gate |
|---|---|---|---|
| `set_classification_coverage` (global & per-session) | `confirmed_working_sets + confirmed_warmup_sets` / `total_valid_nonconflicted_sets` | `null` (`reason = 'NO_LOGGED_SETS'`) | `>= 0.95` (`95%`) |
| `working_set_mapping_coverage_global` | `mapped_confirmed_working_sets` / `confirmed_working_sets` | `null` (`reason = 'NO_CONFIRMED_WORKING_SETS'`) | `>= 0.90` (`90%`) |
| `working_set_mapping_coverage_region` | Region-relevant mapped working sets / (`mapped_region_working_sets + unmapped_confirmed_working_sets`) | `null` if `0` sets | `>= 0.90` (`90%`); **global coverage never overrides region-level unmapped uncertainty** |

- Below `95%` classification coverage or `90%` mapping coverage (either global or region-specific), **preserve observed descriptive counts** (`M01`, `M02`, `M05`, `M06`) and **suppress recommendations** dependent on complete accounting (`LOW_CLASSIFICATION_COVERAGE` / `LOW_MAPPING_COVERAGE`).

---

## 3. Finalized Group A Deterministic Features

All weekly tables align to Monday-start ISO weeks (`iso_week`), distinguishing `calendar_span_weeks`, `logged_session_weeks`, and `confirmed_qualifying_weeks`. **Missing logs never become confirmed rest days or zero stimulus.**

| ID | Grain & Window | Exact Formula & Types | Eligibility & Missing/Duplicate Handling |
|---|---|---|---|
| **M01** | `(user_id, app_region_id, iso_week)` (`int`) | `direct_working_sets`: count of `confirmed_working` sets mapped `direct` to `app_region_id` (post set-level `direct > indirect` deduplication). | Eligible from 1st session with `>= 1` `confirmed_working` set; mark `partial_week_flag = true` if week span incomplete (`as_of_date < week_end` or `first_log_date > week_start`). Excludes `unclassified` and `unmapped` sets. |
| **M02** | `(user_id, app_region_id, iso_week)` (`int`) | `indirect_working_sets`: count of `confirmed_working` sets mapped `indirect` (and not `direct`) to `app_region_id`. | Strictly separate from `M01`; never combined into `M03` (disabled). |
| **M05** | `(user_id, app_region_id, iso_week)` (`int`) | `direct_frequency`: count of distinct `session_date`s in week with `>= 1` `direct` confirmed working set (`any_frequency` optional alongside). | Observed period only; `partial_week_flag` attached; zero inferred rest days. |
| **M06** | `(user_id, app_region_id, iso_week)` (`int`) | `distinct_direct_exercises` (and separate `distinct_indirect_exercises`) mapped to `app_region_id`. | Unmapped exercises reported in `unmapped_distinct_exercises` (`int`). |
| **M07** | `(user_id, app_region_id, as_of_date)` (`int`, `float`) | `recent_4w_direct = sum(M01[w-3..w])`, `prev_4w_direct = sum(M01[w-7..w-4])`, `delta_4w = recent - prev`, `pct_change_4w = delta / prev` (`null` if `prev == 0`). | Requires `8` non-break qualifying weeks (`[w-7..w]`); break weeks excluded (never interpolated). Emits `INSUFFICIENT_HISTORY` below 8 weeks. |
| **M08** | `(user_id, app_region_id, as_of_date)` (`float`) | `consistency_rate = qualifying_weeks_meeting_target / qualifying_non_break_weeks` in trailing window (min `2` weeks). | Requires `>= 2` non-break qualifying weeks AND non-null `user_target_direct_sets`; break weeks excluded from denominator. |
| **M13** | `(user_id, app_region_id, as_of_date)` (`int`, `bool`, `float`) | `unlogged_gap_days = as_of_date - last_direct_session_date` (or `null` if none); `active_injury_flag` (`bool`); `break_weeks_8w` (`int`); `return_ramp_ratio = current_week_M01 / pre_break_4w_mean_M01` (only when break logged & `pre_break_4w_mean > 0`). | Available whenever recorded; `unlogged_gap_days` is never labeled confirmed rest. |
| **M14** | `(user_id, app_region_id, as_of_date)` | Emits `calendar_span_weeks`, `logged_session_weeks`, `confirmed_qualifying_weeks`, `set_classification_coverage`, `working_set_mapping_coverage_global`, `working_set_mapping_coverage_region`, `rating_status`, `rating_age_days`, `rir_known_share`. | Always emitted (`any` history); governs `L3` suppression & abstention. |

**Lineage & Outputs (D4.2):** `muscle_weekly_stimulus.csv`, `muscle_history_summary.csv`, `coverage_eligibility.csv`, `lineage.csv` (mapping every output row to `session_id` / `set_id` / `mapping_version`), `feature_definitions.csv`, `validation_results.csv`, `unresolved_issues.csv`, `transformation_log.csv`, `release_manifest.json` + `.sha256`.
