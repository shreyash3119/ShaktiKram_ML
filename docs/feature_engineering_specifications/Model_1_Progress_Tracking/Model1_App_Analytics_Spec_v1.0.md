# Model 1 — Deterministic App Analytics & Personal Trends Specification (D3 v1.0)

**Component:** App Deterministic Analytics (`O1`, `T4`, `T5`) · **Stage:** D3 Finalized Specification · **Date:** 2026-12-15  
**Design basis:** `Model1_Phase_D_Design_v1.0.md` §2. **Separation rule:** App-derived deterministic analytics are strictly independent of external dataset releases (`Jukic_2023`, `3-7RM_Strength_Test`, `OpenPowerlifting`).

---

## 1. Input Contract (`app_workout_sets`)

| Column | Type | Units | Required | Null / Invalid Handling |
|---|---|---|---|---|
| `user_id` | `string` | — | Yes | Reject record if blank |
| `exercise_id` | `string` | — | Yes | Reject record if blank; no cross-exercise pooling |
| `equipment_type` | `string` | — | Yes | Partition key `(user_id, exercise_id, equipment_type)` |
| `session_date` | `ISO-8601 date` | `YYYY-MM-DD` | Yes | Reject if unparsable |
| `set_order` | `int` | `1..k` | Yes | Deterministic ordering within `(user_id, session_date, exercise_id, equipment_type)` |
| `weight_kg` | `float` | `kg` | Yes | Exclude set if `<= 0` or non-finite; log exclusion reason |
| `reps` | `int` | `count` | Yes | Exclude set if `<= 0` |
| `is_warmup` | `bool` | — | Optional | If null: treat as working set and set `warmup_flag_missing = true`, `confidence = 'low'` |
| `body_mass_kg` | `float` | `kg` | Optional | Dated series `(user_id, measured_date, body_mass_kg > 0)`; nulls `F04` if absent |
| `rir` | `float` | `reps` | Optional | Retained for audit only; `F01` RIR-adjusted & `F07` hard sets **deferred** |
| `break_deload_injury_flag` | `bool` | — | Optional | Required for adjusted `F14` plateau gating; if absent, `F14` remains disabled/withheld |

---

## 2. Finalized Feature & Rule Registry

### 2.1 Group A — Approved Minimum Scope
All outputs are expressed in `kg`, `reps`, `days`, `ratio`, or `%/month`. Default e1RM formula for `F01` remains **undecided** during Phase D (`formula_id` is a required configuration parameter in `{'epley', 'brzycki', 'lombardi', 'mayhew'}`; default provisional evaluation computes all four or selects via config). Provisional `max_reps_cap = 10` (configurable).

