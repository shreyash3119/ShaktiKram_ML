# Intelligence module: conventions, interface integration and Batch 1 handoff (IT-01)

Status: IT-01 foundation, revision R2-aligned (2026-12-23). Documentation only: no code, no migration executed, no UI or Insights change. Authority: `docs/TECHNICAL_CONTRACT.md` 11.A, `docs/DECISIONS.md` D46, the Phase F reconciliation and the scientific contracts supplied by Antigravity. Where this file and a frozen scientific contract disagree, the scientific contract wins and the difference goes to the owner.
Patch baseline: commit `f513464` (P10) in Claude A's worktree only. Claude A cannot inspect the owner's live repository; nothing here claims compatibility with it. Section 9 gives the commands the owner runs to check HEAD, Skills V7, the Supabase sequence and patch applicability.

## 1. Module layout and ownership
```
application/lib/features/intelligence/
  engine/{common,config,m1_strength,m2_recovery,m3_muscle,m4_body}/   pure Dart
  adapters/   data/   insights/   presentation/
application/assets/intelligence/      frozen artifacts + registry (IT-02, Antigravity)
shared/ml_parity/                     fixtures + manifests (IT-02, Antigravity)
application/test/intelligence/        tests (see ownership)
```
| Path | Owner task | Notes |
|---|---|---|
| `engine/common/**`, `engine/config/**` (interfaces, result types, math, windows, artifact loading and integrity) | IT-03a | shared contracts, frozen before any model engine |
| `engine/m1_strength/**`, `m4_body/**`, `m3_muscle/**`, `m2_recovery/**` | one bounded Claude B task per model | one model per assignment; no cross-model imports |
| `adapters/**`, `data/**` | IT-03 (Claude A) | record -> normalized input; Riverpod; cache |
| `insights/**`, `presentation/**` | IT-10 (Claude A) | composer, cards, disclosure widgets |
| `assets/intelligence/**`, `shared/ml_parity/**` | IT-02 (Antigravity) | nobody else edits; Claude A only intakes |
| `test/intelligence/support/**`, parity runner, `engine_purity_test`, `artifact_checksum_test` | IT-06 (Codex) | mechanical harness |
| `test/intelligence/engine/**` | the engine task's author | unit tests next to the engine |
| `test/intelligence/{adapters,data,insights}/**` | Claude A | |
| `core/db/schema.dart`, `entities.dart`, Supabase migrations, `pubspec.yaml` asset entries, router, sync | Claude A only (coordinated with Skills) | |
IT-01 creates no Dart files. The folders appear when their owning task adds real files.

## 2. Import boundaries (enforced later by IT-06's purity test)
| From | May import | Must not import |
|---|---|---|
| `engine/**` | `dart:core`, `dart:math`, `dart:convert`, `dart:typed_data`, `package:crypto`, other files inside the same engine tree under the rules below | `flutter`, `dart:ui`, `dart:io`, `dart:async` state, `riverpod`, `sqflite`, `shared_preferences`, anything under `lib/core`, other `features/**`, `assets`, network or clock access (time is an input) |
| `engine/mN_*` | `engine/common`, `engine/config` | any other `engine/mM_*` (models are independent); `adapters`, `insights`, `data`, `presentation` |
| `engine/common`, `engine/config` | each other only through `config` -> `common` direction | any model folder |
| `adapters/**` | `engine/common` types, `core/db`, repositories and enums in `features/training/data`, `features/settings/data/profile.dart`, lifestyle record readers | `insights`, `presentation`, legacy outputs (below) |
| `insights/**` | `engine/common` result types | repositories, adapters, Flutter widgets |
| `data/**` | engine, adapters, insights, `flutter_riverpod`, `core/db` | `presentation` |
| `presentation/**` | `data`, `insights` models, `core/widgets`, theme | `engine/mN_*` internals |
| other features | `intelligence/data` providers and `insights` cards only | `intelligence/engine/**` directly |
**Legacy firewall:** nothing under `intelligence/` may import `features/progress/data/progress_math.dart` (`groupSets`, `tierOf`, `navyBodyFat`, `liftChange`), `features/lifestyle/data/lifestyle_readiness.dart`, `core/insights/**`, `features/progress/data/progress_insights.dart` or any server briefing model. The engine's own enums (exercise type etc.) are distinct from the app's; adapters map between them.
Naming: files `snake_case.dart`; model prefixes `m1_`..`m4_`; method ids and output ids are exactly the registry strings (never retyped); assets `assets/intelligence/<name>_v<semver>.json`; tests `<unit>_test.dart` under the mirrored path.

