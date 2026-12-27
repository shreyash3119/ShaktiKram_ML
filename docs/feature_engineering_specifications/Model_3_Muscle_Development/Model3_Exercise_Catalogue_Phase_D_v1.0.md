# Model 3 — Exercise Catalogue Preparation Specification (D3 v1.0)

**Component:** `L0` Exercise Catalogue (`Exercise_Muscle_Volume`) · **Stage:** D3 Finalized Specification · **Date:** 2026-12-15  
**Phase C Binding:** Run `14f63d17-5b9c-448a-b1d5-7d447444b324` (`preprocess_exercise_muscle_volume.py v0.1.0`, `2026-12-12T04:12:52+00:00`), under `datasets/muscle_development/processed/Exercise_Muscle_Volume/`.  
**Design Basis:** `Model3_Phase_D_Design_v1.0.md` §2.

---

## 1. Input Artifacts & Manifest Dependencies

| Input File | Verified Rows | Expected SHA-256 | Role in D4.1 |
|---|---:|---|---|
| `preprocessing_report.json` | — | Verified at build | Bind `run_id == "14f63d17-5b9c-448a-b1d5-7d447444b324"` & `validation.status == "PASS"` |
| `exercise_master.csv` | `1,324` | `0aab3352e61500e77093d84a8fb8c76a29bd6f579df2ea352cc09baeebef2945` | Stable exercise keys (`id`, `source_index`, `name`, `equipment`, `category`) |
| `exercise_classification.csv` | `1,115` | `9d8d175eaab071a83ce219de9c2bbadb97a02abaab5c60804e8ea174150063c4` | `body_region`, `movement_group`, `volume_profile` for mapped subset |
| `exercise_volume_mapping.csv` | `3,247` | `d19e9f8dfad937f594477a10a665d64596f0ea7edcb6a2dbae761dee1133e36d` | Direct (`1.0`) and indirect (`0.5`) source muscle mappings |
| `volume_profile_registry.csv` | `37` | `fd1b89d90e7b0ba2daa800b0909b293a36aa163988bc6e7ab1c14bb809a7e1ab` | Reconcile `37` unique involvement profiles |
| `muscle_taxonomy.csv` | `22` | `418d1384b14f765ddfac6693ed59af628d9b7b5661ea702cf68cae46327a2b77` | Canonical `22` source muscles (`source_index` `0..21`) |
| `LICENSE` | — | `306eeb6a3b1c1aedb94ea628eb0c4b4d4f312cddfab134df33debbe61cd833f2` | MIT attribution & notice preservation (`M3-012`) |

*Note:* `exercise_instructions.json` and `exercises_canonical.json` are **not** duplicated in Phase D outputs; `exercise_muscle_mapping.csv` (primary/secondary tags) is not mixed into volume roles.

---

## 2. Identifiers, Involvement Rules & Region Mapping Contract

1. **Stable identifiers:**
   - `catalogue_exercise_id`: exact zero-padded string `id` from `exercise_master.csv` (e.g., `"0001"`, `"0007"`).
   - `source_muscle_id`: `source_index` (`0..21`) paired with canonical `source_muscle` string from `muscle_taxonomy.csv`.
   - `app_region_id`: **provisional** snake-case region key in `provisional_region_taxonomy.csv` (contract status `provisional_unverified` pending Flutter/Supabase verification).
2. **Direct vs indirect & weight metadata:**
   - `source_weight == 1.0` $\implies$ `involvement_role = "direct"`.
   - `source_weight == 0.5` $\implies$ `involvement_role = "indirect"`.
   - Preserve `source_weight` (`1.0` / `0.5`) strictly with `weight_provenance = "source_declared_metadata_only"`. **Prohibit** interpreting `0.5` as an approved hypertrophy or fractional-set multiplier (`M03` disabled).
