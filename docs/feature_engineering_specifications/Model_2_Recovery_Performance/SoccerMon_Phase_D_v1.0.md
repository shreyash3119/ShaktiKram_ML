# SoccerMon Phase D feature engineering specification v1.0

**Model 2 · Recovery & Performance · Primary dataset · 12 December 2026.** D3 specification frozen for review before D4. The objective is a personalized daily estimate of next calendar-day source-reported readiness. Phase C source run `c652a23f-bc69-4bad-bc28-08742604e095`. Source scale meanings, input availability and product rights remain subject to the gates below.

## Population, targets and cutoff

Use the original 50 player IDs. For coverage, form the Cartesian grid of the 730 anchor dates D from 2020-01-01 through 2021-12-30 inclusive. The released date grid ends 2021-12-31. Enrollment and continuous logging are unverified. Define H = D−1; a w-day window is [D−w, D) in calendar dates. A last-value or statistical window may use available in-release days at the left boundary if its stated minimum passes. Flag partial windows. Seven-day coverage fractions, training-day counts and seven-day session aggregates require seven in-release dates. Distinguish the source date, measurement time, report/availability time, feature calculation time and target date in lineage.

| Target ID | Source label and eligibility | Observed anchors / 36,500 | Distinct player-date responses |
|---|---|---:|---:|
| day_readiness (primary) | Nonblank readiness on D+1, observed source range 1–10 | 16,997 | 16,997 |
| day_fatigue (secondary) | Nonblank fatigue on D+1, observed source range 1–5 | 16,992 | 16,992 |
| observed7 (research) | Earliest nonblank readiness in D+1 through D+7 inclusive | 21,560 | 16,997 |

Keep original values. For calendar targets a missing response leaves the target null. For observed7, store actual date and gap, and distinguish a complete seven-day search without a response from right-censoring at release end. A response observed within a truncated horizon is eligible. The same response can label several anchors. Scale direction, equal intervals, morning/pre-workout timing and clinical significance are unverified. Percentage normalization, composite scores and injury/illness/game-performance targets are outside this specification.

Schedule the app prediction at configurable local time (default 20:00 on D). Store local date, IANA timezone, effective cutoff instant and calculation time. Require actual availability timestamps and the record version visible at cutoff, including for edits. Retain H even for eligible app records reported on D if their measurement date is D−1 or earlier; exclude measurements dated D. A recalculation may use newly available eligible records under a separately recorded as-of instant and prediction revision. Preserve the original prediction and evaluate like-for-like revisions. Require separate compatibility validation before using same-day measurements with a D−1-trained model. Historical submission, edit and sleep-night timing are unknown. D−1 reduces exposure to leakage but cannot prove historical availability.

## Registry and missing-input policy

W = `soccermon_daily_wellness.csv`, indexed by player_id, date_parsed and metric_name; read metric_value and retain date_raw, source_file and source_row. S = `soccermon_session_records.csv`, with player_id, date_raw/date_parsed, rpe, duration, srpe, source_file and source_array_index. L = `soccermon_training_load.csv`, with W's long-format fields. All features are player-anchor values except preserved session-level source fields. Calculation requires unique, traceable locators, verified calendar dates, history through H and the availability rules above. A blank stays null. Numeric zero in a nonblank source cell remains a source observation. Quarantine conflicting wellness keys and invalid numeric values. Report reason codes for blank, gap, partial window, insufficient history, ambiguous copies, unavailable unit or missing app timestamp.

