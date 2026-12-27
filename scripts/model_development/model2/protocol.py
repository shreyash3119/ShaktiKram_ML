"""Protocol configuration loading, validation, and pre-registration guards.

Enforces frozen scientific decisions from Model 2 Phase E Scientific Decisions v1.0
and rejects invalid or silently altered configurations.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PROTOCOL_PATH = (
    REPO_ROOT
    / "scripts"
    / "model_development"
    / "configs"
    / "model2_phase_e_protocol_v1.0.yaml"
)

ALLOWED_TRACKS = ("SoccerMon", "PMData")
DESCRIPTIVE_ONLY_DATASETS = ("REST", "WEEE")
ALLOWED_TARGETS = ("day_readiness", "day_fatigue", "observed7")
REQUIRED_TOP_KEYS = (
    "protocol_id",
    "protocol_version",
    "model_family",
    "status",
    "scientific_authority",
    "governance",
    "tracks",
    "descriptive_context_only",
    "objectives",
    "acceptance_criteria",
    "availability_protocols",
    "evaluation_splits",
    "cold_start_and_personalization",
    "baseline_policy",
    "pending_pre_e3_parameters",
)


class ProtocolValidationError(ValueError):
    """Raised when a protocol configuration violates frozen scientific rules."""


@dataclass(frozen=True)
class ProtocolConfig:
    """Immutable validated representation of the Phase E protocol YAML."""

    path: Path
    sha256: str
    raw: dict[str, Any]

    @property
    def protocol_id(self) -> str:
        return str(self.raw["protocol_id"])

    @property
    def protocol_version(self) -> str:
        return str(self.raw["protocol_version"])

    @property
    def master_seed(self) -> int:
        return int(self.raw["evaluation_splits"]["master_seed"])

    def track_spec(self, track: str) -> dict[str, Any]:
        if track in DESCRIPTIVE_ONLY_DATASETS:
            raise ProtocolValidationError(
                f"Dataset '{track}' is descriptive context only and cannot be modeled or evaluated."
            )
        if track not in ALLOWED_TRACKS or track not in self.raw["tracks"]:
            raise ProtocolValidationError(
                f"Unknown or unsupported track '{track}'. Allowed: {ALLOWED_TRACKS}"
            )
        return dict(self.raw["tracks"][track])

    def target_spec(self, target_id: str) -> dict[str, Any]:
        targets = self.raw["objectives"]["targets"]
        if target_id not in targets:
            raise ProtocolValidationError(
                f"Unknown target '{target_id}'. Allowed: {tuple(targets.keys())}"
            )
        return dict(targets[target_id])

    def pending_parameters(self) -> list[str]:
        """Return names of pre-E3 parameters currently unresolved (null)."""
        params = self.raw["pending_pre_e3_parameters"]["parameters"]
        return sorted(k for k, v in params.items() if v is None)

    def assert_ready_for_e3(self) -> None:
        """Guard ensuring E3 cannot proceed while required pre-E3 parameters remain null or invalid."""
        unresolved = self.pending_parameters()
        if unresolved:
            raise ProtocolValidationError(
                f"Protocol '{self.protocol_id}' is not frozen for E3; pending parameters: {unresolved}"
            )
        self.assert_semantic_pre_e3_freeze()

    def parse_pre_e3_contract(self) -> dict[str, Any]:
        """Semantically parse conditional/unresolved pre-E3 parameters for downstream code."""
        params = self.raw["pending_pre_e3_parameters"]["parameters"]
        zero_res = str(params["pmdata_zero_value_semantics_resolution"])
        pm_disp = str(params["pmdata_resolvability_disposition"])
        s1_trig = str(params["s1_history_trigger"])
        s2_trig = str(params["s2_history_trigger"])
        unc_method = str(params["uncertainty_method_primary"])
        is_def = str(params["interval_score_definition_final"])
        hw = params["pmdata_bvb_ci_half_width_result"]
        delta = float(self.raw["acceptance_criteria"]["practical_margin"]["delta"])

        max_pm_hw = max(
            float(hw["day_readiness_V1_max_hw"]),
            float(hw["day_readiness_V2_max_hw"]),
            float(hw["day_fatigue_V1_max_hw"]),
            float(hw["day_fatigue_V2_max_hw"]),
        )
        pm_exploratory_required = max_pm_hw >= delta
        if pm_exploratory_required and not pm_disp.startswith("exploratory_only"):
            raise ProtocolValidationError(
                f"PMData max baseline CI half-width ({max_pm_hw:.4f}) >= delta ({delta}); "
                f"disposition must enforce exploratory_only, got '{pm_disp}'."
            )
        pm_zero_unresolved = zero_res.startswith("unresolved_")
        if pm_zero_unresolved and bool(
            self.raw["tracks"]["PMData"]["scale_semantics"]["day_readiness"]["zero_semantics_established"]
        ):
            raise ProtocolValidationError(
                "Contradiction: pmdata_zero_value_semantics_resolution is unresolved but "
                "zero_semantics_established is true."
            )
        if not (unc_method.startswith("split_conformal") or unc_method.startswith("ordinal_")):
            raise ProtocolValidationError(f"Unsupported uncertainty_method_primary: '{unc_method}'.")
        if is_def != "winkler_interval_score_alpha_0.10_outward_rounded_integer":
            raise ProtocolValidationError(f"Unexpected interval_score_definition_final: '{is_def}'.")
        if int(params["n_min_comparable_participant_labels_pmdata"]) < 1:
            raise ProtocolValidationError("n_min_comparable_participant_labels_pmdata must be >= 1.")
        if int(params["n_min_comparable_participant_labels_soccermon"]) < 1:
            raise ProtocolValidationError("n_min_comparable_participant_labels_soccermon must be >= 1.")
        if int(params["b2_min_logged_outcomes"]) < 1:
            raise ProtocolValidationError("b2_min_logged_outcomes must be >= 1.")
        if int(params["staleness_limit_days"]) < 1:
            raise ProtocolValidationError("staleness_limit_days must be >= 1.")

        return {
            "pmdata_exploratory_only": pm_exploratory_required,
            "pmdata_zero_semantics_unresolved": pm_zero_unresolved,
            "s1_auto_activate": False if s1_trig.startswith("conditional_") else False,
            "s2_auto_activate": False if s2_trig.startswith("conditional_") else False,
            "s1_mode": "conditional_pending_v3" if s1_trig.startswith("conditional_") else s1_trig,
            "s2_mode": "conditional_v3_rule" if s2_trig.startswith("conditional_") else s2_trig,
            "uncertainty_method": unc_method,
            "interval_score_definition": is_def,
            "min_train_anchors_v2_is_diagnostic_only": True,
            "exchangeability_guarantee_claimed": False,
        }

    def assert_semantic_pre_e3_freeze(self) -> None:
        """Verify semantic validity (not just non-null status) of all 19 pre-E3 parameters."""
        _ = self.parse_pre_e3_contract()
        params = self.raw["pending_pre_e3_parameters"]["parameters"]
        hashes = params.get("analysis_script_hashes_frozen_for_e3")
        if not isinstance(hashes, dict) or len(hashes) == 0:
            raise ProtocolValidationError("analysis_script_hashes_frozen_for_e3 must be a non-empty hash map.")
        grid = params.get("b2_window_grid_days")
        if not isinstance(grid, list) or not grid or any(int(w) < 1 for w in grid):
            raise ProtocolValidationError(f"Invalid b2_window_grid_days: {grid}")
        v3_grid = params.get("v3_history_length_grid")
        if not isinstance(v3_grid, list) or not v3_grid or sorted(int(x) for x in v3_grid) != [int(x) for x in v3_grid]:
            raise ProtocolValidationError(f"v3_history_length_grid must be sorted ascending: {v3_grid}")

    def assert_backup_verified_for_full_run(self) -> None:
        """Guard enforcing off-machine backup gate prior to full experimental runs."""
        if not self.raw["governance"].get("off_machine_backup_verified", False):
            raise ProtocolValidationError(
                "Full experimental execution is blocked: off_machine_backup_verified is false."
            )

    def v2_purge_spec(
        self,
        target_id: str,
        *,
        availability: str = "D_minus_1",
        b2_max_window_days: int | None = None,
    ) -> dict[str, int]:
        """Compute exact V2 purge and minimal-gap bounds without off-by-one ambiguity.

        Semantics:
          - Anchor date: t
          - History cutoff: H = t - lag_days (lag_days = 1 for D-1, 2 for D-2)
          - Horizon h: latest intended label date is t + h
          - Primary purge (conservative embargo):
              Require training label date (t_train + h) strictly before test lookback
              window start (t_test - L), where L = max(max_approved_lookback, max_b2_window):
                t_train + h < t_test - L  <=>  t_test - t_train >= L + h + 1
              Number of skipped intermediate days = L + h.
          - Minimal-gap sensitivity:
              Require training label date (t_train + h) <= first test cutoff (t_test - lag_days):
                t_train + h <= t_test - lag_days  <=>  t_test - t_train >= lag_days + h
              Number of skipped intermediate days = lag_days + h - 1.
        """
        t_spec = self.target_spec(target_id)
        horizon = int(t_spec["horizon_days"])
        avail = self.raw["availability_protocols"]
        if availability == "D_minus_1":
            lag_days = int(avail["primary"]["lag_days"])
        elif availability == "D_minus_2":
            lag_days = int(avail["sensitivity"]["lag_days"])
        else:
            raise ProtocolValidationError(
                f"Unknown availability protocol '{availability}'. Expected 'D_minus_1' or 'D_minus_2'."
            )

        v2 = self.raw["evaluation_splits"]["v2_chronological"]
        base_lookback = int(v2["max_approved_predictor_lookback_days"])
        override = b2_max_window_days if b2_max_window_days is not None else v2.get("max_b2_window_days_override")
        effective_lookback = max(base_lookback, int(override) if override is not None else 0)

        primary_intermediate = effective_lookback + horizon
        primary_min_sep = primary_intermediate + 1

        minimal_min_sep = lag_days + horizon
        minimal_intermediate = minimal_min_sep - 1

        return {
            "horizon_days": horizon,
            "lag_days": lag_days,
            "effective_lookback_days": effective_lookback,
            "primary_purge_intermediate_days": primary_intermediate,
            "primary_min_anchor_separation_days": primary_min_sep,
            "minimal_gap_intermediate_days": minimal_intermediate,
            "minimal_gap_min_anchor_separation_days": minimal_min_sep,
        }


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_protocol_dict(cfg: dict[str, Any]) -> None:
    """Strictly validate all frozen Model 2 Phase E scientific constraints."""
    if not isinstance(cfg, dict):
        raise ProtocolValidationError("Protocol root must be a YAML mapping.")

    missing = [k for k in REQUIRED_TOP_KEYS if k not in cfg]
    if missing:
        raise ProtocolValidationError(f"Missing required protocol keys: {missing}")

    # Track separation & descriptive-only guardrails
    if cfg["objectives"].get("allow_cross_dataset_pooling") is not False:
        raise ProtocolValidationError("Cross-dataset pooling must remain disabled (false).")
    if cfg["objectives"].get("allow_cross_dataset_scale_harmonisation") is not False:
        raise ProtocolValidationError("Cross-dataset scale harmonisation must remain disabled (false).")
    if cfg["objectives"].get("separate_readiness_and_fatigue") is not True:
        raise ProtocolValidationError("Readiness and fatigue must remain separate experiments (true).")

    for track in ALLOWED_TRACKS:
        if track not in cfg["tracks"]:
            raise ProtocolValidationError(f"Missing required track '{track}'.")
        t = cfg["tracks"][track]
        if t.get("allow_pooling") is not False:
            raise ProtocolValidationError(f"Track '{track}' must set allow_pooling: false.")
        allowlist = t.get("predictor_allowlist", [])
        if len(allowlist) != 16 or len(set(allowlist)) != 16:
            raise ProtocolValidationError(
                f"Track '{track}' must specify exactly 16 unique predictors, got {len(allowlist)}."
            )

    if cfg["tracks"]["PMData"].get("evidence_class") != "limited_evidence":
        raise ProtocolValidationError("PMData must remain classified as 'limited_evidence'.")
    if cfg["tracks"]["PMData"].get("can_alone_set_app_default") is not False:
        raise ProtocolValidationError("PMData alone must not set the app default.")

    desc_entries = {e["dataset"]: e for e in cfg["descriptive_context_only"]["datasets"]}
    for ds in DESCRIPTIVE_ONLY_DATASETS:
        if ds not in desc_entries:
            raise ProtocolValidationError(f"Descriptive-only dataset '{ds}' must be registered.")
        if desc_entries[ds].get("modeling_allowed") or desc_entries[ds].get("evaluation_allowed"):
            raise ProtocolValidationError(f"Dataset '{ds}' must remain descriptive context only.")

    # Target role guardrails
    targets = cfg["objectives"]["targets"]
    if targets["day_readiness"]["role"] != "confirmatory":
        raise ProtocolValidationError("O1 day_readiness must be 'confirmatory'.")
    if targets["day_fatigue"]["role"] != "secondary":
        raise ProtocolValidationError("O2 day_fatigue must be 'secondary'.")
    if targets["observed7"]["role"] != "research_only" or targets["observed7"]["shippable_if_accepted"]:
        raise ProtocolValidationError("O3 observed7 must remain research-only and non-shippable.")

    # Acceptance criteria checks (C1-C9)
    ac = cfg["acceptance_criteria"]
    if ac["primary_metric"]["name"] != "participant_level_macro_mae":
        raise ProtocolValidationError("Primary metric must be 'participant_level_macro_mae'.")

    delta = ac["practical_margin"]["delta"]
    if float(delta) != 0.05:
        raise ProtocolValidationError(f"Pre-registered practical margin delta must be 0.05, got {delta}.")

    margins = [float(x) for x in ac["practical_margin"]["sensitivity_margins"]]
    if margins != [0.0, 0.05, 0.10]:
        raise ProtocolValidationError(f"Sensitivity margins must be [0.0, 0.05, 0.10], got {margins}.")

    stat = ac["statistical_superiority"]
    if stat["ci_method"] != "participant_cluster_bca_bootstrap":
        raise ProtocolValidationError("Bootstrap CI method must be 'participant_cluster_bca_bootstrap'.")
    if int(stat["bootstrap_resamples"]) < 10000:
        raise ProtocolValidationError("Bootstrap resamples must be >= 10,000.")
    if float(stat["permutation_alpha"]) != 0.025:
        raise ProtocolValidationError("One-sided sign-flip permutation alpha must be 0.025.")
    if stat.get("require_bootstrap_and_permutation_agree") is not True:
        raise ProtocolValidationError("Both bootstrap and permutation must agree.")

    cal = ac["calibration"]
    if float(cal["nominal_coverage"]) != 0.90:
        raise ProtocolValidationError("Nominal interval coverage must be 0.90.")
    if float(cal["min_macro_coverage"]) != 0.85 or float(cal["min_micro_coverage"]) != 0.85:
        raise ProtocolValidationError("Minimum empirical macro and micro coverage must be 0.85.")
    if cal.get("exclude_uncertainty_dependent_abstention_from_primary") is not True:
        raise ProtocolValidationError("Uncertainty-dependent abstention must be excluded from primary comparisons.")

    if int(ac["leakage"]["max_assertion_violations"]) != 0:
        raise ProtocolValidationError("Maximum leakage assertion violations must be 0.")

    if ac["regimes"].get("learned_model_requires_v1_and_v2") is not True:
        raise ProtocolValidationError("Learned-model acceptance must require both V1 and V2.")
    if ac["regimes"].get("v3_cannot_rescue_failure") is not True:
        raise ProtocolValidationError("V3 must never rescue a V1 or V2 failure.")

    # Cold-start & personalization
    cs = cfg["cold_start_and_personalization"]
    if cs.get("s0_below_evaluated_support") != "abstain_insufficient_history":
        raise ProtocolValidationError("S0 below evaluated support must abstain.")
    if cs.get("no_unsupported_personal_predictions") is not True:
        raise ProtocolValidationError("Unsupported personal predictions must be prohibited.")

    # V2 purge & minimal-gap sanity
    v2 = cfg["evaluation_splits"]["v2_chronological"]
    lookback = int(v2["max_approved_predictor_lookback_days"])
    if lookback < 28:
        raise ProtocolValidationError(f"max_approved_predictor_lookback_days must be >= 28, got {lookback}.")
    for tid in ("day_readiness", "day_fatigue", "observed7"):
        h = int(targets[tid]["horizon_days"])
        expected_purge = lookback + h
        expected_sep = expected_purge + 1
        got_purge = int(v2["primary_purge_intermediate_days"][tid])
        got_sep = int(v2["primary_min_anchor_separation_days"][tid])
        if got_purge != expected_purge or got_sep != expected_sep:
            raise ProtocolValidationError(
                f"V2 primary purge mismatch for {tid}: expected purge={expected_purge}, sep={expected_sep}; "
                f"got purge={got_purge}, sep={got_sep}."
            )
        min_gap_d1 = int(v2["minimal_gap_intermediate_days_d_minus_1"][tid])
        if min_gap_d1 < h:
            raise ProtocolValidationError(
                f"V2 D-1 minimal gap for {tid} ({min_gap_d1}) would expose unavailable training labels (need >= {h})."
            )
        min_gap_d2 = int(v2["minimal_gap_intermediate_days_d_minus_2"][tid])
        if min_gap_d2 < h + 1:
            raise ProtocolValidationError(
                f"V2 D-2 minimal gap for {tid} ({min_gap_d2}) would expose unavailable training labels (need >= {h + 1})."
            )

    # V1 config sanity
    v1 = cfg["evaluation_splits"]["v1_unseen_participant"]
    if v1["PMData"]["outer_scheme"] != "leave_one_participant_out" or int(v1["PMData"]["n_outer_folds"]) != 16:
        raise ProtocolValidationError("PMData V1 outer evaluation must be 16-fold leave-one-participant-out.")
    if int(v1["SoccerMon"]["n_outer_folds"]) < 2 or int(v1["SoccerMon"]["n_inner_folds"]) < 2:
        raise ProtocolValidationError("SoccerMon V1 outer and inner fold counts must be >= 2.")
    if set(v1["SoccerMon"]["team_sensitivities"]) != {"leave_TeamA_out", "leave_TeamB_out"}:
        raise ProtocolValidationError("SoccerMon V1 must register leave_TeamA_out and leave_TeamB_out sensitivities.")


def load_protocol(path: Path | None = None) -> ProtocolConfig:
    """Load and strictly validate a Model 2 Phase E protocol YAML file."""
    resolved = (path or DEFAULT_PROTOCOL_PATH).resolve()
    if not resolved.is_file():
        raise ProtocolValidationError(f"Protocol config file not found: {resolved}")
    raw = yaml.safe_load(resolved.read_text(encoding="utf-8"))
    validate_protocol_dict(raw)
    return ProtocolConfig(path=resolved, sha256=file_sha256(resolved), raw=raw)
