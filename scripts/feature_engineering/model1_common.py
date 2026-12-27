"""Shared utilities for Model 1 (Progress Tracking) Phase D feature engineering."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

E1RM_FORMULAS: tuple[str, ...] = ("epley", "brzycki", "lombardi", "mayhew")
ISSUE_REGISTER_REQUIRED_COLS: tuple[str, ...] = (
    "issue_id",
    "dataset",
    "status",
    "safe_handling",
    "resolution",
    "evidence_reference",
)


def load_issue_register_rows(path: Path, *, dataset: str | None = None) -> list[dict[str, str]]:
    """Read the Model 1 issue register with BOM tolerance and explicit schema validation."""
    require(path.is_file(), f"Missing issue register file: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        missing = [col for col in ISSUE_REGISTER_REQUIRED_COLS if col not in fieldnames]
        require(
            not missing,
            f"Issue register schema mismatch in {path.name}: missing {missing}; found {fieldnames}",
        )
        rows = list(reader)
    if dataset is not None:
        rows = [row for row in rows if row["dataset"].strip() == dataset]
        require(len(rows) > 0, f"No issue register rows found for dataset {dataset!r} in {path.name}")
    return rows


def require(condition: bool, message: str) -> None:
    """Raise ValueError when an invariant fails."""
    if not condition:
        raise ValueError(message)


def sha256_file(path: Path) -> str:
    """Compute hex SHA-256 digest of a file using streaming reads."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_input_checksums(expected: dict[Path, str]) -> dict[str, str]:
    """Verify every input path exists and matches its expected SHA-256 digest."""
    observed: dict[str, str] = {}
    for path, want in expected.items():
        require(path.is_file(), f"Missing required input file: {path}")
        actual = sha256_file(path)
        require(actual == want, f"Checksum mismatch for {path}: expected {want}, got {actual}")
        observed[str(path)] = actual
    return observed


def parse_positive_float(raw: Any, field_name: str) -> float:
    """Parse a finite strictly positive float from raw text or numeric value."""
    text = str(raw).strip()
    require(text != "", f"Blank numeric value for {field_name}")
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError(f"Non-numeric value {raw!r} for {field_name}") from exc
    require(math.isfinite(value) and value > 0.0, f"Non-positive or non-finite {field_name}: {value!r}")
    return value


def parse_positive_int(raw: Any, field_name: str) -> int:
    """Parse a strictly positive integer without silent float truncation."""
    text = str(raw).strip()
    require(text != "", f"Blank integer value for {field_name}")
    try:
        value = int(text)
    except ValueError as exc:
        raise ValueError(f"Invalid integer {raw!r} for {field_name}") from exc
    require(value > 0, f"Non-positive integer {field_name}: {value!r}")
    return value


def compute_e1rm(weight_kg: float, reps: int, formula: str) -> float:
    """Compute estimated 1RM using an explicitly named formula (no default)."""
    require(formula in E1RM_FORMULAS, f"Unsupported e1RM formula {formula!r}; expected one of {E1RM_FORMULAS}")
    require(math.isfinite(weight_kg) and weight_kg > 0.0, f"Invalid weight_kg: {weight_kg!r}")
    require(isinstance(reps, int) and not isinstance(reps, bool) and reps >= 1, f"Invalid reps: {reps!r}")
    if reps == 1:
        return float(weight_kg)
    if formula == "epley":
        return float(weight_kg * (1.0 + reps / 30.0))
    if formula == "brzycki":
        require(reps < 37, f"Brzycki formula undefined for reps >= 37 (got {reps})")
        return float(weight_kg * 36.0 / (37.0 - reps))
    if formula == "lombardi":
        return float(weight_kg * (reps ** 0.10))
    # mayhew
    return float(100.0 * weight_kg / (52.2 + 41.9 * math.exp(-0.055 * reps)))


def compute_all_candidate_e1rms(weight_kg: float, reps: int) -> dict[str, float]:
    """Compute all candidate e1RM formulas without selecting a default."""
    return {formula: compute_e1rm(weight_kg, reps, formula) for formula in E1RM_FORMULAS}


def check_rep_eligibility(
    reps: int,
    *,
    max_reps_cap: int = 10,
    exact_range: tuple[int, int] | None = None,
) -> tuple[bool, bool, str]:
    """Evaluate repetition eligibility against an optional exact range and provisional cap."""
    require(isinstance(reps, int) and not isinstance(reps, bool) and reps >= 1, f"Invalid reps: {reps!r}")
    require(max_reps_cap >= 1, f"Invalid max_reps_cap: {max_reps_cap!r}")
    exceeds_cap = reps > max_reps_cap
    if exact_range is None:
        return True, exceeds_cap, ("REPS_EXCEED_PROVISIONAL_CAP" if exceeds_cap else "")
    low, high = exact_range
    in_range = low <= reps <= high
    flag = "" if in_range else f"REPS_OUTSIDE_{low}_{high}"
    return in_range, exceeds_cap, flag


