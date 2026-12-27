# ShaktiKram ML — Model 2 Phase E2.1 Evaluation Infrastructure Specification & Handoff v1.0

**Date:** 2026-12-19  
**Scope:** Phase E2.1 reusable evaluation infrastructure only (no B0–B3 baseline algorithms, no ML training, no full experimental execution).  
**Scientific Authorities:**
- [ShaktiKram_Model_2_Phase_E_Scientific_Decisions_v1.0.docx](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/ShaktiKram_Model_2_Phase_E_Scientific_Decisions_v1.0.docx) *(precedence where revising)*
- [ShaktiKram_Model_2_Phase_E_Scientific_Plan_v1.0.docx](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/ShaktiKram_Model_2_Phase_E_Scientific_Plan_v1.0.docx)
- [Model2_Phase_E_Readiness_Review_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/Model2_Phase_E_Readiness_Review_v1.0.md)

---

## 1. Implemented Files and Responsibilities

| File | Responsibility |
|---|---|
| [model2_phase_e_protocol_v1.0.yaml](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/configs/model2_phase_e_protocol_v1.0.yaml) | Versioned, machine-readable pre-registration separating approved scientific decisions, `[ENG]` thresholds, and 19 `pending_pre_e3` parameters. |
| [protocol.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/model2/protocol.py) | YAML loader, strict frozen-decision validator, exact V2 purge/minimal-gap math, E3 pending-parameter gate, and off-machine backup gate. |
| [data_loader.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/model2/data_loader.py) | Strict v1.0 release loaders (`PMData`, `SoccerMon`) with SHA-256 manifest verification, exact 16-predictor allowlists, forbidden-column checks, key uniqueness, eligibility intersection checks, and `REST`/`WEEE` modeling guards. |
| [history.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/model2/history.py) | Immutable `CausalHistoryStore` supporting expanding and calendar-window queries, strict cutoffs, deterministic ordering, conflict/zero withholding, and inclusion of valid-but-ineligible anchor responses. Supports both Phase D target tables and Phase C daily wellness (which also captures participant day 0). |
| [splits.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/model2/splits.py) | Deterministic `V1` (PMData 16-fold LOPO + nested inner; SoccerMon 5-fold grouped K-fold + nested inner + `leave_TeamA_out`/`leave_TeamB_out`), `V2` (holdout & expanding chronological with primary purge + minimal-gap sensitivity), and `V3` (prospective trajectories, history strata, S0 abstention metadata). |
| [d2_sensitivity.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/model2/d2_sensitivity.py) | Conservative D−2 reconstruction directly from Phase C daily inputs using exact Phase D rules; preserves original anchor/target dates, recalculates ages, rolling windows, recency, coverage, and eligibility; kept separate from published Phase D releases. |
| [preprocessing.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/model2/preprocessing.py) | `FoldPreprocessor` enforcing train-only median imputation, missingness indicators, train-only standardization, native NaN passthrough, and training-fold `EmpiricalOrdinalSupport` (keeping PMData native scale distinct from observed range). |
| [reproducibility.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/model2/reproducibility.py) | `EvaluationSupportLedger` (eligible anchors, issued, identical support, abstentions by reason, availability vs coverage distinction, blocking uncertainty-dependent abstention in primary comparisons), SHA-256 manifest writer (blocks writes inside `datasets/recovery_performance/{processed,features}`), and E2.2 capability contract. |
| [validate_e2_1.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/model2/validate_e2_1.py) | Lightweight targeted verification suite exercising 10 checks against published v1.0 releases and bounded in-memory assertions. |

---

## 2. Scientific Protocol Pre-Registration Summary

- **Tracks & targets:** Separate `SoccerMon` (confirmatory) and `PMData` (limited evidence) tracks; zero pooling or scale harmonisation. Separate `O1` (`day_readiness`, confirmatory), `O2` (`day_fatigue`, secondary), and `O3` (`observed7`, research-only). `REST` and `WEEE` remain descriptive context only.
- **Frozen C1–C9 decisions:** Participant-level macro MAE primary; practical margin `δ = 5%` `[ENG]` with sensitivity `[0%, 5%, 10%]`; participant-cluster BCa bootstrap `≥10,000` resamples (fixed seed `20261219`); one-sided sign-flip permutation `p ≤ 0.025` (fixed seed `20261220`); both agree + SoccerMon team consistency; majority participant improvement check (ties = not improved); nominal coverage `90%`, floor `85%` macro and micro; interval score non-inferior to comparator; zero leakage assertion violations; acceptance requires `V1 ∧ V2` (`V3` personalization eligibility only); baseline retained on reject/inconclusive; `D−1` primary, `D−2` claim-conditioning sensitivity; `S0` abstains below evaluated support (descriptive `B3` only).
- **Pending pre-E3 parameters (`19` explicitly `null`):** `n_min` per track, PMData baseline-vs-baseline resolvability result/disposition, PMData zero-value semantics resolution, `10 pp` stratum shortfall limit freeze, uncertainty method & interval-score finalization, `B2` window grid & minimum outcomes, `V3` history grid & minimum stratum size, `S1`/`S2` triggers, staleness limit, SoccerMon permutation resamples / PMData exact flag, V2 minimum per-participant training anchors, and frozen E3 script hashes.
- **Governance gates:** `off_machine_backup_verified: false` blocks full experimental execution via `protocol.assert_backup_verified_for_full_run()`.