| Group / feature ID(s) | Source, calculation and units | Minimum, missing behavior and application gate |
|---|---|---|
| A · last_{metric}, age_{metric} | W; select latest observed date in 7 days for readiness, fatigue, soreness, mood, stress, sleep quality and sleep duration. Return source value and H minus observation date in calendar days (0–6). | ≥1 nonblank per metric; pair null otherwise. Last and age have identical coverage. Source ranges 1–10 readiness, 1–5 for the other ratings, 1–12 for sleep duration. Its unit is unverified. App must collect equivalent question, scale and sleep-day convention. |
| A · logged_days7 | S; number of distinct session dates in 7 days (0–7). Each date contributes at most once. | Complete in-release window; zero means no recorded session in the window. Null for incomplete window or unavailable app history feed. App requires comparable completed-workout logging. |
| A · recency28 | S; H minus latest logged session date within 28 days, in days (0–27). | ≥1 logged date. Otherwise null plus no-observation/partial-history flags. No inference about physiological rest. |
| A · observed_days7, coverage7, missing and eligibility flags | W per metric; count distinct observed days and divide by 7. Keep per-field presence, source/window boundaries and capture status. | Require full in-release week for coverage measures. Counts may be zero. Quality and eligibility metadata only; exclude from predictor list. |
| B · mean3_{metric} | W; unweighted mean of observed dates in 3 days for fatigue, soreness, sleep quality, sleep duration. Units follow the source. | ≥2 dates. Require unit/scale and arithmetic interpretation approval. |
| B · mean7_{metric} | W; unweighted mean in 7 days for readiness, fatigue, soreness, stress, sleep quality. | ≥4 dates. Same scale and compatibility gate. |
| B · sd7_{metric} | W; sample SD with denominator n−1 in 7 days for fatigue and readiness, in source points. | ≥4 dates. Constant observed values yield zero. Requires scale approval. |
| B · trend14_{metric} | W; OLS slope of fatigue or readiness on elapsed calendar day, source points/day. | ≥7 distinct dates spanning ≥7 elapsed days in 14. Require scale approval; no compression of gaps. |
| B · session_count7, duration_sum7 | S; count locators or sum duration over eligible recorded sessions in the complete 7-day window. Units are records or source-duration units. | ≥1 session, no ambiguous identical payloads, duration complete for the sum. No observed session gives null for these totals under this policy. Verify completion, units, duplicates and capture before enabling. |
| B · mean_rpe7 | S; unweighted mean session rpe (source points) over complete 7-day window. | ≥2 valid sessions, no ambiguous copies. Verify RPE scale and application equivalence. |
| C · source_srpe_sum7; source daily_load, weekly_load, ACWR, ATL, CTL28, CTL42, monotony, strain | S.srpe or L.metric_value; retain only source provenance. | Block derived totals and predictive use until formula, unit, window endpoints and time of availability are verified. No inferred sRPE multiplication. |
| C · injury, illness, game performance; wearable inputs | Published event tables are source context. No SoccerMon steps, resting HR or equivalent wearable stream in these outputs. | Defer event predictors and targets; absence of a report cannot label an event-free day. Wearables require another source and separate inference validation. |

Retain every original session locator including same-day sessions. Array index supplies identity only. Flag exact same-player/date payloads on (srpe, rpe, duration); withhold B aggregates in affected windows. Distinct logged dates and recency remain calculable. Keep original zero values and unknown units. App input compatibility requires field/scale, clock, timestamped edits, completion status, coverage and unit parity. No current app integration is presumed.

**Proposed baseline eligibility for D4 approval:** at least one of seven recent wellness observations. Allow the other wellness fields, observation ages and session recency to be missing. Preserve nullable predictors; the downstream estimator must handle missing values or use a separately approved, training-only missing-input method. Abstain when all recent wellness inputs are absent. A session-only fallback is a separate product decision. Training frequency alone, including a valid zero logged days, cannot trigger a wellness-based prediction. No Group B feature or complete-case requirement gates this baseline.

## Measured coverage

Read-only calculation from the seven 731-row source wellness tables and 16,265 session records. For each player and D, count nonempty source cells over the stated calendar windows; for sessions use distinct days, locators and flagged payloads as specified. Source numeric profiles establish valid nonblank measurements in this release. Counts are structural eligibility before timing, unit/scale clearance, splits, or model fitting. Group B counts assume the semantic gate is eventually satisfied. Blocked features have no approved eligible predictor rows. See [the 50-player coverage table](SoccerMon_D3_coverage_by_player_v1.0.csv) for each feature, target, combined rule and each target after the proposed baseline. Every player denominator is 730. Age columns inherit last-value counts; coverage metadata for all seven metrics inherits coverage7. Arrays of app availability timestamps do not exist in this release.

