"""Shared utilities for Model 4 (Body Composition) Phase D feature engineering."""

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

ISSUE_REGISTER_REQUIRED_COLS: tuple[str, ...] = (
    "issue_id",
    "model",
    "dataset",
    "role",
    "topic",
    "status",
    "safe_handling",
    "resolution",
    "evidence_reference",
)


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


def load_csv_rows(
    path: Path, *, required_cols: Sequence[str] | None = None
) -> tuple[list[str], list[dict[str, str]]]:
    """Load a UTF-8 CSV (BOM-safe) and verify required columns are present."""
    require(path.is_file(), f"Missing CSV file: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        if required_cols:
            missing = [col for col in required_cols if col not in fieldnames]
            require(
                not missing,
                f"Schema mismatch in {path.name}: missing {missing}; found {fieldnames}",
            )
        rows = list(reader)
    return fieldnames, rows


def load_model4_issue_register(
    path: Path,
    *,
    dataset: str | None = None,
    datasets: Sequence[str] | None = None,
) -> list[dict[str, str]]:
    """Read Model4_Master_Open_Issues_Register_v1.2.csv with BOM tolerance and schema checks."""
    _, rows = load_csv_rows(path, required_cols=ISSUE_REGISTER_REQUIRED_COLS)
    if dataset is not None:
        filtered = [r for r in rows if r["dataset"].strip() == dataset]
        require(len(filtered) > 0, f"No issue register rows found for dataset {dataset!r} in {path.name}")
        return filtered
    if datasets is not None:
        wanted = {d.strip() for d in datasets}
        filtered = [r for r in rows if r["dataset"].strip() in wanted]
        require(len(filtered) > 0, f"No issue register rows found for datasets {sorted(wanted)} in {path.name}")
        return filtered
    return rows


def parse_optional_float(raw: Any) -> float | None:
    """Parse an optional numeric value returning None on empty/NaN, raising on non-numeric text."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise ValueError(f"Boolean value is not numeric: {raw!r}")
    if isinstance(raw, (int, float)):
        val = float(raw)
        return None if math.isnan(val) else val
    text = str(raw).strip()
    if text == "" or text.lower() in {"na", "nan", "null", "none"}:
        return None
    val = float(text)
    if math.isnan(val):
        return None
    return val


def is_finite_positive(raw: Any) -> bool:
    """Return True iff raw converts to a finite strictly positive float."""
    try:
        val = parse_optional_float(raw)
    except ValueError:
        return False
    return val is not None and math.isfinite(val) and val > 0.0


def compute_bmi(weight_kg: float, height_cm: float) -> float:
    """Compute BMI (kg/m^2) from strictly positive weight_kg and height_cm."""
    require(is_finite_positive(weight_kg), f"Invalid weight_kg for BMI: {weight_kg!r}")
    require(is_finite_positive(height_cm), f"Invalid height_cm for BMI: {height_cm!r}")
    height_m = float(height_cm) / 100.0
    return float(weight_kg) / (height_m * height_m)


def compute_whtr(waist_cm: float, height_cm: float) -> float:
    """Compute waist-to-height ratio from strictly positive waist_cm and height_cm."""
    require(is_finite_positive(waist_cm), f"Invalid waist_cm for WHtR: {waist_cm!r}")
    require(is_finite_positive(height_cm), f"Invalid height_cm for WHtR: {height_cm!r}")
    return float(waist_cm) / float(height_cm)


def compute_fm_ffm_from_bf_pct(weight_kg: float, bf_pct: float) -> tuple[float, float]:
    """Derive Fat Mass (kg) and Fat-Free Mass (kg) identities from weight_kg and BF% in (0, 100)."""
    require(is_finite_positive(weight_kg), f"Invalid weight_kg for FM/FFM: {weight_kg!r}")
    bf = parse_optional_float(bf_pct)
    require(bf is not None and math.isfinite(bf) and 0.0 < bf < 100.0, f"Invalid bf_pct: {bf_pct!r}")
    fm_kg = float(weight_kg) * (float(bf) / 100.0)
    ffm_kg = float(weight_kg) - fm_kg
    return fm_kg, ffm_kg


@dataclass
class ValidationLedger:
    """Compact validation check collector matching Model 1/Model 2/Model 3 audit schemas."""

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
    lock_prefix: str = "model4",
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
