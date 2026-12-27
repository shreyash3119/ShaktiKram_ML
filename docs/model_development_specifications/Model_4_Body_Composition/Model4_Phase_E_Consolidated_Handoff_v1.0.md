# ShaktiKram ML — Model 4 (Body Composition) Phase E Consolidated Handoff v1.0

**Date:** 2026-12-22  
**Status:** **FORMALLY CLOSED — Owner Approved (2026-12-22).** Technically Complete & Executed (`E1–E8`, exit code `0`, `46.39s`); Scientific Disposition: **`formula_baseline_retained` (`RFM_recal`)**; all 6 targeted closure verifications satisfied (`A1–A9` frozen pre-eval via `protocol_sha256: 3d43c23a...`; train-only recalibration/conformal calibration with zero outer-test leakage; `RFM_recal` won every individual LOCO fold; final coefficients & `q_hat` preserved in `rfm_recal_inference_params_v1.0.json`; `2017–2018` forward temporal distinguished from bidirectional LOCO; `RIDRETH3=6` treated as US subgroup limitation only; `Deurenberg` remains `[UNV]`).  
**Official Project Progress:** **17/24 (70.8%)** *(advanced from 16/24 [66.7%] upon formal owner approval of Model 4 Phase E closure; Model 4 Phase D real app export validation remains open).*

