# PMData Phase D feature engineering specification v1.0

**Model 2 · Recovery & Performance · Primary dataset · D3 · 13 December 2026.** Estimate the next calendar-day self-reported readiness of the same participant using past manual check-ins and logged workouts. The manual registry is implementation-ready upon D4 authorization. The wearable registry is qualified only for the native-date structural assessment described below. This specification binds to Phase C run `f34a9a46-5074-42c9-ab6e-fc57e9436e76`, 16 participants, 18 processed outputs and 27,462,424 records.

## Calendar and information available at prediction

Use UTC calendar dates derived from the Z-marked PMSys effective_time_frame (wellness) and end_date_time (session end). All 1,747 wellness and 783 session clocks have Z. For each participant enumerate every D from first wellness UTC date through last wellness UTC date minus one. This produces 2,195 anchors, with 482 missing wellness days within the inclusive participant spans. Retrospective endpoints are an assessment denominator only. Production enrollment requires independent evidence. Define H = D−1, and past windows [D−w,D) in elapsed calendar dates, confined to the participant. Retain partial-window flags. Logged sessions may predate the first wellness response; use their actual source dates for recency. Require seven dates inside the retrospective span for logged_days7 and weekly session totals.

Use a configurable prediction schedule, default 20:00 in the participant's local timezone. Retain measurement/effective time, event start/end, reported/available_at, edit version/time, calculation time, timezone, cutoff instant and revision separately. For app replay require the version actually available by cutoff. SoccerMon-style historical filtering through H reduces same-day exposure; PMData's UTC grid, unoffset device clocks and absent ingest/edit times leave actual local days and historical availability unresolved. A later recalculation receives a new as-of revision. Same-day app inputs require separate compatibility testing. Manual sources and Fitbit summaries have independent clocks and eligibility.

## Source values, conflicts and zero policy

W = pmdata_daily_wellness.csv. Preserve participant_id, effective_time_frame, original text, source_file and source_row for **every** response. There are 1,729 distinct respondent-days, 17 repeated days, 18 extra rows and zero exact duplicate records. For each participant/date/metric compare all nonblank numeric values before any semantic filtering. An empty set has no observation; a singleton agrees (all contributing locators retained); multiple distinct values constitute a conflict, including zero alongside nonzero. Neither row order nor report time breaks a tie.

Keep four independent states: original source value(s); structural validity (observed, agreeing metric-day); provisional semantic eligibility (structurally valid, nonzero for the specified ambiguous wellness inputs); modeling eligibility (label semantic eligibility AND manual baseline eligibility). Record blank, parse error, conflict, zero present, ambiguous zero, missing history, partial window and censoring as applicable. Never replace or overwrite source values. A conflict can also carry a zero flag. Predictor lookup uses the most recent qualifying observation within the window, which can be older than a withheld observation. For a target, first select the intended response date; withholding its value never advances the label date.

| Wellness field | Zero source rows | Agreeing zero days | Last/age structurally present | Last/age semantically present | Anchors selecting an older nonzero value |
|---|---:|---:|---:|---:|---:|
| readiness | 74 | 70 | 2168 | 2118 | 33 |
| fatigue | 2 | 0 | 2168 | 2168 | 0 |
| soreness | 2 | 0 | 2168 | 2168 | 0 |
| mood | 3 | 1 | 2168 | 2168 | 1 |
| stress | 4 | 1 | 2168 | 2168 | 1 |
| sleep_quality | 2 | 0 | 2168 | 2168 | 0 |
| sleep_duration_h | 2 | 0 | 2168 | 2168 | 0 |

Source scales are observed 0–10 for readiness, 0–5 for fatigue/soreness/mood/stress/sleep quality. Zero remains ambiguous independently for each. Sleep duration is explicitly labelled hours (observed 0–12). Its two zero entries are in p05/pmsys/wellness.csv rows 40 and 48, dated 2019-12-12 and 2019-12-20; all seven fields are zero in both records. Preserve and flag those duration readings as ambiguous here. Neither gives an agreeing zero duration day. This decision does not extend to minute feeds, workout quantities or all numeric zeros. The seven last/age pairs share coverage within each pair. Readiness loses 50 pairs, another 33 change source and age; mood and stress each change one pair. All remaining pairs retain their structural values/ages.

## Group A: approved manual registry

All 16 predictors are keyed by participant, anchor date and cutoff-policy version. Only listed predictor fields enter the model-input allowlist.

