# Model 1 (Progress Tracking) — Phase D Consolidated Handoff & Phase E Readiness (D5 v1.0)

**Model:** Model 1 — Progress Tracking · **Stage:** D5 Handoff · **Date:** 2026-12-15  
**Status:** Feature engineering implementation, execution and validation completed for approved external dataset scope — app analytics real-data verification and documented downstream restrictions retained. **No trained Model 1 ML model exists yet.**

---

> **Real App Validation Addendum & Formal Closure (2026-12-22):** **FORMALLY CLOSED — Owner Approved (2026-12-22) within verified supported scope.** Executed `engineer_model1_app.py` against de-identified `reconciled.db` (`SHA-256` unchanged; `14` total live sessions, `12` with sets, `12` dates, `69` exercise-session rows, `225` sets → `6` warm-ups, `199` working sets, `20` zero-weight bodyweight sets excluded, `69/69` `f04_rel_strength`, `121` `low_conf >10` reps; sequential `set_order` fix eliminated `12` false duplicate conflicts; missing legacy `exercise_type` NOT treated as verified weighted). Assisted exercises & multi-session same-date unavailable; preserved as Phase F prerequisites. Details: [ShaktiKram_ML_Consolidated_Phase_D_App_Validation_v1.0.md](file:///F:/Projects/ShaktiKram_ML/docs/feature_engineering_specifications/ShaktiKram_ML_Consolidated_Phase_D_App_Validation_v1.0.md).

## 1. Final Artifact Inventory & Verification Summary

| Component | Script & Version | Run ID | Output Root | Automated Checks | Verified Counts & Disposition |
|---|---|---|---|---|---|
| **Shared Utilities** | [model1_common.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/model1_common.py) | — | — | Utility unit checks PASS | Explicit `F01` formulas (no default), BOM-safe `load_issue_register_rows`, ledger, atomic staging |
| **3-7RM_Strength_Test** | [engineer_3_7rm.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/engineer_3_7rm.py) (`v0.1.1`) | `5e16ae59-fe99-49b6-ad62-82f2ecd42aa4` | `datasets/progress_tracking/features/3-7RM_Strength_Test/v1.0/` (`10` CSVs + manifest `78f5ac9b8664...`) | `14/14` PASS | `420` rows, `28` IDs; `411` primary `T7`, `9` `reps=8` separate, `383` Group C `F21` rows. (`v0.1.0` UTF-8 BOM failure history preserved.) |
| **Jukic_2023** | [engineer_jukic.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/engineer_jukic.py) (`v0.1.0`) | `8d84bf06-0ac3-438a-9dd9-2d031840755a` | `datasets/progress_tracking/features/Jukic_2023/v1.0/` (`8` CSVs + manifest `f072094cc189...`) | `14/14` PASS | `276` candidate `RTF` sets (`46` IDs; `138` Day 1 / `138` Day 2; `27` corr-absent sets preserved); `formula_eval_eligible=false` (`M1-014`) |
| **OpenPowerlifting** | [engineer_openpowerlifting.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/engineer_openpowerlifting.py) (`v0.1.0`) | `084bb049-73e3-49a2-9485-2d1ddfdf0e0b` | `datasets/progress_tracking/features/OpenPowerlifting/v1.0/` (`11` files + manifest `5e38bf3cacef...`) | `16/16` PASS | `1,201,640` Raw+SBD $\to$ `718` exact dupes collapsed, `75,017` conflicted keys (`151,754` rows) withheld, `1,124,185` anchors, `T2` S/B/D `417,786`/`415,485`/`415,671` (eval `151,962`/`150,957`/`150,833`), `4,488` `F15` strata |
| **App Analytics** | [engineer_model1_app.py](file:///F:/Projects/ShaktiKram_ML/scripts/feature_engineering/engineer_model1_app.py) (`v0.1.0`) | — | Pending real export | Function assertions PASS | Implementation completed and targeted function validation passed — real app data execution and schema compatibility verification pending |
| **Greig_2023** | — (Reference-only) | Phase C `9c699e77-...` | Notes only | Phase C `8/8` PASS | No Phase D script/matrix; study-level load–velocity `SEE%` benchmark notes (`F22`) |

**Consolidated D5 Validation Total:** `44/44` automated validation checks passed across the three external dataset releases, with all manifest `.sha256` and Phase C input SHA-256 digests verified unchanged.

---

## 2. Explicit Scope & Readiness Distinction

1. **Deterministic analytics implementation:** `engineer_model1_app.py` (`F01`–`F11`, explicit `formula` required, `10`-rep provisional cap, causal `< t` baselines, `F14` disabled by default). Verified via in-memory assertions only; awaits real app export.
2. **Descriptive research features:** `3-7RM` primary `T7` (`n=28`), `F21` cross-exercise ratios (Group C), `OpenPowerlifting` pre-2024 `F15` percentiles (`4,488` strata; descriptive-only and **not** temporally safe for `train`/`val` splits without `< split_start` recomputation), and `Greig` `F22` notes.
3. **Candidate modelling datasets:** `Jukic v1.0` (`276` candidate sets; `formula_eval_eligible=false` pending `M1-014`/`M1-002`) and `OpenPowerlifting v1.0` (`T2` `417,786` Squat / `415,485` Bench / `415,671` Deadlift target-eligible pairs).
4. **Scientifically eligible training and evaluation datasets:** `OpenPowerlifting v1.0` `evaluation_eligible` disjoint `lifter_id` + non-overlapping temporal splits (`151,962` Squat / `150,957` Bench / `150,833` Deadlift pairs) for Group B competitive-lifter progression prior (`O3`). `Jukic` remains blocked from authoritative `O2` evaluation until `M1-014` is resolved; `3-7RM` is ineligible for supervised ML.
5. **Production-ready functionality:** **None.** No Model 1 ML model has been trained or validated, default `F01` formula selection remains deferred to Phase E, and real Flutter/Supabase schema verification is pending.

---

## 3. Approved, Conditional, Deferred, and Blocked Scope

- **Group A (Approved):** `F01`–`F11` app deterministic definitions; `3-7RM` primary `T7` (`411` eligible rows; `9` `reps=8` isolated); `Jukic` candidate `276` `RTF` table (eval blocked).
- **Group B (Conditional):** `F14` app plateau detection (`DISABLED_BY_DEFAULT`); `OpenPowerlifting` `Raw+SBD` `F15`, strictly prior `F16` (`< t` historical deltas + legitimate meet-$t$ state; zero future intervals), separate `T2` lift targets; `Jukic` `F18`/`T6` candidate RTF summary.
- **Group C (Research-only):** `3-7RM` `F21`, `Greig` `F22`, deferred `Jukic` `F19`/`F20`/`T9` and `OPL` `F17`/`T8`.
- **Group D (Blocked / Deferred):** `F01_rir_adjusted`, `F07_hard_sets`, `F23` (`Scal_dat` `M1-005`), `F24` (Jukic questionnaires `M1-003`/`013`), `F25` (`3-7RM` `body_fat_pct` `M1-021`), `F26`, `F27` (pooling), `T3` (supervised individual gym-strength forecasting).

---

## 4. Restrictions, Pending Approvals & Phase E Prerequisites

- **Scientific & licensing restrictions preserved:** `M1-002` (Jukic units), `M1-003`/`013` (Jukic questionnaires), `M1-005` (3-7RM anthropometric units), `M1-006`/`007`/`020` (Greig IPD/fields), `M1-012` (Greig `CC BY-NC-SA 4.0`), `M1-014` (`Day.1RM`/failure semantics blocking `O2`), `M1-015` (Jukic OSF licence), `M1-016` (3-7RM licence/DOI), `M1-019` (OPL name-hash pseudonymity), `M1-021` (3-7RM formula `body_fat_pct`), plus competition-to-gym domain mismatch.
- **Formal owner approvals still pending:** Phase C formal sign-off across all 4 Model 1 datasets; Model 1 Phase D sign-off; decision on `M1-014` (author verification vs accepting `O2` literature basis for default `F01` formula); Flutter/Supabase schema mapping for `engineer_model1_app.py`; off-machine backup.
- **Phase E prerequisites (after separate authorization):**
  1. Do **not** start Phase E until consolidated Phase D review across Models 1, 3, and 4 is completed and Phase E is separately authorized.
  2. For `O3` (`T2` quantile/baseline progression modelling), use only `evaluation_eligible` pairs, verify `Age`-complete vs all-age sensitivity, and recompute any `F15` context strictly `< split_start`.
  3. For `O1`/`O2`, lock default `F01` formula + `F14` parameters via owner sign-off and run `engineer_model1_app.py` against a verified app workout export.
