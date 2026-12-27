# ShaktiKram Phase F — IT-02 Scientific Reference Package (v1.1)

Generated: `2026-12-23T10:32:02.058673+00:00` by `scripts/integration/build_it02_artifacts.py`.
Contains **ONLY authorized IT-02 R1 reference deliverables** (zero Dart code, zero research-only `.joblib` binaries, zero raw datasets/DBs/PII). Original v1.0 package preserved untouched.

## Contents
- `assets/intelligence/rfm_recal_inference_params_v1.0.json` (`.sha256`: `f8520f924b88b6a39afd9b5124ac61de8ab9e8def4444b568d4425356ba0c9e3`, byte-for-byte unchanged)
- `assets/intelligence/method_registry_v1.0.json` (schema `v1.1`, additive M1/M3 sub-outputs; filename preserved for zero breaking change to Claude A/Codex; `.sha256`: `fdcae92e26ce4e71...`)
- `assets/intelligence/restriction_config_v1.0.json` (`.sha256`: `592ccbf4a4f805d0...`)
- `assets/intelligence/disclosures_v1.0.json` (`.sha256`: `6a967fa2a7ceea00...`)
- `shared/ml_parity/m1/` (`41` cases), `m2/` (`13` cases), `m3/` (`15` cases), `m4/` (`19` cases), `real_data/` (de-identified Phase D golden set)
- `reports/d_f06_native_muscle_mapping_audit_v1.0.{json,md}` (`CONDITIONAL_STRUCTURAL_PASS_SEMANTIC_REVIEW_REQUIRED`)

## Manifest-Count Reconciliation (v1.0: 45 vs 43)
- `package_manifest.json` lists **every file except itself and its `.sha256` sidecar** (`v1.0`: `43` listed + `package_manifest.json` + `package_manifest.json.sha256` = **`45` total ZIP entries**).

## Parity Tolerance Confirmation (Task C)
- Arithmetic (`e1RM`, `rel_strength`, `BMI`, `WHtR`, `RFM_recal`, `FM`/`FFM`): `max(1e-6, 1e-6 * |expected|)`
- Stricter frozen invariants preserved: `FM + FFM == weight_kg` (`abs_tol=1e-9`), `M3` `/4.0` target (`1e-9`), `M3` set counts (exact int)
- Theil-Sen (`%/month`): `abs_tol=1e-4`
- Categoricals, rules, reason codes, availability, eligibility, `f01_low_conf`, disclosures, SHA-256: exact match (zero tolerance); no `NaN`/`Infinity`.

## Historical Check-In Causality Rule (Frozen R1)
- `occurred_at != null`: eligible iff `occurred_at <= as_of_utc` (`tz_offset_minutes` preserves local context).
- `occurred_at == null`: eligible iff `as_of_local_date > record.local_date` (strictly later local day; same-day excluded; `created_at` never used).