| Feature | Source / formula | Unit, minimum and handling |
|---|---|---|
| last_{metric}, age_{metric} for seven W fields above | Select latest structurally agreeing, semantically eligible observation in [D−7,D); return source-scale value and H minus observation date | Source category or sleep hours; age 0–6 days. One qualifying date per field; both null otherwise. Keep source time, all agreeing locators and skipped ambiguity in lineage. |
| logged_days7 | pmdata_session_rpe.csv (S), participant_id and UTC date of end_date_time. Count distinct logged dates in [D−7,D). | Days, 0–7; require full in-span week. Valid for 2,083 anchors including 1,525 with ≥1 logged date. No logged dates means zero logged days. |
| recency28 | H minus latest session date in [D−28,D) | Days, 0–27; require ≥1 logged date. Available for 1,926 anchors. Null when none. No inferred physiological rest. |
| Quality/eligibility only | Per metric record number of structurally and semantically observed days, zero/conflict/missing flags, available span, eligibility and abstention reason. | Full-week coverage fractions use denominator seven; flag partial weeks and withhold full-week fractions. One qualifying W metric in seven days enables the manual baseline; retain every anchor and null remaining predictors. |

Seven days admits 2,168 anchors under both policies; 27 abstain. D2 sensitivities at three and fourteen days were 2,081 and 2,178 respectively under both any-wellness rules. Session availability, training-date counts and session recency are unaffected by the zero policy. No imputation, full-case requirement or session-only fallback. Session RPE and duration have 11 missing entries each; keep original locators, all legitimate sessions, repeated dates and source units. No repeated participant/end-time key was observed.

## Targets and D4 manual acceptance counts

Keep all anchors for all targets, including ineligible ones. R = readiness on D+1; F = fatigue on D+1; O = readiness on the earliest responding date strictly after D and at most D+7. Store intended interval, actual response date, gap, source-scale value(s), zero/conflict flags, structural/semantic/baseline-labeled indicators and all locators. A first O response that conflicts or equals zero remains identified on that day and cannot be replaced by a later response. Five conflicting readiness days and five conflicting fatigue days explain the D2 ambiguity losses (nine anchor-searches for O). Distinguish no response with a completed horizon from incomplete observation at the right boundary. An observed early response in a truncated horizon is usable if otherwise eligible.

| Target | Structural → semantic labels | Distinct structural → semantic responses | Baseline-labeled structural → modeling-eligible | Distinct baseline-labeled structural → modeling-eligible |
|---|---:|---:|---:|---:|
| R | 1,708 → 1,638 | 1,708 → 1,638 | 1,691 → 1,623 | 1,691 → 1,623 |
| F | 1,708 → 1,708 | 1,708 → 1,708 | 1,691 → 1,691 | 1,691 → 1,691 |
| O | 2,175 → 2,098 | 1,708 → 1,638 | 2,149 → 2,075 | 1,691 → 1,623 |

Distinct responses are participant/metric/date, with all agreeing source rows attached. Counts precede split and operational availability filters. [Per-participant manual acceptance counts](PMData_D3_manual_coverage_v1.0.csv) use R/F/O as above, struct/sem for the two validity policies, baseline for their intersection with matching history eligibility, and uniq for distinct responses. Zero counts are per field. Replaced counts denote changed last-value locators among anchors that remain covered. No percentage normalization, composite recovery targets or cross-dataset scale equivalence.

## Group B: conditional native-day shortlist

D3 streamed only the six shortlisted compressed CSVs and parsed source_record_json one original object at a time. The native day is the outer dateTime calendar token for daily streams and dateOfSleep for sleep. No UTC conversion or manual-day pairing. Denominator for **each** stream: for each participant, every date from the earliest to latest date across the six shortlisted streams (2,398 participant/date tokens total). This includes dates of an entirely absent feed; the first/last actual source date for each feed is reported separately. This common token grid measures exported-day coverage, not study enrollment, wear time, synchronization, or a verified common instant. In the table, absent means no source row; conflicted/invalid are present but withheld days. Hist columns count full seven-day retrospective native windows with at least 1, 4 or 7 qualified days through the previous date (2,286 candidate windows). These are sensitivity counts only.

| Stream | People | Rows | Present days | Absent days | Repeated day keys | Conflicted | Invalid days | Usable native observations | Hist ≥1 | ≥4 | ≥7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| resting_heart_rate | 14 | 1803 | 1803 | 595 | 0 | 0 | 145 | 1658 | 1676 | 1634 | 1383 |
| lightly_active_minutes | 15 | 2244 | 2244 | 154 | 0 | 0 | 0 | 2244 | 2141 | 2141 | 2141 |
| moderately_active_minutes | 16 | 2396 | 2396 | 2 | 0 | 0 | 0 | 2396 | 2286 | 2286 | 2286 |
| very_active_minutes | 16 | 2396 | 2396 | 2 | 0 | 0 | 0 | 2396 | 2286 | 2286 | 2286 |
| sedentary_minutes | 16 | 2396 | 2396 | 2 | 0 | 0 | 0 | 2396 | 2286 | 2286 | 2286 |
| sleep | 16 | 2064 | 1881 | 517 | 174 | 61 | 0 | 1820 | 2036 | 1884 | 1056 |