---

## 3. Data & Split Semantics

### Verified Release Counts (`v1.0`, SHA-256 Verified)
- **SoccerMon** (`run_id: b639e958-...`): `50` players (`TeamA: 27`, `TeamB: 23`), `36,500` anchors, `21,454` feature-eligible, `O1: 16,675` supervised / `16,997` valid target observations, `O2: 16,670` supervised.
- **PMData** (`run_id: 8bcc956f-...`): `16` participants, `2,195` anchors, `2,168` feature-eligible, `O1: 1,623` supervised / `1,638` valid target observations, `O2: 1,691` supervised.
- Exact 16-predictor allowlists preserve native names (`last_sleep_duration_h`/`age_sleep_duration_h` on PMData vs `last_sleep_duration`/`age_sleep_duration` on SoccerMon).

### V2 Chronological Purge & Minimal-Gap Convention (Zero Off-by-One Ambiguity)
Let anchor date = `t`, history cutoff = `t - lag_days` (`lag_days=1` for `D−1`, `2` for `D−2`), horizon = `h`, effective lookback = `L = max(28, max_b2_window)`:
- **Primary purge (conservative embargo):** `t_train + h < t_test - L  ⇔  t_test - t_train >= L + h + 1`.
  - `O1`/`O2` (`h=1`, `L=28`): **`29` intermediate days purged, `≥30` day anchor separation**.
  - `O3` (`h=7`, `L=28`): **`35` intermediate days purged, `≥36` day anchor separation**.
- **Minimal-gap sensitivity:** `t_train + h <= t_test - lag_days  ⇔  t_test - t_train >= lag_days + h` (never exposes unavailable training labels at first test prediction time).
  - `O1`/`O2`: `D−1` → **`1` intermediate day (`≥2` day separation)**; `D−2` → **`2` intermediate days (`≥3` day separation)**.
  - `O3`: `D−1` → **`7` intermediate days (`≥8` day separation)**; `D−2` → **`8` intermediate days (`≥9` day separation)**.
- Causal lookback overlap permitted under minimal-gap is flagged as legitimate and distinct from label-availability leakage.

---

## 4. D−2 Reconstruction Methodology

Directly rebuilds all 16 Group A predictors from Phase C daily wellness and session records under cutoff `H_d2 = D - 2` (`[D−8, D−2]` 7-day wellness/session window, `[D−29, D−2]` 28-day session recency window, full-week span check `H_d2 - 6 >= first_date`), preserving exact Phase D conflict-withholding and PMData ambiguous-zero policies. Supports `age_convention="from_cutoff"` (default, mirrors Phase D formula relative to `H_d2`) and `"from_d_minus_1"` (extra staleness relative to `D−1`). Original anchor and target dates are preserved via `attach_original_targets(...)`.

---

## 5. Targeted Validation Evidence

Executed `python scripts/model_development/model2/validate_e2_1.py` (exit code `0`, `22s`, full SHA-256 verification ON):

- `protocol_and_invalid_config_rejection`: **PASS** (11 invalid mutations rejected; 19 pre-E3 params pending; E3 & backup gates block execution).
- `descriptive_only_guards`: **PASS** (REST/WEEE manifests verified & blocked from modeling).
- `loaders_allowlists_keys_eligibility`: **PASS** (PMData `O1=1623`, `O2=1691`; SoccerMon `O1=16675`, `O2=16670`; SHA-256 ON).
- `causal_history_access`: **PASS** (PMData valid=`1638` vs sup=`1623`; SoccerMon valid=`16997` vs sup=`16675`; future/conflict/zero guards verified).
- `v1_splits_and_determinism`: **PASS** (PMData 16 LOPO + 5 inner; SoccerMon 5 GKF + 4 inner + Leave-TeamA/B-Out; deterministic).
- `v2_chronological_and_purge`: **PASS** (`O1` primary `29d/30d`; minimal-gap `D−1=1d/2d`, `D−2=2d/3d`; SoccerMon expanding 3 folds; off-by-one caught).
- `v3_prospective_infrastructure`: **PASS** (16 PMData trajectories, zero eval leak, monotone prospective history).
- `d2_reconstruction_and_d1_parity`: **PASS** (PMData exact D−1 `2195×16` parity; D−2 eligible=`2152`, recovered fallback on `1604/1627` age-0 anchors; SoccerMon 2-player exact D−1 `1460×16` parity).
- `fold_preprocessing_isolation`: **PASS** (train-only fit, outlier-invariant, native NaNs, provisional PMData bounds).
- `reproducibility_and_support_ledger`: **PASS** (identical support enforced, uncertainty abstention blocked, manifest hashes verified).

---

