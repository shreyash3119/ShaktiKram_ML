# ShaktiKram Phase F: architecture, integration and implementation review (v1.0)

Author: Claude A (application architecture). Status: **planning only**. Nothing was implemented, modified, committed or pushed. The existing Insights system is untouched. ML progress stays **20/24 (83.3%)**; no Phase F milestone is closed.
Repo state reviewed: `shreyash3119/ShaktiKram` working copy after patch P10 (app 1.0.0+100), read-only, targeted inspection. The ML repository (`F:\Projects\ShaktiKram_ML`) and the three supplied ML documents were **not available to me**; ML-side statements below come only from the assignment text and are marked **[ML]**. Labels: **[F]** repository fact, **[ML]** ML requirement as stated in the assignment, **[P]** proposal, **[U]** unresolved prerequisite.
Not done and why: section 24 (numbered questions of the Phase F readiness document) cannot be answered until that file is supplied; see 24.

## 1. Executive summary
1. **Recommended architecture: Option C (hybrid), implemented as application-native pure Dart** engines for the four models, executed on the phone from local records. The Python repository stays the scientific reference and the source of parity vectors. **No Python inference service, FastAPI endpoint or ML runtime is needed.** [P]
2. **What "Insights" is today [F]:** not Flutter rules but a *server-calculated, phone-cached* layer. Postgres functions and views (`api_daily_briefing`, `v_exercise_trends`, `pfs_readiness`, `pfs_deload_signals`, `pfs_weak_point_suggestions`, `v_muscle_exposure_weekly`, `v_body_composition`, ...) are fetched over Supabase and stored in the local-only `insight_cache` table; they refresh only when the laptop is reachable. Beside it, the app already runs on-device analytics (`progress_math.dart`). So there are already **two parallel implementations** of several rules.
3. **Replacement strategy [P]:** build a new on-device intelligence module that produces typed results and vetted insight templates; run it in **shadow mode** beside the old system; switch card sources one family at a time after parity and real-data checks; retire the old sources only after validation. Keep every non-ML part of the daily briefing (plan, supplements, hydration, nutrition, steps, goals, streak).
4. **Existing rules that conflict with the ML restrictions [F vs ML]:** server `plateau` label (`calc_trend`), `deload` signals, `pfs_weak_point_suggestions` (names exercises), merged direct+indirect muscle exposure in `groupSets`, silent `weighted` default for exercise types, the Navy body-fat estimator beside RFM, readiness levels. Each needs an owner decision (section 23).
5. **Blockers [U]:** no `sex` field anywhere (Model 4); exercise type confirmation cannot be told from the column default; check-ins have no observation timestamp beyond the date; the ML questionnaire definitions and frozen artifacts are not in my hands; licence/deployment gates (section 19). **No blocker stops starting Model 1 and Model 3 design work.**
6. **Web [F]:** the repository contains **no web application** (`docs/DECISIONS.md` D2: web on hold). "Web reuses mobile" is satisfied by keeping the engine pure Dart; a web dashboard is out of scope until it exists.

## 2. The new ML system (as stated in the assignment) [ML]
Four independent components, retained only where scientifically accepted: deterministic formulas, statistics, personal baselines, robust trends (Theil-Sen), rules with precedence, confidence/uncertainty and explicit **abstention**. Learned models are research-only (Model 1 competition HGBT excluded from personal use; Model 2 S1/S2 inactive, S3 disabled; Model 4 frozen RFM_recal). Runtime need is arithmetic, sorting, medians, trends, mapping and rules: no ML runtime.

## 3. Four-model overview [ML] with application fit
| Model | Supported outputs (as stated) | Main app inputs [F] | Fit |
|---|---|---|---|
| 1 Strength | e1RM (explicit formula), PRs, progression, relative strength, volume, intensity, frequency, Theil-Sen trend | `sets`, `session_exercises`, `workout_sessions`, `exercises.exercise_type`, `body_measurements` (weight) | Good; overlaps heavily with existing code |
| 2 Recovery | personal baselines B1 expanding / B2 rolling-28-day median, S0 abstain | `daily_checkins` (1-5 scales), `sleep_logs`, pain/injury | Data thin; semantics must be verified |
| 3 Muscle | direct/indirect exposure, balance, weak/average/strong, targets, R1-R6 rules | `exercise_muscles`, `muscle_assessments`, `personal_targets.muscle_targets`, injuries, breaks | Native mapping exists; semantics to verify |
| 4 Body | weight/BMI/WHtR trends, RFM_recal body-fat, FM/FFM | `body_measurements`, `profile_versions` | Missing sex; waist exists; neck not a type |

