# ShaktiKram ML — Model 3 Scientific References, Pelland Evaluation & Attribution Package v1.0

**Date:** 2026-12-27 *(Outcome B restricted-scope closure approved by owner)*  
**Status:** **Outcome B — Restricted-Scope Closure Approved by Owner (2026-12-27).**  
- **`M3-012` (`Exercise_Muscle_Volume`):** Provenance traced — **`NOT APPLICABLE` for app distribution** (accepted by owner; MIT notice preserved in `ShaktiKram_ML` research repo; upstream commit remains unpinned; frozen `restriction_config_v1.3.json` left unchanged to preserve SHA-256 sidecars).  
- **`M3-013` / `M16`:** Permanently excluded per **F4** after local Pelland evaluation.  
- **`D-F06_AUDIT`:** **Unvalidated** (`CONDITIONAL` in frozen `v1.3`; zero qualified human anatomical review completed or claimed).  
- **Runtime state:** **Stage 5 (`m3ExposureAnalytics`) inactive**, **`M03` inactive descriptive candidate (F3)**, **Stage 6 (`m3Recommendations`) excluded (F4)**; all existing DB mappings and historical records preserved untouched.  
**No fabricated optimal-volume bands.** **No silent activation of `M03` fractional sets or `M16` optimal-volume recommendations.**

---

## 1. Authoritative Source: Pelland et al. (2025/2026) — `M3-013`

