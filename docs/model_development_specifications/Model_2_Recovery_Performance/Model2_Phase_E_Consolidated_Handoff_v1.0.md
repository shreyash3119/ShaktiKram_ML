# ShaktiKram ML — Model 2 (Recovery & Performance) Phase E Consolidated Handoff v1.0

**Date:** 2026-12-22  
**Status:** **FORMALLY CLOSED — Owner Approved (2026-12-22).** Technically Complete & Executed (`E1–E8`, exit code `0`); Scientific Disposition: Baseline-Only Retention Across All 4 Tracks.  
**Official Project Progress:** **14/24 (58.3%)** *(advanced from 13/24 [54.2%] upon formal owner closure approval).*

**Frozen Protocol & Prior Specs (preserved untouched):**
- [model2_phase_e_protocol_v1.0_frozen.yaml](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/configs/model2_phase_e_protocol_v1.0_frozen.yaml) (`protocol_sha256: 9fc8fea1709368fc...`; `19/19` script SHA-256 hashes verified **MATCH**)
- [ShaktiKram_Model_2_Phase_E_Scientific_Decisions_v1.0.docx](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/ShaktiKram_Model_2_Phase_E_Scientific_Decisions_v1.0.docx)
- [ShaktiKram_Model_2_Phase_E_Scientific_Plan_v1.0.docx](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/ShaktiKram_Model_2_Phase_E_Scientific_Plan_v1.0.docx)
- [Model2_Phase_E_Readiness_Review_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/Model2_Phase_E_Readiness_Review_v1.0.md)
- [Model2_Phase_E2_1_Evaluation_Infrastructure_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_2_Recovery_Performance/Model2_Phase_E2_1_Evaluation_Infrastructure_v1.0.md)

---

## 1. Execution & Verification Summary

- **Artifacts root:** `artifacts/model2_phase_e/run_v1.0/`
- **Checkpoints (`6/6` complete):** `E2.done.json`, `E3_E7_SoccerMon_day_readiness.done.json`, `E3_E7_SoccerMon_day_fatigue.done.json`, `E3_E7_PMData_day_readiness.done.json`, `E3_E7_PMData_day_fatigue.done.json`, `E3_E8_complete.done.json`.
- **Pipeline status:** `COMPLETE` (`exit code 0`). All `4` tracks appear in `phase_f_handoff_contracts.json`.
- **Reused verified evidence:** Full `D−1` parity (`SoccerMon` `36,500×16` across `50` participants `PASS`; `PMData` `2,195×16` across `16` participants `PASS`), `4/4` E2 `experiment_manifest.json.sha256` sidecars **MATCH**, `10/10` E2.1 targeted checks, Codex `tests_codex_core.py`, and `19/19` frozen script SHA-256 hashes **MATCH**.
- **Conditional Tier 2 escalation (`E4`):** `tier2_escalated = False` on **all 4 tracks** (`hgbt` did not beat `ridge` in inner validation by `≥ δ = 5%`); `random_forest` and `mixed_effects_ri` were correctly skipped.
- **Note on `e7_verification_ledger.json`:** Records the 2 resumed `PMData` tracks from the resumed run; both `SoccerMon` tracks independently record identical `BASELINE_ONLY_NO_LEARNED_MODEL_SERIALIZED` in their respective `track_phase_e_summary.json` files.

---

## 2. Final Four-Track Scientific Results (`C1–C9`, Identical Support)

All `16/16` Tier 1 candidate runs (`ridge`, `elastic_net`, `ordinal_prop_odds`, `hgbt` × `4` tracks) were **REJECTED** on both `V1` and `V2` against the inner-fold personal-history comparator (`B1_median` or `B2_median`).

| Track (Role / Evidence) | Best Baseline Retained | Best ML (`V1` / `V2` MAE) | `V1` Skill vs Comp (`95% BCa CI`, `p`) | `V2` Skill vs Comp (`95% BCa CI`, `p`) | `V1`/`V2` Improved | `V1`/`V2` Cov (Macro/Micro) | Disposition |
|---|---|---|---|---|---|---|---|
| **SoccerMon O1** Readiness *(confirmatory)* | **`B2_median` (28d)** (`0.7560` / `0.7659`) | `ordinal_prop_odds` `0.9492` / `hgbt` `0.9409` | `-25.55%` (`[-0.340,-0.190]`, `1.0`) | `-22.84%` (`[-0.391,-0.153]`, `1.0`) | `4/50` / `4/42` | `96.4/97.0%` / `96.0/96.7%` | **Baseline Retained** |
| **SoccerMon O2** Fatigue *(secondary)* | **`B1_median`** (`0.3371` / `0.3384`; V1 comp `0.3414`) | `elastic_net` `0.3821` / `0.3947` | `-11.93%` (`[-0.213,-0.060]`, `0.9997`) | `-16.61%` (`[-0.400,-0.106]`, `1.0`) | `15/50` / `2/42` | `99.7/99.7%` / `99.9/99.9%` | **Baseline Retained** |
| **PMData O1** Readiness *(exploratory-only)* | **`B1_median`** (`0.9951` / `0.9883`; comp `1.0179`/`0.9348`) | `elastic_net` `1.1420` / `ordinal` `1.0906` | `-12.20%` (`[-0.242,-0.021]`, `0.980`) | `-16.66%` (`[-0.314,+0.017]`, `0.933`) | `6/16` / `3/11` | `97.0/97.4%` / `95.5/97.0%` | **Baseline Retained** *(exploratory)* |
| **PMData O2** Fatigue *(exploratory-only)* | **`B1_median`** (`0.4387` / `0.4036`; comp `0.4387`/`0.4249`*) | `hgbt` `0.5335` / `elastic_net` `0.4856` | `-21.61%` (`[-0.372,-0.115]`, `1.0`) | `-14.29%` (`[-0.692,+0.034]`, `0.954`) | `1/16` / `3/11` | `99.6/99.7%` / `100/100%` | **Baseline Retained** *(exploratory)* |

