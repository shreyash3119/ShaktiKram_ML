# Model 4 App Deterministic Body Composition Analytics Specification — v1.0

**Feature Scope:** `F08_APP` *(preserving provisional `F08` for Phase E model-family transforms)*, `F06` (BMI), `F07` (WHtR), `T3` / `T4` mathematical identities (`FM_kg`, `FFM_kg`)  
**Target Script:** `scripts/feature_engineering/engineer_model4_app.py` (`v0.1.0`)  
**Shared Utilities:** `scripts/feature_engineering/model4_common.py`  
**Schema Status:** Provisional input contract (real Flutter/Supabase schema and workout/body-composition export unavailable in `ShaktiKram_ML`).

---

## 1. Provisional Input Contract (`body_composition_logs`)

Each record represents one logged user measurement event (`measurement_id` unique within `user_id`):

| Field | Required | Type | Semantics & Validation |
|---|---|---|---|
| `measurement_id` | Yes | `str` | Stable unique measurement identifier |
| `user_id` | Yes | `str` | Stable user identifier |
| `observed_at_utc` | Yes | `datetime (ISO-8601 UTC)` | Physical measurement timestamp |
| `available_at_utc` | No | `datetime (ISO-8601 UTC)` | Ingestion/availability time; defaults to `observed_at_utc` for causal filtering |
| `age_years` | Opt | `float \| None` | User age in years (`18–59` governs BF% estimation eligibility only, **not** descriptive logging) |
| `sex_code` | Opt | `str \| None` | `"M"` / `"F"` (required only for ML BF% estimation or gender-specific checks) |
| `weight_kg` | Opt | `float \| None` | Positive body mass (`kg`, converted only when `unit_provenance` explicitly specifies `kg` or verified `lb`) |
| `height_cm` | Opt | `float \| None` | Positive standing height (`cm`; explicit unit conversion required if verified `m`) |
| `waist_cm` | Opt | `float \| None` | Positive waist circumference (`cm`) |
| `unit_provenance` | Yes | `str` | Explicit source unit tag (e.g., `"metric_kg_cm"`); missing/unknown blocks silent unit conversion |
| `measured_bf_pct` | Opt | `float \| None` | Measured BF% (`0 < x < 100`) if logged from external method |
| `estimated_bf_pct` | Opt | `float \| None` | Externally supplied ML BF% estimate (`0 < x < 100`) — **never computed inside Phase D** |
| `measurement_method` | Opt | `str` | `"dxa"`, `"bia"`, `"4c"`, `"caliper"`, `"anthropometric_estimate"`, `"manual_anthropometry"`, `"unknown"` |
| `estimation_model_id` / `estimation_model_version` | Opt | `str \| None` | Required when `estimated_bf_pct` is supplied |
| `estimator_provenance` | Opt | `str \| None` | Origin descriptor of supplied estimate |
| `supplied_lower_pct` / `supplied_upper_pct` / `supplied_uncertainty_note` | Opt | `float \| str \| None` | Preserved verbatim if supplied; **never fabricated** |

---

## 2. Deterministic Calculations & Abstention Rules

1. **Age-Scope Separation:**
   - `descriptive_logging_eligible = True` whenever `weight_kg` (or height/waist) is physically valid, **even if `age_years` is outside `18–59` or missing**.
   - `bf_estimation_eligible = False` with reason `AGE_OUTSIDE_18_59_MODEL_SCOPE` when `age_years < 18` or `age_years > 59` (or `AGE_MISSING`).
2. **BMI (`F06`) & WHtR (`F07`):**
   - `bmi = weight_kg / ((height_cm / 100.0) ** 2)` when both `weight_kg > 0` and `height_cm > 0`; else `None` (`MISSING_WEIGHT_OR_HEIGHT`).
   - `whtr = waist_cm / height_cm` when both `waist_cm > 0` and `height_cm > 0`; else `None` (`MISSING_WAIST_OR_HEIGHT`).
3. **Measured vs Estimated `BF%` Separation (`bf_pct_effective`):**
   - Never silently pool or overwrite measured and estimated values. Track `bf_source_type` (`"measured"` | `"estimated"` | `"unavailable"`).
   - If both `measured_bf_pct` and `estimated_bf_pct` appear on the same observation, prioritize `measured` for `bf_pct_effective` while preserving both source fields and `estimator_provenance`.
   - When neither valid `measured_bf_pct` nor valid `estimated_bf_pct` exists, return `bf_pct_effective = None` (`BF_UNAVAILABLE`) — **never fabricate BF%**.