| Feature or policy | Eligible anchors | With day readiness | With day fatigue | With observed7 | Lost from grid | Extra lost vs ≥1 observation in same wellness window |
|---|---:|---:|---:|---:|---:|---:|
| last_fatigue | 21447 | 16675 | 16670 | 20235 | 15053 | — |
| mean3_fatigue | 17745 | 15165 | 15158 | 17427 | 18755 | 2415 |
| mean7_fatigue | 18054 | 15280 | 15275 | 17636 | 18446 | 3393 |
| sd7_fatigue | 18054 | 15280 | 15275 | 17636 | 18446 | 3393 |
| trend14_fatigue | 18372 | 15254 | 15249 | 17795 | 18128 | 4165 |
| last_mood | 21445 | 16675 | 16670 | 20235 | 15055 | — |
| last_readiness | 21450 | 16673 | 16668 | 20232 | 15050 | — |
| mean7_readiness | 18051 | 15277 | 15272 | 17633 | 18449 | 3399 |
| sd7_readiness | 18051 | 15277 | 15272 | 17633 | 18449 | 3399 |
| trend14_readiness | 18389 | 15266 | 15260 | 17812 | 18111 | 4155 |
| last_sleep_duration | 21447 | 16675 | 16670 | 20235 | 15053 | — |
| mean3_sleep_duration | 17747 | 15168 | 15161 | 17429 | 18753 | 2414 |
| last_sleep_quality | 21447 | 16675 | 16670 | 20235 | 15053 | — |
| mean3_sleep_quality | 17758 | 15174 | 15168 | 17440 | 18742 | 2405 |
| mean7_sleep_quality | 18059 | 15281 | 15277 | 17641 | 18441 | 3388 |
| last_soreness | 21447 | 16675 | 16670 | 20235 | 15053 | — |
| mean3_soreness | 17757 | 15173 | 15166 | 17439 | 18743 | 2404 |
| mean7_soreness | 18057 | 15280 | 15275 | 17639 | 18443 | 3390 |
| last_stress | 21447 | 16675 | 16670 | 20235 | 15053 | — |
| mean7_stress | 18049 | 15277 | 15271 | 17631 | 18451 | 3398 |
| coverage7 | 36150 | 16997 | 16992 | 21524 | 350 | — |
| logged_days7 | 36150 | 16997 | 16992 | 21524 | 350 | — |
| recency28 | 23615 | 16794 | 16788 | 20809 | 12885 | — |
| session_count7 | 20579 | 15977 | 15972 | 19343 | 15921 | — |
| duration_sum7 | 20579 | 15977 | 15972 | 19343 | 15921 | — |
| mean_rpe7 | 19449 | 15511 | 15505 | 18518 | 17051 | — |
| any_wellness | 21454 | 16675 | 16670 | 20236 | 15046 | — |
| any_recent_input | 22049 | 16760 | 16755 | 20479 | 14451 | — |
| all_baseline | 21255 | 16605 | 16600 | 20107 | 15245 | — |

**Combined rules.** any_wellness is the proposed baseline. any_recent_input adds the alternative of ≥1 logged session within seven days. all_baseline is a diagnostic requiring all seven last values and ages, logged_days7 and recency28. Of 36,500 anchors, 15,046 lack all recent wellness, leaving 21,454. Of these, 4,779 lack day_readiness, 4,784 lack day_fatigue and 1,218 lack a qualifying observed7 response. Baseline unique responses are 16,675 / 16,670 / 16,732 respectively. Session fallback adds 595 anchors and 85 primary labels. Complete cases remove 199 anchors and 70 primary labels relative to the proposed baseline. Requiring all fields provides no demonstrated product benefit.

**Condition losses.** Seven-day full-window checks remove 350 left-boundary anchors. Of the remaining 36,150, 15,052 have no session that week, leaving 21,098; 519 further windows have ambiguous sessions, leaving 20,579. For mean RPE another 1,130 fail the two-session minimum before the duplicate check, leaving 19,968 before and 19,449 after that check. All published session RPE and duration fields are numeric. Recency28 lacks a logged session in 12,885 anchors. The final column isolates wellness minimum losses from loss due to no observation. For the trend specifically, ≥7 observations leaves 18,449 fatigue / 18,465 readiness anchors; the span condition removes another 77 / 76.

**Threshold decision.** Three days represents recent state; seven represents a reporting week; fourteen provides enough elapsed time to test a slope. Twenty-eight days is a bounded session lookup only. Group B thresholds would be costly as mandatory baseline requirements: the 7-day readiness mean alone permits 15,277 primary labels versus 16,675 under the partial baseline. Retain thresholds for optional fields, leave insufficient values null and compare on matched anchors if enabled. Loosening ordinal-statistic minima or discarding all sparse players would change the estimand without resolving the semantic gate. Final training counts require split-specific eligibility and actual approved inputs.