3. **Unmapped exercises:** All `209` exercises present in `exercise_master.csv` without rows in `exercise_volume_mapping.csv` are retained in `catalogue_exercises.csv` with `has_volume_mapping = false`, `unmapped_volume_reason = "NO_SOURCE_VOLUME_DATA"`.
4. **Provisional `22`-muscle-to-app-region contract & anti-head-invention:**
   - By default, retain canonical `1:1` snake-case regions for the `22` source muscles (`abductors`, `abs`, `adductors`, `biceps`, `calves`, `chest`, `forearms`, `front_delts`, `glutes`, `hamstrings`, `lats`, `lower_back`, `neck`, `obliques`, `quads`, `rear_delts`, `serratus`, `side_delts`, `tibialis`, `triceps`, `upper_back`, `upper_traps`) so no source granularity is silently lost and **zero** unsupported head-level subdivisions (e.g., biceps short/long head, chest upper/lower) are invented.
   - Configurable grouping into coarser app regions (if required by the Flutter app later) is declared explicitly via `provisional_region_taxonomy.csv` versioned config.
5. **Set-level deduplication precedence (D2/D3 invariant):**
   - When multiple `source_muscle` entries for one exercise map onto the same `app_region_id`, resolve per `(set, app_region_id)` using **`direct` (`1.0`) > `indirect` (`0.5`)**:
     - If $\ge 1$ mapped source muscle is `direct`, emit `direct` (`1`) only.
     - Else if $\ge 1$ mapped source muscle is `indirect`, emit `indirect` (`1`) only.
     - Never count a single set twice for one `app_region_id`.
6. **Versioned overrides:** Supported via explicit `mapping_overrides` schema (`override_id`, `mapping_version`, `app_exercise_id`, `catalogue_exercise_id`, `app_region_id`, `involvement_role`, `override_source`, `author`, `effective_from_utc`, `reason`). Uncontrolled fuzzy string matching is prohibited.

---

## 3. Output Artifacts, Expected Counts & Mandatory Checks

**Output root:** `datasets/muscle_development/features/Exercise_Muscle_Volume/v1.0/`

| Output Artifact | Expected Rows | Schema Summary |
|---|---:|---|
| `catalogue_exercises.csv` | `1,324` | `catalogue_exercise_id`, `source_index`, `name`, `equipment`, `category`, `body_region`, `movement_group`, `volume_profile`, `has_volume_mapping`, `direct_muscle_count`, `indirect_muscle_count`, `unmapped_volume_reason` |
| `catalogue_muscle_involvement.csv` | `3,247` | `catalogue_exercise_id`, `source_index`, `source_muscle_id`, `source_muscle`, `involvement_role`, `source_weight`, `weight_provenance`, `volume_profile` |
| `provisional_region_taxonomy.csv` | `22` | `source_muscle_id`, `source_muscle`, `provisional_app_region_id`, `used_in_volume_profiles`, `contract_status` |
| `mapping_override_schema.csv` | `0` (header template) | `override_id`, `mapping_version`, `app_exercise_id`, `catalogue_exercise_id`, `app_region_id`, `involvement_role`, `override_source`, `author`, `effective_from_utc`, `reason` |
| `coverage_eligibility.csv` | `6` | Summary reconciliation rows (`1,324` total, `1,115` mapped, `209` unmapped, `37` profiles, `22` muscles, `3,247` links) |
| `lineage.csv` | `1,324` | Maps every `catalogue_exercise_id` to Phase C `run_id`, `exercise_master.csv` row, `exercise_volume_mapping.csv` count |
| `feature_definitions.csv`, `validation_results.csv`, `unresolved_issues.csv`, `transformation_log.csv` | exact audit | Carry forward `M3-011` (`verified`), `M3-012` (`open`, MIT notice preserved), and `provisional_unverified` taxonomy notice |
| `release_manifest.json` + `.sha256` | `1` + `1` | Input/output SHA-256 digests, `run_id`, `source_run_id`, validation ledger |

**Mandatory validation checks (`V01`–`V08`):** `V01` Phase C `run_id` & all input SHA-256 digests match; `V02` exactly `1,324` unique `catalogue_exercise_id`s (`1,115` mapped + `209` unmapped); `V03` `3,247` involvement rows strictly in `{direct: 1.0, indirect: 0.5}`; `V04` `37` unique `volume_profile`s & `22` unique `source_muscle`s reconciled; `V05` zero `(catalogue_exercise_id, source_muscle_id)` duplicates; `V06` set-level deduplication unit check (`direct > indirect`, max `1` per region); `V07` MIT licence & `M3-012` carried forward; `V08` staged atomic publish + unchanged input SHA-256s.
