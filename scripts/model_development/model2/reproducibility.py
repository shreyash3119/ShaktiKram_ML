"""Reproducibility, identical-support tracking, and artifact contracts for Model 2 Phase E.

Tracks:
  - Eligible evaluation anchors, predictions issued, identical comparison support,
    and exclusions/abstentions by reason.
  - Distinction between prediction availability (issued / eligible) and statistical
    interval coverage (covered / issued on identical support).
  - Prohibition of uncertainty-dependent abstention inside primary comparisons.
  - Participant-level evaluation support summaries.
  - Dataset, target, protocol, fold IDs, release IDs & SHA-256 hashes, config &
    script SHA-256 hashes, random seeds, and Python/package environment versions.
  - Contract specification for E2.2 metrics, inference tests, and audits.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .data_loader import ReleaseManifestCheck
from .protocol import ProtocolConfig, file_sha256


class ComparisonSupportError(ValueError):
    """Raised when primary comparison support rules are violated."""


# Explicit future E2.2 statistical and audit contract (documentation + machine schema)
E2_2_REQUIRED_CAPABILITIES: dict[str, Any] = {
    "baselines": [
        "B0_persistence (lag-aware: 1-day under D-1, 2-day under D-2)",
        "B1_expanding_median_primary_mean_secondary (ties: unrounded midpoint)",
        "B2_calendar_window_median (grid chosen in inner training folds only)",
        "B3_training_population_median (cold-start descriptive reference)",
    ],
    "primary_metric": "participant_level_macro_mae",
    "companion_metrics": [
        "record_level_micro_mae",
        "relative_macro_mae_skill = 1 - MAE_model / MAE_comparator",
        "rmse",
        "spearman_correlation",
        "change_day_mae",
        "low_readiness_and_high_fatigue_tail_mae",
    ],
    "statistical_inference": {
        "bootstrap": "participant_cluster_bca_bootstrap (>=10000 resamples, fixed seed)",
        "permutation": "one_sided_sign_flip (alpha <= 0.025, agreement with bootstrap required)",
        "sensitivity_margins": [0.0, 0.05, 0.10],
        "soccermon_team_consistency": "both TeamA and TeamB point estimates favour model; leave-team-out keeps sign",
        "majority_participant_improvement": "consistency check only (>50% of comparable participants; ties = not improved)",
    },
    "calibration_and_intervals": {
        "nominal_coverage": 0.90,
        "min_macro_coverage": 0.85,
        "min_micro_coverage": 0.85,
        "interval_quality": "mean Winkler/interval score not worse than comparator",
        "outward_rounding": "integer-valued conformal sets rounded outward",
        "non_exchangeability_disclosure": "report participant-cluster intervals; no exchangeability guarantee",
    },
    "pmdata_resolvability": (
        "Report 95% CI half-width of baseline-vs-baseline contrasts in E2; "
        "if half-width >= delta (0.05), PMData candidate tests are exploratory and "
        "the baseline is the predetermined product method."
    ),
    "leakage_audits": [
        "within_participant_target_shuffle",
        "one_day_feature_shift_probe",
        "top_feature_ablation",
        "participant_identity_probe",
    ],
}


def capture_environment_metadata() -> dict[str, Any]:
    """Capture Python interpreter and scientific library versions for reproducibility."""
    versions: dict[str, str] = {}
    for pkg in ("numpy", "pandas", "scipy", "sklearn", "yaml", "openpyxl"):
        try:
            mod = __import__(pkg)
            versions[pkg] = str(getattr(mod, "__version__", "unknown"))
        except ImportError:
            versions[pkg] = "not_installed"
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": versions,
    }


def hash_scripts(paths: list[Path]) -> dict[str, str]:
    """Compute SHA-256 hashes for protocol/code files contributing to an experiment."""
    out: dict[str, str] = {}
    for p in sorted(paths, key=lambda x: str(x)):
        resolved = p.resolve()
        if resolved.is_file():
            out[str(resolved)] = file_sha256(resolved)
    return out


@dataclass(frozen=True)
class EvaluationSupportLedger:
    """Tracks eligible anchors, predictions issued, exclusions, and identical comparison support."""

    track: str
    target_id: str
    regime: str
    split_id: str
    eligible_anchor_keys: tuple[tuple[str, str], ...]
    candidate_predictions: dict[str, dict[tuple[str, str], str]]
    # candidate_predictions[candidate_name][(pid, anchor_date)] = "issued" OR "<abstention_reason>"
    is_primary_comparison: bool = True
    uncertainty_dependent_abstention_used: bool = False

    def __post_init__(self) -> None:
        if self.is_primary_comparison and self.uncertainty_dependent_abstention_used:
            raise ComparisonSupportError(
                "Uncertainty-dependent abstention is prohibited inside primary comparisons "
                "(analyze separately with risk-coverage curves)."
            )
        eligible_set = set(self.eligible_anchor_keys)
        if len(eligible_set) != len(self.eligible_anchor_keys):
            raise ComparisonSupportError("Duplicate anchor keys inside eligible_anchor_keys.")
        for cand, statuses in self.candidate_predictions.items():
            extra = set(statuses.keys()) - eligible_set
            if extra:
                raise ComparisonSupportError(
                    f"Candidate '{cand}' reported keys outside eligible evaluation anchors ({len(extra)} extra)."
                )

    @property
    def n_eligible(self) -> int:
        return len(self.eligible_anchor_keys)

    def identical_support_keys(self, candidates: list[str] | None = None) -> tuple[tuple[str, str], ...]:
        """Return intersection of eligible anchor keys where ALL compared candidates issued a prediction."""
        names = list(self.candidate_predictions.keys()) if candidates is None else candidates
        if not names:
            return ()
        for n in names:
            if n not in self.candidate_predictions:
                raise ComparisonSupportError(f"Unknown candidate '{n}' in support ledger.")
        common: set[tuple[str, str]] | None = None
        for n in names:
            issued = {k for k, status in self.candidate_predictions[n].items() if status == "issued"}
            common = issued if common is None else (common & issued)
        return tuple(sorted(common or set()))

    def candidate_availability_report(self) -> dict[str, dict[str, Any]]:
        """Report availability (issued / eligible) and abstention reasons per candidate.

        Explicitly distinguishes prediction availability from statistical interval coverage.
        """
        report: dict[str, dict[str, Any]] = {}
        denom = self.n_eligible
        for cand, statuses in sorted(self.candidate_predictions.items()):
            issued = sum(1 for s in statuses.values() if s == "issued")
            missing_keys = denom - len(statuses)
            reasons = Counter(s for s in statuses.values() if s != "issued")
            if missing_keys > 0:
                reasons["unreported_anchor"] += missing_keys
            report[cand] = {
                "eligible_anchors": denom,
                "predictions_issued": issued,
                "availability_fraction": (issued / denom) if denom > 0 else float("nan"),
                "abstentions_and_exclusions_by_reason": dict(sorted(reasons.items())),
                "note": "Availability != statistical interval coverage (coverage denominator is issued on identical support).",
            }
        return report

    def participant_support_summary(self, candidates: list[str] | None = None) -> pd.DataFrame:
        """Per-participant eligible count and identical-support count."""
        common = set(self.identical_support_keys(candidates))
        elig_by_pid: Counter[str] = Counter(pid for pid, _ in self.eligible_anchor_keys)
        common_by_pid: Counter[str] = Counter(pid for pid, _ in common)
        rows = [
            {
                "participant_id": pid,
                "eligible_anchors": elig_by_pid[pid],
                "identical_support_anchors": common_by_pid[pid],
                "excluded_anchors": elig_by_pid[pid] - common_by_pid[pid],
            }
            for pid in sorted(elig_by_pid.keys())
        ]
        return pd.DataFrame(rows)

    def assert_identical_support_for_comparison(
        self,
        candidate_a: str,
        candidate_b: str,
        *,
        eval_keys_a: list[tuple[str, str]],
        eval_keys_b: list[tuple[str, str]],
    ) -> None:
        """Guard ensuring neither candidate is scored on a different subset of anchors."""
        set_a, set_b = set(eval_keys_a), set(eval_keys_b)
        if set_a != set_b:
            raise ComparisonSupportError(
                f"Non-identical evaluation support between '{candidate_a}' ({len(set_a)}) "
                f"and '{candidate_b}' ({len(set_b)}); symmetric difference={len(set_a ^ set_b)}. "
                "A candidate must never appear superior by withholding difficult observations."
            )
        common = set(self.identical_support_keys([candidate_a, candidate_b]))
        if set_a != common:
            raise ComparisonSupportError(
                f"Evaluation keys ({len(set_a)}) do not match intersection support ({len(common)}) "
                f"for '{candidate_a}' vs '{candidate_b}'."
            )


def build_experiment_manifest(
    *,
    experiment_id: str,
    protocol: ProtocolConfig,
    manifest_check: ReleaseManifestCheck,
    target_id: str,
    regime: str,
    availability: str,
    fold_ids: list[str],
    script_paths: list[Path],
    seeds: dict[str, int],
    support_summary: dict[str, Any] | None = None,
    notes: list[str] | None = None,
) -> dict[str, Any]:
    """Assemble a canonical JSON-serializable reproducibility manifest."""
    if not experiment_id or not str(experiment_id).strip():
        raise ValueError("experiment_id must be non-empty.")
    manifest = {
        "schema_version": "model2_experiment_manifest_v1.0",
        "experiment_id": str(experiment_id),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol": {
            "protocol_id": protocol.protocol_id,
            "protocol_version": protocol.protocol_version,
            "protocol_path": str(protocol.path),
            "protocol_sha256": protocol.sha256,
            "pending_pre_e3_parameters": protocol.pending_parameters(),
        },
        "dataset_release": {
            "track": manifest_check.track,
            "release_dir": str(manifest_check.release_dir),
            "run_id": manifest_check.run_id,
            "source_run_id": manifest_check.source_run_id,
            "execution_report_sha256": manifest_check.execution_report_sha256,
            "verified_files_sha256": dict(manifest_check.verified_files_sha256),
            "status": manifest_check.status,
        },
        "task": {
            "target_id": target_id,
            "regime": regime,
            "availability": availability,
            "fold_count": len(fold_ids),
            "fold_ids": list(fold_ids),
        },
        "seeds": dict(seeds),
        "script_hashes_sha256": hash_scripts(script_paths),
        "environment": capture_environment_metadata(),
        "support_summary": support_summary or {},
        "e2_2_required_contract": E2_2_REQUIRED_CAPABILITIES,
        "notes": list(notes or []),
    }
    return manifest


def write_experiment_manifest(manifest: dict[str, Any], output_path: Path) -> str:
    """Persist manifest JSON and companion SHA-256 checksum; refuse overwriting verified releases."""
    resolved = output_path.resolve()
    norm = str(resolved).replace("\\", "/")
    if "/datasets/recovery_performance/features/" in norm or "/datasets/recovery_performance/processed/" in norm:
        raise PermissionError(
            f"Refusing to write experiment manifest inside published/processed data path: {resolved}"
        )
    resolved.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(manifest, indent=2, sort_keys=False) + "\n"
    resolved.write_text(payload, encoding="utf-8")
    digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
    sha_path = resolved.with_suffix(resolved.suffix + ".sha256")
    sha_path.write_text(f"{digest}  {resolved.name}\n", encoding="ascii")
    return digest
