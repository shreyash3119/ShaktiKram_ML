# Local research archive

Paths are relative to the repository root. The archive commit following `cf73789` records reproducibility code, aggregate results and selected metadata. The following material remains on the research workstation.

| Local location | Contents and purpose |
| --- | --- |
| `datasets/*/raw/` | Original study inputs. The 73 downloaded files under `muscle_development/raw/Pelland_Meta_Regression/` have unverified redistribution permission. Its project-authored inspection and checksum manifest are tracked. |
| `datasets/*/processed/`, `datasets/*/features/` | Derived tables, source staging, compressed records, third-party supplements, record-level provenance and detailed validation reports. Selected project-generated aggregate reports and manifests are tracked. The Exercise Muscle Volume MIT notice applies to that source only. |
| `artifacts/model1_phase_e/run_v1.0/` | OpenPowerlifting research model binaries under `openpowerlifting/` and run markers under `checkpoints/`. |
| `artifacts/model2_phase_e/run_v1.0/` | Checkpoints, reconstructed features, out-of-fold and prospective predictions, and E2 reports or manifests containing participant-level details. The archived E3–E8 track summaries record aggregate candidate evaluation and selection. |
| `datasets/app_validation/shaktikram_real_v1.0/`, `artifacts/phase_d_app_validation/run_v1.0/` | Real-app exports and their validation results. Local database files are also excluded by the repository's database rules. |
| `handoff/` | Both complete reference packages and their ZIPs remain local. Git contains a selection from v1.1: configuration, synthetic M1–M4 parity fixtures, and original package documentation and manifest. The latter describe the **complete local package**. Real-data fixtures, the audit naming custom exercises, older package copies, and application patches remain local. |
| `archive/one_time_investigations/`, `notebooks/` | Internal tracker workbook, workstation directory listing and zero-byte exploration notebook. The investigation scripts are tracked. |

The root-level 3–7RM scripts are historical research tools. The finalized preprocessing implementation in `scripts/preprocessing/` remains the reference for the committed ML workflow.
