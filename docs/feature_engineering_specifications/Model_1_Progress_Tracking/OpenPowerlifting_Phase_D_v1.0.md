# OpenPowerlifting — Phase D Feature Engineering Specification (D3 v1.0)

**Dataset:** `OpenPowerlifting` (Model 1 · Primary External Competition Reference) · **Stage:** D3 Finalized Specification · **Date:** 2026-12-15  
**Phase C binding:** Run `40f0f8a5-9def-486d-a699-c5766e20950a` (`preprocess_openpowerlifting.py v0.1.1`), input `datasets/progress_tracking/processed/OpenPowerlifting/competition_results.csv` (`4,063,068` rows × `31` cols).  
**Design basis:** `Model1_Phase_D_Design_v1.0.md` §3.3 & §5.

---

## 1. Scope, Verified D3 Counts vs D4-Computed Counts

- **Initial development scope:** `Equipment == 'Raw'` AND `Event == 'SBD'`.
- **D3-verified counts (from Phase C + targeted D3 coverage check):**
  - `Raw + SBD` source rows: **`1,201,640`** (`435,951` distinct `lifter_id`).
  - Exact-row duplicates removed (identical on all `30` non-`source_record_id` columns): **`718`** $\to$ **`1,200,922`** post-exact rows (`1,124,185` distinct `(lifter_id, Date)` keys).
  - Conflicted same-date `(lifter_id, Date)` keys (`>1` post-exact row on same date): **`75,017`** (`6.7%` of distinct keys) $\to$ withheld from clean anchors (no arbitrary row selection).
  - `Age` coverage (after exact collapse): **`1,030,365 / 1,200,922` (`85.8%`)** overall (`<2010`: `68.6%`; `2010–2017`: `80.5%`; `2018–2026`: `87.5%`; `F`: `85.9%`, `M`: `85.8%`, `Mx`: `88.8%`).
  - Clean consecutive pairs within provisional `90–548` day horizon: **`429,459`** pairs total; **`377,564` (`87.9%`)** have `Age` on both meets.
- **Counts established only during D4 execution:** Per-lift (`Best3SquatKg > 0`, `Best3BenchKg > 0`, `Best3DeadliftKg > 0`) target-eligible pair counts, `BodyweightKg > 0` pair exclusions, exact train/validation/temporal-holdout split counts, and `F15` percentile cell counts.

---

## 2. Deterministic Deduplication, Missingness & Three-Tier Eligibility

1. **Exact-duplicate collapse:** Group `Raw + SBD` rows by all `30` columns excluding `source_record_id`; emit `1` canonical row per unique tuple, recording collapsed `source_record_id` list/count in lineage (`718` excess rows collapsed).
2. **Same-date conflict withholding:** Group post-exact rows by `(lifter_id, Date)`. If `count == 1`, mark `same_date_conflict = false`. If `count > 1`, mark `same_date_conflict = true`, **do not arbitrarily select a winner**, and withhold all rows in that `(lifter_id, Date)` group from `feature_available` anchors and `T2` consecutive-pair endpoints (log all `75,017` conflicted keys in `coverage_eligibility` / `lineage`).
3. **Age & Sex handling:**
   - **Age is optional initially:** Preserve missing-`Age` records (`Age = NULL`, `age_present = false`). Do **not** drop missing-`Age` rows at Phase D; add `age_pair_complete` flag so downstream `T2` or age-stratified components can opt in cleanly without losing `12.1%–14.2%` of valid lifters.
   - **Sex preserved verbatim:** Keep all original `Sex` values (`M`, `F`, `Mx`) with zero forced recoding; downstream evaluation flags thin strata (e.g. `Mx`: `161` rows).
4. **Three independent eligibility flags:**
   - `feature_available` (meet $t$ anchor): `not same_date_conflict` AND `BodyweightKg > 0` AND valid ISO `Date`.
   - `target_eligible_{squat,bench,deadlift}` (pair $(t, t+1)$): consecutive clean anchors (`not same_date_conflict` at $t$ and $t+1$), `90 <= (Date_{t+1} - Date_t).days <= 548`, and `Best3{Lift}Kg > 0` at both $t$ and $t+1$ (`feature_available` at $t$ is `true`).
   - `evaluation_eligible_{lift}`: `target_eligible_{lift}` AND non-null `Sex` AND valid `temporal_split` assignment (`train` / `val` / `temporal_test`), with `age_pair_complete` recorded separately for age-stratified evaluation.

---

## 3. Feature & Target Definitions (`Raw + SBD`)

### 3.1 Separate Lift-Specific Targets (`O3` / `T2`, Group B)
- **`T2_squat`**, **`T2_bench`**, **`T2_deadlift`** (separate tables / targets; `TotalKg` excluded as primary target):
  - `y_log_ratio_{lift} = ln(Best3{Lift}Kg_{t+1} / Best3{Lift}Kg_t)` (`float`, log-ratio).
  - Target audit metadata (strictly excluded from predictor allowlist): `target_meet_date`, `target_source_record_id`, `target_best3_{lift}_kg`, `horizon_days_observed = (Date_{t+1} - Date_t).days` (`int`, `90..548`).