## 4. Existing application architecture [F]
```
Flutter app (Riverpod, go_router, sqflite)
  features/{home,training,progress,lifestyle,reports,settings,auth}/{data,presentation}
  core/{db,sync,backend,insights,anatomy,notifications,routing,widgets}
        |  ChangeWriter -> LocalStore (JSON `records` + outbox + local-only tables: insight_cache v3, export_log v4, live_workout v6)
        v  SyncEngine (push ops / pull by rev)           BackendGateway.callInsight / readView
Supabase Postgres (pfs_* functions, calc_* rules, v_* views, api_* RPC)   <--  FastAPI (read-only role: reports, exports, backup only)
```
Key files: `core/db/{entities,schema,sqflite_local_store,local_store}.dart`; `core/sync/*`; `core/insights/{insight_repository,insight_providers}.dart`; `features/progress/data/{progress_math,progress_models,progress_providers,progress_insights,progress_local,progress_service}.dart`; `features/training/data/{training_repository,training_metrics,exercise_type}.dart`; `core/anatomy/{muscle_mapping,muscle_exposure_mapper,body_map}.dart`. Backend rules: `backend/supabase/migrations/2026110900*` (calculation rules, record detection, views, API); specs `shared/calculation_specs/*`; vectors `shared/test_vectors/*` run by `backend/tests/run_vectors.py`.
Server rule already on record [F]: `docs/TECHNICAL_CONTRACT.md` section 11 says each rule is specified once in `shared/calculation_specs`, with test vectors; the server has one implementation; "the phone implements in Dart only what it needs offline; server and Dart both pass the same vectors"; results cached in `insight_cache` "with an `inputs_hash`". **The shipped `insight_cache` table has no `inputs_hash` column** (key, payload, fetched_at only).
Implemented vs planned: no web app; no inference service; FastAPI never writes (D18).

## 5. Existing Insights system [F]
```
synced records -> Postgres calc_*/pfs_* rules + v_* views -> api_daily_briefing / readView
   -> BackendGateway (Supabase RPC) -> InsightRepository -> insight_cache (local) -> insightProvider (AsyncNotifier family)
   -> dailyBriefingProvider / trend, goal, muscle, body providers (progress_providers.dart) -> Home, Progress, Training screens
```
- Specs (what is fetched): `progress_insights.dart`: `daily_briefing`, `v_exercise_trends`, `v_exercise_session_best`, `v_goal_progress`, `v_goal_milestones`, `v_muscle_exposure_weekly`, `v_muscle_ratings`, `v_body_composition`, `v_session_summary`.
- State/UI: `InsightSnapshot {data, fetchedAt, freshness fresh|stale|none, error, refreshing}`, `core/widgets/insight_status.dart`, consumers `home_screen.dart`, `home_redesign_part.dart` (deload banner), `progress_screen.dart`, `training_screen.dart`, `report_repository.dart` (report summary cached the same way).
- Daily briefing content (`api_daily_briefing`): plan, **readiness**, restriction warnings, next targets, supplements, hydration, nutrition, steps, reassessment, **deload signals**, goals, streak, recent records, **trends (plateau/declining)**, **weak-point suggestions**.
- Triggers: screen open + 15-60 min freshness; pull-to-refresh. Needs the server to refresh; offline shows the last cached answer.
- Tests: `insight_cache_test`, `progress_screen_test`, `home_screen_test`, `report_repository_test`, `backend/tests/95_stage4_insights.test.sql`.
- No stored insight history, severity model or insight notification channel exists; reminders are separate (`core/notifications`).