## 3. Shared interface integration specification (expectations for IT-03a and IT-03; not implemented here)
Authority: Reconciliation document section 12 (R2 contract freeze, T01-T08; verified present) and the IT-02 registry `assets/intelligence/method_registry_v1.0.json` (`contract_authority` points to R2 section 12). IT-03a takes enum values verbatim from the registry `unified_envelope_axes`; this file never redefines them.

**`AnalyticResult` (R2 T02, five orthogonal axes, never collapsed):**
| Axis / field | Definition (verbatim from R2) |
|---|---|
| `availability_status` | `available`, `limited`, `insufficient`, `abstained`, `disabled`, `unavailable`. `unavailable` = checksum/runtime/NaN-Inf; `disabled` = policy off; `abstained` = missing mandatory input or out-of-range; `insufficient` = below history support; `limited` = valid with caveats (e.g. `f01_low_conf`, aging, `pending_changes`) |
| `output_class` | `measured`, `deterministic_calc`, `statistical_baseline`, `formula_estimate`, `rule_observation`, `research_prediction` |
| `scientific_eligibility` | `personal_deterministic`, `personal_provisional_restricted`, `personal_baseline`, `descriptive_only`, `research_only` |
| `evidence_tier`, `recommendation_eligible` | tier string where the model defines one (M3 rules: `OBSERVED`); boolean, `false` outside eligible M3 R5 |
| `deployment_flags` | `{implemented, eligible, licence_ok, active}`, four separate booleans; the UI renders a value only when all required flags pass |
| also carried | `uncertainty` (model-native, never one score), `reason_codes[]`, `restriction_codes[]`, `disclosure_ids[]`, `method_id`, `method_version`, `config_version`, `provenance {inputs_hash, pending_changes, last_full_sync, artifact_sha256}` plus `model_id`, `output_id`, `value`, `unit`, `observation_timestamp`, `calculated_at_utc`, `history_window`, `data_sufficiency` (readiness handoff section 3) |
Scientific eligibility, engineering availability, licence permission and feature activation stay separate fields.