- **Exact Citation:** Pelland, J. C., Remmert, J. F., Robinson, Z. P., Hinson, S. R., & Zourdos, M. C. (2026; Epub ahead of print December 2025, accepted 14 Oct 2025). *The Resistance Training Dose-Response: Meta-Regressions Exploring the Effects of Weekly Volume and Frequency on Muscle Hypertrophy and Strength Gains.* **Sports Medicine**.
- **DOI:** `https://doi.org/10.1007/s40279-025-02344-w`
- **Public Open Science Framework (OSF) Repository:** `https://osf.io/6z3xu/`
- **Local Archival & Evaluation Status:** **EVALUATED FROM LOCAL FILES** (`F:\Projects\ShaktiKram_ML\datasets\muscle_development\raw\Pelland_Meta_Regression\`, `73` files; see full tables in [SKX_PHASE_F_FINAL_CLOSURE_READINESS.md](file:///F:/Projects/ShaktiKram_ML/SKX_PHASE_F_FINAL_CLOSURE_READINESS.md)). *No downloaded R script or `.RData` file was executed; no Pelland tables/PDFs/plots are bundled in the ShaktiKram app (file-level redistribution rights remain unverified).*

### 1.1 Directly Supported Findings (Verified From Local Primary Files)

1. **Sample Scope:** Bayesian multi-level meta-regressions pooling **67 studies** and **2,058 participants** (79.1% male, 20.9% female; mean age ~25 years).
2. **Direct vs Indirect Set Quantification:** Evaluated `direct-only` (`0.0`), `fractional` (`0.5`), and `total` (`1.0`). AIC/BIC indirect-weight curves peak at **`~38%` (hypertrophy volume)**, **`~39%` (strength volume)**, **`~34–35%` (strength frequency)**, and **`~71%` flat (hypertrophy frequency)**.
3. **PICOS Scope Boundary:** Dynamic resistance training (concentric + eccentric), ≥4 weeks, healthy adults ≤70 yrs. **Excludes static/isometric-only protocols.** Contains **no exercise-by-muscle assignment ledger**.
4. **Uncertainty (95% Prediction Intervals):** Every weekly-volume dose from **`1–45` fractional sets (hypertrophy)** and **`1–32` fractional sets (strength)** has a **95% prediction interval crossing zero** (e.g., hypertrophy 10 sets: `+4.18%`, 95% PI `[-6.12%, +15.62%]`; strength 10 sets: `+14.23%`, 95% PI `[-4.37%, +36.64%]`).

### 1.2 Claims NOT Supported & NOT Implemented

- **`M16` Optimal Weekly Set Bands / MEV-MAV-MRV Prescriptions:** **EXCLUDED PER F4** (`M3-013`: `EXCLUDED_PER_F4` in `restriction_config_v1.3.json`; `0/19` recommendation-eligible outputs).
- **`M03` Fractional Exposure (`M01 + 0.5 × M02`):** Retained **inactive** as a descriptive-only candidate contract ([m03_fractional_exposure_candidate_v1.0.json](file:///f:/Projects/ShaktiKram_ML/docs/model_development_specifications/Model_3_Muscle_Development/m03_fractional_exposure_candidate_v1.0.json), `.sha256`: `a105e0a1e8b7fc977ec359546f89cee18062f4dd07f644968b5137bb0020f09f`, `8/8` exact IEEE-754 parity cases) per **F3**. **Not promoted** based on arithmetic parity alone; gated by `D-F06_AUDIT` and separate owner promotion approval.
- **Full Numerical Reproduction:** Blocked by missing Sheet 2 (`Final.Volume.Data.xlsx`), `Polito et al. RT Extracted Data.csv`, `Steele.Control.Estimates.RData`, and fitted `.RData` models — unnecessary for ShaktiKram's deterministic scope; **do not** rerun or fabricate inputs.

---

## 2. Corroborating Source: Schoenfeld et al. (2019)

- **Exact Citation:** Schoenfeld, B. J., Grgic, J., Haun, C., Itagaki, T., & Helms, E. R. (2019). *Calculating Set-Volume for the Limb Muscles with the Performance of Multi-Joint Exercises: Implications for Resistance Training Prescription.* **Sports**, 7(7), 177.
- **Licence:** **CC BY 4.0** (`https://creativecommons.org/licenses/by/4.0/`).
- **Role:** Qualitative conceptual basis for `1.0` (direct prime mover) vs `0.5` (indirect synergist) separation; does **not** establish individualized optimal weekly set bands or validate ShaktiKram exercise mappings.

---

## 3. Verified Technical Attribution & `M3-012` Provenance Ruling

### 3.1 `Exercise_Muscle_Volume` Provenance Trace (`M3-012`)

- **Upstream source (ML repo research archive only):** `https://github.com/smyrdev/exercises-dataset` (original dataset by Hasan Emir Yıldırım: `https://github.com/hasaneyldrm/exercises-dataset`), `1,324` exercises, `22` coarse muscles, `37` volume profiles. `upstream_commit: null` (unpinned in `preprocessing_report.json`).
- **ML repo usage (`F:\Projects\ShaktiKram_ML`):** Used strictly as a **reference-only external catalogue** during Phase C (`preprocess_exercise_muscle_volume.py`), Phase D (`engineer_exercise_catalogue.py`, `engineer_model3_app.py`, `engineer_model3_rules.py`, `validate_phase_d_app_real.py`), and IT-02 golden parity generation (`build_it02_artifacts.py`). MIT `LICENSE` preserved locally (`SHA-256: 306eeb6a3b1c1aedb94ea628eb0c4b4d4f312cddfab134df33debbe61cd833f2`).
- **App repo audit (`F:\Projects\ShaktiKram`):**
  - **Zero** `Exercise_Muscle_Volume` data files, derived CSV/JSON tables, volume profiles, or media (`© Gym visual`) exist in `application/assets/`, `backend/supabase/`, or `backend/fastapi/`.
  - Exhaustive text search across `F:\Projects\ShaktiKram` (excluding `.git`, `.dart_tool`, `build`, `.venv`, caches) returns **only 2 references** — both explicitly documenting non-use:
    1. `application/assets/intelligence/restriction_config_v1.3.json` (`"Exercise_Muscle_Volume MIT kept unshipped (not incorporated)"`).
    2. `application/lib/features/settings/presentation/about_licenses_page.dart` (`shipped: false`).
  - **App catalogue independence confirmed:** Built-in `144` native rows (`139` `native_original` + `5` reused) are seeded by `backend/supabase/seed_exercise_catalogue.sql` using ShaktiKram's own **29-muscle** vocabulary (subheads absent from EMV's 22-muscle taxonomy; EMV's `Serratus`/`Neck`/`Tibialis` absent from app). Exact-name overlap is only **`18/139`** common English gym names (`native_original`) and **`7/74`** common calisthenics names (`skills_kb_seeded`, all `79` KB entries authored with `muscle_basis: "independent_proposal"` per `docs/skills/PROVENANCE_AND_LICENSING.md`).
- **Evidence-Based Ruling:**
  - **App distribution (`ShaktiKram`):** **`NOT APPLICABLE`** — no `Exercise_Muscle_Volume` catalogue data, mappings, derived tables, or media are incorporated into or distributed with the app. `shipped: false` in `about_licenses_page.dart` is verified accurate.
  - **ML research archive (`ShaktiKram_ML`):** **MIT notice preserved**; upstream commit SHA remains `null`. If any EMV data is ever incorporated into the app or redistributed later, pin the upstream commit SHA and flip `shipped: true` with the verbatim MIT notice.
  - **Frozen `restriction_config_v1.3.json` state:** Kept **`OPEN` / `personal_active: false`** per owner approval (`2026-12-27`) to avoid an unnecessary policy version bump; documented here as **accepted `NOT APPLICABLE` for app distribution**.

### 3.2 Bundled App Attribution Inventory

| Asset / Dataset | Licence | Local Evidence Path & SHA-256 | Status |
|---|---|---|---|
| **Exercise Muscle Volume** (`1,324` ex, research-only) | **MIT License** (`smyrdev` / Hasan Emir Yıldırım) | ML repo: `datasets/muscle_development/processed/Exercise_Muscle_Volume/LICENSE` (`1,184 B`, `306eeb6a...`) | **`NOT APPLICABLE` for app dist** (`shipped: false`); MIT retained in ML repo; media (`© Gym visual`) absent |
| **Anatomical Body-Map Vectors** (`application/assets/anatomy/muscles.json`) | **Apache License 2.0** (`vulovix/body-muscles`, modified anterior segmentations) | `application/assets/licenses/body-muscles_LICENSE` (`10,765 B`), `body-muscles_NOTICE` (`142 B`, `Copyright 2024 Ivan Vulović`), `application/assets/anatomy/NOTICE.md` | **DONE & BUNDLED** — §4(b) modification line, §4(d) `NOTICE`, and verbatim `LICENSE` rendered in `Settings → About & licenses` |
| **Skills Knowledge Base** (`application/assets/skills/exercises.json`) | ShaktiKram authored (`muscle_basis: independent_proposal`) + single `OpenProgression` MIT value (`air squat, 20 reps`) | `application/assets/licenses/OpenProgression_MIT_LICENSE` (`1,093 B`); `docs/skills/PROVENANCE_AND_LICENSING.md` | **DONE & BUNDLED** — verbatim MIT rendered in `Settings → About & licenses` |
| **Pelland et al. (2025/2026)** | Springer Nature copyright; no local redistribution licence | ML repo raw only (`73` files) | **NOT bundled in app** (rights unverified) |
| **Northampton / Mendeley** | Unknown (research-only) | ML repo raw/processed only | **NOT bundled in app** |

---

## 4. `D-F06_AUDIT` Nine-Item Semantic Review (225 Live Exercises, 986 Links)

Database state (executed post-`OD-10` on persistent PostgreSQL; verified `api_pull_changes` `next_rev=6039`): **`225` exercises**, **`986` live links** (`361` primary / `625` secondary / `0` indirect / `0` duplicates; `+133` primary links across `66` seeded Skills exercises). *Structural integrity does NOT establish anatomical semantic validity; zero qualified human reviewer sign-off exists.*

| # | Review Item | Verified Evidence (`SKX_MUSCLE_MAPPING_REVIEW.csv`) | Semantic Status |
|---:|---|---|---|
| 1 | `primary → direct (M01)` / `secondary → indirect (M02)` equivalence | All `225` exercises (`0` DB `indirect` rows). Pelland has **no** exercise-by-muscle ledger and cannot validate individual classifications. | **UNVERIFIED — requires qualified human review** (currently described as catalogue-based logged exposure, not biological stimulus). |
| 2 | Multi-primary exercises | `2` custom (`Barbell bent over rows`: 3P; `Dumbbell shrugs`: 2P) + `66` reconciled seeded Skills rows (`+133` primary links). Zero set/volume inflation verified in `m3_types.dart` / `progress_math.dart` (dedupe per `(ex, region)`, `direct > indirect`). | **Technically verified; anatomical agreement unverified.** |
| 3 | **10 flagged straight-arm / isometric triceps-lockout entries** *(+ other isometric holds)* | **10 flagged:** `Advanced tuck planche`, `Back-to-wall handstand hold`, `Chest-to-wall handstand hold`, `Elevated pike hold`, `Freestanding handstand hold`, `Full planche`, `Half-lay planche`, `Kick-up handstand` *(dynamic entry to hold)*, `Straddle planche`, `Tuck planche` (`front_delts` + 3× triceps heads primary). Note: `26` total Skills `duration` rows exist (incl. `Support hold` w/ 3× triceps primary, front levers, L-sits, hollow body hold, dragon flag, frog stand, planche lean, wall plank, active hang). | **Outside Pelland PICOS** (dynamic concentric+eccentric only). **Must NOT be represented as dynamic hypertrophy volume** or fed into `M03`. |
| 4 | `5` reused native exercises preserved under D4 | `Bodyweight squat`, `Dead hang`, `Hanging knee raise`, `Hanging leg raise`, `Lying leg raise` (`PRESERVE_NATIVE_MAPPING_PER_D4`). Primary diffs: `4` demoted to secondary + `1` omitted (`Lying leg raise`: `upper_abs`); `17` omitted KB secondary links. | **Preserved untouched per D4**; reviewer decision needed only if adopting KB multi-primary later. |
| 5 | `Band-assisted bar muscle-up` `lower_chest` distinction | **Verified exact CSV finding:** `Band-assisted bar muscle-up` **has `lower_chest` in `secondary`** (omitted from **`primary`**), whereas the other 5 muscle-ups (`Strict`, `Kipping`, `Jumping`, `Negative`, `Ring`) list `lower_chest` in **`primary`**. Left unchanged (no unapproved anatomy edit). | **Unresolved semantic consistency item** (confirm primary vs secondary vs intentional assistance difference). |
| 6 | Nearest-substitute mappings for missing vocabulary keys | Canonical `29`-muscle vocabulary lacks `hip_flexors`, `serratus_anterior` / `scapular depressors`, and `ankle_dorsiflexors`. Documented across `application/assets/skills/skills/*.json` `missing_vocabulary` (`lower_abs/upper_abs/quadriceps`, `lower_traps/middle_traps/lats`, `quadriceps/glutes/calves` marked `substituted_informational`, *not exact equivalents*). | **Documented limitation**; accept or extend vocabulary in a future schema version. |
| 7 | `abductors` legs / glutes distinction | `16` links. PostgreSQL vocabulary group = **`legs`**; graphical body map ([muscle_mapping.dart](file:///f:/Projects/ShaktiKram/application/lib/core/anatomy/muscle_mapping.dart#L32)) renders under **`glutes`** (`gluteus-medius`). | **Retained per D3** (presentation-only alias; confirm label note if surfaced). |
| 8 | `adductors` exposure without SVG shape | `28` links, `11` historical working sets. Tracked in `M01`/`M02`/coverage, never dropped, no SVG shape, `DIS_M3_ADDUCTORS_NO_SHAPE`. | **Resolved & enforced (`OD-06`).** |
| 9 | Custom identities & near-duplicate pairs | `7` custom rows (`Barbell bent over rows`, `Cable pullover`, `Forearm dumbell curl` typo, `Reverse Forearm curl`, `Dumbbell lateral raise`, `Machine Hamstring curl`, `Dumbbell shrugs`) + `6` near-match entries (`Pike push-up`/`s`, `Pull-up`/`s`, `Push-up`/`s`). All UUIDs and history preserved; zero merges/deletions. | **Preserved untouched**; optional cosmetic spelling cleanup only (never destructive merges). |

### 4.1 Concise Unresolved Semantic Decision Sheet *(Requires External Qualified Review or Owner Authorization)*

1. **Qualified anatomical sign-off on `primary→direct (M01)` / `secondary→indirect (M02)`** across the 225-exercise catalogue (or owner decision to keep M3 disabled / restrict explicitly to unvalidated descriptive logged-set counts).
2. **Isometric straight-arm hold treatment:** Confirm keeping the 10 flagged triceps-lockout entries *(and other 26 Skills `duration` holds)* labeled separately as isometric exposure rather than dynamic hypertrophy sets.
3. **`Band-assisted bar muscle-up` `lower_chest` role:** Confirm keeping `lower_chest` as `secondary` vs promoting to `primary` to match the other 5 muscle-ups.
4. **D4 legacy native rows (`5`) & missing vocabulary substitutes (`3` missing keys):** Confirm retaining legacy D4 mappings and documented nearest-substitute limitations for v1.x.
5. **`M3-012` (`Exercise_Muscle_Volume`):** **Accepted by owner (`2026-12-27`) as `NOT APPLICABLE` for app distribution** (MIT retained in `ShaktiKram_ML`; frozen `v1.3` unchanged to preserve sidecars).

**Scientific Conclusion & Formal Scope Exception (Outcome B, Owner-Approved 2026-12-27):** Model 3 implementation and DB reconciliation are complete (`225` exercises, `986` links, `0` dups), `M3-012` is accepted as `NOT APPLICABLE` for app distribution, and `M3-013`/`M16` are excluded per **F4**. Because qualified human anatomical validation (`D-F06_AUDIT`) has **not** been completed, **M3 Phase F is formally closed strictly as an Outcome B restricted-scope development exception** — `D-F06` remains recorded as **unvalidated**, **Stage 5 stays inactive**, **`M03` stays an inactive descriptive candidate (F3)**, and **Stage 6/hypertrophy predictions stay excluded (F4)**. No anatomical validity or active exposure validation is claimed. Frozen `method_registry_v1.3.json` and `restriction_config_v1.3.json` remain unchanged (`active: false`, `recommendation_eligible: false`, fail-closed).