## 6. Overlap matrix
Class codes: **OK** compatible; **CORR** needs correction; **EXT** extend; **REP** replace; **NEW** new; **EXC** unsupported/excluded.
| Output | Existing implementation [F] | ML method [ML] | Compat. | Authoritative implementation [P] | Affected |
|---|---|---|---|---|---|
| e1RM | Epley `weight x (1+reps/30)`: SQL `pfs_e1rm` (reps 1-12 only) and Dart `e1rm()` (no cap; callers cap at `progress_math.dart:84`) | explicit configurable formulas, rep-confidence limits | CORR | One Dart function with explicit formula id and rep limits; SQL kept for reports until parity | Strength card, trends, PRs |
| Personal records | Server-detected at completion, append-only, client-unwritable (`pfs_add_pr`, kinds max_weight, est_1rm, best_reps_at_weight, session_volume, workout_volume; P4 added type-aware kinds) | PR identification | OK / compare | Keep server PR rows as stored facts; Dart engine must reproduce them (parity) before it may show its own | Progress, briefing |
| Strength progression/trend | SQL `calc_trend` (last 4 sessions in 56 days, `improving/plateau/declining`); Dart `liftChange`/`repChange` (first vs last 2 sessions) | Theil-Sen; **no plateau detection** | CORR/REP | Single Dart Theil-Sen engine; retire the `plateau` label | briefing, Progress, deload signal input |
| Relative strength | not implemented | defined | NEW | needs dated bodyweight series (same adapter as Skills) | Progress |
| Volume, intensity | `v_session_summary`, `v_working_sets`; Dart `SessionSummary` | defined; no hard sets, no RIR-adjusted e1RM | EXT | Dart engine; reports keep SQL views | Training, Progress, reports |
| Exercise frequency | views by date/session | defined | EXT | Dart engine; key on `session_id` (several sessions per date exist) | Progress |
| Muscle exposure | SQL `v_muscle_exposure_weekly` counts sets by role (primary = direct, secondary/indirect separate); Dart `groupSets` weights primary 1.0 + secondary 0.5 per body-map group | direct and indirect stay separate | CORR | Engine keeps direct/indirect apart; the weighted value stays a display convenience only | Muscles tab, body map |
| Muscle balance / ratings / targets | `v_muscle_ratings`, `muscle_assessments`, `personal_targets.muscle_targets` (4-week set targets, mode normal/priority/not_a_goal, keyed by body-map group id), `tierOf` | R1-R6 rules, weak/average/strong, targets | EXT | New rules engine over these records; ratings stay owner-entered | Muscles, Goals |
| Weak-point suggestions | `pfs_weak_point_suggestions` names up to 3 exercises per weak muscle | **no automatic exercise prescription** | EXC/CORR | Remove exercise naming from Insights; owner decision D-F11 | briefing |
| Bodyweight trend, BMI | weight rows in `body_measurements`; BMI computed in the app (not in SQL views) | trends, BMI, freshness | EXT | Dart engine | Body, Home |
| Body fat | stored `body_fat` rows with `method`; `v_body_composition` marks them `estimated`; Dart `navyBodyFat` needs neck, which is not an allowed measurement type | frozen RFM_recal, uncertainty +-5.665 pp (external) | CORR | RFM_recal as a separate estimate with disclosure; Navy kept only as a labelled, user-entered method | Body, reports |
| Recovery observations | `pfs_readiness` (levels review/lighter/proceed/no_checkin/limited_data; soreness, fatigue, stress reversed); `pfs_deload_signals` | personal B1/B2 medians, abstain; **no deload recommendations**, no readiness invention | REP/CORR | Baseline observations only; readiness level and deload banner need owner decision D-F10 | Home, check-in |
| Rule-based Insights | see section 5 | none | REP | new insight composer | Home, Progress, Training |
| Goals, supplements, hydration, steps, streak | server briefing sections | out of scope | OK | unchanged | Home |

## 7. Insights replacement and migration architecture
**Proposed pipeline [P]:** local source records -> input adapters (normalized, typed) -> four independent engines -> typed `AnalyticResult`s (each may be available, abstained, restricted or unavailable) -> insight composer (closed set of vetted templates, deterministic order, deduplication, validity) -> `InsightCard`s -> existing card widgets. Detailed numbers appear in the analytical screens, insights point to them.
Reuse: `InsightSnapshot` freshness idea (becomes availability + age), `insight_status.dart`, the Home/Progress card widgets, `insight_cache` (as local result cache), Riverpod family-provider pattern. Replace: the server specs for trends/readiness/deload/weak points/exposure/body composition as *sources* of insight text. Retain: briefing sections that are not intelligence.
| Concern | Rule [P] |
|---|---|
| Insight data | `{id (deterministic), family, template_key, params, source_output_ids, disclosure_ids, valid_until / invalidated_by, state}`; **no free-form generated text**: unsupported advice cannot be produced |
| Priority | fixed class order, no scores: (1) safety guards (injury/pain, M3 R1), (2) data-sufficiency and missing-input notices, (3) restrictions, (4) observations; within a class by recency, then model order. **No universal fitness score, no cross-model confidence** |
| Deduplication | by (`family`, `subject`, `template_key`); a detail on a screen is not repeated as an insight |
| Refresh / stale | recomputed when source revision, method version or config version changes; results carry `inputs_hash` |
| History | only what the owner has seen or dismissed is stored (state, not text); results are reproducible from records and `method_version` |
| Conflicts | R1-R6 precedence for muscle outputs; across models observations are listed side by side, never merged into a cause |
| Failure isolation | each engine runs in its own guarded call; an error or abstention in one never blocks another |
| Unsupported old rules | `plateau`, deload signals, exercise-naming weak-point suggestions: **not carried over under the new name**; either retired or kept as a plainly separate, non-ML "planning reminder" if the owner decides (D-F10, D-F11) |
**Cutover:** (1) shadow: new engines run, results only visible in a hidden debug screen and compared to the old numbers; (2) parity and real-data gates pass; (3) per family, flip the card's provider to the new source behind a setting; (4) one release of both available; (5) stop fetching the replaced sections; (6) later, remove dead server functions in a separate, owner-approved cleanup (nothing is deleted in Phase F planning).