Registered output ids (11): `f01_e1rm_kg`, `f04_rel_strength`, `f07_volume_f08_intensity_f09_freq` (grouped), `f11_theil_sen_trend`, `f14_plateau_and_o3_hgbt` (disabled/research-only), `checkin_descriptive_summary`, `b1_b2_recovery_baselines` (disabled/abstained), `m01_direct_m02_indirect_exposure`, `r1_r6_muscle_rules`, `bmi_whtr_weight_trends`, `rfm_recal_bf_fm_ffm`. Disclosure ids (12) are in `disclosures_v1.0.json`; the engine emits ids, the UI shows the registry copy.
| Topic | Application-side expectation | Owner |
|---|---|---|
| Normalized inputs | Plain immutable value types in `engine/common`, no app classes: `SetInput`, `ExerciseInput` (effective type + `type_source` explicit/unknown), `BodyMeasurementInput`, `ProfileInput` (height, date of birth, optional sex), `CheckinInput`, `MuscleContextInput`. Missing is `null`, never 0 or a default | types: IT-03a; filling them: IT-03 |
| Engine boundary | Each engine exposes pure functions: (normalized inputs, config, `asOf`) -> list of results. No I/O, no clock, no globals. Errors become `unavailable` results, not exceptions across the boundary | IT-03a interface, model tasks |
| Registry/config | Method ids, versions, thresholds, restrictions and activation flags come from the IT-02 registry JSON passed in as parsed data. No scientific constant is a Dart literal | IT-02 files, IT-03a loader interface |
| Artifact loading | `data/` reads bytes from the asset bundle and hands bytes to the engine-side checker; checksum mismatch makes the dependent output `unavailable` (never silently falls back). The RFM file must hash to `f8520f924b88b6a39afd9b5124ac61de8ab9e8def4444b568d4425356ba0c9e3` | IT-03a (check), IT-03 (loading) |
| Result envelope | One type for all models with exactly the fields above | IT-03a |
| Reason codes and disclosures | Codes (`reason_codes`, `restriction_codes`) and `disclosure_ids` are strings from the registry; the engine emits ids only, the UI maps ids to approved copy (`presentation`). Unknown id renders a generic "details unavailable" and is logged in debug | engine ids, IT-10 copy |
| Provenance / `inputs_hash` | Hash over the canonical serialization of the normalized inputs actually used plus method and config versions (algorithm named in the registry; SHA-256). Provenance lists source entities, counts, first/last observation date, and `pending_changes` | IT-03a defines, IT-03 supplies |
| Causal windows | Every computation takes an explicit `asOf`. A record counts only if its observation instant is at or before `asOf`; windows are measured in the record's own stored `local_date`, not the phone's current date or zone. Records with `occurred_at` count when `occurred_at <= asOf`. **Day-resolution records** (`occurred_at` null, e.g. all historical check-ins): R2 and the IT-02 fixture `historical_day_resolution_no_invented_timestamp` fix only the observation *date* (`local_date`), never a time, and forbid using `created_at` as observation time. Application rule (not stored anywhere, not a timestamp): such a record is eligible only when `asOf`'s local date is strictly later than the record's `local_date`; for an `asOf` on the same local day it is excluded, so no future or same-day-later observation leaks into a historical calculation. IT-02 has no fixture for this boundary; reported to Antigravity (section 7) and conditional until confirmed | IT-03a semantics |
| Profile selection (height, sex, age) | Causal: the profile version whose `effective_from <= observation instant < effective_to`. Effective dates are always read from the live profile-version rows, never hard-coded. Evidence: the Phase D export (`shared/ml_parity/real_data/real_profile_versions.csv`, from `reconciled.db` of 2026-12-10) shows version `pv_01` height 172.0 effective 2026-09-01 and `pv_02` height 174.0 effective 2026-12-09T09:59:13Z. The owner confirmed 174 cm as current height; that confirmation does not create or change any historical date, and the live profile may have newer versions than the export. Nothing is overwritten. Age comes from `date_of_birth` at the observation date | IT-03 |
| Edit/delete invalidation | Providers watch a data-revision signal per source entity. Any create, edit, soft delete, pull or merge of `sets`, `session_exercises`, `workout_sessions`, `exercises`, `exercise_muscles`, `body_measurements`, `profile_versions`, `daily_checkins`, `muscle_assessments`, `personal_targets`, `injuries`, `planned_breaks` invalidates results that read them, and downstream windows (4w/8w/90d) are recomputed lazily when next watched | IT-03 |
| Offline / partial sync | Computation uses local records (including unsynced edits). Provenance records `pending_changes` and whether the last pull completed. A result is shown with pending changes only if its sufficiency and eligibility gates pass on the data present; incomplete history never counts as sufficient | IT-03 |
| Cache keys | `insight_cache` key `intel:v1:<model_id>:<output_id>:<subject>`; payload JSON includes `inputs_hash`, `method_version`, `config_version`, `calculated_at`. Mismatch means ignore. The table has no `inputs_hash` column (shipped schema: key, payload, fetched_at) and none is added. Note `clearInsights()` and the reset path delete every row of `insight_cache`: acceptable because the cache is disposable | IT-03 |
| Exercise type and bodyweight (shared with Skills) | One adapter helper resolves an exercise's effective type and a dated bodyweight series. Claude A owns the file; Skills code must call it, not copy it. Legacy exercises without a confirmation marker resolve to `unknown` for Intelligence even though the app displays them as weighted | IT-03 (Claude A), Skills B reuse |
| Recovery check-ins | All six current fields are descriptive-only inputs; `pain_flag` goes to the M3 injury guard only. New rows may carry `occurred_at` + `tz_offset_minutes`; old rows are day-resolution forever | IT-03 |

