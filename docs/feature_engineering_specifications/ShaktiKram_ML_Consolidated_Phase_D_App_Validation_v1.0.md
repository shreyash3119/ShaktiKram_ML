# ShaktiKram ML — Consolidated Phase D Real Application Validation Addendum v1.0

**Date:** 2026-12-22  
**Status:** **FORMALLY CLOSED — Owner Approved (2026-12-22) within verified supported scope.** Real-data validation (`APP-SCHEMA-CONTRACT`) executed via read-only access to `F:\Projects\ShaktiKram` (`reconciled.db`, SHA-256 unchanged, de-identified). **Model 2 Phase D remains formally closed** (questionnaire compatibility inspected read-only). **No Phase F work performed; main application repository untouched.**  
**Official Project Progress:** **20/24 (83.3%)** *(advanced from 17/24 [70.8%]: Models 1, 3 & 4 Phase D formally closed; 4/4 Phase D milestones complete; 4 Phase F milestones remain unstarted).*

**Validation Artifacts:**
- De-identified export (`SHA-256` verified, zero PII/secrets): `datasets/app_validation/shaktikram_real_v1.0/` (`export_manifest.json` `e1de2e5f65917c46...`)
- Shared adapter & consolidated runner: [validate_phase_d_app_real.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/validate_phase_d_app_real.py)
- Machine-readable validation summary: [phase_d_app_validation_summary.json](file:///F:/Projects/ShaktiKram_ML/artifacts/phase_d_app_validation/run_v1.0/phase_d_app_validation_summary.json) (`.sha256` **MATCH**)

---

## 1. Real Application Schema Evidence (`F:\Projects\ShaktiKram`)

- **Storage architecture:** SQLite schema v6 generic JSON document store `records(entity, id, server_rev, server_data, data, dirty, deleted, local_date, occurred_at)` + `record_refs` (plus `outbox`, `sync_state`, `insight_cache`, `export_log`, `live_workout`). Authoritative vocabularies live under `shared/vocabulary/*.json` and contracts under `shared/api_contracts/*.md`.
- **Bounded de-identified extract (`reconciled.db`, `2026-12-10`, live rows):** `225` `sets` (`12` sessions with sets, `14` total `workout_sessions`, `2026-11-12..2026-12-09`), `151` `exercises`, `437` `exercise_muscles`, `29` `muscles`, `1` `muscle_assessments` (`29` items), `1` `personal_targets`, `2` `body_measurements`, `2` `profile_versions`, `35` `schedule_entries` (`1` rest day), `1` `pain_entries`, `2` `daily_checkins`.
- **Absent / zero-row entities in real DB:** `injuries (0)`, `injury_updates (0)`, `planned_breaks (0)`, `break_events (0)`, `exercise_restrictions (0)`, `waist` measurements `(0)`, `profile_versions.sex` field **(absent)**, `personal_targets.muscle_targets` **(absent)**, `exercises.exercise_type` **(absent on all 151 legacy rows)**.

---

## 2. Shared Application-to-ML Field Mapping & Adapter Classification

| Source Entity / Field | Target ML Field | Status | Transformation / Finding |
|---|---|---|---|
| `sets.session_exercise_id → session_exercises.{session_id, exercise_id}` | `session_id`, `exercise_id` | **Adapter** | Real `sets` lack direct `session_id`/`exercise_id`; joined via `session_exercises`. |
| `sets.set_number` + `sets.set_type` (`warmup`/`working`) | `set_order`, `is_warmup` | **Adapter (critical fix)** | App numbers warm-up & working sets separately (`1..k`, `1..m`). Adapter assigns sequential `set_order = 1..(k+m)` per `(session_id, session_exercise_id)`. Eliminated **12 false `CONFLICTING_DUPLICATE_SET` exclusions**. |
| `exercises.exercise_type` | load/rep semantics | **Legacy gap (Phase F)** | Missing on all `151/151` rows (`weighted` fallback per `exercise_types.md`). **`20` real zero-weight sets** are bodyweight (`Chest dips`: 5, `Hanging knee raise`: 12, `Pull-ups`: 3) — flagged transparently, never assigned fake body mass. |
| `exercises.name` → `Exercise_Muscle_Volume/v1.0` | `catalogue_exercise_id` | **Gap (Phase F)** | Strict exact normalized match: **`20/151` exercises (`2/32` used, `13/225` sets)**. App's own `exercise_muscles` covers **`151/151`** (`154` primary, `283` secondary; 0 indirect). |
| `muscle_assessment_items.level` (`1–5`) | `rating_category` | **Adapter** | Crosswalk documented from `scales.json` (`1–2→weak`, `3→average`, `4–5→strong`, conservative group min). |
| `body_measurements.{measurement_type='weight', value, local_date, occurred_at}` | M1 `body_mass_kg`, M4 `weight_kg` | **Adapter** | Actual key is `measurement_type` (not `type`), `source` (not `data_source`). Unit provenance mapped to `metric_kg_cm` per `units.json`. |
| `profile_versions.{height_cm, date_of_birth}` | M4 `height_cm`, `age_years` | **Adapter** | Causal version lookup (`172.0 cm` effective `2026-09-01`, `174.0 cm` effective `2026-12-09`; age `22`). |
| `profile_versions.sex` / `body_measurements[waist]` | M4 `sex_code`, `waist_cm` | **Missing in app** | Absent in real schema/records; **never fabricated**. Causes clean `BF%`/`WHtR` abstention. |
| `daily_checkins.{energy, sleep_quality, soreness, fatigue, motivation, stress}` | M2 recovery | **Incompatible** | All `1–5` (mixed polarity), no `readiness`, no `occurred_at`. **No crosswalk** to SoccerMon/PMData. |
| `planned_breaks` / `injuries` | M3 `interruption_events` | **Unavailable (0 rows)** | Contract preserved (`affected_app_region_id = ""` for global breaks). |

---

## 3. Model-Wise Real-Data Validation Summary

| Model | Real-Data Execution Status | Key Verified Results | Limitations / Unavailable Scenarios |
|---|---|---|---|
| **Model 1 — Progress Tracking** | **`FORMALLY CLOSED` (`PASS_WITH_DOCUMENTED_LIMITATIONS`)** | `14` total live `workout_sessions`, **`12` sessions with sets** (`12` dates, `69` exercise-session aggregate rows); `225` real sets → **`6` warm-ups** excluded from e1RM/volume; **`199` weighted working sets** computed `f01_e1rm_kg` (`epley`/`brzycki`, `121` `low_conf >10` reps); `69/69` `f04_rel_strength`; `20` zero-weight bodyweight sets excluded; sequential `set_order` fix eliminated `12` false duplicates. | Legacy `exercise_type` (`225/225` sets) **NOT** treated as verified weighted classifications; assisted exercises & multi-session same-date real examples unavailable; `0` trend-eligible rows (`<4` sessions / `21d`); `F14`/`T3`/`M1-014` preserved. |
| **Model 3 — Muscle Development** | **`FORMALLY CLOSED` (`PASS_WITH_DOCUMENTED_GAPS`)** | Strict exact-match mapping (`2/32` used exercises, `13/225` sets) → `48` weekly rows, `12` history rows, `12` rule rows. **`M01`/`M02` strictly separated (`True`)**. All `12/12` fired **`R2_DATA_SUFFICIENCY`** (`evidence_tier: OBSERVED`, `recommendation_eligible: False`, `prohibited_claim_check_all_pass: True`). **Zero real-data recommendation eligibility claimed.** | Low external catalogue overlap (`20/151` exact match); app-native `151/151` `exercise_muscles` **NOT** misrepresented as validated external catalogue mappings (reconciliation is a Phase F prerequisite); `0` `muscle_targets`/`injuries`/`breaks`/`restrictions`; `M03`/`M04`/`M12`/`M16`/`M3-013` preserved. |
| **Model 4 — Body Composition** | **`FORMALLY CLOSED` (`PASS_WITH_MISSING_APP_FIELDS`)** | `2` real scale-weight rows (`78.0`, `73.0 kg`) + causal `height_cm` (`172.0 cm`) → **`BMI = [26.37, 24.68]`**; `WHtR = 0`; **`BF%`/`FM`/`FFM` cleanly abstained** (`BF_UNAVAILABLE\|FM_FFM_UNAVAILABLE_NO_BF`); `2` trend rows (`<4` obs). `rfm_recal_inference_params_v1.0.json` SHA-256 **MATCH** (**parameter integrity only — NOT real-data BF% inference validation**). | `sex_code` & `waist_cm` absent (never fabricated); `height_cm` changed `172.0 → 174.0 cm` (`2026-09-01` → `2026-12-09`, flagged for profile verification); real-data BF% inference NOT validated; `M4-032`/`M4-033`, `Colombian BIA G1–G5`, `UCS`, `Rancho Bernardo` preserved. |
| **Model 2 — Recovery** *(already closed)* | **Read-only questionnaire check** | `2` real `daily_checkins` (`2026-11-12` blank, `2026-11-19` filled), `1–5` scale (`energy`/`sleep_quality`/`motivation` higher=better; `soreness`/`fatigue`/`stress` higher=worse). | No `readiness`, no `occurred_at`, no crosswalk to SoccerMon/PMData; `M2-PMD-003`, `D-E14`, `S0–S3`, `last_sleep_duration`/`_h`, `SoccerMon_day_fatigue` metadata preserved for Phase F. |

---

## 4. Cross-Model Consistency & Validation Ledger

- **Verified against real application records (`PASS`):** `m1_m3_total_sets_equal = True`, `m1_m3_warmup_match = True`, `m1_m3_working_match = True`, `m1_m4_body_mass_count_match = True`, `deterministic_reproducibility = True`.
- **Reused verified technical evidence:** External Phase D releases (`9/9`), `44/44` M1, `16/16` + `15/15` M3, `14/14` + `12/12` M4 checks, and all four closed Phase E handoffs.
- **Unavailable real-data scenarios (not counted as passed real-data):** `injuries`, `injury_updates`, `planned_breaks`, `break_events`, `exercise_restrictions`, `multi-session same-date`, `waist_cm`, `sex_code`, `muscle_targets`, and `exercise_type`-tagged `bodyweight`/`assisted`/`duration` sets.

---

## 5. Required Application-Side Changes (Documented for Future Phase F — NOT Implemented)

1. **Backfill `exercises.exercise_type`** on legacy rows (especially `Chest dips`, `Pull-ups`, `Hanging knee raise`, etc.).
2. **Add optional `sex` field** in `profile_versions` and encourage `waist` logging in `body_measurements` if `RFM_recal` estimation is desired.
3. **Curate exercise mapping** (either `app_exercise_id → catalogue_exercise_id` or formally adopt app-native `exercise_muscles` graph with `M3` coverage policy).
4. **Add `occurred_at` / `tz_offset_minutes`** to `daily_checkins` and preserve explicit `1–5` polarity semantics.
5. **Confirm `muscle_targets`** schema when user-defined weekly targets are populated in `personal_targets`.
6. **Confirm off-machine backup** and licensing gates (`DM1-12`, `D-E14`, `M3-012`) before Phase F deployment.

---

## 6. Formal Closure Record & Preserved Phase F Prerequisites

**Formal Closure (Owner Approved, 2026-12-22):** Models **1, 3 & 4 Phase D** are **formally closed within their verified supported scope** (joining Model 2 Phase D → **4/4 Phase D milestones closed**). Official project progress advances from **17/24 (70.8%) → 20/24 (83.3%)**. Source database `reconciled.db` verified unchanged (`SHA-256` MATCH); main application repository untouched; **Phase F not started**.

**Preserved Phase F prerequisites (not implemented):** legacy `exercises.exercise_type` backfill; bodyweight/assisted load semantics; application-native muscle mapping reconciliation (`151/151` native vs `20/151` external catalogue); `muscle_targets` & `1–5` assessment compatibility; optional `waist_cm` & `sex` fields; profile `height_cm` (`172.0 → 174.0 cm`) verification; `daily_checkins` `1–5` scale polarity & `occurred_at` timestamps; `DM1-12`, `D-E14` & `M3-012` licences; population/scientific disclosures (`M4-032`/`M4-033`, `M2-PMD-003`, `M1-014`/`M1-002`, `M3-013`); off-machine backup confirmation.

*Reproducible verification command:*
```powershell
python scripts/feature_engineering/validate_phase_d_app_real.py
```