## 8. Architecture alternatives
| Criterion | A native Dart | B laptop Python | C hybrid (A + Python reference) |
|---|---|---|---|
| Offline [F: laptop mostly off] | works | fails: results appear only after a laptop run and a sync | works |
| Mobile + future web | one pure-Dart engine runs in both | web would also need results synced | same as A |
| Consistency | one implementation per rule, vectors from Python | Python is the implementation, results synced, can be stale | one implementation + parity gate |
| Infrastructure | none | scheduler/service on a laptop that is not always on; D18 forbids FastAPI writes | none beyond Python tests |
| Reuse | existing `progress_math`, `training_repository`, contract section 11 rule 3 | existing SQL/Python | as A |
| Maintenance | two languages in parity tests | one language, but sync of results | same as A; Python stays frozen as reference |
| Testing | vectors both sides | Python only | vectors both sides |
**Recommendation: C.** FastAPI and any inference service are **not necessary**: the supported work is arithmetic over a few thousand rows. This amends `TECHNICAL_CONTRACT.md` section 11 (rule 2 "server has exactly one implementation; never both"): for these rules the Dart engine becomes the single implementation for app analytics, with SQL retained only where reports require it until parity is proven (D-F02). Owner approval required.

## 9. Proposed integrated architecture
```
application/lib/features/intelligence/            (new; Flutter-free engine below)
  engine/common/      windows, medians, Theil-Sen, reason codes, result types, method/config versions
  engine/m1_strength/ engine/m2_recovery/ engine/m3_muscle/ engine/m4_body/
  engine/config/      frozen parameters (loaded from assets/intelligence/*.json, never typed in code)
  adapters/           LocalStore/TrainingRepository -> normalized engine inputs (one adapter per model, shared helpers)
  insights/           composer, templates, prioritizer, dedupe, models
  data/               providers (Riverpod), result cache (insight_cache), invalidation
  presentation/       card + disclosure widgets reusing existing components
assets/intelligence/  frozen artifacts + method registry
shared/ml_parity/     vectors and de-identified golden fixtures exported from the Python reference
```
Ownership of concerns: input normalization = `adapters/`; shared maths = `engine/common`; model maths = `engine/mN_*`; versioning/config = `engine/config`; insight generation = `insights/`; availability = result types; restriction enforcement = **inside each engine** (not in the UI), tested by vectors. Models stay independent: optional cross-model context is an input that may be absent. Coordination with the Skills feature: it shares the exercise-effective-type and dated-bodyweight adapters; keep these in a common adapter file owned by Claude A.
```
Data flow: records -> adapter -> engine -> AnalyticResult -> (screen detail) and -> composer -> InsightCard
```