## 4. Descriptive-only rules already decided (carried into every task)
Epley is the default displayed formula only; the engine always carries the formula id. Reps above 10 are shown with the low-confidence label, no 12-rep cap. Adductors count in authoritative exposure and coverage with an exposure-only, no-shape marker, never "unmapped". Sex lives in `profile_versions.preferences.sex` as `M`, `F` or absent. **WHtR needs eligible waist and height only; missing sex alone never suppresses WHtR.** RFM_recal additionally needs sex (`M`/`F`) and age 18-59; missing waist makes both abstain, missing sex makes RFM abstain only. D-F06 stays **conditional**: the IT-02 audit is a structural pass only (`CONDITIONAL_STRUCTURAL_PASS_SEMANTIC_REVIEW_REQUIRED`); M3 outputs remain `eligible=false`/`active=false` in the registry, and structural coverage never activates M3.

## 5. Current compatibility findings (targeted; baseline `f513464`)
| Item | Finding | Effect |
|---|---|---|
| Local DB version | `databaseVersion = 6`; migrations V1..V6 exist in `core/db/schema.dart`; no V7 in this tree | Intelligence needs no local schema version. Do not claim V7 |
| Skills V7 | only a reservation in Claude A's Skills contract; no Skills code or V7 migration in this tree. **Live state unknown to Claude A** | owner/Claude B must confirm in the live repo before anyone edits `schema.dart` |
| Supabase sequence | tree ends at `20261211000200_muscle_targets.sql`. `20261215000100_exercise_types.sql` (Claude B, P4) and a pending Skills equipment migration are outside this tree | executable timestamp must be chosen after listing the live `migrations/` directory; drafts use no real timestamp |
| `exercise_type` | app code (`features/training/data/exercise_type.dart`) reads `exercise_type`, falls back to `weighted` when missing; column comes from the P4 migration. No confirmation concept exists | add nullable `exercises.type_confirmed_at`; absent or null = unconfirmed |
| Profile preferences | `profile.dart` already reads `preferences` jsonb (the name is stored there). The column exists (`jsonb not null default '{}'`) | no migration for sex. **Risk:** every profile edit creates a new version via `pfs_new_version`; IT-09 must copy all existing preference keys forward so `sex` and `name` are never dropped |
| Waist | `waist` is an allowed measurement type (`lifestyle_service.dart:263`, server enum). The only UI path today saves it as a side effect of the male-only Navy calculator (`progress_body.dart:429`) | OD-09 needs a standalone optional waist entry later (IT-09). No schema change |
| `daily_checkins` | columns: `local_date` (unique per live row), six 1-5 fields, `pain_flag`, `notes`, standard sync columns. No `occurred_at`, no `tz_offset_minutes` | add the two nullable columns |
| Sync of additive fields | server write path `pfs_check_payload_keys` allows exactly the table's real columns and **rejects unknown keys** with `validation_failed`; pull returns `to_jsonb(t)` so new columns flow to the phone automatically; local `records` stores generic JSON | **Critical:** an app that sends `occurred_at` before the migration is applied will have those check-in ops refused. Refused ops must never be discarded, so the writer must not send new keys until the column exists (see 6.4) |
| Old app builds | unknown keys in pulled JSON are ignored by the models | safe |
| `insight_cache` | `key, payload, fetched_at`; local-only; wiped by clear/reset | compatible with `intel:` keys as specified |
| Skills dependencies | shared helper for effective exercise type and dated bodyweight; shared files `schema.dart`, `entities.dart`, Supabase migrations | coordinate through Claude A |
Not re-checked (outside IT-01 scope): reports, notifications, UI.