**Protocol, Runner & Verified Inputs (preserved untouched):**
- [model4_phase_e_protocol_v1.0.yaml](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/configs/model4_phase_e_protocol_v1.0.yaml) *(frozen `A1–A9` thresholds; `protocol_sha256: 3d43c23a0fed2b40...`)*
- [run_model4_phase_e.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/run_model4_phase_e.py) → [model4_phase_e_summary.json](file:///F:/Projects/ShaktiKram_ML/artifacts/model4_phase_e/run_v1.0/model4_phase_e_summary.json) (`.sha256` **MATCH**)
- Final `RFM_recal` inference coefficients & conformal calibration: [rfm_recal_inference_params_v1.0.json](file:///F:/Projects/ShaktiKram_ML/artifacts/model4_phase_e/run_v1.0/rfm_recal_inference_params_v1.0.json) (`.sha256` **MATCH**; full `NHANES/v1.0`: `intercept = 2.925183`, `slope = 0.873481`, `90%` split-conformal half-width `q_hat = 5.665111 pp`; per-fold LOCO params included).
- Reused `NHANES/v1.0` (`c71bcdf3-...`, SHA-256 **MATCH**, `8,717` primary `T1` rows, `8,707` FFM available, **`8,659` clean-flag rows** [`58` `bmi_comment_flag`, `5` `has_medical_appliance_flag`, `5` overlap], `14/14` Phase D checks, `nhanes_bca_adjusted=True`, no extra correction applied), [model4_common.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/model4_common.py), and [engineer_model4_app.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/engineer_model4_app.py).

---

## 1. Baseline & Candidate Results (`LOCO`, `n=8,717`, US Adults `18–59`)

Leave-one-cycle-out across `2011–2012`, `2013–2014`, and **`2017–2018` (strictly forward temporal)**; split-conformal calibration (`90%` nominal) fitted on disjoint `20%` training tail; uncertainty via **rescaled PSU-within-strata cluster bootstrap (`5,000` resamples)**.

| Method | MAE (`pp`) | RMSE (`pp`) | Bias (`pp`) | `dMAE` vs `RFM_recal` (`95% PSU CI`) | `90%` Cov / Winkler IS | FM / FFM MAE (`kg` vs DXA) | Disposition (`A1–A9`) |
|---|---:|---:|---:|---:|---:|---:|---|
| `pop_median` / `sex_median` | `7.225` / `5.029` | `8.653` / `6.294` | `-0.31` / `+0.41` | — | `89.9%` / `32.75` (`89.7%` / `25.75`) | — | Baseline |
| `stratified` (`sex×age×BMI`) | `3.263` | `4.133` | `+0.07` | — | `89.3%` / `17.40` | — | Baseline |
| `RFM_raw` / `CUN_BAE_raw` / `Deurenberg_raw [UNV]` | `3.119` / `4.232` / `4.662` | `3.934` / `5.302` / `5.955` | **`+1.38`** / `+0.25` / `-0.68` | — | `89.4%` / `16.52` | — | Formula (raw) |
| **`RFM_recal` *(Retained)*** | **`2.761`** | **`3.507`** | **`+0.003`** | **Comparator** | **`90.3%` / `14.73`** | — | **Retained (`formula_baseline_retained`)** |
| `CUN_BAE_recal` / `Deurenberg_recal [UNV]` | `3.438` / `3.800` | `4.320` / `4.728` | `-0.003` / `-0.002` | — | `90.3%` / `17.83` (`19.22`) | — | Formula (recal) |
| `spline_ridge_C3` *(best ML)* | `2.633` *(wt `2.633`, clean `2.633`)* | — | `+0.007` | **`+0.128`** (`[+0.115,+0.141]`, wt `+0.124`) | `89.6%` / `14.20` | `2.107` / `2.151` *(sn `2.098`)* | **Rejected (`A1` `<0.5 pp`; `A2–A7` PASS)** |
| `linear_interact_C3` / `ridge_C1` | `2.635` / `2.636` | — | `+0.009` / `+0.006` | `+0.126` / `+0.125` | `89.5%` / `14.24` (`14.20`) | `2.116` / `2.149` | Rejected (`A1`) |
| `hgbt_C3` *(conditional Tier 2)* | `2.653` | — | `+0.008` | `+0.108` (`[+0.094,+0.122]`) | `90.3%` / `14.32` | `2.122` / `2.163` | Rejected (`A1`; `rf` skipped) |

- **Audits (`A9`):** Target-shuffle `MAE = 7.247 pp` (`-4.49 pp` vs `RFM_recal`, **PASS**); `0` implausible outputs (`0 < BF% < 100`); exact mass consistency (`FM + FFM == weight_kg`); clean-flag sensitivity (`n=8,659`; `58` `bmi_comment_flag`, `5` `has_medical_appliance_flag`, `5` overlap) unchanged (`2.6325` vs `2.6332 pp`); cycle deltas all positive (`2011–12: +0.126`, `2013–14: +0.115`, **`2017–18: +0.147 pp`**).
- **`RIDRETH3 = 6` (Non-Hispanic Asian, `n=1,297`) subgroup finding:** `spline_ridge_C3` systematically **underestimates** DXA BF% by **`-1.117 pp`** (coverage `87.7%`, `dMAE = +0.032 pp`). Treated strictly as a **US subgroup limitation**, not direct evidence of Indian population generalization; no unsupported correction factor added.
- **Note on `A1` margin & comparator:** Under the frozen `δ = 0.50 pp` practical margin, `RFM_recal` (`2.761 pp`) is retained (no ML `.joblib` serialized). `RFM_recal` won in every individual held-out LOCO fold (`2011–12: 2.778`, `2013–14: 2.703`, `2017–18: 2.821 pp`), beating `RFM_raw` by `0.33–0.39 pp` and every other baseline by `> 0.60 pp`. `hgbt` did not beat `spline_ridge_C3`, so `random_forest` was skipped. `Deurenberg` remains `[UNV]` and is not promoted.

---

## 2. Deterministic Analytics, Adapters & Eligibility Tiers

- **Verified helpers & adapter (`PASS`):** `compute_bmi`, `compute_whtr`, `compute_fm_ffm_from_bf_pct` (exact mass consistency), `sex_code → sex_binary` (`M→0, F→1`), and `height_effective_cm → height_cm`. Provisional app defaults (`min_trend_observations = 4`, `min_trend_span_days = 21`, `height_staleness_days = 365.0`) remain configurable policies.
- **Eligibility tiers:** (1) *External research validation:* US adults `18–59` (`NHANES` DXA); (2) *Provisional personal use:* prominent US-adult bias/uncertainty disclosure, emphasizing measured weight & waist trends; (3) *Unsupported/abstained:* age `<18` or `>59`, missing/stale inputs, implausible outputs, or South Asian population-validated claims (**blocked**).
- **Non-primary datasets:** `Colombian BIA` (`R4-B`, blocked on `G1–G5`), `UCS` (`R4-C`, context-only, no waist, `M4-019–025`), `Rancho Bernardo` (`R4-D`, excluded, ages `60–97`, `M4-034`).

---

## 3. Remaining Restrictions & Owner Actions

- **Preserved restrictions:** `30` open Model 4 register issues (`M4-001`–`005`, `M4-031`, `M4-032` South Asian shift, `M4-033` FFM = lean + BMC ≠ skeletal muscle, etc.); DXA is a device-dependent reference, not true BF%; scale weight vs DXA total mass discrepancy preserved; no longitudinal body-composition forecasting; falling weight/waist does not prove fat loss; `APP-SCHEMA-CONTRACT` real Flutter/Supabase exports pending (Phase D app validation remains open).
- **Formal closure & remaining owner actions:**
  1. **Completed:** Model 4 Phase E formally closed (**2026-12-22**) accepting **`RFM_recal`** baseline-only retention under frozen `A1–A9` margins & all disclosure restrictions → official progress **17/24 (70.8%)**.
  2. **Pending before Phase F deployment:** Supply real Flutter/Supabase exports (`APP-SCHEMA-CONTRACT`; Model 4 Phase D app validation remains open) and resolve dataset/formula licence & regulatory disclosures.