## 10. Model-specific plans
**Model 1.** Source: `sets` (working only, `completed`), `session_exercises`, `workout_sessions` (key on `session_id`; several sessions per date exist), `exercises.exercise_type/equipment_id`, weight series. Adapters: warm-up/working numbering is already separate per set type (`uq_sets_number`), so the adapter orders by `occurred_at` then (`set_type`, `set_number`); effective type per `ExerciseType` (assisted: lower is better; bodyweight 0/none is not weight; duration uses `duration_s`). Services: e1RM with explicit formula id and 1-12 rep rule, relative strength, volume, intensity, frequency, Theil-Sen. Config: formula id, rep limits, windows. App changes: replace the trend sources in Progress/briefing; **exercise-type confirmation (D-F07)**. DB: none for the engine. Trigger: on demand + after workout completion for the session's exercises. Storage: recompute (cheap). UI: Strength card, exercise history, trends. Restrictions: no competition forecast, no plateau, no RIR-adjusted e1RM, no hard sets, unknown type is never silently weighted. Verification: vectors from Python; existing `e1rm.json`/`trend.json` extended.
**Model 2.** Source: `daily_checkins` (energy, sleep_quality, soreness, fatigue, motivation, stress; 1-5; one row per date), `sleep_logs`, pain/injury. Facts [F]: no readiness field; polarity differs (soreness, fatigue, stress: higher is worse); **no observation timestamp** (only `local_date`; `created_at` is the server-assigned first-sync time, so observation time = the day, reporting time = `created_at`, with the day-granularity limit stated). Needed before any build **[U]**: the ML questionnaire definitions and the baseline eligibility rules (Phase F readiness document). Service: B1/B2 medians per eligible field, S0 abstention; cold start abstains; **missing check-ins are never read as good recovery**. App changes: possibly the check-in wording/field definitions (owner decision D-F09). DB: possibly none; a field/time change would be additive. Storage: recompute. UI: check-in screen, Home. Restrictions: no injury or medical output, no deload recommendation, no learned personalization.
**Model 3.** Source: `exercise_muscles` (role primary/secondary), `muscles`, `muscle_assessments/items`, `personal_targets.muscle_targets`, `injuries`, `planned_breaks`/`break_events`, sets. Prefer the **application-native mapping** [ML finding: 151/151 mapped vs 20/151 matching the ML catalogue]; it must be verified for direct/indirect semantics, taxonomy and weights **[U: mapping contract D-F06]**. Taxonomy [F]: muscles are per-muscle keys (29), targets and the body map use group ids (`anatomyGroupByMuscle`); the adapter maps muscle->group and keeps both. Rules R1-R6 run in fixed precedence; M03 disabled, M04/M12 deferred, M16 blocked are enforced inside the engine config. Missing workouts never imply rest; missing injury records never imply no injury. Storage: recompute. UI: Progress > Muscles, body map, Insights. DB: none expected.
**Model 4.** Source: `body_measurements` (weight, waist, body_fat with method), `profile_versions` (`height_cm`, `date_of_birth`). Gaps [F]: **no sex field**; neck is not a measurement type (relevant to Navy only); the 172 vs 174 cm height needs the owner's confirmation. Service: weight/BMI/WHtR trends, freshness, RFM_recal from the **frozen artifact** (never hand-typed constants), derived FM/FFM labelled estimated; abstain on any missing mandatory input; never impute. App changes: a one-time sex input (D-F08), waist reminders/freshness display, disclosure UI. DB: sex needs a home: `profile_versions.preferences` (jsonb, no migration) or a new column (migration). Estimated and measured values are visually distinct; FFM is never called muscle.

## 11. Application data and schema changes
| Gap | Status | Resolution |
|---|---|---|
| Legacy `exercise_type` | **[F]** column default `weighted`; app `fromWire` default weighted; `inferBodyweight` reads unloaded weighted exercises as bodyweight; P4 review script exists | The default cannot be told from an owner choice. Needs owner review + a confirmation marker (new column or local flag) before M1 may treat a type as known (D-F07) |
| Warm-up/working numbering | resolved in data model | adapter ordering only |
| Several sessions per date | exists | key on `session_id` |
| Exercise/equipment/muscle ids | stable uuids; catalogue stable ids | adapter |
| Native muscle mapping | exists | verify semantics (D-F06); no migration |
| Muscle assessments, targets | exist (`muscle_assessments`, `personal_targets.muscle_targets`) | adapter |
| Injuries, interruptions | `injuries`, `pain_entries`, `planned_breaks`, `break_events` exist | adapter; missing never means absent |
| Questionnaire definitions | unresolved [U] | owner + Phase F document |
| Observation vs reporting time | day only | document the limit; additive timestamp only if the ML document requires it |
| Waist | `measurement_type='waist'` exists | none |
| Sex encoding | absent | D-F08 |
| Height verification | profile value 172 vs 174 | owner action, no code |
Migration risk: all changes additive; Supabase migrations forward-only; local schema changes share **migrationV7** with the Skills feature (one version step, coordinated). No backfill is proposed without owner approval.

