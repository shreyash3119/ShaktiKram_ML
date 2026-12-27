# ShaktiKram ML — Model 1 (Progress Tracking) Phase E Consolidated Handoff v1.0

**Date:** 2026-12-22  
**Status:** **FORMALLY CLOSED — Owner Approved (2026-12-22).** Technically Complete & Executed (`E1–E8`, exit code `0`, `227.8s`); all 6 closure checks verified (`M1–M7` pre-established, inner-val tuning & conformal calibration isolated from outer test, interval scores & `F`/`M` strata pass, V2 cutoffs verified, inter-formula spread non-authoritative).  
**Official Project Progress:** **15/24 (62.5%)** *(advanced from 14/24 [58.3%] upon formal owner approval of Model 1 Phase E closure; Model 1 Phase D real app export validation remains open).*

**Protocol & Source Artifacts (preserved untouched):**
- [model1_phase_e_protocol_v1.0.yaml](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/configs/model1_phase_e_protocol_v1.0.yaml) *(reconciled from Phase D; provisional `[ENG]` thresholds await formal sign-off under `DM1-14`)*
- [run_model1_phase_e.py](file:///F:/Projects/ShaktiKram_ML/scripts/model_development/run_model1_phase_e.py)
- Summary & checksum: `artifacts/model1_phase_e/run_v1.0/model1_phase_e_summary.json` (`.sha256`), checkpoints under `artifacts/model1_phase_e/run_v1.0/checkpoints/`
- Reused Phase D releases (`3/3` manifest `.sha256` **MATCH**): `OpenPowerlifting/v1.0` (`084bb049-...`), `3-7RM_Strength_Test/v1.0` (`5e16ae59-...`), `Jukic_2023/v1.0` (`8d84bf06-...`), and [engineer_model1_app.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/engineer_model1_app.py).

---

## 1. Supported Objectives & Final Scientific Dispositions

1. **Deterministic App Analytics (`O1` / `F01–F11`):** **`8/8` targeted checks PASS** (`explicit_formula_required`, warm-up exclusion, body-mass relative strength & missing abstention, equipment isolation, `10`-rep cap low-conf flag, Theil-Sen `4 sessions / 21 days` gating, `F14` disabled by default, future-truncation invariance). Real Flutter/Supabase exports remain pending (`APP-SCHEMA-CONTRACT`; Model 1 Phase D app validation not closed).
2. **e1RM Formula Evaluation (`O2` — Non-Authoritative):**
   - **`3-7RM` (`n=411` primary, `28` participants; `9` flagged `reps=8` isolated):** No measured 1RM ground truth. Median inter-formula spread **`2.43 kg` (`5.56%`, p90 `7.32%`)**; `reps=8` spread **`1.95 kg` (`2.84%`)**. Descriptive only.
   - **`Jukic_2023` (`n=276` sets, `46` participants; `formula_eval_eligible=0`):** **BLOCKED from authoritative `O2` validation** (`M1-014` `Day.1RM`/failure semantics; `M1-002` units). Exploratory dimensionless macro abs rel error (`≤10` vs `>10` reps): `epley` `4.76%/6.40%`, `brzycki` `4.39%/15.14%`, `lombardi` `3.94%/8.15%`, `mayhew` `5.25%/4.23%`. `Day 1` vs `Day 2` `Day.1RM` difference was `0.000` across all `46` lifters (consistent with a single carried reference).
   - **Disposition:** **No single authoritative e1RM formula selected.** App retains explicit user formula selection and displays formula spread.
3. **OpenPowerlifting `T2` Next-Competition Progression (`O3` — Population Research ONLY, NOT Gym Forecast):**
   - Target: `y_log_ratio_{lift}` (`Raw+SBD`, `90–548d` consecutive pairs); `horizon_days_observed` and `age_pair_complete` **strictly excluded**.
   - `V1`: published `evaluation_eligible == True` (zero lifter overlap; `train 1972–2021`, `val 2022–2023`, `test 2024–2026`).
   - `V2`: `target_eligible == True` (`train target ≤ 2021-12-31`, `test anchor ≥ 2024-01-01`; recurring lifters explicitly permitted: `7,250–7,298` shared lifters).
   - **Tier 2 (`hgbt`) escalated & accepted on ALL 3 lifts** (`M1–M7` PASS on both `V1` and `V2`; serialized `.joblib` round-trip parity `≤1e-10` **PASS**):

| Lift | Selected Model | `V1` (`n_te`, `n_l`) MAE / Comp (`B3`) | `V1` Skill (`95% CI`) / Cov / IS | `V2` (`n_te`, `n_l`) MAE / Comp (`B3`) | `V2` Skill (`95% CI`) / Cov / IS | `2024/2025/2026` `V1` Skill | Shuffle `V1`/`V2` | `M1-019` Jumps `>0.35` |
|---|---|---|---|---|---|---|---|---|
| **Squat** | **`hgbt`** *(saved `.joblib`)* | `18,683` / `10,204` — **`0.06099`** vs `0.06575` | **`+7.24%`** (`[+6.2,+8.3%]`) / `90.1%` / `0.452` vs `0.512` | `123,692` / `67,278` — **`0.06141`** vs `0.06609` | **`+7.08%`** (`[+6.6,+7.6%]`) / `91.3%` / `0.453` vs `0.515` | `+7.9% / +6.4% / +4.3%` | `-4.2% / -4.1%` **PASS** | `1.44% / 1.48%` |
| **Bench** | **`hgbt`** *(saved `.joblib`)* | `18,623` / `10,167` — **`0.05606`** vs `0.05961` | **`+5.96%`** (`[+4.9,+7.0%]`) / `90.2%` / `0.391` vs `0.433` | `123,223` / `67,007` — **`0.05586`** vs `0.05945` | **`+6.04%`** (`[+5.6,+6.5%]`) / `91.8%` / `0.383` vs `0.426` | `+6.8% / +5.7% / +3.5%` | `-3.0% / -2.8%` **PASS** | `1.01% / 1.00%` |
| **Deadlift** | **`hgbt`** *(saved `.joblib`)* | `18,662` / `10,207` — **`0.05445`** vs `0.05957` | **`+8.60%`** (`[+7.4,+9.9%]`) / `90.4%` / `0.408` vs `0.476` | `123,499` / `67,210` — **`0.05531`** vs `0.06039` | **`+8.42%`** (`[+7.9,+8.9%]`) / `91.8%` / `0.417` vs `0.486` | `+9.3% / +8.8% / +5.6%` | `-3.4% / -2.8%` **PASS** | `1.19% / 1.30%` |

   - **Other candidates:** `ridge` failed `M3` (negative `2026` skill on all 3 lifts); `elastic_net` (`+2.9%` to `+4.0%`) and `huber` (`+4.1%` to `+5.3%`) passed `M1–M7` but were outperformed by `hgbt`. On `V2`, `B1` causal personal history (`~51.5%` support) had higher MAE (`0.081–0.091`) than `B3` (`0.059–0.066`).
   - **Saved serialized models (`E7` PASS):** `artifacts/model1_phase_e/run_v1.0/openpowerlifting/opl_{squat,bench,deadlift}_hgbt_V1.joblib`.

---

## 2. Uncertainty, Restrictions & Remaining Blockers

- **Conformal intervals (`O3`):** Split-conformal calibration achieved `89.7–90.4%` (`V1`) and `91.3–91.8%` (`V2`) coverage with lower Winkler scores than `B3` across every lift; **never interpreted as personal gym-strength intervals**. No formal exchangeability guarantee claimed under temporal/lifter dependence.
- **Disabled / deferred / excluded:** `F14` plateau detection (`DISABLED_BY_DEFAULT`), `F01_rir_adjusted`, `F07_hard_sets`, `T3` individual gym strength forecaster, `F25` (`3-7RM` formula `body_fat_pct`), joint 3-lift model, deep learning, and cross-dataset pooling. `Greig_2023` remains reference-only. `Mx` (`18–19` pairs) reported descriptive-only.
- **Preserved open issues & gates:** `M1-002`, `M1-003`, `M1-005`, `M1-006`, `M1-007`, `M1-008`, `M1-009`, `M1-010`, `M1-012` (`Greig CC BY-NC-SA 4.0`), `M1-013`, `M1-014` (`Jukic` reference), `M1-015`/`M1-016` (licences), `M1-018`, `M1-019` (name-hash pseudonymity), `M1-020`, `M1-021`, plus `APP-SCHEMA-CONTRACT` (real Flutter/Supabase exports pending for `V3`).
- **Owner actions required:**
  1. Formally approve Model 1 Phase E closure (including provisional `M1–M7` / `DM1-14` thresholds and baseline/explicit-formula policies) → advances official progress to **15/24 (62.5%)**.
  2. Supply real Flutter/Supabase workout exports for `APP-SCHEMA-CONTRACT` (`V3`) and complete `DM1-12` licence review before any Phase F deployment.
  3. Do not treat `OpenPowerlifting` `hgbt` progression models as validated personal gym-strength forecasters.
