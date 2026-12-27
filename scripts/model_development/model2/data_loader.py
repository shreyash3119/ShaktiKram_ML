"""Strict verified modeling data loaders for Model 2 published Phase D v1.0 releases.

Guarantees:
  - Enforces separate SoccerMon and PMData tracks (no pooling, no scale harmonisation).
  - Blocks REST and WEEE from modeling or evaluation loading.
  - Verifies release integrity via execution_report.json + execution_report.sha256
    and pinned file SHA-256 digests (no repeated feature engineering).
  - Enforces exact 16-predictor allowlists and rejects duplicate/ambiguous keys.
  - Preserves native target definitions, missingness, zero-withholding, and
    conflicting-observation policies.
  - Excludes participant IDs, target dates, future info, and evaluation metadata
    from the predictor allowlist.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from .protocol import (
    DESCRIPTIVE_ONLY_DATASETS,
    REPO_ROOT,
    ProtocolConfig,
    ProtocolValidationError,
    file_sha256,
    load_protocol,
)


class DataIntegrityError(ValueError):
    """Raised when a feature release fails schema, count, key, or hash validation."""


@dataclass(frozen=True)
class ReleaseManifestCheck:
    """Summary of manifest-based integrity verification for one published release."""

    track: str
    release_dir: Path
    run_id: str
    source_run_id: str
    execution_report_sha256: str
    verified_files_sha256: dict[str, str]
    status: str


@dataclass(frozen=True)
class Model2Dataset:
    """Loaded, validated single-track, single-target dataset contract.

    `frame` holds all analytical anchors (eligible and ineligible) with canonical
    metadata keys, exact 16 native predictor columns, eligibility flags, and
    target columns cleanly partitioned.

    `predictor_cols` is the exact verified 16-predictor allowlist. No identifiers,
    target dates, future info, or evaluation metadata are permitted inside it.
    """

    track: str
    target_id: str
    target_code: str
    target_role: str
    horizon_days: int
    cutoff_policy_id: str
    evidence_class: str
    predictor_cols: tuple[str, ...]
    native_scale: tuple[float, float]
    zero_semantics_established: bool
    frame: pd.DataFrame
    target_raw: pd.DataFrame
    manifest_check: ReleaseManifestCheck

    @property
    def target_col(self) -> str:
        """Canonical column holding the semantically valid target value (NaN if withheld)."""
        return "target_value"

    @property
    def feature_eligible_frame(self) -> pd.DataFrame:
        return self.frame.loc[self.frame["feature_eligible"] == 1].copy()

    @property
    def supervised_frame(self) -> pd.DataFrame:
        """Anchors eligible for supervised training/evaluation (feature & target eligible)."""
        return self.frame.loc[self.frame["modeling_eligible"] == 1].copy()

    def get_predictors_and_target(
        self, df: pd.DataFrame | None = None
    ) -> tuple[pd.DataFrame, pd.Series]:
        """Return strictly separated (X, y) from supervised rows only."""
        source = self.supervised_frame if df is None else df
        if (source["modeling_eligible"] != 1).any():
            raise DataIntegrityError(
                "Attempted to extract supervised (X, y) containing ineligible anchors."
            )
        assert_no_forbidden_predictors(self.predictor_cols)
        X = source.loc[:, list(self.predictor_cols)].copy()
        y = source[self.target_col].copy()
        return X, y

    def participant_summary(self) -> pd.DataFrame:
        """Summarize analytical anchors, eligible anchors, and labels per participant."""
        grp = self.frame.groupby("participant_id", sort=True)
        out = pd.DataFrame(
            {
                "analytical_anchors": grp.size(),
                "feature_eligible_anchors": grp["feature_eligible"].sum().astype(int),
                "target_valid_anchors": grp["target_valid"].sum().astype(int),
                "modeling_eligible_anchors": grp["modeling_eligible"].sum().astype(int),
                "zero_present_targets": grp["zero_present"].sum().astype(int),
                "conflict_targets": grp["conflict"].sum().astype(int),
                "first_anchor_date": grp["anchor_date"].min(),
                "last_anchor_date": grp["anchor_date"].max(),
            }
        )
        if "team_id" in self.frame.columns:
            out["team_id"] = grp["team_id"].first()
        return out.reset_index()


FORBIDDEN_PREDICTOR_TOKENS = (
    "participant_id",
    "player_id",
    "team_id",
    "anchor_date",
    "history_end",
    "response_date",
    "target",
    "intended_start",
    "horizon_end",
    "gap_days",
    "source_value",
    "structural_value",
    "semantic_value",
    "modeling_eligible",
    "label_eligible",
    "baseline_labeled",
    "feature_eligible",
    "cutoff_policy",
    "calculated_at",
    "availability_evidence",
    "source_file",
    "source_row",
    "conflict",
    "zero_present",
    "reason",
)


def assert_no_forbidden_predictors(cols: tuple[str, ...] | list[str]) -> None:
    """Reject any identifier, target, date, or evaluation-metadata column in predictors."""
    for col in cols:
        lower = col.lower()
        for tok in FORBIDDEN_PREDICTOR_TOKENS:
            if tok in lower:
                raise DataIntegrityError(
                    f"Forbidden metadata/target/identifier column detected in predictor allowlist: '{col}' (matched '{tok}')."
                )


def verify_release_manifest(
    track: str,
    protocol: ProtocolConfig,
    *,
    files_to_hash: tuple[str, ...],
    repo_root: Path = REPO_ROOT,
) -> ReleaseManifestCheck:
    """Verify execution_report.sha256, run IDs, and SHA-256 digests of requested release CSVs."""
    t_spec = protocol.track_spec(track)
    release_dir = (repo_root / t_spec["release_dir"]).resolve()
    report_path = release_dir / "execution_report.json"
    sha_path = release_dir / "execution_report.sha256"

    if not report_path.is_file() or not sha_path.is_file():
        raise DataIntegrityError(f"Missing execution report or checksum file in {release_dir}")

    expected_report_sha = sha_path.read_text(encoding="ascii").strip().split()[0]
    actual_report_sha = file_sha256(report_path)
    if actual_report_sha != expected_report_sha:
        raise DataIntegrityError(
            f"{track}: execution_report.json SHA-256 mismatch "
            f"(expected {expected_report_sha}, got {actual_report_sha})."
        )

    report = json.loads(report_path.read_text(encoding="utf-8-sig"))
    if report.get("dataset") != track:
        raise DataIntegrityError(f"{track}: execution_report dataset mismatch: {report.get('dataset')}")
    if report.get("run_id") != t_spec["expected_run_id"]:
        raise DataIntegrityError(
            f"{track}: run_id mismatch (expected {t_spec['expected_run_id']}, got {report.get('run_id')})."
        )
    if report.get("source_run_id") != t_spec["expected_source_run_id"]:
        raise DataIntegrityError(
            f"{track}: source_run_id mismatch (expected {t_spec['expected_source_run_id']}, got {report.get('source_run_id')})."
        )

    # Verify allowlist matches release manifest exactly
    manifest_predictors = list(report.get("predictors", []))
    expected_predictors = list(t_spec["predictor_allowlist"])
    if manifest_predictors != expected_predictors:
        raise DataIntegrityError(
            f"{track}: manifest predictor allowlist mismatch.\n"
            f"  Expected: {expected_predictors}\n  Manifest: {manifest_predictors}"
        )

    verified_hashes: dict[str, str] = {}
    outputs = report.get("outputs", {})
    for fname in files_to_hash:
        if fname not in outputs:
            raise DataIntegrityError(f"{track}: '{fname}' absent from execution_report outputs.")
        fpath = release_dir / fname
        if not fpath.is_file():
            raise DataIntegrityError(f"{track}: missing release file {fpath}")
        expected_fsha = outputs[fname]["sha256"]
        actual_fsha = file_sha256(fpath)
        if actual_fsha != expected_fsha:
            raise DataIntegrityError(
                f"{track}: SHA-256 mismatch for {fname} (expected {expected_fsha}, got {actual_fsha})."
            )
        verified_hashes[fname] = actual_fsha

    return ReleaseManifestCheck(
        track=track,
        release_dir=release_dir,
        run_id=report["run_id"],
        source_run_id=report["source_run_id"],
        execution_report_sha256=actual_report_sha,
        verified_files_sha256=verified_hashes,
        status=report.get("status", "UNKNOWN"),
    )


def _assert_unique_keys(df: pd.DataFrame, key_cols: list[str], label: str) -> None:
    if df[key_cols].isna().any().any():
        raise DataIntegrityError(f"{label}: null values found in primary key columns {key_cols}.")
    dups = int(df.duplicated(subset=key_cols, keep=False).sum())
    if dups > 0:
        raise DataIntegrityError(f"{label}: detected {dups} duplicate/ambiguous rows on key {key_cols}.")


def _extract_team_id(participant_id: str) -> str:
    prefix = str(participant_id).split("-", 1)[0]
    if prefix not in ("TeamA", "TeamB"):
        raise DataIntegrityError(f"Unexpected SoccerMon team prefix in player_id '{participant_id}'.")
    return prefix


def assert_descriptive_only_blocked(dataset_name: str) -> None:
    """Explicit guard preventing REST/WEEE from entering modeling pipelines."""
    if dataset_name in DESCRIPTIVE_ONLY_DATASETS:
        raise DataIntegrityError(
            f"Dataset '{dataset_name}' is descriptive context only (D-E11); modeling and evaluation are prohibited."
        )


def load_model2_dataset(
    track: str,
    target_id: str,
    *,
    protocol: ProtocolConfig | None = None,
    repo_root: Path = REPO_ROOT,
    verify_hashes: bool = True,
) -> Model2Dataset:
    """Load and strictly validate one (track, target_id) pair from published Phase D v1.0 releases.

    Never pools tracks, never alters published files, and strictly preserves
    native target values, missingness, zero-withholding, and conflict flags.
    """
    assert_descriptive_only_blocked(track)
    proto = protocol or load_protocol()
    t_spec = proto.track_spec(track)
    target_spec = proto.target_spec(target_id)

    feature_file = str(t_spec["feature_table"])
    target_file = str(target_spec["target_file"])
    coverage_file = "coverage_eligibility.csv"

    if verify_hashes:
        manifest_check = verify_release_manifest(
            track,
            proto,
            files_to_hash=(feature_file, target_file, coverage_file),
            repo_root=repo_root,
        )
    else:
        release_dir = (repo_root / t_spec["release_dir"]).resolve()
        manifest_check = ReleaseManifestCheck(
            track=track,
            release_dir=release_dir,
            run_id=t_spec["expected_run_id"],
            source_run_id=t_spec["expected_source_run_id"],
            execution_report_sha256="SKIPPED",
            verified_files_sha256={},
            status="UNHASHED_FAST_LOAD",
        )

    release_dir = manifest_check.release_dir
    pid_col = str(t_spec["participant_id_col"])
    anchor_col = str(t_spec["anchor_date_col"])
    hist_col = str(t_spec["history_end_col"])
    policy_id = str(t_spec["expected_cutoff_policy_id"])
    allowlist = tuple(str(c) for c in t_spec["predictor_allowlist"])
    assert_no_forbidden_predictors(allowlist)

    # Load feature table
    feat_df = pd.read_csv(release_dir / feature_file, low_memory=False)
    required_feat_cols = [pid_col, anchor_col, "cutoff_policy_id", hist_col, *allowlist]
    missing_feat = [c for c in required_feat_cols if c not in feat_df.columns]
    if missing_feat:
        raise DataIntegrityError(f"{track}/{feature_file}: missing columns {missing_feat}")
    _assert_unique_keys(feat_df, [pid_col, anchor_col, "cutoff_policy_id"], f"{track}/{feature_file}")
    if set(feat_df["cutoff_policy_id"].unique()) != {policy_id}:
        raise DataIntegrityError(
            f"{track}/{feature_file}: unexpected cutoff_policy_id values {feat_df['cutoff_policy_id'].unique()}"
        )

    # Load baseline feature eligibility from coverage_eligibility.csv
    cov_df = pd.read_csv(release_dir / coverage_file, low_memory=False)
    cov_base = cov_df.loc[cov_df["definition_id"] == "baseline"].copy()
    _assert_unique_keys(cov_base, [pid_col, anchor_col, "cutoff_policy_id"], f"{track}/{coverage_file}[baseline]")
    if track == "PMData":
        cov_elig = cov_base[[pid_col, anchor_col, "structural_eligible", "semantic_eligible", "reason"]].rename(
            columns={
                "structural_eligible": "feature_structural_eligible",
                "semantic_eligible": "feature_eligible",
                "reason": "feature_eligibility_reason",
            }
        )
    else:
        cov_elig = cov_base[[pid_col, anchor_col, "eligible", "reason"]].rename(
            columns={
                "eligible": "feature_eligible",
                "reason": "feature_eligibility_reason",
            }
        )
        cov_elig["feature_structural_eligible"] = cov_elig["feature_eligible"]

    # Load target table (all analytical anchors preserved)
    tgt_raw = pd.read_csv(release_dir / target_file, low_memory=False)
    _assert_unique_keys(tgt_raw, [pid_col, anchor_col, "target_id"], f"{track}/{target_file}")
    if set(tgt_raw["target_id"].unique()) != {target_id}:
        raise DataIntegrityError(
            f"{track}/{target_file}: unexpected target_id values {tgt_raw['target_id'].unique()}"
        )

    # Strictly merge 1:1 on (participant, anchor_date)
    merged = feat_df[[pid_col, anchor_col, "cutoff_policy_id", hist_col, *allowlist]].merge(
        cov_elig, on=[pid_col, anchor_col], how="inner", validate="one_to_one"
    )
    if len(merged) != len(feat_df):
        raise DataIntegrityError(
            f"{track}: feature/coverage 1:1 merge changed cardinality ({len(feat_df)} -> {len(merged)})."
        )

    if track == "PMData":
        tgt_sub = tgt_raw[
            [
                pid_col,
                anchor_col,
                "target_id",
                "intended_start",
                "horizon_end",
                "response_date",
                "gap_days",
                "structural_value",
                "semantic_value",
                "zero_present",
                "conflict",
                "structural_valid",
                "semantic_valid",
                "structural_baseline_labeled",
                "modeling_eligible",
                "reason",
            ]
        ].rename(
            columns={
                "semantic_value": "target_value",
                "structural_value": "target_structural_value",
                "semantic_valid": "target_valid",
                "structural_valid": "target_structural_valid",
                "reason": "target_reason",
            }
        )
    else:
        tgt_sub = tgt_raw[
            [
                pid_col,
                anchor_col,
                "target_id",
                "intended_start",
                "horizon_end",
                "response_date",
                "gap_days",
                "source_value",
                "label_eligible",
                "baseline_labeled",
                "reason",
            ]
        ].rename(
            columns={
                "source_value": "target_value",
                "label_eligible": "target_valid",
                "baseline_labeled": "modeling_eligible",
                "reason": "target_reason",
            }
        )
        tgt_sub["target_structural_value"] = tgt_sub["target_value"]
        tgt_sub["target_structural_valid"] = tgt_sub["target_valid"]
        tgt_sub["structural_baseline_labeled"] = tgt_sub["modeling_eligible"]
        tgt_sub["zero_present"] = (tgt_sub["target_value"] == 0).astype(int)
        tgt_sub["conflict"] = 0

    frame = merged.merge(tgt_sub, on=[pid_col, anchor_col], how="inner", validate="one_to_one")
    if len(frame) != len(feat_df):
        raise DataIntegrityError(
            f"{track}/{target_id}: feature/target 1:1 merge changed cardinality ({len(feat_df)} -> {len(frame)})."
        )

    # Standardize metadata key names while leaving the 16 predictor columns untouched
    frame = frame.rename(
        columns={
            pid_col: "participant_id",
            anchor_col: "anchor_date",
            hist_col: "history_end",
        }
    )

    # Enforce strict eligibility intersection invariant: modeling_eligible == feature_eligible & target_valid
    computed_elig = ((frame["feature_eligible"] == 1) & (frame["target_valid"] == 1)).astype(int)
    if not (computed_elig == frame["modeling_eligible"].astype(int)).all():
        n_bad = int((computed_elig != frame["modeling_eligible"].astype(int)).sum())
        raise DataIntegrityError(
            f"{track}/{target_id}: eligibility intersection mismatch on {n_bad} rows "
            "(modeling_eligible must equal feature_eligible & target_valid)."
        )

    # Ensure predictors are strictly numeric float64 preserving NaNs
    for col in allowlist:
        frame[col] = pd.to_numeric(frame[col], errors="raise").astype("float64")
    frame["target_value"] = pd.to_numeric(frame["target_value"], errors="raise").astype("float64")
    frame["target_structural_value"] = pd.to_numeric(
        frame["target_structural_value"], errors="raise"
    ).astype("float64")

    # Enforce exact ISO date sorting for determinism
    frame = frame.sort_values(["participant_id", "anchor_date"], kind="mergesort").reset_index(drop=True)
    _assert_unique_keys(frame, ["participant_id", "anchor_date"], f"{track}/{target_id}[frame]")

    # Verify target counts and participant/team counts match verified v1.0 release
    n_participants = int(frame["participant_id"].nunique())
    if n_participants != int(t_spec["expected_participants"]):
        raise DataIntegrityError(
            f"{track}: participant count mismatch (expected {t_spec['expected_participants']}, got {n_participants})."
        )
    if len(frame) != int(t_spec["expected_analytical_anchors"]):
        raise DataIntegrityError(
            f"{track}: anchor count mismatch (expected {t_spec['expected_analytical_anchors']}, got {len(frame)})."
        )
    n_feat_elig = int((frame["feature_eligible"] == 1).sum())
    if n_feat_elig != int(t_spec["expected_feature_eligible_anchors"]):
        raise DataIntegrityError(
            f"{track}: feature-eligible anchor mismatch "
            f"(expected {t_spec['expected_feature_eligible_anchors']}, got {n_feat_elig})."
        )
    expected_labeled = int(t_spec["expected_eligible_labeled_anchors"][target_id])
    got_labeled = int((frame["modeling_eligible"] == 1).sum())
    if got_labeled != expected_labeled:
        raise DataIntegrityError(
            f"{track}/{target_id}: eligible labeled anchor mismatch "
            f"(expected {expected_labeled}, got {got_labeled})."
        )

    # Verify team counts for SoccerMon
    if track == "SoccerMon":
        frame["team_id"] = frame["participant_id"].map(_extract_team_id)
        team_counts = frame.groupby("team_id")["participant_id"].nunique().to_dict()
        expected_teams = dict(t_spec["expected_teams"])
        if team_counts != expected_teams:
            raise DataIntegrityError(
                f"SoccerMon team participant count mismatch (expected {expected_teams}, got {team_counts})."
            )

    scale_meta = t_spec.get("scale_semantics", {}).get(target_id, {})
    native_scale_raw = scale_meta.get("native_scale", [float("nan"), float("nan")])
    native_scale = (float(native_scale_raw[0]), float(native_scale_raw[1]))
    zero_established = bool(scale_meta.get("zero_semantics_established", True))

    return Model2Dataset(
        track=track,
        target_id=target_id,
        target_code=str(target_spec["code"]),
        target_role=str(target_spec["role"]),
        horizon_days=int(target_spec["horizon_days"]),
        cutoff_policy_id=policy_id,
        evidence_class=str(t_spec["evidence_class"]),
        predictor_cols=allowlist,
        native_scale=native_scale,
        zero_semantics_established=zero_established,
        frame=frame,
        target_raw=tgt_raw,
        manifest_check=manifest_check,
    )


def describe_descriptive_only_releases(
    protocol: ProtocolConfig | None = None,
    repo_root: Path = REPO_ROOT,
) -> list[dict[str, Any]]:
    """Verify REST/WEEE descriptive-only manifest presence without loading modeling data."""
    proto = protocol or load_protocol()
    results = []
    for entry in proto.raw["descriptive_context_only"]["datasets"]:
        rel_dir = (repo_root / entry["release_dir"]).resolve()
        manifest_path = rel_dir / "release_manifest.json"
        sha_path = rel_dir / "release_manifest.sha256"
        ok = False
        run_id = None
        if manifest_path.is_file() and sha_path.is_file():
            exp = sha_path.read_text(encoding="ascii").strip().split()[0]
            ok = file_sha256(manifest_path) == exp
            run_id = json.loads(manifest_path.read_text(encoding="utf-8-sig")).get("run_id")
        results.append(
            {
                "dataset": entry["dataset"],
                "allowed_use": entry["allowed_use"],
                "modeling_allowed": False,
                "evaluation_allowed": False,
                "manifest_sha256_valid": ok,
                "run_id": run_id,
            }
        )
    return results