### 3.2 Strictly Earlier-History Predictors (`F16`, Group B) & Context (`F15`, Group B)
All `F16` predictors at meet $t$ use **only** clean meets $\le t$ of `lifter_id` (zero meet $t+1$ or future-interval leakage):

| Predictor | Type / Unit | Exact Definition (at meet $t$) | Missing / Cold-Start |
|---|---|---|---|
| `sex` | `string` | Source `Sex` (`M`, `F`, `Mx`) | Preserved verbatim |
| `age_years` | `float` (`years`) | Source `Age` at meet $t$ | Nullable; `age_present` flag |
| `bodyweight_kg` | `float` (`kg`) | `BodyweightKg` at meet $t$ (`> 0`) | Required for `feature_available` |
| `current_best_{lift}_kg` | `float` (`kg`) | `Best3{Lift}Kg` at meet $t$ (`> 0`) | Required for `T2_{lift}` |
| `current_rel_{lift}` | `float` (`ratio`) | `Best3{Lift}Kg / BodyweightKg` at meet $t$ | Derived from valid $t$ |
| `prior_meet_count` | `int` (`count`) | Count of clean meets strictly before $t$ (`0` at first clean meet) | `0` if none |
| `days_since_prev_meet` | `int` (`days`) | `Date_t - Date_{t-1}` (if `prior_meet_count >= 1`) | `NULL` if `prior_meet_count == 0` |
| `prev_log_change_{lift}` | `float` (`log-ratio`) | `ln(Best3{Lift}Kg_t / Best3{Lift}Kg_{t-1})` | `NULL` if `prior_meet_count == 0` or `Best3_{t-1} <= 0` |
| `prev_bw_change_kg` | `float` (`kg`) | `BodyweightKg_t - BodyweightKg_{t-1}` | `NULL` if `prior_meet_count == 0` |
| `weight_class_changed` | `bool` | `WeightClassKg_t != WeightClassKg_{t-1}` | `NULL` if `prior_meet_count == 0` or blank class |
| `temporal_split` | `string` | Deterministic assignment combining `lifter_id` group split + temporal cutoff on `Date_t` | Zero `lifter_id` overlap across splits |

- **`F15` Percentile context (Group B):** Cross-sectional percentiles (`p10, p25, p50, p75, p90`) of `Best3{Lift}Kg / BodyweightKg` over clean non-conflicted `Raw + SBD` anchors grouped by `(Sex, AgeClass, WeightClassKg)` with explicit `n_records` and `thin_stratum_flag = (n_records < 30)`.
- **Excluded / Group C / Leakage blocks:** Never include `TotalKg`, `Place`, `Dots`, `Wilks`, `Glossbrenner`, `Goodlift`, `horizon_days_observed`, or any $t+1$ field in `F16` predictor allowlists. `F17`/`T8` (`lift_attempts.csv.gz`) deferred to Group C.

---

## 4. Output Artifacts, Lineage, and Validation

- **Output root:** `datasets/progress_tracking/features/OpenPowerlifting/v1.0/`
- **Artifacts:**
  - `opl_raw_sbd_anchors.csv.gz` (all `1,124,185` post-exact `(lifter_id, Date)` keys with `feature_available`, `same_date_conflict`, `F16` predictors, and `temporal_split`).
  - `opl_t2_pairs_squat.csv.gz`, `opl_t2_pairs_bench.csv.gz`, `opl_t2_pairs_deadlift.csv.gz` (separate per-lift targets with `target_eligible_*`, `evaluation_eligible_*`, `age_pair_complete`, and `horizon_days_observed` metadata).
  - `opl_percentile_reference.csv` (`F15` descriptive context table).
  - `coverage_eligibility.csv`, `lineage.csv` (collapsed exact-dupe & conflicted same-date `source_record_id` mapping), `feature_definitions.csv`, `validation_results.csv`, `unresolved_issues.csv` (`M1-008`, `M1-010`, `M1-019`), `transformation_log.csv`, `release_manifest.json` (+ `.sha256`).
- **Mandatory validation checks (`V01`–`V08`):**
  - `V01`: Phase C `run_id` & `competition_results.csv` SHA-256 unchanged.
  - `V02`: Exact count reconciliation: `1,201,640` `Raw+SBD` rows = `718` exact dupes + `1,200,922` post-exact rows (`1,124,185` `(lifter_id, Date)` anchors).
  - `V03`: `75,017` conflicted same-date anchors flagged `same_date_conflict == true` and `0` included as `T2` endpoints.
  - `V04`: Every `T2` pair satisfies `90 <= horizon_days_observed <= 548` and positive lift values at $t$ and $t+1$.
  - `V05`: Zero predictor columns from `{horizon_days_observed, TotalKg, Place, Dots, Wilks, Glossbrenner, Goodlift}` or $t+1$ fields.
  - `V06`: Zero `lifter_id` overlap across `train` / `val` / `temporal_test` splits.
  - `V07`: Missing `Age` preserved (`age_present == false`) and all `Sex` values (`M`, `F`, `Mx`) preserved without recoding.
  - `V08`: Schema, spot-check lineage, staged atomic write, and output SHA-256 verification pass.
- **Downstream restrictions:** Competitive powerlifters only; `lifter_id` is a name-hash pseudonym (`M1-019`); no individual gym-strength forecast claims.