4. **Derived `FM_kg` & `FFM_kg` (`T3` / `T4` Identities):**
   - Computed ONLY on the same observation where valid `weight_kg > 0` and `bf_pct_effective` exist (never across unaligned dates for BF%):
     - `fat_mass_kg = weight_kg * (bf_pct_effective / 100.0)`
     - `ffm_kg = weight_kg - fat_mass_kg`
   - When `bf_pct_effective` is unavailable, both remain `None` (`FM_FFM_UNAVAILABLE_NO_BF`).
   - Output `ffm_interpretation_guard = "derived_fat_free_mass_not_measured_hypertrophy"` (never infer muscle gain from FFM changes).

---

## 3. Temporal, Alignment, Deduplication & Trend Safeguards

1. **Causal Cutoff (`as_of_utc`):** Exclude all rows with `available_at_utc > as_of_utc` or `observed_at_utc > as_of_utc` to prevent retroactive leakage.
2. **Duplicate & Conflict Handling:**
   - Deduplicate exact duplicate `measurement_id` rows deterministically.
   - Same `(user_id, observed_at_utc, measurement_method)` with **conflicting** numeric values: withhold from trends and emit `CONFLICTING_SAME_TIMESTAMP_RECORD` rather than silently overwriting.
3. **Measurement Alignment & Staleness:**
   - Optional configurable height carry-forward (`height_staleness_days = 365` provisional default) strictly from earlier observations `<= observed_at_utc`.
   - `weight_kg`, `waist_cm`, and `bf_pct` require same-timestamp alignment by default (`pairing_tolerance_hours = 0`, configurable only with explicit flag) — **no arbitrary cross-date pairing**.
   - Missing logs are never interpolated as stationary values or zero change.
4. **Method & Model-Version Trend Segmentation (`F08_APP`):**
   - Weight/waist/BMI/WHtR trends compute baseline delta and ordinary linear slope over eligible chronologically ordered observations.
   - `BF%`, `FM_kg`, and `FFM_kg` trends are segmented strictly within contiguous runs sharing identical **`bf_source_type`**, **`measurement_method`**, and (when estimated) **`estimation_model_version`**.
   - Any method transition (e.g., `bia` -> `anthropometric_estimate`) or model-version upgrade resets the comparable segment (`TREND_SEGMENT_BROKEN_METHOD_CHANGE` / `TREND_SEGMENT_BROKEN_VERSION_CHANGE`) instead of fitting an uninterrupted slope across incompatible methods.
5. **Provisional Configurable Trend Gate:**
   - Default gate: **`min_trend_observations = 4`** comparable observations spanning **`min_trend_span_days = 21`** days.
   - Below gate: emit explicit `INSUFFICIENT_TREND_HISTORY` (keeping single-point descriptive outputs available).
   - Emit explicit limitation metadata: cross-sectional `BF%` accuracy does not validate longitudinal `BF%`/`FM`/`FFM` change accuracy, and South Asian accuracy remains unvalidated (`M4-032`).

---

## 4. Outputs & Mandatory Targeted Validation (`V_APP_01–V_APP_12`)

- **Function/Pipeline Outputs:** `app_measurement_analytics` (per-measurement `BMI`, `WHtR`, `bf_pct_effective`, `bf_source_type`, `fat_mass_kg`, `ffm_kg`, eligibility & abstention codes, verbatim uncertainty fields), `app_trend_summary` (per-user & metric-segment baseline/latest/delta/slope, eligibility, segment-break flags), `app_coverage_summary`, plus manifest/ledger metadata if invoked on a verified real export.
- **Targeted In-Memory Assertions (No Synthetic CSV Releases):** `V_APP_01` missing `BF%` leaves `FM/FFM` unavailable; `V_APP_02` measured vs estimated separation; `V_APP_03` `FM/FFM` identities; `V_APP_04` invalid/missing units & bounds rejected; `V_APP_05` duplicate & same-timestamp conflict handling; `V_APP_06` `as_of_utc` causal cutoff prevents future leakage; `V_APP_07` method change segments trend; `V_APP_08` model-version change segments trend; `V_APP_09` no arbitrary cross-date BF%/waist pairing & height staleness respected; `V_APP_10` configurable `4-log / 21-day` gate; `V_APP_11` `age < 18` or `> 59` blocks `BF%` estimation while retaining descriptive weight/BMI logging; `V_APP_12` missing provenance / non-fabricated uncertainty / non-muscle-gain guard.