## 6. Outstanding Limitations & E2.2 Orchestration Status

- **E2.2 Orchestration Implemented (Awaiting Codex Core Modules + Backup Verification):**
  - [e2_experiment.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/model2/e2_experiment.py) — complete E2 baseline suite orchestrator across all 4 independent supervised tracks (`SoccerMon/day_readiness`, `SoccerMon/day_fatigue`, `PMData/day_readiness`, `PMData/day_fatigue`), covering full `50`-player `SoccerMon` `D−1` parity verification, `D−1` & `D−2` reconstructions, `V1` (`LOPO` / grouped K-fold + `Leave-TeamA/B-Out`), `V2` (primary `29`-day purge + minimal-gap sensitivity), `V3` (prospective strata & `S0` abstention), inner-fold `B2` window & comparator selection, identical-support enforcement, availability reporting, `PMData` baseline-vs-baseline resolvability, participant label distributions (for pre-E3 `n_min` freeze), and SHA-256 provenance manifests stored outside `datasets/recovery_performance/`.
  - [run_e2.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/run_e2.py) — single unified CLI entrypoint enforcing the off-machine backup gate unless `--backup-confirmed` is supplied after independent backup verification. Both compile cleanly (`py_compile` exit `0`) and `run_e2.py --help` exits `0`.
- **Codex Exclusive Assignment (Pending Integration):**
  - `scripts/model_development/model2/baselines.py` (`B0–B3` lag-aware deterministic calculators, median primary/mean secondary, unrounded midpoint ties, `B2→B1` fallback).
  - `scripts/model_development/model2/metrics.py` (macro/micro MAE, RMSE, relative skill, Spearman, change-day & tail MAE, participant-cluster BCa bootstrap `≥10,000`, exact/MC one-sided sign-flip permutation, consistency + sign test, outward rounding, macro/micro coverage, Winkler interval score).
  - `scripts/model_development/model2/tests_codex_core.py` (targeted unit assertions).
- **Limitations & Gates:** Full `50`-player `SoccerMon` `D−1` parity verification runs inside `run_e2.py` upon execution. Historical reporting times and `PMData` zero-value semantics (`M2-PMD-003`) remain unresolved; `off_machine_backup_verified` remains `false`; `19` pre-E3 parameters remain pending; `O3`, `REST`, and `WEEE` are excluded from confirmatory/secondary execution. Do not begin E3 candidate ML training before E2 execution and pre-E3 parameter freeze.

### Verified E2 Execution Results (2026-12-19 — Exit Code `3`, `PAUSED_AT_PRE_E3_GATE`)
- **All 4 independent tracks completed** (`artifacts/model2_phase_e/run_v1.0/e2/`), checkpoint `E2.done.json` present, all 4 `experiment_manifest.json.sha256` sidecars **MATCH**, zero leakage assertion violations.
- **Full `D−1` parity verified:** `SoccerMon`: **`36,500` rows × `16` predictors across `50` participants (`PASS`)**; `PMData`: **`2,195` rows × `16` predictors across `16` participants (`PASS`)**.
- **PMData resolvability (relative macro MAE skill units, same unit as `δ = 0.05`):** Both `O1` and `O2` exceed `δ` (`V1` max CI half-width `0.1406` / `0.1655`; `V2` `0.2043` / `0.2786`; `V2` `B1_vs_B0` `0.1059` / `0.2121`) → **`exploratory_only_flag = true`**; baselines remain the predetermined product method. For `PMData O2 V2_primary_D_minus_1`, best overall numerical baseline is `B3_median` (`0.3888`), while best applicable personal comparator (`B0–B2`) is `B1_median` (`0.4036`).
- **PMData `D−2` separate support counts:** `O1`: `V1=1,609`, `V2_primary=266`, `V2_minimal_gap=266`; `O2`: `V1=1,675`, `V2_primary=270`, `V2_minimal_gap=270`.
- **Final frozen pre-E3 protocol:** [model2_phase_e_protocol_v1.0_frozen.yaml](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/configs/model2_phase_e_protocol_v1.0_frozen.yaml) (`protocol_sha256: 9fc8fea1709368fc...`; original `v1.0` and `v1.0_frozen_PROPOSED` preserved; `19` fresh script hashes frozen; semantic contract guards verified `4/4` negative tests). Primary `n_min` (`PMData: 10`, `SoccerMon: 20`) + descriptive sensitivity (`PMData: 5`, `SoccerMon: 10`) never override primary criteria or redefine `C1` macro MAE. `b2_min_logged_outcomes = 3` confirmed in actual E2 config; `min_train_anchors_per_participant_v2 = 10` is diagnostic-only (no participant exclusions). `S1`/`S2` activation deferred to V3 candidate curves; `S0` abstains; `S3` disabled.

### Resume Command (Execute Only After Explicit Owner Authorization for E3–E8)
```powershell
python scripts/model_development/run_phase_e.py --backup-confirmed --resume --protocol-path scripts/model_development/configs/model2_phase_e_protocol_v1.0_frozen.yaml
```