*\*Note: On `PMData O2 V2_primary_D_minus_1`, `B3_median` (`0.3888`) is numerically lower than personal baseline `B1_median` (`0.4036`) and `B2_median` (`0.4249`).*

- **Descriptive `n_min` sensitivities (`PMData: 5`, `SoccerMon: 10`):** Agreed 100% with primary rejections (`outcome = reject` across all tracks).
- **Winkler interval scores (`α = 0.10`, outward-rounded integer sets):** Candidate intervals comfortably exceeded the `85%` macro/micro coverage floor (`94.9–100.0%`) but showed conservative over-coverage and generally worse mean interval scores than personal baselines on `V1` (e.g., `SoccerMon O1`: `5.678` vs `5.327`; `PMData O1`: `6.742` vs `6.266`).
- **Leakage & target-shuffle audit (`C6`):** Zero programmatic leakage assertion violations across all tracks. On `SoccerMon V1/V2` and `PMData V2`, every `target_shuffle` audit **passed (`True`)**. On `PMData V1` (LOPO), `last_split` holds `n = 1` participant so `target_shuffle` statistical verification is recorded as **`inconclusive` (`degenerate: insufficient_participants`, NOT a passed statistical test)** — shuffled point skills were strongly negative (`-1.053` `O1`, `-0.283` `O2`).
- **Consolidated `E7` ledger:** `e7_verification_ledger.json` explicitly references all `4` completed tracks (including both previously verified `SoccerMon` checkpoints).
- **Mandatory deployment & Phase F prerequisites retained:** `D-E14` (legal/licence review for `PMData CC BY-NC 4.0` and `SoccerMon` licence confirmation) remains a mandatory deployment prerequisite; application questionnaire alignment and output-contract compatibility remain mandatory Phase F prerequisites.
- **`D−2` sensitivity & `V2` minimal-gap / `LTO` (from E2):** Personal baselines retained their relative ordering under `D−2` (`SoccerMon O1`: `B2=0.7629` `V1`, `0.7711` `V2`; `PMData O1`: `B2=0.9896` `V1`, `0.8989` `V2`) and across `Leave-TeamA/B-Out`. No learned candidate passed `D−1`, so `D−2` cannot rescue any ML candidate.

---

## 3. Personalization & Application-Facing Output Contracts (Phase F Prerequisites)

- **`S0` (Cold start):** Abstain (`insufficient_history`) below evaluated history support; `B3_median` may be displayed solely as a descriptive population-typical reference (never as a personal prediction).
- **`S1` / `S2` (Personalization):** **Not activated** (`s1_activated: false`, `s2_activated: false` in `phase_f_handoff_contracts.json`). Personal baselines (`B2_median` 28-day for `SoccerMon O1`; `B1_median` expanding for `SoccerMon O2` and `PMData O1/O2`) directly serve as the deterministic product predictors using causally available history (`≤ D−1`; `7`-day provisional staleness check).
- **`S3` (Online adaptation):** Disabled until prospective app data exist.
- **Required Phase F contract fields (from `phase_f_handoff_contracts.json`):** `track`, `target_id`, `selected_method` (`B2_median` / `B1_median`), `required_predictors` (16-feature Group A schema where logged), `native_scale` (no cross-dataset harmonisation), `availability_assumption` (`D−1` retrospective; unknown historical report times), `s0_abstention_rule`, outward-rounded interval representation (no formal exchangeability guarantee), `licence_note`, and `clinical_or_injury_claims_allowed: false`.
- **No model artifact serialization required:** Baseline-only retention avoids shipping unvalidated ML `.joblib` binaries (`BASELINE_ONLY_NO_LEARNED_MODEL_SERIALIZED`).

---

## 4. Remaining Restrictions & Owner Actions for Formal Closure

- **Preserved scientific & legal restrictions:**
  - `M2-PMD-003`: `PMData` zero-value semantics remain unresolved; empirical training-fold bounds remain provisional.
  - `PMData` limited-evidence & exploratory-only status (baseline-vs-baseline CI half-widths `≥ δ = 0.05` across both targets/regimes).
  - Historical reporting timestamps unknown (`D−1` is an assumption; real-time app freshness checks required).
  - `SoccerMon` covers `50` players across `2` teams (`TeamA: 27`, `TeamB: 23`); general active-adult generalization is unestablished.
  - `D-E14`: `PMData` is `CC BY-NC 4.0` (legal review required before commercial deployment); `SoccerMon` licence confirmation pending; `REST`/`WEEE` remain descriptive context only; `O3` remains research-only.
  - No clinical, diagnostic, injury-risk, or causal training claims permitted.
- **Owner actions required:**
  1. Formally approve Model 2 Phase E closure (accepting the baseline-only scientific outcome: `B2_median` 28d for `SoccerMon O1`, `B1_median` for `SoccerMon O2` and `PMData O1/O2`) → advances official progress to **14/24 (58.3%)**.
  2. Complete `D-E14` legal/licence review and confirm Phase F integration scope before any Flutter/Supabase implementation.
- **Minor CLI note:** `run_phase_e.py` resumes by default (accepts `--no-resume`, not `--resume`); left unchanged to preserve frozen SHA-256 hash.