**Potential configuration B footprint.** At least one structurally usable value exists on 2,398 vendor-date tokens; all six coincide on 1,504 tokens. All 2,286 full history windows have at least one stream passing even the 7/7 criterion. This is an upper bound on a configuration accepting any available feed; it cannot establish wearable coverage at manual prediction time. Paired manual/wearable coverage remains blocked. Manual-only eligibility remains independent. [Per-participant, per-stream native coverage and diagnostics](PMData_D3_native_coverage_v1.0.csv) includes the source-day denominator, usable/absent/invalid/conflicted days, duplicate rows/IDs, original zero counts and threshold sensitivity. Zero-filled diagnostic columns outside a stream's schema mean inapplicable; a blank source date range means the entire feed is absent.

**Common extraction rule.** Preserve participant_id, source_file, source_array_index, source_timestamp, original object and raw clock strings. Group by participant and native calendar token; deduplicate equivalent payloads for a single observation while retaining all locators. Preserve conflicts; never use array order as revision priority. Full-object equality uses canonical JSON content. Missing feeds and days remain null. No availability timestamp was verified; enable predictors only after an app provides comparable measurement semantics, calendar, wear/sync evidence and first-availability/version timestamps.

| Candidate / exact fields | Native interpretation and tests | Status and app dependency |
|---|---|---|
| Daily Fitbit resting HR — resting_heart_rate: $.dateTime, $.value.date, $.value.value, $.value.error | One unoffset midnight timestamp (YYYY-MM-DD HH:MM:SS); inner MM/DD/YY must decode to same calendar date. Of 1,803 rows, all 1,658 populated inner dates agreed. Remaining 145 had null inner date and numeric HR zero. No null scalar HR or error fields. Require one unambiguous dated, finite positive estimate. Preserve error and withheld records. | Conditional Fitbit estimate. Source JSON supplies no explicit scalar unit; BPM interpretation and error units/method need confirmation. Feeds absent p12/p13. Verify proprietary resting-HR method and sync; refrain from substitution with instant HR or sleep-score HR. |
| Light, moderate, very active, sedentary minutes — lightly_active_minutes, moderately_active_minutes, very_active_minutes, sedentary_minutes: $.dateTime, $.value | Each is one source-labelled daily minutes summary. Every outer clock is unoffset midnight, matching source_timestamp. Parse numeric string as whole minutes in [0,1440]; no invalid or duplicate daily keys. Preserve observed zeros (201 light, 573 moderate, 583 very active, 0 sedentary). One complete eligible record supplies one value; never sum repeated exports. | Four independent conditional fields. Light feed absent p12. A syntactically valid day cannot establish full wear or final synchronization. Require equivalent vendor intensity bands and completed-day availability. No total from these bands until compatibility and mutual exclusivity are verified. |
| Main-sleep minutes — sleep: $.mainSleep, $.logId, $.dateOfSleep, $.startTime, $.endTime, $.minutesAsleep | Requires boolean true, integer participant-scoped log ID, ISO date, parseable ordered endpoints, end date matching dateOfSleep and integer sleep minutes 0–1440. startTime uses space separator; endTime uses T and milliseconds, both unoffset. All 2,064 rows passed field checks, with source_timestamp matching startTime: 1,942 main and 122 non-main. Use minutesAsleep only. | Conditional Fitbit episode measurement; require comparable main-sleep selection, overnight day and completed/synced episode. Start time alone cannot establish availability. Preserve naps and repeated logs separately. |

Sleep has 174 multi-row native days, 63 repeated participant/log IDs, two exact extra payloads and 61 IDs with different payloads. On the 61 affected main-sleep days the revisions **agree on logId and minutesAsleep**; absent a verified revision policy v1.0 conservatively withholds those days. Multiple distinct episodes on a date alone do not invalidate a unique main sleep. No main-sleep summary per night is fabricated for gaps. Native-day structural qualification is specified; production wearable features and manual-calendar joins require owner clearance under M2-PMD-002/003/004.

## Conditional and deferred work

