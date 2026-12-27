# REST Phase D supplementary feature specification v1.0

D3 finalized, 14 December 2026. The approved release contains two descriptive Group A tables. REST can describe what was recorded about sleep and recovery within an individual response, and how much actigraphy evidence a recording contains. Its three source grains remain separate. No prediction target, predictor allowlist or application inference contract is proposed.

## Group A — minimum descriptive release proposed for D3

**Response table.** Retain all 370 source responses from `rest_daily_responses.csv`, keyed by `(source_file, source_row)`. Keep the exact local `id` as provenance. The 21 nonblank IDs have 17–20 responses each. Phase C retained one exact duplicate. Preserve both locators and flag duplicate content for analysis. Row order and weekday cannot establish a response date. The following counts are field-specific nonblank responses, including duplicates.

| Descriptor | Phase C source | Observed / 370 | Interpretation |
|---|---|---:|---|
| Reported sleep quality | sleepquality | 273 | Original response scale |
| Self-reported sleep duration | sleepdura_sr | 280 | Original value, duration unit unverified |
| Reported fatigue | fatigue | 278 | Original response scale |
| Reported soreness | soreness | 273 | Original response scale |
| Reported readiness | readiness | 280 | Original response scale |
| Handgrip | handgrip_kg_parsed | 142 | kg as labelled, with original handgrip_kg and source locator retained |

Retain native labels, numeric precision and blanks. Preserve recorded zero separately from missing. For each field expose observed status for coverage; an empty or unparseable handgrip has no numeric value. Each descriptor stands alone. There is no complete-case threshold, scale reversal, averaging of ratings, imputation or inference of recovery from a grip result. Measurement protocol and rating direction remain unverified. These concurrent responses cannot serve as prospective inputs to predict each other.

**Actigraphy coverage table.** One recording per `source_file` in `rest_actigraphy.csv.gz`, 21 files of 48,480 observations each. Retain filename-derived local ID for traceability. Record the row count and nonblank count for each of `x, y, z, vm`. For each of `CK, Oakley, Sadeh, fourier_HMM, LSTM`, retain counts of each literal output, blank count and observed fraction (nonblank rows / recording rows). Reconcile label counts including blanks to the recording row count. Fractions are dimensionless and undefined for an empty denominator. These are row-based coverage measures. They have no duration, wear-time, sleep-stage or accuracy interpretation.

Phase C reports 1,018,080 observations with all four signal fields populated. The first four classifiers each have 1,018,080 nonblank outputs; LSTM has 1,017,900 nonblank and 180 blank. Each classifier has 212,613 literal `n` outputs. Keep `n`, `s`, `w` and blank distinct, without selecting a reference classifier. Keep count denominators within each recording.

## Other candidates and gates

| Group | Candidate, grain and source | Coverage, units and decision |
|---|---|---|
| B — conditional descriptors | Source-response `total_sleep_time`, `longest_interval_duration`, `sleep_intervals` and sleep-period mean, standard deviation and MSD | Each populated in 332/370 responses. Preserve native fields in Phase C; defer inclusion until definitions, units, derivation and relation to self-report are documented. No subtraction of onset/offset clocks across midnight. |
| B — conditional recording summaries | Per-file median and interquartile range for each of x/y/z/vm among valid observations, alongside valid count | Channels are populated across 21 files. Device units, calibration, placement comparability, signal validity and nonwear policy require confirmation (M2-REST-001). No cross-device comparison; withhold summaries when valid support is absent. |
| C — derived sleep or recovery measures | Per-night sleep duration/efficiency, within-person lagged changes, or associations of prior sleep with a response | Eligible aligned nights cannot be established. Require documented epoch duration, wear policy, label semantics, night boundaries, verified date/time linkage and measurement availability. Denominators and windows await that evidence. |
| C — questionnaire scoring | Respondent-level ASBQ item scoring or composite | 22 baseline records, 21 identified and one unassigned. Require the instrument version, item key, score direction and missing-item rules. Baseline stays separate. |
| D — outside supplementary release | Synthetic dates or longitudinal targets, weekday-only matching, cross-dataset joins, wearable ground truth or consensus labels, clinical recovery scores | No supported keys, outcomes or validated interpretation for these uses. |

## Phase C verification and outstanding gates

Phase C run `eda7d870-7097-477f-ac03-aea854bc953c`, script v0.1.0, is complete with documented warnings. Its report records schema, staged count/locator reconciliation and unchanged raw hashes. Bounded comparisons matched source row 2 across all original fields for each table, including the questionnaire’s semicolon-delimited record, handgrip `46,8` to `46.8` kg, and filename ID plus index for the actigraphy file beginning `1e9c2639`. Keep the unassigned questionnaire row separate. UUID overlap is insufficient to establish person-level linkage (M2-REST-006).

The report counts 1,018,059 adjacent 30-second clock steps. Clock cadence does not establish epoch duration, calendar dates, timezone or recording-to-response alignment (M2-REST-002). The source index remains a locator with unresolved semantics (003). Sleep and caffeine definitions (004), questionnaire scoring (005), licensing and formal owner sign-off remain open. The report records a resolved input path; available PowerShell history shows a REST invocation without flags. Run-specific explicit raw/output arguments and project-root working directory are unverified.

## Frozen output contract

Publish under `datasets/recovery_performance/features/REST/v1.0/`. The two data CSVs use UTF-8, a header and CSV quoting. Headers follow the order below. A blank cell encodes a missing value. Counts and row locators are base-10 integers. Flags use lowercase `true` and `false`. Preserve source text exactly, including case, precision and recorded zero. Use Phase C's empty-string rule for source missingness. Unexpected tokens require review; never coerce them to blank. IDs and locators are metadata.