def compute_relative_strength(strength_value: float | None, body_mass_kg: float | None) -> float | None:
    """Compute strength-to-body-mass ratio safely, returning None when ineligible."""
    if strength_value is None or body_mass_kg is None:
        return None
    if not (math.isfinite(strength_value) and math.isfinite(body_mass_kg)):
        return None
    if strength_value <= 0.0 or body_mass_kg <= 0.0:
        return None
    return float(strength_value / body_mass_kg)


@dataclass
class ValidationLedger:
    """Compact validation check collector matching Model 1/Model 2 D4 audit schemas."""

    run_id: str
    records: list[tuple[str, str, str, str, str, str]]

    def __init__(self, run_id: str) -> None:
        self.run_id = run_id
        self.records = []

    def check(self, check_id: str, description: str, expected: Any, actual: Any) -> None:
        """Assert expected == actual and record a PASS entry."""
        require(actual == expected, f"{check_id} ({description}): expected {expected!r}, got {actual!r}")
        self.records.append((self.run_id, check_id, description, str(expected), str(actual), "PASS"))

    def check_true(self, check_id: str, description: str, condition: bool, detail: str = "true") -> None:
        """Assert a boolean invariant and record a PASS entry."""
        require(condition, f"{check_id} ({description}): condition failed ({detail})")
        self.records.append((self.run_id, check_id, description, "True", str(detail), "PASS"))


def write_csv_table(path: Path, columns: Sequence[str], rows: Iterable[Sequence[Any]]) -> int:
    """Write a UTF-8 CSV table with strict column-width verification."""
    count = 0
    width = len(columns)
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for row in rows:
            require(len(row) == width, f"{path.name}: expected {width} columns, got {len(row)}")
            writer.writerow(row)
            count += 1
    return count


def read_json(path: Path) -> dict[str, Any]:
    """Read a JSON object from disk."""
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    require(isinstance(data, dict), f"Expected JSON object in {path}")
    return data


def write_release_manifest(stage_dir: Path, payload: dict[str, Any]) -> tuple[Path, str]:
    """Write release_manifest.json and release_manifest.sha256 into stage_dir."""
    manifest_path = stage_dir / "release_manifest.json"
    manifest_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    digest = sha256_file(manifest_path)
    (stage_dir / "release_manifest.sha256").write_text(f"{digest}  release_manifest.json\n", encoding="ascii")
    return manifest_path, digest


def publish_staged_release(
    output_dir: Path,
    build_fn: Callable[[Path], dict[str, Any]],
    *,
    protected_paths: Sequence[Path],
    owned_filenames: set[str],
    expected_dataset: str,
    expected_source_run_id: str,
    overwrite: bool = False,
    dry_run: bool = False,
    lock_prefix: str = "model1",
) -> dict[str, Any]:
    """Stage outputs in a temp directory and atomically publish with rollback protection."""
    require(not output_dir.is_symlink(), f"Output directory must not be a symbolic link: {output_dir}")
    resolved_out = output_dir.resolve()
    for protected in protected_paths:
        resolved_prot = protected.resolve()
        require(
            not (resolved_out.is_relative_to(resolved_prot) or resolved_prot.is_relative_to(resolved_out)),
            f"Output path {resolved_out} overlaps protected path {resolved_prot}",
        )

    if dry_run:
        with tempfile.TemporaryDirectory(prefix=f"{lock_prefix}-dry-") as tmp:
            stage = Path(tmp) / "release"
            stage.mkdir()
            return build_fn(stage)

    resolved_out.parent.mkdir(parents=True, exist_ok=True)
    lock_path = resolved_out.with_name(f".{resolved_out.name}.lock")
    with lock_path.open("x", encoding="utf-8") as handle:
        handle.write(f"{lock_prefix} pid={os.getpid()}\n")

    try:
        existed = resolved_out.exists()
        if existed:
            require(overwrite and resolved_out.is_dir(), f"Destination exists; --overwrite required: {resolved_out}")
            entries = list(resolved_out.iterdir())
            if entries:
                require(
                    {p.name for p in entries} == owned_filenames
                    and all(p.is_file() and not p.is_symlink() for p in entries),
                    f"Destination contains unexpected entries: {resolved_out}",
                )
                prev_manifest = read_json(resolved_out / "release_manifest.json")
                require(
                    prev_manifest.get("dataset") == expected_dataset
                    and prev_manifest.get("source_run_id") == expected_source_run_id,
                    "Destination does not match expected dataset/source_run_id release",
                )

        with tempfile.TemporaryDirectory(dir=resolved_out.parent, prefix=f".{lock_prefix}-stage-") as tmp:
            stage = Path(tmp) / "release"
            stage.mkdir()
            manifest = build_fn(stage)
            backup = resolved_out.with_name(f".{resolved_out.name}.{uuid.uuid4().hex}.previous")
            if existed:
                resolved_out.rename(backup)
            try:
                stage.rename(resolved_out)
            except BaseException:
                if existed and backup.exists() and not resolved_out.exists():
                    backup.rename(resolved_out)
                raise
            if existed and backup.exists():
                shutil.rmtree(backup)
            return manifest
    finally:
        if lock_path.exists():
            lock_path.unlink()