## 6. Additive migration plan (drafts only)
Drafts: `docs/drafts/phase_f/intelligence_additive_columns.sql.draft` (not in `backend/supabase/migrations/`, not executable by the migration runner).
1. **Fields**
| Table.column | Type | Null | Meaning |
|---|---|---|---|
| `exercises.type_confirmed_at` | `timestamptz` | yes, no default | when the owner explicitly confirmed `exercise_type`; null = unconfirmed (all existing rows) |
| `daily_checkins.occurred_at` | `timestamptz` | yes, no default | the instant the person was describing/filling the check-in, new rows only. Canonical name; no `observed_at` |
| `daily_checkins.tz_offset_minutes` | `smallint` | yes | minutes east of UTC at `occurred_at` (matches injuries); required together with `occurred_at` |
Check: both null or both set; offset between -840 and 840. `questionnaire_version` is deferred. `created_at` stays the first-sync server time and is never reinterpreted as observation or reporting time.
2. **Existing records:** untouched, null/null forever; no backfill.
3. **Old app compatibility:** old builds never send the new keys and ignore them on pull.
4. **Allowlist / serialization:** no allowlist edit (dynamic from `pg_attribute`). Later (IT-09, not now): Dart entity JSON gains the keys; the check-in writer sets them only when the server capability is known (probe the column through a read, or an owner-set flag after the migration is confirmed); `shared/api_contracts` entity docs updated.
5. **Safe order:** (a) off-machine backup verified by the owner; (b) list the live migration directory and choose the timestamp; (c) apply to a scratch copy and run `backend/tests/run.sh`; (d) apply to the real database; (e) only then ship an app build that writes the keys.
6. **Rollback:** nothing is dropped. If the app side must be reverted, leave the columns unused. A `drop column` is a separate owner-approved step, only after confirming no non-null data, and is commented in the draft.
7. **Backup prerequisite: OPEN.** Off-machine backup is unverified; no migration may run.
8. **Tests to add with the real migration (IT-09):** columns exist and are nullable; pair check accepts null/null and set/set and rejects half-set; old rows unchanged; `api_apply_operations` accepts the new keys after the migration and rejects them before; backup/restore round trip includes the columns.