**Group C.** Three-day means require ≥2 qualifying days, seven-day means/sample SD ≥4, and fourteen-day calendar-time slopes ≥7 observations spanning ≥7 elapsed days. On nonzero unambiguous readiness these minima admit 1,712 / 1,744 / 1,788 anchors; on fatigue 1,792 / 1,819 / 1,857. Other field counts appear in the manual CSV. Conditional weekly duration sum requires full week, ≥1 session and complete source durations (1,452 anchors); mean session RPE requires full week and ≥2 valid RPEs (1,176). Counts establish feasibility only. Gate ordinal arithmetic, RPE × duration, capture completeness and duplicate treatment on PMD-003/004. Wearable trends require approved summaries and timing; no trend values calculated.

**Group D / deferred.** No injury/performance target, retrospective 5 km profile predictor, composite recovery score, dataset pooling, or HRV from ordinary heart rate. Full minute-level steps, intraday HR, sleep timing variability and proprietary sleep scores await separate approval. No scan or aggregation of those streams in D3. Keep source scales/units and separate release lineage.

## Output contract and release acceptance

Proposed release root: `datasets/recovery_performance/features/PMData/v1.0/`. Source and Phase C data remain immutable. D4 may build the manual release independently. Separate measures of eligibility from approval:

| Logical output | Primary key within version | Required payload |
|---|---|---|
| manual_features | participant_id, anchor_date_utc, cutoff_policy_id | H, calculation time and allowlisted 16 nullable Group A predictors. |
| wearable_native (conditional) | participant_id, native_date, stream, calendar_policy_id | Source units, retained/withheld value, clock convention, log/revision status and native-only eligibility. Wearable-enhanced participant-day table requires a separately versioned validated mapping; until then paired eligibility is unknown. |
| candidate_targets | participant_id, anchor_date_utc, target_id | Intended/actual dates and horizon, source-linked values, flags and four validity/eligibility states. Keep withheld responses available in target/audit records only. |
| coverage_eligibility | participant_id, calendar_id, date, configuration_id, definition_id | Source-day boundaries, partial windows, structural/semantic counts, rejected zeros/conflicts, selected age, reason codes, abstention/censor state. |
| feature_definitions; lineage | definition_id + version; output key + field + source locator | Grain, formula, cutoff, group, unit/scale, minimum and gate; source run, file, row/array index, original time and nested path for every contributing or excluded ambiguous record. Empty windows retain bounds, inventory and reason. |
| validation_results; issues; execution report and transformation log | run/check ID; issue_id; release/run ID and output key | Schemas, source hashes before/after, output hashes, record and distinct counts, versioned allowlist, checks, dispositions and outstanding approvals. Stage, validate then publish with overwrite protection. |

Acceptance requires the following:

1. Verify Phase C run, input fingerprints, schemas, source locators, participant boundaries and one row per declared output key. Reconcile every participant to the supplied coverage references. Verify independent structural, semantic and baseline-labeled counts and distinct target dates. Explain any mismatch before publication.
2. Replay the four accepted Phase C samples. Independently trace at least one agreeing repeat, conflict, all-zero source row, older qualifying predictor and first zero/conflicting research response. Assert retained raw values with no imputation, row-order dependence or target look-ahead substitution. Validate abstentions, incomplete weeks, exact window endpoints and missing sessions.
3. Keep predictors, metadata and targets on separate allowlists. Perturb same-day/future inputs and confirm historical predictors are invariant. Audit late arrival/edit behavior separately in app replay. Evaluation uses chronological splits with boundary-label purging and held-out participants. Prevent a reused future response from appearing on both sides of a split; fit preprocessing on training folds. Report per-participant coverage, abstention, unique labels and horizon.
4. Before enabling any B stream: trace nested fields, nulls, exact copies, conflicting revisions and missing feeds; recheck participant-scoped IDs, clock formats, range tests, native-day counts and 1/4/7 sensitivities. No forced manual join, implicit zero fill or proven-wear claim. Independently gate paired coverage on calendar mapping and as-of availability. Test absent wearable feeds leave A eligibility unchanged.

## Evidence and outstanding approvals

Four bounded comparisons accepted (tracker Validation Checklist H14). M2-PMD-001 closes solely for verified Phase C JSON parsing/preservation of the published inputs; each new nested analytical extraction still requires its own validation. M2-PMD-002–005 remain open (calendar/timing, semantics including zeros, coverage and rights). Phase C explicit-path execution and formal owner sign-off remain pending. PMData non-commercial use and attribution terms require clearance before redistribution or deployment. No approval to begin implementation or model training is implied.

[Phase C run report](../../../datasets/recovery_performance/processed/PMData/preprocessing_report.json) · [Schema manifest](../../../datasets/recovery_performance/processed/PMData/schema_manifest.json) · [Issue register](../../preprocessing_specifications/Model_2_Recovery_Performance/model2_open_issues_unified_v1.0.csv) · [Master tracker](../../../archive/one_time_investigations/ShaktiKram_ML_Master_Tracker.xlsx)
