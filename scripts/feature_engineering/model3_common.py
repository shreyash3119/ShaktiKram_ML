"""Shared utilities for Model 3 (Muscle Development) Phase D feature engineering."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

RATING_CATEGORIES: tuple[str, ...] = ("weak", "average", "strong")
SET_CLASSIFICATIONS: tuple[str, ...] = ("confirmed_working", "confirmed_warmup", "unclassified")
INVOLVEMENT_WEIGHTS: dict[float, str] = {1.0: "direct", 0.5: "indirect"}
ISSUE_REGISTER_REQUIRED_COLS: tuple[str, ...] = (
    "issue_id",
    "model",
    "dataset",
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


def load_csv_rows(path: Path, *, required_cols: Sequence[str] | None = None) -> tuple[list[str], list[dict[str, str]]]:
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


def load_model3_issue_register(
    path: Path,
    *,
    dataset: str | None = None,
    datasets: Sequence[str] | None = None,
) -> list[dict[str, str]]:
    """Read model3_open_issues_v1.1.csv with BOM tolerance and explicit schema validation."""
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


def canonical_app_region_id(source_muscle: str) -> str:
    """Convert a canonical source muscle name into a provisional snake-case region key."""
    cleaned = re.sub(r"[^a-z0-9]+", "_", source_muscle.strip().lower()).strip("_")
    require(cleaned != "", f"Blank source muscle name: {source_muscle!r}")
    return cleaned


def classify_involvement_weight(raw_weight: Any) -> tuple[str, float]:
    """Validate and map source involvement weight (1.0=direct, 0.5=indirect) as metadata."""
    text = str(raw_weight).strip()
    require(text != "", "Blank involvement weight")
    try:
        val = float(text)
    except ValueError as exc:
        raise ValueError(f"Non-numeric involvement weight: {raw_weight!r}") from exc
    require(val in INVOLVEMENT_WEIGHTS, f"Unsupported involvement weight {val!r}; expected 1.0 or 0.5")
    return INVOLVEMENT_WEIGHTS[val], val


def resolve_set_region_involvement(
    source_involvements: Iterable[tuple[str, str]],
    region_map: dict[str, str],
) -> dict[str, str]:
    """Resolve one exercise's source muscle roles into unique app_region_id roles (direct > indirect)."""
    resolved: dict[str, str] = {}
    for source_muscle, role in source_involvements:
        require(role in {"direct", "indirect"}, f"Invalid involvement role {role!r}")
        if source_muscle not in region_map:
            continue
        app_region = region_map[source_muscle]
        prev = resolved.get(app_region)
        if prev is None or (prev == "indirect" and role == "direct"):
            resolved[app_region] = role
    return resolved


def resolve_exercise_mapping(
    app_exercise_id: str,
    *,
    mapping_config: dict[str, str | None],
    catalogue_involvements: dict[str, list[tuple[str, str]]],
    region_map: dict[str, str],
    overrides: dict[str, list[tuple[str, str]]] | None = None,
) -> tuple[dict[str, str], str]:
    """Resolve an app_exercise_id deterministically without fuzzy matching or silent guessing."""
    if overrides and app_exercise_id in overrides:
        # Overrides declare explicit (app_region_id, involvement_role) pairs with direct > indirect.
        resolved_ov: dict[str, str] = {}
        for region_id, role in overrides[app_exercise_id]:
            require(role in {"direct", "indirect"}, f"Invalid override role {role!r}")
            prev = resolved_ov.get(region_id)
            if prev is None or (prev == "indirect" and role == "direct"):
                resolved_ov[region_id] = role
        return resolved_ov, "MAPPED_OVERRIDE"

    if app_exercise_id not in mapping_config:
        return {}, "UNMAPPED_UNKNOWN_EXERCISE"

    cat_id = mapping_config[app_exercise_id]
    if not cat_id or cat_id not in catalogue_involvements:
        return {}, "UNMAPPED_NO_VOLUME"

    resolved = resolve_set_region_involvement(catalogue_involvements[cat_id], region_map)
    if not resolved:
        return {}, "UNMAPPED_NO_VOLUME"
    return resolved, "MAPPED_VOLUME"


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
    lock_prefix: str = "model3",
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