**`response_descriptors.csv`** ? one row per Phase C response, ordered by the composite primary key `(source_file, source_row)`. Required columns, in order:

1. `source_file`, `source_row`, `id`: exact source filename, original logical record number (header = 1) and local response ID, copied from the same Phase C row.
2. `sleepquality`, `sleepdura_sr`, `fatigue`, `soreness`, `readiness`: nullable source text, copied from the identically named fields. Units and scale interpretation are as documented above.
3. `handgrip_kg`, `handgrip_kg_parsed`: original source text and nullable Phase C decimal text in kg. Use only the parsed field as the handgrip descriptor. Preserve its precision and retain nonblank raw text even if the parsed value is missing.
4. Append `_observed` to each descriptor name, in order: `sleepquality`, `sleepdura_sr`, `fatigue`, `soreness`, `readiness`, `handgrip_kg_parsed`. Each flag is true exactly when its descriptor is populated.
5. `duplicate_content`: true on **both** members of the exact duplicate pair. Compare the complete tuple of original response fields within source file, excluding Phase C provenance and the parsed grip companion. Equality of the six descriptors alone is insufficient. Retain one row per locator. Denominators include both rows.

**`actigraphy_coverage.csv`** ? one row per original recording, ordered by primary key `source_file`. The input is the set of Phase C observation locators for that file. Required columns, in order:

1. `source_file`, `participant_id`, `recording_rows`: source-relative recording path, exact filename-derived local ID, and count of input observation rows. Require one ID per file and unique input `(source_file, source_row)` pairs.
2. For each of `x, y, z, vm`, in order, emit `<channel>_observed_count` and `<channel>_missing_count`. Count populated and empty source cells respectively; presence says nothing about signal validity.
3. For each of `CK, Oakley, Sadeh, fourier_HMM, LSTM`, in order, emit `<method>_n_count`, `<method>_s_count`, `<method>_w_count`, `<method>_missing_count`, `<method>_observed_fraction`. Count exact literals and empty strings separately. An absent category has count zero. An unrecognized label fails validation. The fraction is the sum of the three literal counts divided by `recording_rows`, serialized to at least 12 decimal places. An empty recording fails this release's count baseline.

## Mandatory acceptance and publication

| Check | Acceptance for the audited release |
|---|---|
| Input identity | Require complete Phase C run `eda7d870-7097-477f-ac03-aea854bc953c` and matching schema and recorded SHA-256 for the two consumed tables. Retain Phase C warnings. The 22 questionnaire records, including the unassigned row, remain solely in the separate Phase C table. |
| Response reconciliation | Exactly 370 distinct output keys, identical to all input response locators, and 21 nonblank local IDs. All copied fields and flags must reconcile by locator. Exactly one excess duplicate and two flagged rows with distinct locators. |
| Response coverage | In descriptor order, observed counts are 273, 280, 278, 273, 280, 142. Missing counts are 97, 90, 92, 97, 90, 228. Each pair sums to 370. All 142 populated raw grip values have a populated Phase C parsed value. |
| Recording coverage | All 21 input files appear exactly once; each has 48,480 observations. Total 1,018,080. For each file and signal the two counts sum to recording rows. All four channels individually have 1,018,080 observed and zero missing across recordings. |
| Classifier reconciliation | Compare every count with its own file and classifier. The four mutually exclusive counts sum to recording rows. Fraction must agree with the specified ratio within 0.000000000001. Also reconcile the pooled totals below; never substitute pooled fractions for per-file fractions. |
| Scope and integrity | Require exact output schemas, keys, types and null rules on staged CSV read-back. Only the two Group A tables may carry analytical data. Reject additional descriptors, scores, dates, targets, or joins. |

| Classifier | Literal n | Literal s | Literal w | Missing |
|---|---:|---:|---:|---:|
| CK | 212,613 | 531,698 | 273,769 | 0 |
| Oakley | 212,613 | 333,894 | 471,573 | 0 |
| Sadeh | 212,613 | 334,981 | 470,486 | 0 |
| fourier_HMM | 212,613 | 334,259 | 471,208 | 0 |
| LSTM | 212,613 | 291,145 | 514,142 | 180 |

Record the D4 run ID, script and specification versions, invocation, working directory, resolved paths, source run and input hashes, per-field mappings and grouping rules, validation outcomes, warnings, row counts and artifact hashes in release evidence. Lineage must permit tracing a response to its original row and each recording count to its field and the full set of rows for that source file. Recheck consumed input hashes after processing. Stage the whole release separately, verify staged hashes and evidence, then publish as one directory only after every mandatory check passes. Protect raw, processed and existing releases from accidental overwrite. Failure leaves the prior release intact. Do not mark owner sign-off or historical Phase C explicit-path verification complete during publication.

## Permitted downstream uses

Subject to licensing and owner approval, use the response table for within-REST field availability, source-label frequency distributions, and descriptive distributions of recorded grip in kg. Report observed denominators, duplicate retention and repeated responses per local ID; 370 rows do not represent 370 independent people. Use recording counts for within-REST recording completeness and classifier output-frequency or missingness audits, reporting the relevant file and denominator. Coverage describes recorded rows rather than elapsed time. Source tracing and release QA are permitted. The two tables remain independent; individual recovery assessment, model training or evaluation, app inference, temporal or cross-table linkage, and clinical or algorithm-accuracy claims are outside this release. Groups B?D retain the restrictions above. D4 requires separate authorization.

Evidence: REST Phase B specification v1.0, consolidated handoff v1.3, REST Phase C preprocessing report, schema manifest and validation ledger, and Model 2 unified issue register.
