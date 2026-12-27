# WEEE Phase D supplementary specification v1.0

14 December 2026. D3 finalized; approved 54-row scope. WEEE can describe which exercise-study measurements, protocol entries and responses are available. These sources do not establish a common participant timeline or a prospective recovery outcome.

## Approved Group A

One field-coverage table would answer, for example, how often each oxygen-uptake channel is populated across individual source files, or which stress questions have high nonresponse. Each row describes one field independently. Joint availability cannot be inferred from marginal counts. Key by Phase C partition, original relative source file and exact field name. Include source family, source record denominator, observed and missing counts, and observed fraction. Preserve a VO2 participant folder label solely as provenance; leave shared Fitbit identity blank. All coverage measures use counts of records or a dimensionless fraction.

| Source and observation grain | Fields and purpose | Proposed coverage baseline |
|---|---|---|
| Shared Fitbit Active Zone Minutes, one export record | Availability of literal device category `heart_zone_id` and source-labelled `total_minutes`. Retain the two export partitions separately. A row count measures recording coverage, not minutes spent exercising. | 2 files, 428 records in total, 4 coverage rows |
| VO2, one top-level `Pxx/VO2/DataAverage.csv` record | Availability of `VO2[mL/kg/min]` and `VO2[mL/min]` separately, using the units printed in each header. A recorded zero is present; it does not establish physiological validity. | 17 top-level files, 29,944 records, 34 coverage rows |
| PSS questionnaire, one form response | Availability of each of the ten original “In the last week” item fields. Use exact headers and original labels. Exclude timestamp and respondent ID from the item denominator. | 1 file, 17 responses, 10 coverage rows |
| Study_Information, one source protocol record | Presence of each of the six source start fields: Start_Sit, Start_Stand, Start_Cycle1, Start_Cycle2, Start_Run1 and Start_Run2. Presence describes protocol documentation only. | 1 file, 17 records, 6 coverage rows |

**Expected acceptance:** 54 unique coverage rows from 21 named partitions. Each partition retains its own Phase C manifest row count as denominator. For each field, observed plus missing must equal that count; observed fraction is observed / denominator (null if zero). Count only exact empty cells as missing. Retain literal zero and sentinel-looking tokens as populated source text; missingness does not measure usable signal. Preserve duplicate records in denominators. Any absent field, ambiguous layout, unexpected partition or count discrepancy requires review before publication. Do not sum denominators across fields or interpret source records as unique participants. The frozen registry below pins each input and field.

Require traceability to the contributing Phase C source records, report run and partition schema. Keep differently labelled units, questionnaire instruments and device families separate. Permitted use is within-WEEE measurement coverage and protocol documentation, subject to licensing. No references to source comments, questionnaire text responses or precise event times are needed in the minimum data table.

## Other candidates and restrictions

| Group | Candidate and condition |
|---|---|
| B — optional source descriptions | Within-file frequencies of literal Fitbit zone labels or PSS item responses (retain blanks separately); native-scale descriptive VO2 distributions after confirming validity, repeated observations and source averaging; IFIS, diet and PSQI/SSS item coverage after instrument-specific header review. All four form families have 17 responses apiece. Demographics has 18 source records: review record roles and units before proposing a participant summary. Extend the allowlist only by explicit approval. |
| C — dependent on missing evidence | Questionnaire composites need verified instrument versions, scoring keys and missing-item rules. Protocol-stage or time-weighted summaries need verified boundaries, clock semantics, protocol interpretation and validated linkage. Neither class is available for this release. |
| D — outside scope | E4, earbuds, Muse, Zephyr and Apple Watch remain reference-only. Exclude signal or binary decoding, HRV (including from RR or HR), synchronization, inferred identity, VO2max or recovery inference, longitudinal targets and cross-dataset joins. |

The top-level VO2 selection is a file convention, not a claim of clinical primacy. The full DataAverage inventory has 25 files and 37,589 records, including eight part files. Leave the parts out to avoid counting potentially overlapping exports. Never pool shared Fitbit exports by person or use clock coincidence for assignment. Demographics, additional Fitbit families, VO2 diagnostics and other forms remain in Phase C.

## Evidence and decisions for D3