## Planned D4 outputs, keys and lineage

Root: `datasets/recovery_performance/features/SoccerMon/v1.0/`. Publish separately from processed files; bind each release to specification version, source run, input hashes, cutoff policy and validation run. Use ISO dates, nullable numeric values and immutable text IDs. Scope keys below to a single versioned release.

| Output | Primary key | Required contents |
|---|---|---|
| participant_day_features | player_id, anchor_date, cutoff_policy_id | History end, nullable A predictors, approved feature IDs, calculation time and availability evidence. |
| session_features | source_run_id, source_file, player_id, source_array_index | Raw/parsed date, original session measurements and ambiguity flags. |
| candidate_targets | player_id, anchor_date, target_id | Intended date or horizon end, actual response date, gap, source value, locator, eligibility and censoring reason. |
| coverage_eligibility | player_id, anchor_date, cutoff_policy_id, definition_id | Expected/observed dates, counts, span, partial-window flags, baseline and feature/target eligibility, exclusion reasons. Keep target metadata out of predictor joins. |
| feature_definitions | feature_id, version | Formula, source fields, grain, unit, availability, group, window, minimum and approval state. |
| lineage | output table, output key, field ID, source locator | Source run, file, row and player column for wide data, or player and array index for sessions. Record all contributors to aggregates. For empty windows retain window bounds, input inventory and eligibility reason. |
| validation_results; unresolved_issues | validation_run_id + check_id; issue_id | Expected/observed counts, pass/fail and exception locators; affected operations, owner decision and evidence. |

## Validation and release acceptance

1. Reconcile source hashes/run, player IDs, dates, 36,500 unique anchors, target counts, distinct responses and every feature total in the coverage table. Reject unexplained differences. Preserve source-scale labels.
2. Reproduce the five tracker samples and trace representative last values, session-day counts, nulls and aggregates to source. Enforce uniqueness at each declared grain. Aggregate before joining sessions; ensure participant-day joins preserve the intended row count.
3. Test first/last dates, gaps, zero coverage, repeated dates and exact payloads. Test exact minimum and one below, elapsed span, and 3/7/14/28-day boundaries. Compare manual window calculations, including sample SD, against implementation. No carry-forward labels or assumed rest.
4. Perturb D and later measurements and verify earlier features remain unchanged. Test late availability, edits, configurable schedule, timezone transitions and recalculation versions in app replay. Unverified historical availability must remain visible in evaluation reports.
5. Evaluate chronologically on later dates and separately on held-out players; group all rows of each held-out player, and enforce chronological cutoffs for prospective evaluation. Fit preprocessing or imputation only on training folds. Purge training labels crossing evaluation boundaries and prevent a shared next-observed response from labeling multiple splits. Report per-player results, eligible anchors, unique labels, gap strata and abstention. Compare to prior readiness on matched anchors. No model training belongs to D3.
6. Verify predictor allowlist excludes coverage metadata, future eligibility, target locators, blocked data and unsupported same-day app fields. Compare app replay with offline calculation on identical eligible inputs. Require versioned provenance, passing validation and explicit owner authorization for gated calculations or deployment.

## Issue disposition and rights

M2-SOC-001–004 close only for this run's wide schema/count reconciliation, structural player inventory, calendar-date parsing (wide/session only) and session traversal respectively. Player completeness, timely reporting, duplicate interpretation and event linkage remain unresolved. M2-SOC-005–007 remain open for measurement scales/units, load semantics and event/performance interpretation. The five bounded Phase C sample checks passed; explicit-path execution and formal owner sign-off remain pending. SoccerMon's reported CC BY 4.0 status and attribution still require confirmation before redistribution/deployment. No cross-dataset identity linkage. D4 execution requires separate approval.

**Evidence:** [SoccerMon run report](../../../datasets/recovery_performance/processed/SoccerMon/preprocessing_report.json), [published schema](../../../datasets/recovery_performance/processed/SoccerMon/schema_manifest.json), [validation issues](../../../datasets/recovery_performance/processed/SoccerMon/validation_issues.csv), [issue register](../../preprocessing_specifications/Model_2_Recovery_Performance/model2_open_issues_unified_v1.0.csv), [master tracker](../../../archive/one_time_investigations/ShaktiKram_ML_Master_Tracker.xlsx).
