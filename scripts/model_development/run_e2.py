"""Unified CLI entrypoint for the complete Model 2 Phase E2 baseline experiment suite.

Covers all four independent supervised tracks in one command:
  - SoccerMon / day_readiness (O1 confirmatory)
  - SoccerMon / day_fatigue   (O2 secondary)
  - PMData    / day_readiness (O1 confirmatory; limited evidence)
  - PMData    / day_fatigue   (O2 secondary; limited evidence)

Includes:
  - Full 50-player SoccerMon D-1 parity verification & D-2 reconstruction
  - PMData full D-1 parity verification & D-2 reconstruction
  - V1 (LOPO / grouped K-fold + Leave-TeamA/B-Out), V2 (primary purge + minimal-gap), V3
  - Inner-fold B2 window selection & strongest applicable comparator selection
  - Identical-support enforcement, availability reporting, BCa bootstrap, sign-flip test
  - PMData baseline-vs-baseline resolvability & label distribution reporting

Backup gate:
  Refuses execution while protocol governance `off_machine_backup_verified` is false
  unless `--backup-confirmed` is passed explicitly after independent backup verification.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _parse_int_tuple(raw: str) -> tuple[int, ...]:
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    vals = tuple(int(p) for p in parts)
    if not vals:
        raise argparse.ArgumentTypeError("Expected comma-separated integers.")
    return vals


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=_REPO_ROOT / "artifacts" / "model2_phase_e2" / "run_v1.0",
        help="Destination outside datasets/recovery_performance/ for E2 artifacts.",
    )
    parser.add_argument(
        "--b2-grid",
        type=_parse_int_tuple,
        default=(7, 14, 28),
        help="Diagnostic B2 calendar-day window grid (pending pre-E3 owner freeze).",
    )
    parser.add_argument(
        "--b2-min-obs",
        type=int,
        default=3,
        help="Minimum logged outcomes for B2 before falling back to B1.",
    )
    parser.add_argument(
        "--v3-history-grid",
        type=_parse_int_tuple,
        default=(0, 7, 14, 28, 56, 84),
        help="Diagnostic V3 personal-history strata grid (pending pre-E3 owner freeze).",
    )
    parser.add_argument(
        "--bootstrap-resamples",
        type=int,
        default=10000,
        help="Participant-cluster BCa bootstrap resamples (must be >= 10000).",
    )
    parser.add_argument(
        "--skip-hashes",
        action="store_true",
        help="Skip Phase D release SHA-256 verification (not recommended for final E2 run).",
    )
    parser.add_argument(
        "--backup-confirmed",
        action="store_true",
        help="Acknowledge independent off-machine backup has been verified before running full E2.",
    )
    args = parser.parse_args()

    # Lazy import so `--help` works before Codex lands baselines.py / metrics.py
    from scripts.model_development.model2.e2_experiment import E2RunConfig, run_e2_suite
    from scripts.model_development.model2.protocol import ProtocolValidationError, load_protocol

    proto = load_protocol()
    if not args.backup_confirmed:
        try:
            proto.assert_backup_verified_for_full_run()
        except ProtocolValidationError as exc:
            print(f"[BLOCKED] {exc}", file=sys.stderr)
            print(
                "Once off-machine backup is independently verified, re-run with --backup-confirmed.",
                file=sys.stderr,
            )
            return 2

    cfg = E2RunConfig(
        output_dir=args.output_dir,
        b2_window_grid=args.b2_grid,
        b2_min_obs=args.b2_min_obs,
        v3_history_grid=args.v3_history_grid,
        bootstrap_resamples=args.bootstrap_resamples,
        verify_hashes=not args.skip_hashes,
        require_backup_verified=not args.backup_confirmed,
    )
    summary = run_e2_suite(cfg, protocol=proto)
    print(f"E2 suite completed. Summary saved to {cfg.output_dir / 'e2_suite_summary.json'}")
    print("Full D-1 parity checks:", summary["full_d1_parity_checks"])
    print("PMData resolvability summary:", summary["pmdata_resolvability_summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