## 12. Input and output contracts (conceptual)
Inputs (per model): source entity + field -> normalized field, type, unit, nullability, ids, history window, transformation, missing behaviour. Summary mapping [F->P]:
| Normalized input | Source | Unit / null rule |
|---|---|---|
| `set` {session_id, exercise_id, type, set_type, order, weight_kg?, reps?, duration_s?, rpe?, rir?, completed, local_date, occurred_at} | `sets` + `session_exercises` + `exercises` | none is never 0; warm-up excluded by flag |
| `exercise` {id, effective_type, type_source explicit/inferred/unknown, equipment_id, muscles[{id, role}]} | `exercises`, `exercise_muscles` | unknown type stays unknown |
| `bodyweight_series`, `waist_series`, `height_cm`, `dob`, `sex?` | `body_measurements`, `profile_versions` | dated; no imputation |
| `checkin` {local_date, fields 1-5, reported_at} | `daily_checkins` | missing field = null |
| `muscle_context` {assessments, targets(group), injuries, breaks} | records above | missing is "unknown" |
Output `AnalyticResult`: `model_id, output_id, method_id, method_version, config_version, value (typed), unit, observation window, calculated_at, provenance {entities, counts, first/last date, inputs_hash, pending_changes}, availability (available | abstained | restricted | unavailable), sufficiency {required, actual}, uncertainty (none | interval | qualitative, **per-output typed, not one numeric confidence**), eligibility flags, reason_codes[], restrictions[], disclosures[]`. Existing models (`BriefingResult`, `InsightSnapshot`) can host display data but cannot carry abstention/provenance, so a new typed result is needed; no database table.

## 13. Storage and persistence
| Item | Decision [P] |
|---|---|
| M1-M4 results | compute from local records, memoized in providers (key: data revision + method + config version). Persist nothing for correctness |
| Warm cache | optional last result per output in the existing local-only `insight_cache` (key prefix `intel:`; payload carries `inputs_hash`, versions): no migration, covered by the Storage page cleanup |
| Insight history | local-only state of cards seen/dismissed (key-value, reuse `sync_state`/`insight_cache`); text is regenerated from templates; no Supabase persistence |
| Supabase | no analytic result tables (derived values are reproducible; avoids stale rows after edits or deletes). Reports keep their own SQL |
| Reproducibility | results carry method/config versions; frozen artifacts versioned in `assets/intelligence/` |
Reason: edits and deletes of sets would make persisted results stale; recompute is cheap (hundreds to a few thousand rows [F: validation set 225 sets]).

## 14. Execution and invalidation
```
local write / sync pull -> dataRevisionProvider bump -> providers watching it recompute lazily (only for the open screen)
workout completed -> M1 for that session's exercises only
check-in saved -> M2; measurement/profile saved -> M4; assessment/target/injury/break/mapping change -> M3
method or config version change -> all cached warm results ignored
```
Immediate: none heavy. On demand: screen open. Cached: warm results. Incremental: only M1 per completed workout. No background service, no all-model run per event, no extra Android components.

## 15. Offline and synchronization
All source tables sync to the phone [F]; every calculation therefore works offline on local data (including unsynced local edits, because the local overlay is what screens show). Results are **not** synced (derived). Partial sync: results state `pending_changes` and `last_full_sync` in provenance; an unfinished pull does not block display but is disclosed. Conflicting source records follow the existing sync rules (server copy / `base_rev`), unchanged. After a failed sync the engines simply keep working on local data. No change to the sync system is required. Future web: the pure engine can serve both clients; no results sync is needed.

## 16. UI placement
| Output | Existing screen/component | Change |
|---|---|---|
| Strength, PRs, trends | Progress > Strength, exercise history | swap data source; add abstention/uncertainty text |
| Volume/frequency | Training overview, Progress | same |
| Muscle exposure, balance, targets | Progress > Muscles, body map, goal bands | engine feeds both; direct/indirect shown separately in detail |
| Body trends, BMI, RFM body fat | Progress > Body, Home weight tile, `body_fat_card` | estimated badge, measurement freshness, disclosure sheet |
| Recovery baselines | check-in, Home | observation text only |
| Insights | Home/Progress briefing cards | new composer feeds existing card widgets |
States to add everywhere: missing input, insufficient data, restricted, unavailable. Disclosure placement: info icon opening a per-output sheet. No full redesign; approved designs kept.