## 7. IT-02 intake checklist (package `SKX_Phase_F_IT02_Scientific_Reference_v1.0.zip`)
Claude A does not generate or edit any of these files.
1. Extract into an empty directory; `sha256sum -c` the supplied manifest; every file listed, none extra, none missing.
2. Layout: the ZIP holds `shared/ml_parity/**`, `assets/intelligence/**`, `reports/**`, `README.md`, `package_manifest.json`. No Dart, no migrations, no `.joblib`. Destination mapping is in section 7.1.
3. JSON/YAML parse cleanly; each file declares a schema version; registry method ids unique; every output id used in fixtures exists in the registry.
4. RFM file byte-identical, SHA-256 `f8520f92...0c9e3`; registry reads intercept, slope and half-width from it.
5. Fixtures follow `{function, cases[{name, input, expect}]}` with a sibling manifest holding versions and tolerances; tolerances match IT-02/R2 T05: arithmetic `|actual-expected| <= max(1e-6, 1e-6*|expected|)`; `FM+FFM == weight_kg` within 1e-9; M3 weekly target conversion 1e-9; M3 set counts exact integers; Theil-Sen (`slope_pct_per_month`) abs 1e-4. Stricter output-specific tolerances in a fixture manifest override these. Exact comparison for rule ids, `evidence_tier`, `recommendation_eligible`, reason/restriction codes, `availability_status`, `output_class`, `scientific_eligibility`, `f01_low_conf`, `disclosure_ids`, integers, booleans, dates and SHA-256; no NaN/Infinity.
6. Coverage cases present: warm-up/working order, sequential `set_order`, same-date sessions, unknown exercise type, `>10` reps with low-confidence flag and Brzycki at 37+, missing waist/sex abstention, age outside 18-59, weekly target = four-week / 4, adductors exposure-only, global break `""`, confirmed rest vs unlogged, causal ordering, edit/delete, offline, partial sync, M2 descriptive-only/abstained.
7. Registry carries the four separate flags (engineered, eligible, licence, active) per output, M2 baselines disabled/abstained, S1/S2 inactive, S3 disabled, M03 disabled, M04/M12 deferred, M16 blocked, O3 research-only.
8. Mapping audit lists adductors as exposure-only counted in coverage; native role semantics (primary = direct, secondary = indirect) stated with evidence or marked unverified; no catalogue mapping changed.
9. No competing file for anything Claude A owns (no adapter, no schema, no registry copy outside `assets/intelligence`).
10. Asset size is acceptable (JSON only) and `pubspec.yaml` needs `assets/intelligence/` added (Claude A, IT-03).
### 7.1 Destination mapping (ZIP unchanged)
| In the ZIP | Destination in the main repository | Owner after intake |
|---|---|---|
| `shared/ml_parity/**` | `shared/ml_parity/**` (repository root) | Antigravity |
| `assets/intelligence/*.json` and `.sha256` | `application/assets/intelligence/` | Antigravity (Claude A only adds the `pubspec.yaml` asset line in IT-03) |
| `reports/d_f06_native_muscle_mapping_audit_v1.0.{json,md,sha256}` | `docs/intelligence/it02/reports/` | Antigravity |
| `README.md`, `package_manifest.json(+.sha256)` | `docs/intelligence/it02/` | Antigravity |
Paths inside `package_manifest.json` are ZIP-relative; after copying, `assets/intelligence/` becomes `application/assets/intelligence/` and checksums are unchanged (files are copied byte for byte).

### 7.2 Intake result (actual package inspected 2026-12-23)
ZIP SHA-256 `72ba19ae...2a21` matches. 43/43 manifest entries and all sidecars verify; no unlisted or binary files; RFM artifact `f8520f92...0c9e3` byte-identical. Counts match Antigravity's report: cases M1 35, M2 7, M3 9, M4 16 (67); 11 registry outputs; 13 restriction gates; 12 disclosures; 11 real-data files. Envelope enums in the registry equal R2 T02. Disclosure wording equals R2 T07. M2 baselines are `disabled`/`abstained`, S1/S2 inactive, S3 disabled; M1 plateau/O3 disabled and research-only; M3 outputs `eligible=false`.
**Genuine contract-coverage defects for Antigravity (files not modified by Claude A):**
1. M1 personal records (f03/f05/f06): no registry output and no fixture case.
2. M1 intensity (f08) and frequency (f09): listed in the grouped registry output but no fixture case; volume (f07) appears only inside `session_and_contract_cases.json` (`warmup_excluded_and_zero_wt_bw_excluded`, one delete case); no equipment-isolation case. f02 session-best is covered only inside session cases and has no registry output id of its own.
3. M3 rules: only R1 has a branch case (`r1_injury_beats_break_and_insufficiency`); R2-R6 appear only in the precedence list, so R2, R3, R4, R5, R6 selection is untested. M3 frequency/consistency outputs (M05-M08, M13-M14) have no registry entry.
4. Theil-Sen: unit (`slope_pct_per_month`) and 4/21/90 minimums are present, but there is no case for the 90-day window excluding older points and none for a negative slope.
5. M4 WHtR: no case showing WHtR `available` with `sex_code` null, and no WHtR abstention on missing waist/height; `missing_sex_abstains` and `missing_waist_abstains` cover RFM only.
6. M2/day-resolution: no fixture defines whether a same-local-day day-resolution check-in may enter a calculation as of that day (section 3 causal rule).
7. Minor: `real_profile_versions.csv` gives age 21 at 2026-12-09 (column `age_years_at_2026_12_09`) while Phase D text and several M4 fixtures use age 22; eligibility (18-59) is unaffected, but one should be corrected.
Conditional, not defects: D-F06 semantic review; M3 eligibility; all `OD-10`, licence and M4-032/033 gates.

