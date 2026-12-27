"""Single unified CLI entrypoint for remaining Model 2 Phase E (E2 through E8).

Automatically progresses between internal stages, checkpoints completed work,
reuses verified E2 outputs under `--resume`, and pauses cleanly at:
  - Off-machine backup gate (exit code 2).
  - Pre-E3 scientific parameter freeze gate (exit code 3).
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
        default=_REPO_ROOT / "artifacts" / "model2_phase_e" / "run_v1.0",
        help="Destination outside datasets/recovery_performance/ for Phase E artifacts.",
    )
    parser.add_argument(
        "--protocol-path",
        type=Path,
        default=None,
        help="Path to frozen Phase E protocol YAML (defaults to v1.0 pre-registration).",
    )
    parser.add_argument("--b2-grid", type=_parse_int_tuple, default=(7, 14, 28))
    parser.add_argument("--b2-min-obs", type=int, default=3)
    parser.add_argument("--v3-history-grid", type=_parse_int_tuple, default=(0, 7, 14, 28, 56, 84))
    parser.add_argument("--no-resume", action="store_true", help="Do not reuse existing stage checkpoints.")
    parser.add_argument(
        "--backup-confirmed",
        action="store_true",
        help="Acknowledge independent off-machine backup has been verified before running experiments.",
    )
    args = parser.parse_args()

    from scripts.model_development.model2.phase_e_pipeline import run_phase_e_pipeline

    code, report = run_phase_e_pipeline(
        output_dir=args.output_dir,
        protocol_path=args.protocol_path,
        backup_confirmed=args.backup_confirmed,
        resume=not args.no_resume,
        b2_window_grid=args.b2_grid,
        b2_min_obs=args.b2_min_obs,
        v3_history_grid=args.v3_history_grid,
    )
    print(f"Pipeline status: {report.get('status')} (exit code {code})")
    if code == 3:
        print(f"Pre-E3 gate report written to: {args.output_dir / 'pre_e3_gate_report.json'}")
        print(f"Pending parameters ({len(report['pending_pre_e3_parameters'])}): {report['pending_pre_e3_parameters']}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