## 17. Cross-model intelligence
Required dependencies: none (each model stands alone). Optional context: M1 may read bodyweight series; M3 may read M1 exposure inputs, injuries and breaks; M2 none. Supported combined **display**: side-by-side observations (for example strength trend next to bodyweight trend), never a stated cause. Prohibited: universal score, recovery score, combined confidence, workout or diet prescriptions, injury or growth prediction. Deferred: any dependency not in the ML documents. One engine's abstention never hides another's output.

## 18. Scientific parity and verification
Python repository is the reference; vectors are exported per output to `shared/ml_parity/<model>/` in the existing `{function, cases[{name,input,expect}]}` format (tolerance 0.005 unless an output declares otherwise; reason codes, availability and restrictions are compared exactly). Plus a de-identified real-data golden fixture (the validation package) run through both implementations. Minimum future tests: formula and trend parity; B1/B2 parity; exposure + R1-R6 precedence parity; abstention/missing-data cases; frozen-parameter checksum; offline engine run with no network; adapter tests (warm-up exclusion, same-date sessions, types); insight composer snapshot tests; **regression tests for everything the old Insights fed** (Home, Progress, Training, report summary); sync-state provenance test. No full suites run in this planning task.

## 19. Licensing and deployment gates
Preserved as **unresolved** (none approved by me): DM1-12, D-E14, PMData CC BY-NC 4.0 limits, SoccerMon licence confirmation, M3-012 catalogue provenance and MIT notice, M2-PMD-003, M1-014/M1-002, M3-013, M4-032, M4-033, population-specific limits (no South Asian calibration claim), research-only artifacts, disclosure requirements, off-machine backup confirmation.
| Use | Rule [P] |
|---|---|
| Internal research | as done |
| Personal app use | engineering can be ready, but each affected feature stays **disabled until the owner records acceptance of its open gate**; implementation readiness is not permission |
| Redistribution / public / commercial | blocked until each licence and provenance item is resolved by Antigravity/owner; CC BY-NC items must not reach any such build |
Do not ship in the app: Model 1 competition HGBT, any non-frozen artifact, catalogue-dependent features with unresolved provenance.

## 20. Feasibility and risks (relative complexity)
| Component | Complexity | Reuse | Main risks |
|---|---|---|---|
| Shared engine core + adapters | Medium | training_repository, progress_math | duplicate maths if old code is not retired |
| M1 | Medium | e1rm, strength sessions | type confirmation; PR parity |
| M3 | High | native mapping, targets, body map | mapping semantics; R1-R6 precedence; taxonomy mismatch |
| M4 | Medium | measurements, body_fat_card | sex input; frozen artifact fidelity; disclosure wording |
| M2 | Medium-High | check-ins | semantics, thin history, timestamps |
| Insight composer + cutover | High | card widgets, insight_cache | silent retention of unsupported rules; regressions on Home |
| Parity harness | Medium | vectors format | fixture export quality |
| Schema/data changes | Low-Medium | additive only | coordination with Skills (V7) |
Mitigations: shadow mode, retire-per-family, single authoritative implementation, closed templates, owner gates.

## 21. Implementation roadmap
1. Prerequisites: supply the three ML documents; owner decisions D-F01..D-F12; licence gate list. 2. Reconcile existing functionality (list in section 6). 3. Shared input/output contracts + method registry. 4. Data changes (sex, type confirmation, checked mapping contract). 5. Local schema V7 coordination. 6. Shared engine core + adapters. **7. M1 and M4 in parallel** (low dependency), 8. M3 (after mapping contract), 9. M2 (after questionnaire contract). 10. Insight composer. 11. Shadow mode + Insights replacement. 12. UI integration per screen. 13. Parity verification (continuous from step 6). 14. Integrated validation on the real database copy. 15. Cutover per family. 16. Deprecate superseded sources. 17. Phase F closure (owner + Antigravity).
```
decisions -> contracts -> core+adapters -> {M1, M4} -> composer -> shadow -> cutover
                                  \-> M3 (needs mapping contract) /
                                  \-> M2 (needs questionnaire contract)
parity vectors: Antigravity, ahead of each model build
```