Phase B WEEE specification v1.2, Model 2 handoff v1.3, D1 scope, unified issue register and Phase C run `0d0c43d0-9f09-44bc-82b2-b3762681a768` (v0.1.0, complete with warnings). Phase C reports reconciled inventory, staged schemas/locators/counts and unchanged raw hashes. One record per proposed family plus a demographics record matched the raw header, field values and locator: source record 2 of partitions 0427 (Active Zone Minutes), 0524 (P01 DataAverage), 2473 (PSS), 2475 (Study_Information) and 0007 (Demographics). The first Fitbit source category was FAT_BURN with total_minutes 1; P01’s first relative and absolute VO2 fields both contained 0.0. The available command history contains a bare script invocation; explicit Phase C paths and working directory for that run remain unverified. Formal owner sign-off remains pending.

Inventory and canonical path issues M2-WEEE-001 and 008 are closed. Keep 002–007 open for licensing/attribution, device semantics, clocks, Zephyr binary formats, shared identity and scoring. Preserve Phase C warnings.

## D3 release contract v1.0

Publish UTF-8 field_coverage.csv ordered by registry partition and field order. Columns in order: partition, source_file, source_family, participant_id, field_name, source_records, observed_count, missing_count, observed_fraction. The key is (partition, source_file, field_name). Copy only VO2 folder IDs as provenance; all shared IDs are empty. Serialize integer counts in base ten and fractions to 12 decimal places. No field values, individual questionnaire answers or times are released.

Before and after streaming, verify the selected input checksums and metadata hashes. Reconcile exact headers, source paths, file-level identities, logical record locators and per-partition row counts. Stop for unmapped cells or schema drift. Each original record contributes once per selected field, including duplicate payloads. Reconcile all keys, marginal counts, denominators, fractions and 4/34/10/6 family output rows on staged read-back. Record run identity, versions, paths, hashes, lineage, restrictions and validation in release_manifest.json with a separate SHA-256. Publish only a fully verified staged directory; protect existing releases and roll back failed replacement.

The registry pins compressed bytes measured during design finalization. Entries contain original source path, Phase C row count and SHA-256 in that order. The metadata hashes bind the published schema and Phase C reconciliation evidence. Approved use is descriptive field availability within a source. Groups B-D remain outside the release.

