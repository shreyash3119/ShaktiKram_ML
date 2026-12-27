# Model 3 — Configurable Rules Engine & Research Disposition Specification (D3 v1.0)

**Component:** `L2`–`L4` Rules Engine & Group C/D Boundaries · **Stage:** D3 Finalized Specification · **Date:** 2026-12-15  
**Design Basis:** `Model3_Phase_D_Design_v1.0.md` §§3.3, 6–7; consumes `Model3_App_Analytics_Spec_v1.0.md` outputs.

---

## 1. Rule Precedence & Output Schema

**Strict Precedence Order:**
`R1_INJURY_GUARD` > `R2_DATA_SUFFICIENCY` > `R3_INTERRUPTION_CONTEXT` > `R4_CONFIG_PREREQUISITE` > `R5_WEAK_MUSCLE_PRIORITY` > `R6_CONSISTENCY_AND_DESCRIPTIVE_FALLBACK`

Every rule evaluation row for `(user_id, app_region_id, as_of_date, rule_id)` emits:
- `rule_id` (`string`), `feature_id` (`string`), `status` (`enum{'TRIGGERED', 'SUPPRESSED', 'DESCRIPTIVE_ONLY', 'ABSTAIN'}`), `evidence_tier` (`enum{'OBSERVED', 'SOURCE_DECLARED_MAPPING', 'USER_CONFIGURED', 'SUBJECTIVE_RATING'}`), `confidence_gate_passed` (`bool`), `reason_codes` (`semicolon-delimited`), `explanation_text` (`string`), `prohibited_claim_check` (`bool == true`).
- **Banned language invariant:** Output text must never state or imply predicted hypertrophy, muscle growth/loss forecasts, medical diagnoses, recovery timelines, or automated volume prescriptions.

---

## 2. Deterministic Rule Conditions & Conflict Resolution

| Precedence / Rule | Trigger Condition | Action & Reason Codes |
|---|---|---|
| **1. `R1_INJURY_GUARD`** | `active_injury_flag == true` on `app_region_id` at `as_of_date` | Sets `M10` and `M11` to `SUPPRESSED` (`SUPPRESSED_INJURY_GUARD`); outputs observed `M01`/`M02` only. Zero medical claims. |
| **2. `R2_DATA_SUFFICIENCY`** | `set_classification_coverage < 0.95` OR `working_set_mapping_coverage_global < 0.90` OR `working_set_mapping_coverage_region < 0.90` OR `confirmed_qualifying_weeks < gate` | Downgrades recommendation rules (`M10`, `M11`, `M08`) to `ABSTAIN` or `DESCRIPTIVE_ONLY` (`LOW_CLASSIFICATION_COVERAGE`, `LOW_MAPPING_COVERAGE`, `INSUFFICIENT_HISTORY`). Preserves observed descriptive counts. |
| **3. `R3_INTERRUPTION_CONTEXT`** | `break` or `deload` event overlaps trailing window | Excludes break weeks from `M07`/`M08` denominators; qualifies `M10`/`M11` (`BREAK_CONTEXT_ACTIVE`); emits `return_ramp_ratio` descriptively. Missing logs remain `UNLOGGED_GAP`. |
| **4. `R4_CONFIG_PREREQUISITE`** | `user_target_direct_sets_per_week is null` | Suppresses/abstains `M08` and `M10` (`MISSING_USER_TARGET`); **does not block `M15`** descriptive rating changes. |
| **5. `R5_WEAK_MUSCLE_PRIORITY`** (`M11`) | `R1`–`R3` clear AND `rating_status in {'current', 'aging'}` AND `rating_category == 'weak'` AND `confirmed_qualifying_weeks >= 4` AND (`M01_4w_mean < user_target` OR `M01_4w_mean` in lower third of user's mapped muscles) | Emits `TRIGGERED` (`PRIORITY_ATTENTION_GAP` + `RATING_AGING_REMINDER` if `15–28`d). If `rating_status == 'stale'` (`>28`d) or `'unknown'`, suppresses `M11` (`RATING_STALE_OR_MISSING`). **Strong ratings never auto-reduce target volume.** |
| **6. `R6_CONSISTENCY_AND_DESCRIPTIVE_FALLBACK`** | `confirmed_qualifying_weeks >= 2` and `user_target` set (`M08`), else descriptive fallback | Reports `M08` consistency (`TRIGGERED`), `M09` balance ratios (`DESCRIPTIVE_ONLY`, `>= 4` weeks), `M15` rating delta (`DESCRIPTIVE_ONLY`), or `M01`/`M02` observed fallback (`DESCRIPTIVE_ONLY`). |

- **Conflicting-rule resolution:** `R1 > R2 > R3 > R4` override downstream recommendations cleanly. If `M08` reports `CONSISTENT_AT_TARGET` while `M11` triggers due to subjective `weak` rating (lower within-user rank), both facts are reported side-by-side with `reason_codes` including `CONFLICT_RESOLVED_BY_PRECEDENCE` ("observed target met; user-rated weak priority flagged for review").

---

## 3. Conditional Group B & Blocked/Deferred Scope

- **`M09` (Balance ratios):** Descriptive `M01_4w(region_a) / M01_4w(region_b)` (e.g., upper push/pull or quad/hamstring) over `>= 4` qualifying weeks when denominator `> 0`; zero universal ideal ratios.
- **`M10` (Undertrained indicator):** Requires `R1`–`R4` clear + `>= 4` qualifying weeks + `M01 < user_target_direct_sets_per_week` for `>= N_under` consecutive qualifying weeks (configurable default `N_under = 2`).
- **`M11` (Categorical weak-muscle priority):** Strictly `weak`/`average`/`strong`; never converts ratings to numeric scores.
- **`M15` (Subjective rating change):** Pairs latest two causal ratings `(rating_{k-1} -> rating_k)` with `M01_4w` change over that interval (`DESCRIPTIVE_ONLY`); **explicitly independent of `user_muscle_targets`** (`R4` never blocks `M15`).
- **Disabled / Deferred / Blocked:** `M03` fractional sets **disabled**; `M04` RIR sets & `M12` Model 1 overload **deferred**; `M16` optimal-volume bands **blocked** (`M3-013` Pelland unresolved).

---

## 4. Research Dataset Disposition (Group C Only)

`Northampton_12_Week` (`d2c96968-...`, `36` IDs; `M3-001`–`004`), `Northampton_Detraining` (`45fbe56d-...`, `21` IDs; `M3-001`/`005`/`006`), and `Mendeley_Resistance_Study` (`d98d293f-...`, `40` all-subject / `9` biopsy; `M3-007`–`010`/`014`) remain **Group C descriptive scientific references only**. **No D4 feature engineering scripts, training matrices, pooled tables, or longitudinal targets** are built for these datasets.