## 22. Agent distribution and ownership
| Agent | Scope and files | Inputs | Deliverables / acceptance |
|---|---|---|---|
| **Claude A (lead)** | architecture, `features/intelligence/{adapters,insights,data,presentation}`, `core/routing`, UI, final integration, Git patches, review of everything | decisions, vectors | patches that apply cleanly; shadow comparison report |
| **Antigravity** | Python reference, `shared/ml_parity/**`, frozen artifacts, method/config spec, licence tracking, parity runner on both sides | ML repo | vectors + golden fixtures, artifact checksums, restriction list as machine-readable config |
| **Claude B** | `features/intelligence/engine/**` pure Dart (after vectors), any additive migration drafts, backend compatibility notes | vectors, this document | engines passing vectors, no Flutter imports |
| **Codex** | mechanical tasks only: vector loader/test harness, JSON-to-const config loaders, fixture conversion | exact specs | tests only; no ownership of engine logic |
No two agents edit the same directory. Special-care files (sync, schema, router, notification gateway) stay with Claude A.

## 23. Architecture decision register
| ID | Question | Evidence [F] | Options | Recommendation | Owner approval |
|---|---|---|---|---|---|
| D-F01 | Replace Insights how | server-cached insights + local analytics | big-bang / shadow+per-family | shadow + per-family cutover | yes |
| D-F02 | Where to compute | contract section 11; laptop mostly off | A/B/C | C native Dart, Python reference; amend section 11 | yes |
| D-F03 | Module shape | no analytics module exists | feature-local / shared module | new `features/intelligence` with pure engines | yes |
| D-F04 | Reuse of existing maths | `progress_math`, `training_metrics` | keep / wrap / replace | wrap then retire duplicates once parity passes | no |
| D-F05 | Storage | `insight_cache` local-only | persist results / recompute | recompute + warm cache; no Supabase result tables | yes |
| D-F06 | Muscle mapping authority | native mapping 437 links; taxonomy 29 muscles + groups | native / ML catalogue | native, after a semantic verification | yes |
| D-F07 | Exercise type confirmation | DB default `weighted`, inference exists | assume / review marker / abstain | owner review + explicit marker; unknown stays unknown | yes |
| D-F08 | Sex encoding for RFM | no field | profile jsonb / new column | decide location and allowed values; owner enters once | yes |
| D-F09 | Check-in changes | no readiness field, day-only time, mixed polarity | none / additive fields | decide after the ML questionnaire definitions | yes |
| D-F10 | Readiness levels and deload signals | rule-based, not ML-supported | retire / keep as labelled planning reminders | owner choice; not shown under ML name | yes |
| D-F11 | Weak-point exercise suggestions | names exercises | retire / keep outside Insights | retire from Insights | yes |
| D-F12 | Navy vs RFM body fat | both exist/planned | one / both labelled | both labelled estimates; RFM default | yes |
| D-F13 | Trend source | `calc_trend` plateau | keep / Theil-Sen | Theil-Sen, no plateau label | yes |
| D-F14 | Execution triggers | `dataRevisionProvider` | background / lazy | lazy, per open screen | no |
| D-F15 | Sync | derived values | sync results / sync records | records only | no |
| D-F16 | Insight prioritization | none exists | score / class order | class order, no scores | yes |
| D-F17 | UI placement | section 16 | redesign / reuse | reuse | no |
| D-F18 | Parity | vectors exist | ad hoc / vectors + golden | vectors + golden, tolerance 0.005 | no |
| D-F19 | Agent split | section 22 | | as proposed | yes |
| D-F20 | Cutover | | | owner signs each family | yes |
Conflicts between ML requirements and the existing application (each resolved only by an owner decision above): plateau label (D-F13), deload (D-F10), exercise-naming suggestions (D-F11), merged exposure weighting (D-F06), silent weighted default (D-F07), section 11 rule 2 (D-F02), missing sex (D-F08).

## 24. Answers to Antigravity's architecture questions
The Phase F readiness document with the numbered questions **was not supplied**, so I have not answered them and have not guessed their content. Questions already posed inside the assignment are answered in sections 8 (execution and FastAPI), 13 (storage), 14 (triggers), 15 (sync), 9 (module), 12 (contracts) and 23 (decisions). **Please supply only:** (1) `ShaktiKram_ML_Phase_F_Integration_Readiness_and_Requirements_v1.0.md` (required to answer this section); (2) from the Phase E handoff, the exact path/name of the frozen RFM_recal artifact and the method/config version registry; (3) the exported reference outputs or vectors, when Antigravity can produce them. The Phase D validation handoff is not needed beyond what the assignment already states. I will extend this document in place; no second document will be created.