```json
{
  "metadata": {
    "preprocessing_report.json": "e1151853cd523138a2dc1a527fa409be4653009592c5a11dbd6cf059983ec870",
    "schema_manifest.json": "82e88f344b139de617e02af7ca50c4ec9432a4fdd970c1df174c3152fe733889"
  },
  "fields": {
    "fitbit": [
      "heart_zone_id",
      "total_minutes"
    ],
    "vo2": [
      "VO2[mL/kg/min]",
      "VO2[mL/min]"
    ],
    "questionnaires": [
      "In the last week ... [how often have you been upset because of something that happened unexpectedly?]",
      "In the last week ... [how often have you felt that you were unable to control the important things in your life?]",
      "In the last week ... [how often have you felt nervous and “stressed”?]",
      "In the last week ... [how often have you felt confident about your ability to handle your personal problems?]",
      "In the last week ... [how often have you felt that things were going your way?]",
      "In the last week ... [how often have you found that you could not cope with all the things that you had to do?]",
      "In the last week ... [how often have you been able to control irritations in your life?]",
      "In the last week ... [how often have you felt that you were on top of things?]",
      "In the last week ... [how often have you been angered because of things that were outside of your control?]",
      "In the last week ... [how often have you felt difficulties were piling up so high that you could not overcome them?]"
    ],
    "study": [
      "Start_Sit",
      "Start_Stand",
      "Start_Cycle1",
      "Start_Cycle2",
      "Start_Run1",
      "Start_Run2"
    ]
  },
  "partitions": {
    "fitbit/shared/active_zone_minutes/0427_records.csv.gz": [
      "Fitbit/Physical Activity/Active Zone Minutes - 2021-11-01.csv",
      243,
      "176ea549f6b2f077b5d5f2923e5539303393412bca69f0408df969cc5bbe0da7"
    ],
    "fitbit/shared/active_zone_minutes/0428_records.csv.gz": [
      "Fitbit/Physical Activity/Active Zone Minutes - 2021-12-01.csv",
      185,
      "9a98b4b274cb63c33d44ca0d80828d50d37c4fe52cc8eae583ed50ee7b180cb5"
    ],
    "vo2/P01/dataaverage/0524_records.csv.gz": [
      "P01/VO2/DataAverage.csv",
      1803,
      "b4a9a72df600ec297fd9290a174b72b703bae018232fc87bd1ee1ad9b8b50104"
    ],
    "vo2/P02/dataaverage/0607_records.csv.gz": [
      "P02/VO2/DataAverage.csv",
      2148,
      "5ddbee5623e7f5a6b8dd9263501cd480e495972e8dfea844e7ee370e891fd591"
    ],
    "vo2/P03/dataaverage/0744_records.csv.gz": [
      "P03/VO2/DataAverage.csv",
      1992,
      "d2b802a8694539124ae57f12fefd980dc114fb8c9d174276f4dbd9afd9d50a05"
    ],
    "vo2/P04/dataaverage/0879_records.csv.gz": [
      "P04/VO2/DataAverage.csv",
      1820,
      "22cb033ee837798ce00a6d4da5632c9f7e9c0bbf64fe94115425194406ea6cfe"
    ],
    "vo2/P05/dataaverage/0988_records.csv.gz": [
      "P05/VO2/DataAverage.csv",
      1719,
      "3a418ab4152345ecb43b8b566b3277c533b00eb0fef02735bffce22f7cf59079"
    ],
    "vo2/P06/dataaverage/1101_records.csv.gz": [
      "P06/VO2/DataAverage.csv",
      1904,
      "9d08365ecc61b24eb6080b9b130d753d556d2c0bc82ee08d7bc476a277b48ed8"
    ],
    "vo2/P07/dataaverage/1216_records.csv.gz": [
      "P07/VO2/DataAverage.csv",
      1796,
      "283b6064f6e77c61b4d652299ab6c5606dbe8b9c21391cf70f00d37fbec2205a"
    ],
    "vo2/P08/dataaverage/1331_records.csv.gz": [
      "P08/VO2/DataAverage.csv",
      1710,
      "65adc7dfcacda10fea30d4a4653affd1576ea0948b4a7691f554d5314b9392bd"
    ],
    "vo2/P09/dataaverage/1450_records.csv.gz": [
      "P09/VO2/DataAverage.csv",
      1807,
      "4e722cd9102634e94f9b4f13c34ba875258436106ab036bf4a466a2e1843c4dc"
    ],
    "vo2/P10/dataaverage/1565_records.csv.gz": [
      "P10/VO2/DataAverage.csv",
      1361,
      "8e90da2fd4722c2201c327c6eb95058cee9f0ee853cc75da24ba770cd149e7fe"
    ],
    "vo2/P11/dataaverage/1680_records.csv.gz": [
      "P11/VO2/DataAverage.csv",
      1765,
      "be3ae7684575446bf9b8d27fd51d91188e29946eb808c619b3f6d27c36c1207d"
    ],
    "vo2/P12/dataaverage/1795_records.csv.gz": [
      "P12/VO2/DataAverage.csv",
      1962,
      "8b61f24f0eb6f05baf9df59372f76fbf5fd5f3354e641a4be675ab6fbecddf73"
    ],
    "vo2/P13/dataaverage/1932_records.csv.gz": [
      "P13/VO2/DataAverage.csv",
      1802,
      "c9f4f896194b84d6ae3455cb38c10a6d3b5ba95580dcb7306143556cb17097dc"
    ],
    "vo2/P14/dataaverage/2047_records.csv.gz": [
      "P14/VO2/DataAverage.csv",
      1131,
      "b5909cd450be2633775555f307e338a1526df4bf047c2213319c81c94ef64f7c"
    ],
    "vo2/P15/dataaverage/2166_records.csv.gz": [
      "P15/VO2/DataAverage.csv",
      1882,
      "28b4089dd5d3a513a492efb39ebaf4605d64ecd31619d42fbb307ff26cbceb6e"
    ],
    "vo2/P16/dataaverage/2279_records.csv.gz": [
      "P16/VO2/DataAverage.csv",
      1541,
      "91a40193dcb6331f9c48e7176924810e4c1ba866eb2ad38a02fb4a4f5a5d3237"
    ],
    "vo2/P17/dataaverage/2418_records.csv.gz": [
      "P17/VO2/DataAverage.csv",
      1801,
      "7c101c9b152bd9dbb7b4bcdf9ca568c7dba0fba15efb82f76a0d0e46bc181ce9"
    ],
    "questionnaires/shared/perceived_stress_scale_pss_responses_form_responses_1/2473_records.csv.gz": [
      "Questionnaires/Perceived Stress Scale (PSS) (Responses) - Form Responses 1.csv",
      17,
      "923a779cdfe5db3fc57ccd9cc42b5a5f672fd9673e9f6f6c16507c6ac7f4dbbe"
    ],
    "study/shared/study_information/2475_records.csv.gz": [
      "Study_Information.csv",
      17,
      "bbf602f21f656495072ca62ede27ff4a493154b7d4042b872ef801b04965169e"
    ]
  }
}
```
