# ShaktiKram ML — Model 2 (Recovery & Performance) Phase E1 Readiness Review v1.0

**Date:** 2026-12-16  
**Scope:** Phase E1 Scientific Plan Reconciliation, Schema & Availability Audit, Decision Disposition, and E2–E8 Roadmap (no E2 baselines, training, or release modifications).  
**Primary Authority:** [ShaktiKram_Model_2_Phase_E_Scientific_Plan_v1.0.docx](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/ShaktiKram_Model_2_Phase_E_Scientific_Plan_v1.0.docx) (Claude, 14 Nov 2026)  
**Authoritative Phase D Releases Reused:** `PMData/v1.0` (`8bcc956f-...`), `SoccerMon/v1.0` (`b639e958-...`), `REST/v1.0` (`9227c59a-...`), `WEEE/v1.0` (`78e2b21b-...`), and [model2_open_issues_unified_v1.0.csv](file:///F:/Projects/ShaktiKram_ML/docs/preprocessing_specifications/Model_2_Recovery_Performance/model2_open_issues_unified_v1.0.csv) (`26` total: `19` open, `7` closed).

> **Inspection Clarification:** An initial E1 script exited with code `1` (`FileNotFoundError`) by assuming `PMData` shared `SoccerMon`'s `participant_day_features.csv` filename instead of `manual_features.csv`. Subsequent inspections succeeded (`exit code 0`), leaving zero unresolved schema issues.

---

## 1. Scientific Plan vs Verified Phase D Release Reconciliation

| Element | Claude Phase E Plan Specification | Verified Phase D Artifact Reality | Reconciliation Status |
|---|---|---|---|
| **Independent Tracks** | `PMData` (`16` IDs, `2,195` anchors, `2,168` baseline) & `SoccerMon` (`50` IDs, `36,500` anchors, `21,454` eligible); zero pooling | Verified identical in `execution_report.json` (`0.1.0`, `PASS with documented restrictions/limitations`) | **Exact Match** |
| **O1 Next-Day Readiness** | Primary target (`PMData` native `0–10`, `1,623`; `SoccerMon` `1–10`, `16,675`) | `PMData`: native/structural `0.0–10.0` (`1,708` valid, `71` `zero_present`), semantic `1.0–10.0` (`1,638` non-zero -> `1,623` `modeling_eligible`); prediction display bounded to `1–10` (or `0–10` structural sensitivity). `SoccerMon`: `16,997` `label_eligible` -> `16,675` w/ `baseline` (`1.0–10.0`). | **Reconciled** *(SoccerMon intersects `label_eligible` & `baseline`)* |
| **O2 Next-Day Fatigue** | Secondary target (`PMData` native `0–5`, `1,691`; `SoccerMon` `1–5`, `16,670`) | `PMData`: native scale `0–5` (`2` `zero_present`), observed valid `structural_value`/`semantic_value` in `1.0–5.0` (`1,708` valid -> `1,691` `modeling_eligible`); `SoccerMon`: `16,992` -> `16,670` w/ `baseline` (`1.0–5.0`). Predictions bounded to valid scale without altering target definitions. | **Reconciled** |
| **O3 Observed-7 Readiness** | Research-only (`O3`, never mixed/shipped) | `PMData`: `2,075` `modeling_eligible` (`1.0–10.0`). `SoccerMon` (`36,500` total): `21,454` structurally `baseline`-eligible, `21,560` `label_eligible` (`16,997` distinct), **`20,236` `baseline+label` eligible** mapping to **`16,732` distinct `(player_id, response_date)`** observations. | **Exact Match** |
| **16 Group A Predictors** | Identical 16 wellness/age/session predictors (`D-1` cutoff) | **Verified schema naming differences:** `PMData` (`manual_features.csv`: `participant_id`, `anchor_date_utc`, `last_sleep_duration_h`, `age_sleep_duration_h`) vs `SoccerMon` (`participant_day_features.csv`: `player_id`, `anchor_date`, `last_sleep_duration`, `age_sleep_duration`). Sleep values `1.0–12.0`, ages `0–6` days. | **Reconciled via thin E2 loader mapping** |
| **Team Keys (`D-E08`)** | Check whether team identifiers exist in `SoccerMon` | **Confirmed:** `player_id` encodes team prefix (`TeamA`: `27` players / `19,710` rows; `TeamB`: `23` players / `16,790` rows). | **Resolved (`D-E08` ready)** |
| **REST & WEEE (`D-E11`)** | Descriptive context only; zero training/eval | Verified: `REST` (`370` descriptors, `21` actigraphy summaries), `WEEE` (`54` field coverage rows across `21` partitions) — no longitudinal `D+1` targets | **Exact Match** |

---

## 2. Predictor Availability & Missingness Audit (`D-E02`, `D-E07`)

1. **Missingness on Eligible `O1` Anchors:**
   - **PMData (`n=1,623`):** `100.0%` non-null on `last/age` for `fatigue`, `soreness`, `mood`, `stress`, `sleep_quality`, `sleep_duration_h`; **`99.9%`** on `last_readiness`/`age_readiness`; **`94.6%`** on `logged_days7`; **`91.2%`** on `recency28`.
   - **SoccerMon (`n=16,675`):** `100.0%` non-null across all 14 wellness & `logged_days7` predictors; **`99.6%`** on `recency28`.
   - **Action (`D-E07`):** Tree models handle native NaNs; linear/ordinal models fit median imputation + missingness indicators strictly inside training folds.
2. **Retrospective `D-1` Timing & `B0–B3` / `D-2` Reconstruction Sufficiency (`D-E02`):**
   - Both `feature_definitions.csv` tables mark all 16 predictors as `"D-1 UTC research boundary; actual reporting time unknown"` (`PMData`) and `"historical report time unknown"` (`SoccerMon`).
   - **Causal `B0–B3` Sufficiency:** Fully supported by Phase D target tables alone (`target_day_readiness.csv` / `target_day_fatigue.csv` record every anchor's `response_date` and value, allowing strict `response_date <= H` fold-only filtering).
   - **Conservative `D-2` (`<= D-2`) Sensitivity Limitation:** Phase D feature tables store only the latest qualifying metric-day (`last_*` + `age_*`, where `age_readiness == 0` on `1,627/2,195` `PMData` and `16,974/36,500` `SoccerMon` rows) and therefore **cannot** directly recover an earlier `D-2..D-7` fallback when `age_* == 0`. Without leakage, `D-2` sensitivity must either (a) use `anchor = D-2` Phase D rows (`history_end = D-2`, evaluating `D-2 -> D+1`) or mask `age_* == 0` values to `NaN`, or (b) rebuild `[D-7..D-2]` strictly from Phase C daily tables if full `6`-day fallback is required.

---

## 3. Scientific Decision Register Reconciliation (`D-E01`–`D-E14`)

- **Ready to Lock Now / E1:**
  - `D-E01` (separate single-output `O1`/`O2` first), `D-E04` (regression + ordinal candidate), `D-E05` (participant-level macro MAE primary), `D-E10` (exclude deep sequence models), `D-E11` (REST/WEEE context only), `D-E12` (`O3` research-only), **`D-E08`** (use `TeamA`/`TeamB` prefixes for 2-team leave-team-out sensitivity in `SoccerMon`), **`D-E07`** (native tree NaNs + fold-only imputation/indicators for linear/ordinal), **`D-E02`** (freeze `H = D-1` primary + `<= D-2` availability sensitivity).
- **Mandatory Pre-Experiment Gate (Required BEFORE `E2/E3`, NOT Deferred to `E5/E6`):**
  - **`D-E06` (Critical Pre-Experiment Gate):** Per Claude's scientific plan (§6 & §10, timing `"Now"`), the owner must pre-register the uncertainty method (conformal vs ordinal probabilities) and **minimum skill improvement / empirical coverage tolerances before experiments begin**.
- **Later-Stage Gates (`E5` / `E7`):** `D-E03` (default track & domain statement at `E5`), `D-E09` (personalisation triggers `S1`/`S2` from V3 learning curves at `E5`), `D-E13` (explanation templates at `E7`), `D-E14` (legal review for `PMData` `CC BY-NC 4.0` & `SoccerMon`/`REST`/`WEEE` licence confirmation before `E7`/deployment).

---

## 4. Technical Implementation Roadmap (`E2–E8`) & Backup Estimate

All Phase E development will live under `scripts/model_development/` cleanly separated from frozen `datasets/*/features/v1.0/`:
- **E2 (`Baselines`):** Deterministic `B0–B3` under **`V1`** (`16`-fold LOPO `PMData`; grouped K-fold + `TeamA/TeamB` `SoccerMon`), **`V2`** (within-participant chronological forward-chaining with provisional **`29`-day purge proposal**), and **`V3`** (prospective rolling-origin learning curves).
  - *Provisional `V2` Purge Clarification:* Claude's §5 requires `purge gap >= longest feature window + horizon`. Because `recency28` spans `28` days (`[H-27..H]` where `H = t-1`) and `O1`/`O2` predicts `D+1` (`1` day), the **`29`-day** (`28 + 1`) figure is an **engineering proposal** (not pre-specified by Claude) kept **provisional pending scientific review**. Exact boundary: for training anchor $t_{\text{train}}$ (target observed $t_{\text{train}} + 1$) and first test anchor $t_{\text{test}}$ (window start $t_{\text{test}} - 28$), enforcing $t_{\text{train}} + 1 < t_{\text{test}} - 28$ requires **`t_test - t_train >= 30` calendar days** (`29` skipped intermediate days `[t_train+1 .. t_test-1]`). For `O3` (`7`-day horizon), `28 + 7 = 35` skipped days (`t_test - t_train >= 36`).
- **E3–E8:** Tier 1 (`E3`), Tier 2 & leakage/availability audits (`E4`), pre-registered selection/rejection (`E5`), conformal/ordinal calibration & `S0–S2` (`E6`), independent reproducibility & licence review (`E7`), Model Card & Phase F contract (`E8`).

### Off-Machine Backup Storage Estimate & Procedure (Not Executed)
- **Measured Footprint (`10.34 GiB` total):** `docs` (`1.2 MiB`) + `scripts` (`1.3 MiB`) + `archive` (`0.2 MiB`) = `~2.7 MiB`; published `features/` across Models 1–4 = `0.64 GiB` (`M2` `0.487 GiB`); `processed/` = `2.72 GiB` (`M2` `1.408 GiB`); `raw/` = `6.93 GiB` (`M2` `6.105 GiB`). Allocate **`~11–12 GB`** off-machine storage (plus external Downloads plans).
- **Recommended Procedure:** (1) Archive modified/untracked worktree files (`docs/`, `scripts/`, `ShaktiKram_ML_Master_Tracker.xlsx`, root utilities, `requirements.txt`, external plans) to checksummed off-machine storage; (2) Mirror `datasets/` (or at minimum `processed/` + `features/` `~3.4 GiB` alongside verified raw archive) via read-only `robocopy` / encrypted backup and verify SHA-256 manifests at destination.