| ID | Grain | Exact Formula / Rule | Output Type & Unit | Eligibility & Confidence Flags |
|---|---|---|---|---|
| **F01** | `S` (set) | If `reps == 1`: `weight_kg`. Else: `epley`: `w*(1+r/30)`; `brzycki`: `w*36/(37-r)` (`r<37`); `lombardi`: `w*(r**0.10)`; `mayhew`: `100*w/(52.2+41.9*exp(-0.055*r))`. | `float` (`kg`) | `f01_eligible = (not is_warmup) and (reps >= 1) and (weight_kg > 0)`; `f01_low_conf = (reps > max_reps_cap) or warmup_flag_missing` |
| **F02** | `X` (exercise-session) | `max(F01)` over working sets (`is_warmup != true`) within `(user_id, session_date, exercise_id, equipment_type)` where `reps <= max_reps_cap` if high-conf, else max over all working sets with `f02_low_conf = true`. | `float` (`kg`) | `f02_eligible = working_set_count >= 1`; `reason = 'NO_WORKING_SETS'` if 0 |
| **F03** | `L` (session $t$) | `best_to_date_kg = max(F02)` over `d <= t`; `prior_best_kg = max(F02)` over `d < t`; `rolling_28d_kg = max(F02)` over `(t-28d, t]`; `rolling_90d_kg = max(F02)` over `(t-90d, t]` (plus strict `< t` prior variants for `F08`/`F10`). | `float` (`kg`) | `prior_best_kg = null` on first exposure (`cold_start = true`) |
| **F04** | `X` / `L` | `rel_strength = F02 / latest_body_mass_kg` (using latest `body_mass_kg` with `measured_date <= t`). | `float` (`ratio`) | `f04_eligible = f02_eligible and (body_mass_kg is not null)`; `bm_age_days = t - measured_date` |
| **F05** | `L` | `abs_strength_kg = rolling_90d_kg` (or `best_to_date_kg`, labeled separately). | `float` (`kg`) | Same as `F03` |
| **F06** | `S` / `X` | `max_reps_at_load`: max `reps` at exact `weight_kg` (`d <= t`); `rep_pr_flag`: `reps > max(prior_reps at weight >= weight_kg)` (`d < t`); `max_reps_ge_pct`: max `reps` among sets with `weight_kg >= x * prior_best_kg`. | `int` / `bool` | Requires `prior_best_kg` for `%` metric; `rep_pr_flag = false` if no prior exposure at `>= weight_kg` |
| **F07** | `X` / `W` | `session_volume_load_kg = sum(weight_kg * reps)` over working sets; `weekly_volume_load_kg = sum` over ISO week or `[t-6d, t]`. | `float` (`kg*reps`) | Excludes `is_warmup == true`; never summed across `exercise_id`/`equipment_type` |
| **F08** | `S` / `X` | `rel_intensity = weight_kg / prior_best_kg`; session mean, max, and working-set shares in `<0.60`, `[0.60, 0.75)`, `[0.75, 0.85]`, `>0.85`. | `float` (`ratio`) | Requires `prior_best_kg > 0` (`d < t`); null on first exposure |
| **F09** | `W` / `L` | `exposures_7d`, `exposures_28d` (distinct session dates in `[t-6d, t]`, `[t-27d, t]`); `days_since_last_exposure = t - prev_session_date`. | `int` (`count` / `days`) | `days_since_last_exposure = null` on first exposure |
| **F10** | `L` | `e1rm_pr_flag = (F02 > prior_best_kg)`; `pr_pct_gain = (F02 - prior_best_kg) / prior_best_kg`; `days_since_pr`; `prs_last_8w`, `prs_last_12w`. | `bool` / `float` / `int` | Strictly uses `d < t` for `prior_best_kg` |
| **F11** | `L` | Theil–Sen slope (median pairwise `(y_j - y_i) / (d_j - d_i) * 30.4375 / median(y) * 100`) over trailing window (default `90d`), plus bootstrap 95% CI. | `float` (`%/month`) | Provisional eligibility: `n_sessions >= 4` AND `span_days >= 21` (configurable) |

### 2.2 Group B, C, and D Status
- **Group B (Conditional / disabled by default):** `F04_allometric` (`e1RM / BM^0.67`), `F11_trend_class` (`T4`), `F12` (`MAD/median` over `N >= 5` sessions), `F13` (robust $z$-score vs trailing median `< t`), and **`F14` / `T5` plateau detection** (disabled by default until configurable thresholds `delta, N, T, eps` and `break_deload_injury_flag` inputs are provided).
- **Group D (Deferred / Blocked):** `F01_rir_adjusted`, `F07_hard_sets`, `F26` (warm-up/rest/session duration), `F27` (cross-dataset pooling), `T3` (supervised individual gym-strength forecasting).

---

## 3. Output Artifacts, Lineage, and Validation

- **Module target (D4):** Shared pure-Python/NumPy utility module (`scripts/feature_engineering/model1_common.py` or `src/` utility) consumed by app analytics tests and `3-7RM` / `Jukic` candidate `F01` calculations.
- **Expected release artifacts (D4):** `app_set_features`, `app_session_features`, `app_lifter_trends`, `feature_definitions.csv`, `validation_results.csv`, `release_manifest.json` (executed against synthetic/fixture contract vectors in D4; no live user database required).
- **Mandatory validation checks (`V01`–`V06`):**
  - `V01`: Non-negative/positive `weight_kg` and `reps` enforcement; rejected-row accounting.
  - `V02`: Strict `(user_id, exercise_id, equipment_type)` isolation (zero cross-equipment aggregation).
  - `V03`: `F01(reps=1) == weight_kg` across all four candidate formulas; monotonic cap flagging at `reps > max_reps_cap`.
  - `V04`: Strict causal cutoff (`d < t`) verified for `prior_best_kg`, `F08`, `F10`, and `F13`.
  - `V05`: `F11` returns `null` when `n_sessions < 4` or `span_days < 21`; `F14` remains disabled/null by default.
  - `V06`: Fixture test-vector checksum & schema parity pass.