## 8. Handoff for IT-03a (Claude B) and IT-06 (Codex)
Baseline: `f513464` plus the IT-01 patch. Dependency order: IT-02 package accepted -> IT-03a (interfaces, result types, math, windows, artifact check; no model logic) -> in parallel one bounded task each for M1, M4, and the harness IT-06 -> M3 after its mapping audit gate -> M2 contracts last (disabled/abstention paths only).
| Task | Writes only | Needs | Acceptance |
|---|---|---|---|
| IT-03a (sole owner of `engine/common/**` and `engine/config/**`; Claude B per R2 T08) | `engine/common/**`, `engine/config/**`, `test/intelligence/engine/common/**` | IT-02 registry + R2 T02 envelope (section 3), `package:crypto` already in `pubspec.yaml` | no forbidden imports; unit tests for windows, medians, Theil-Sen interface, hash, checksum; interfaces documented; no model code |
| IT-06 | `test/intelligence/support/**`, parity runner, purity and checksum tests | IT-02 fixture format and manifests (`{function, cases[{name,input,expect}]}` + sibling `manifest.json` with per-file `tolerance`), section 2, tolerances in 7 | runs on a sample fixture; compares with the exact rules in 7; import rule check matches section 2; **may build independent fixture parsing/comparison utilities, but only in `test/intelligence/support/**`, written against the frozen IT-03a interfaces; it never edits `engine/**`, and integration with engine code waits for the IT-03a freeze** |
| M1 / M4 tasks | their own `engine/mN_*/**` + tests | IT-03a frozen, fixtures | parity green per tolerance rules |
Known compatibility issues for the tasks: legacy `weighted` default must not read as verified; Dart `e1rm()` has no cap and the old SQL used 1-12, neither is reused; `groupSets` and the readiness percentage are forbidden inputs; `daily_checkins` has no timestamp for history.
Outstanding migration prerequisites: backup confirmation, live migration listing, IT-09 authorisation. Continuation point if interrupted: all seven IT-01 deliverables are in this file, the contract amendment, `docs/drafts/phase_f/`, and the module README.

### 8.1 Final IT-03a and IT-06 input requirements
- IT-03a needs: accepted IT-02 files at the destinations in 7.1 (registry, restriction config, disclosures, RFM artifact); section 3 envelope and window rules; section 2 import rules; no model logic; the open coverage defects in 7.2 do not block IT-03a (they affect model fixtures, not shared interfaces).
- IT-06 needs: `shared/ml_parity/**` at the repository root; the tolerance table in 7; IT-03a's frozen result/config interfaces before any engine-facing harness code; M1 items 1, 2, 4, 5 and M3 item 3 above wait for Antigravity's fixture additions before those branches can be checked.

## 9. Live-repository check (owner runs; Claude A cannot inspect the live repository)
```
git status --short && git log --oneline -3
grep -n "databaseVersion" application/lib/core/db/schema.dart
grep -n "migrationV7" application/lib/core/db/schema.dart || echo "no V7"
ls backend/supabase/migrations | tail -5
git apply --check IT01-intelligence-foundation-R2.patch
```
Expected on an unchanged P10 tree: clean status, `databaseVersion = 6`, "no V7", last migration `20261211000200` or later (P4's `20261215000100` and any Skills migration should appear if applied). If HEAD differs from `f513464`, `git apply --check` may report conflicts in `docs/DECISIONS.md` (the new D46 row) or `docs/TECHNICAL_CONTRACT.md`; report the output rather than forcing it. Skills work is untouched by this patch.
