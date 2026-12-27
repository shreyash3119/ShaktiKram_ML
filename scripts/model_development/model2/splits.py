"""V1, V2, and V3 evaluation split infrastructure for Model 2 Phase E.

Design invariants:
  - V1 (Unseen-participant): zero participant overlap between outer train and test;
    for SoccerMon leave-team-out sensitivities, zero team overlap. Held-out
    participant history may feed causal personal-history baselines/features later
    (E2.2), never population model fitting or preprocessing.
  - V2 (Chronological known-participant): explicit anchor_date, history_end, and
    response/horizon semantics preventing off-by-one errors.
      * Primary purge: training label horizon (t_train + h) < test window start
        (t_test - L), where L = max(max_approved_lookback, max_b2_window).
        With L=28 and h=1 (O1/O2), purge = 29 intermediate days, min anchor
        separation = 30 calendar days.
      * Minimal-gap sensitivity: training label horizon (t_train + h) <= first test
        cutoff (t_test - lag_days). With D-1 (lag=1) and h=1, min separation = 2
        calendar days (1 intermediate day).
    Training-partition-only preprocessing enforced downstream.
  - V3 (Prospective personalization): population training strictly excludes the
    evaluation participant; personal history counts accumulate prospectively with
    zero retrospective fitting. No S2 adaptation or residual calibration is done here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

import numpy as np
import pandas as pd

from .data_loader import Model2Dataset
from .history import CausalHistoryStore
from .protocol import ProtocolConfig, load_protocol


class SplitLeakageError(AssertionError):
    """Raised immediately when any split violates participant or temporal isolation."""


@dataclass(frozen=True)
class EvaluationSplit:
    """Immutable specification of one train/test partition using integer row indices.

    Indices refer to row positions in the supplied `frame` (typically `dataset.supervised_frame`).
    """

    split_id: str
    regime: Literal["V1", "V1_team_sensitivity", "V2", "V3"]
    track: str
    target_id: str
    scheme: str
    fold_index: int
    repeat_index: int
    train_idx: np.ndarray
    test_idx: np.ndarray
    train_participants: tuple[str, ...]
    test_participants: tuple[str, ...]
    exclusions: dict[str, int] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def n_train(self) -> int:
        return int(len(self.train_idx))

    @property
    def n_test(self) -> int:
        return int(len(self.test_idx))


def _shuffled_group_folds(
    groups: list[str],
    n_folds: int,
    seed: int,
) -> list[tuple[tuple[str, ...], tuple[str, ...]]]:
    """Deterministically partition unique group IDs into `n_folds` balanced folds."""
    unique_groups = sorted(set(groups))
    if n_folds < 2 or n_folds > len(unique_groups):
        raise ValueError(
            f"n_folds={n_folds} invalid for {len(unique_groups)} unique participants."
        )
    rng = np.random.default_rng(seed)
    ordered = list(unique_groups)
    rng.shuffle(ordered)
    buckets = [ordered[i::n_folds] for i in range(n_folds)]
    folds: list[tuple[tuple[str, ...], tuple[str, ...]]] = []
    for i in range(n_folds):
        test_g = tuple(sorted(buckets[i]))
        test_set = set(test_g)
        train_g = tuple(sorted(g for g in unique_groups if g not in test_set))
        folds.append((train_g, test_g))
    return folds


def assert_zero_participant_overlap(split: EvaluationSplit) -> None:
    overlap = set(split.train_participants) & set(split.test_participants)
    if overlap:
        raise SplitLeakageError(
            f"{split.split_id}: participant overlap detected between train and test: {sorted(overlap)[:5]}"
        )
    idx_overlap = np.intersect1d(split.train_idx, split.test_idx)
    if len(idx_overlap) > 0:
        raise SplitLeakageError(
            f"{split.split_id}: row index overlap detected ({len(idx_overlap)} rows)."
        )


def _split_from_participants(
    df: pd.DataFrame,
    *,
    split_id: str,
    regime: Literal["V1", "V1_team_sensitivity"],
    track: str,
    target_id: str,
    scheme: str,
    fold_index: int,
    repeat_index: int,
    train_groups: tuple[str, ...],
    test_groups: tuple[str, ...],
    metadata: dict[str, Any] | None = None,
) -> EvaluationSplit:
    train_set = set(train_groups)
    test_set = set(test_groups)
    pids = df["participant_id"].to_numpy()
    train_idx = np.flatnonzero(np.isin(pids, list(train_set)))
    test_idx = np.flatnonzero(np.isin(pids, list(test_set)))

    split = EvaluationSplit(
        split_id=split_id,
        regime=regime,
        track=track,
        target_id=target_id,
        scheme=scheme,
        fold_index=fold_index,
        repeat_index=repeat_index,
        train_idx=train_idx,
        test_idx=test_idx,
        train_participants=train_groups,
        test_participants=test_groups,
        exclusions={"participants_excluded_from_train": len(test_groups)},
        metadata=dict(metadata or {}),
    )
    assert_zero_participant_overlap(split)
    return split


def generate_v1_outer_splits(
    dataset: Model2Dataset,
    *,
    frame: pd.DataFrame | None = None,
    protocol: ProtocolConfig | None = None,
    n_outer_folds: int | None = None,
    n_repeats: int | None = None,
    seed: int | None = None,
    include_team_sensitivities: bool = True,
) -> list[EvaluationSplit]:
    """Generate deterministic V1 outer splits for SoccerMon or PMData.

    SoccerMon: repeated participant-grouped K-fold + leave-TeamA-out / leave-TeamB-out.
    PMData: 16-fold leave-one-participant-out (LOPO).
    """
    proto = protocol or load_protocol()
    df = dataset.supervised_frame if frame is None else frame.reset_index(drop=True)
    v1_cfg = proto.raw["evaluation_splits"]["v1_unseen_participant"][dataset.track]
    base_seed = int(v1_cfg["seed"] if seed is None else seed)
    unique_pids = sorted(df["participant_id"].unique())
    splits: list[EvaluationSplit] = []

    if dataset.track == "PMData":
        if n_outer_folds is not None and n_outer_folds != len(unique_pids):
            raise ValueError(
                f"PMData V1 requires leave-one-participant-out ({len(unique_pids)} folds), got {n_outer_folds}."
            )
        for fold_idx, held_out in enumerate(unique_pids):
            train_g = tuple(p for p in unique_pids if p != held_out)
            test_g = (held_out,)
            splits.append(
                _split_from_participants(
                    df,
                    split_id=f"V1_PMData_{dataset.target_id}_lopo_f{fold_idx:02d}_{held_out}",
                    regime="V1",
                    track=dataset.track,
                    target_id=dataset.target_id,
                    scheme="leave_one_participant_out",
                    fold_index=fold_idx,
                    repeat_index=0,
                    train_groups=train_g,
                    test_groups=test_g,
                    metadata={"seed": base_seed, "held_out_participant": held_out},
                )
            )
        return splits

    # SoccerMon: repeated participant-grouped K-fold
    k = int(v1_cfg["n_outer_folds"] if n_outer_folds is None else n_outer_folds)
    reps = int(v1_cfg["n_repeats"] if n_repeats is None else n_repeats)
    if reps < 1:
        raise ValueError(f"n_repeats must be >= 1, got {reps}.")

    for rep in range(reps):
        rep_seed = base_seed + rep * 1009
        folds = _shuffled_group_folds(unique_pids, k, rep_seed)
        for fold_idx, (train_g, test_g) in enumerate(folds):
            splits.append(
                _split_from_participants(
                    df,
                    split_id=f"V1_SoccerMon_{dataset.target_id}_gkf{k}_r{rep}_f{fold_idx}",
                    regime="V1",
                    track=dataset.track,
                    target_id=dataset.target_id,
                    scheme="grouped_kfold_by_participant",
                    fold_index=fold_idx,
                    repeat_index=rep,
                    train_groups=train_g,
                    test_groups=test_g,
                    metadata={"seed": rep_seed, "n_outer_folds": k, "n_repeats": reps},
                )
            )

    if include_team_sensitivities:
        if "team_id" not in df.columns:
            raise SplitLeakageError("SoccerMon frame missing required 'team_id' column for leave-team-out.")
        pid_to_team = df.groupby("participant_id")["team_id"].first().to_dict()
        for held_team in ("TeamA", "TeamB"):
            test_g = tuple(sorted(p for p in unique_pids if pid_to_team[p] == held_team))
            train_g = tuple(sorted(p for p in unique_pids if pid_to_team[p] != held_team))
            if not test_g or not train_g:
                raise SplitLeakageError(f"Empty train or test partition for leave_{held_team}_out.")
            sp = _split_from_participants(
                df,
                split_id=f"V1_SoccerMon_{dataset.target_id}_leave_{held_team}_out",
                regime="V1_team_sensitivity",
                track=dataset.track,
                target_id=dataset.target_id,
                scheme=f"leave_{held_team}_out",
                fold_index=0 if held_team == "TeamA" else 1,
                repeat_index=0,
                train_groups=train_g,
                test_groups=test_g,
                metadata={"held_out_team": held_team, "seed": base_seed},
            )
            train_teams = {pid_to_team[p] for p in sp.train_participants}
            test_teams = {pid_to_team[p] for p in sp.test_participants}
            if train_teams & test_teams:
                raise SplitLeakageError(f"{sp.split_id}: team overlap detected.")
            splits.append(sp)

    return splits


def generate_v1_inner_splits(
    outer_split: EvaluationSplit,
    df: pd.DataFrame,
    *,
    protocol: ProtocolConfig | None = None,
    n_inner_folds: int | None = None,
    seed: int | None = None,
) -> list[EvaluationSplit]:
    """Generate nested participant-grouped inner splits strictly within `outer_split.train_idx`."""
    proto = protocol or load_protocol()
    v1_cfg = proto.raw["evaluation_splits"]["v1_unseen_participant"][outer_split.track]
    k_in = int(v1_cfg["n_inner_folds"] if n_inner_folds is None else n_inner_folds)
    inner_seed = int(
        (v1_cfg["seed"] + 10007 + outer_split.repeat_index * 97 + outer_split.fold_index * 13)
        if seed is None
        else seed
    )

    outer_train_df = df.iloc[outer_split.train_idx]
    train_pids = sorted(outer_train_df["participant_id"].unique())
    outer_test_set = set(outer_split.test_participants)
    if set(train_pids) & outer_test_set:
        raise SplitLeakageError(f"{outer_split.split_id}: outer test participant inside inner pool.")

    folds = _shuffled_group_folds(train_pids, k_in, inner_seed)
    inner_splits: list[EvaluationSplit] = []
    pids_arr = df["participant_id"].to_numpy()
    outer_train_mask = np.zeros(len(df), dtype=bool)
    outer_train_mask[outer_split.train_idx] = True

    for idx, (in_train_g, in_val_g) in enumerate(folds):
        in_train_idx = np.flatnonzero(outer_train_mask & np.isin(pids_arr, list(in_train_g)))
        in_val_idx = np.flatnonzero(outer_train_mask & np.isin(pids_arr, list(in_val_g)))
        sp = EvaluationSplit(
            split_id=f"{outer_split.split_id}__inner_f{idx}",
            regime=outer_split.regime,
            track=outer_split.track,
            target_id=outer_split.target_id,
            scheme="nested_grouped_inner_kfold",
            fold_index=idx,
            repeat_index=outer_split.repeat_index,
            train_idx=in_train_idx,
            test_idx=in_val_idx,
            train_participants=in_train_g,
            test_participants=in_val_g,
            metadata={"outer_split_id": outer_split.split_id, "seed": inner_seed},
        )
        assert_zero_participant_overlap(sp)
        if set(sp.train_participants) & outer_test_set or set(sp.test_participants) & outer_test_set:
            raise SplitLeakageError(f"{sp.split_id}: outer test participant leaked into inner split.")
        inner_splits.append(sp)
    return inner_splits


def assert_v2_chronological_and_purge(
    split: EvaluationSplit,
    df: pd.DataFrame,
    *,
    horizon_days: int,
    lag_days: int,
    min_anchor_separation_days: int,
    purge_mode: Literal["primary", "minimal_gap"],
) -> dict[str, Any]:
    """Verify strict chronological ordering, purge boundary, and label availability.

    Checks per participant present in both train and test:
      - max(train_anchor_date) + min_anchor_separation_days <= min(test_anchor_date)
      - max(train_label_date) <= min(test_history_end)  (ALWAYS required!)
      - If response_date is available in `df`, also verifies max(train response_date)
        <= min(test_history_end) across every participant.
    """
    train_df = df.iloc[split.train_idx]
    test_df = df.iloc[split.test_idx]
    if len(train_df) == 0 or len(test_df) == 0:
        raise SplitLeakageError(f"{split.split_id}: empty train or test partition.")

    train_dates = pd.to_datetime(train_df["anchor_date"]).dt.date
    test_dates = pd.to_datetime(test_df["anchor_date"]).dt.date
    train_max_anchor = train_dates.max()
    test_min_anchor = test_dates.min()

    # Global cutoff check
    if train_max_anchor >= test_min_anchor:
        raise SplitLeakageError(
            f"{split.split_id}: chronological violation — max train anchor {train_max_anchor} "
            f">= min test anchor {test_min_anchor}."
        )

    actual_sep = (test_min_anchor - train_max_anchor).days
    if actual_sep < min_anchor_separation_days:
        raise SplitLeakageError(
            f"{split.split_id} [{purge_mode}]: anchor separation {actual_sep} days "
            f"< required minimum {min_anchor_separation_days} days."
        )

    # Label availability guard: NO training label may be unavailable at first test prediction time
    first_test_cutoff = test_min_anchor - timedelta(days=lag_days)
    latest_intended_train_label = train_max_anchor + timedelta(days=horizon_days)
    if latest_intended_train_label > first_test_cutoff:
        raise SplitLeakageError(
            f"{split.split_id} [{purge_mode}]: unavailable training label leaked! "
            f"latest intended train label {latest_intended_train_label} > first test cutoff {first_test_cutoff}."
        )

    if "response_date" in train_df.columns and train_df["response_date"].notna().any():
        max_resp = pd.to_datetime(train_df["response_date"].dropna()).dt.date.max()
        if max_resp > first_test_cutoff:
            raise SplitLeakageError(
                f"{split.split_id} [{purge_mode}]: actual training response_date {max_resp} "
                f"> first test cutoff {first_test_cutoff}."
            )

    # Track whether causal lookback window overlap occurs (legitimate under minimal_gap, NOT leakage)
    test_lookback_start = test_min_anchor - timedelta(days=28)
    causal_window_overlap = latest_intended_train_label >= test_lookback_start
    if purge_mode == "primary" and causal_window_overlap:
        raise SplitLeakageError(
            f"{split.split_id} [primary]: unexpected lookback overlap "
            f"(latest train label {latest_intended_train_label} >= test lookback start {test_lookback_start})."
        )

    return {
        "train_max_anchor_date": str(train_max_anchor),
        "test_min_anchor_date": str(test_min_anchor),
        "first_test_cutoff_date": str(first_test_cutoff),
        "latest_intended_train_label_date": str(latest_intended_train_label),
        "actual_anchor_separation_days": actual_sep,
        "actual_intermediate_days_purged": actual_sep - 1,
        "causal_lookback_window_overlap": bool(causal_window_overlap),
        "label_availability_leakage": False,
    }


def generate_v2_chronological_splits(
    dataset: Model2Dataset,
    *,
    frame: pd.DataFrame | None = None,
    protocol: ProtocolConfig | None = None,
    purge_mode: Literal["primary", "minimal_gap"] = "primary",
    availability: Literal["D_minus_1", "D_minus_2"] = "D_minus_1",
    b2_max_window_days: int | None = None,
    mode: Literal["holdout", "expanding"] = "holdout",
    test_fraction: float | None = None,
    n_expanding_folds: int | None = None,
) -> list[EvaluationSplit]:
    """Generate V2 chronological splits using a global calendar boundary across known participants.

    Uses exact anchor/cutoff/horizon semantics from `protocol.v2_purge_spec(...)`.
    Purged intermediate anchors are explicitly counted in `exclusions["purged_anchors"]`.
    """
    proto = protocol or load_protocol()
    df = dataset.supervised_frame if frame is None else frame.reset_index(drop=True)
    purge_spec = proto.v2_purge_spec(
        dataset.target_id,
        availability=availability,
        b2_max_window_days=b2_max_window_days,
    )
    if purge_mode == "primary":
        min_sep = purge_spec["primary_min_anchor_separation_days"]
        inter_days = purge_spec["primary_purge_intermediate_days"]
    elif purge_mode == "minimal_gap":
        min_sep = purge_spec["minimal_gap_min_anchor_separation_days"]
        inter_days = purge_spec["minimal_gap_intermediate_days"]
    else:
        raise ValueError(f"Unknown purge_mode '{purge_mode}'. Expected 'primary' or 'minimal_gap'.")

    v2_cfg = proto.raw["evaluation_splits"]["v2_chronological"]
    frac = float(v2_cfg["test_fraction"] if test_fraction is None else test_fraction)
    if not (0.05 <= frac <= 0.5):
        raise ValueError(f"test_fraction must be in [0.05, 0.5], got {frac}.")

    anchor_dates = pd.to_datetime(df["anchor_date"]).dt.date
    unique_dates = sorted(anchor_dates.unique())
    if len(unique_dates) < min_sep + 2:
        raise ValueError(
            f"Insufficient date span ({len(unique_dates)} dates) for V2 {purge_mode} separation ({min_sep} days)."
        )

    # Determine test start cutoffs
    cutoffs: list[tuple[date, date | None]] = []
    if mode == "holdout":
        test_start_idx = max(1, int(round(len(unique_dates) * (1.0 - frac))))
        cutoffs.append((unique_dates[test_start_idx], None))
    elif mode == "expanding":
        n_folds = int(v2_cfg["n_expanding_folds"] if n_expanding_folds is None else n_expanding_folds)
        if n_folds < 1:
            raise ValueError(f"n_expanding_folds must be >= 1, got {n_folds}.")
        # Reserve earliest (1 - n_folds * block_frac) or ~50% for initial training
        total = len(unique_dates)
        block = max(1, int(total * frac / max(n_folds, 1)))
        first_test_start = total - n_folds * block
        if first_test_start <= min_sep:
            raise ValueError("Insufficient early calendar dates for expanding V2 folds with purge.")
        for f in range(n_folds):
            s_idx = first_test_start + f * block
            e_date = unique_dates[s_idx + block - 1] if f < n_folds - 1 else None
            cutoffs.append((unique_dates[s_idx], e_date))
    else:
        raise ValueError(f"Unknown V2 mode '{mode}'. Expected 'holdout' or 'expanding'.")

    splits: list[EvaluationSplit] = []
    for f_idx, (test_start, test_end) in enumerate(cutoffs):
        max_train_date = test_start - timedelta(days=min_sep)
        train_mask = (anchor_dates <= max_train_date).to_numpy()
        if test_end is None:
            test_mask = (anchor_dates >= test_start).to_numpy()
        else:
            test_mask = ((anchor_dates >= test_start) & (anchor_dates <= test_end)).to_numpy()
        purged_mask = ((anchor_dates > max_train_date) & (anchor_dates < test_start)).to_numpy()

        train_idx = np.flatnonzero(train_mask)
        test_idx = np.flatnonzero(test_mask)
        train_pids = tuple(sorted(df.iloc[train_idx]["participant_id"].unique()))
        test_pids = tuple(sorted(df.iloc[test_idx]["participant_id"].unique()))

        split = EvaluationSplit(
            split_id=f"V2_{dataset.track}_{dataset.target_id}_{mode}_{purge_mode}_{availability}_f{f_idx}",
            regime="V2",
            track=dataset.track,
            target_id=dataset.target_id,
            scheme=f"chronological_{mode}_{purge_mode}",
            fold_index=f_idx,
            repeat_index=0,
            train_idx=train_idx,
            test_idx=test_idx,
            train_participants=train_pids,
            test_participants=test_pids,
            exclusions={
                "purged_anchors": int(purged_mask.sum()),
                "test_participants_unseen_in_train": len(set(test_pids) - set(train_pids)),
            },
            metadata={
                "availability": availability,
                "purge_mode": purge_mode,
                "requested_intermediate_purge_days": inter_days,
                "requested_min_anchor_separation_days": min_sep,
                "effective_lookback_days": purge_spec["effective_lookback_days"],
                "horizon_days": purge_spec["horizon_days"],
                "lag_days": purge_spec["lag_days"],
                "test_start_date": str(test_start),
                "test_end_date": str(test_end) if test_end else str(unique_dates[-1]),
                "max_allowed_train_anchor_date": str(max_train_date),
                "distinction_note": (
                    "Causal lookback window overlap in minimal_gap is legitimate and NOT leakage; "
                    "leakage would require unavailable training labels or non-causal statistics."
                ),
            },
        )
        audit = assert_v2_chronological_and_purge(
            split,
            df,
            horizon_days=purge_spec["horizon_days"],
            lag_days=purge_spec["lag_days"],
            min_anchor_separation_days=min_sep,
            purge_mode=purge_mode,
        )
        split.metadata.update(audit)
        splits.append(split)

    return splits


@dataclass(frozen=True)
class V3ParticipantTrajectory:
    """Prospective evaluation trajectory for one held-out participant (V3).

    Populates causal personal history lengths ONLY. No personalized model fitting,
    residual calibration, or S2 adaptation occurs in E2.1.
    """

    split_id: str
    track: str
    target_id: str
    evaluation_participant: str
    availability: Literal["D_minus_1", "D_minus_2"]
    population_train_idx: np.ndarray
    evaluation_idx: np.ndarray
    population_train_participants: tuple[str, ...]
    anchor_dates: tuple[str, ...]
    history_cutoffs: tuple[str, ...]
    available_history_counts: np.ndarray
    history_strata: tuple[str, ...]
    s0_support_status: tuple[str, ...]
    metadata: dict[str, Any] = field(default_factory=dict)


def _assign_history_stratum(count: int, grid: tuple[int, ...]) -> str:
    """Bucket a prospective history length into deterministic configurable strata."""
    sorted_g = tuple(sorted(set(grid)))
    if not sorted_g:
        return "unstratified"
    if count < sorted_g[0]:
        return f"<{sorted_g[0]}"
    for lo, hi in zip(sorted_g[:-1], sorted_g[1:]):
        if lo <= count < hi:
            return f"[{lo},{hi})"
    return f">={sorted_g[-1]}"


def generate_v3_prospective_trajectories(
    dataset: Model2Dataset,
    history_store: CausalHistoryStore,
    *,
    frame: pd.DataFrame | None = None,
    availability: Literal["D_minus_1", "D_minus_2"] = "D_minus_1",
    history_grid: tuple[int, ...] = (0, 7, 14, 28, 56, 84),
    min_evaluated_s0_history: int = 1,
) -> list[V3ParticipantTrajectory]:
    """Generate V3 prospective personalization evaluation infrastructure.

    Guarantees:
      - Population training rows strictly exclude the evaluation participant.
      - Each evaluation anchor records strictly causal personal history count
        at cutoff = anchor_date - lag_days (D-1 or D-2).
      - Below `min_evaluated_s0_history`, `s0_support_status` is set to
        `'abstain_insufficient_history'` (B3 may be displayed as descriptive
        population-typical reference only, never as an unsupported personal prediction).
    """
    lag_days = 1 if availability == "D_minus_1" else (2 if availability == "D_minus_2" else 0)
    if lag_days == 0:
        raise ValueError(f"Unsupported availability '{availability}'.")
    if min_evaluated_s0_history < 1:
        raise ValueError("min_evaluated_s0_history must be >= 1.")

    df = dataset.supervised_frame if frame is None else frame.reset_index(drop=True)
    pids = df["participant_id"].to_numpy()
    unique_pids = sorted(df["participant_id"].unique())
    trajectories: list[V3ParticipantTrajectory] = []

    for eval_pid in unique_pids:
        pop_train_idx = np.flatnonzero(pids != eval_pid)
        eval_idx = np.flatnonzero(pids == eval_pid)
        eval_sub = df.iloc[eval_idx]
        # Verify deterministic chronological ordering within participant
        a_dates = list(eval_sub["anchor_date"].astype(str))
        if a_dates != sorted(a_dates):
            order = np.argsort(np.array(a_dates, dtype=str), kind="mergesort")
            eval_idx = eval_idx[order]
            eval_sub = df.iloc[eval_idx]
            a_dates = list(eval_sub["anchor_date"].astype(str))

        pop_pids = tuple(sorted(set(unique_pids) - {eval_pid}))
        if eval_pid in pop_pids:
            raise SplitLeakageError(f"V3 leakage: evaluation participant {eval_pid} inside population pool.")

        cutoffs: list[str] = []
        counts: list[int] = []
        strata: list[str] = []
        s0_status: list[str] = []
        prev_count = -1
        for a_str in a_dates:
            a_date = date.fromisoformat(a_str)
            cutoff = a_date - timedelta(days=lag_days)
            if cutoff >= a_date:
                raise SplitLeakageError(f"V3 cutoff {cutoff} not strictly before anchor {a_date}.")
            hist = history_store.get_expanding(eval_pid, cutoff, max_date_guard=cutoff)
            c = hist.count
            if c < prev_count:
                raise SplitLeakageError(f"V3 prospective history decreased for {eval_pid} on {a_str}.")
            prev_count = c
            cutoffs.append(cutoff.isoformat())
            counts.append(c)
            strata.append(_assign_history_stratum(c, history_grid))
            if c < min_evaluated_s0_history:
                s0_status.append("abstain_insufficient_history")
            else:
                s0_status.append("within_evaluated_support")

        trajectories.append(
            V3ParticipantTrajectory(
                split_id=f"V3_{dataset.track}_{dataset.target_id}_{availability}_{eval_pid}",
                track=dataset.track,
                target_id=dataset.target_id,
                evaluation_participant=eval_pid,
                availability=availability,
                population_train_idx=pop_train_idx,
                evaluation_idx=eval_idx,
                population_train_participants=pop_pids,
                anchor_dates=tuple(a_dates),
                history_cutoffs=tuple(cutoffs),
                available_history_counts=np.array(counts, dtype=int),
                history_strata=tuple(strata),
                s0_support_status=tuple(s0_status),
                metadata={
                    "history_grid": list(history_grid),
                    "history_grid_status": "configurable_example_pending_pre_e3_freeze",
                    "min_evaluated_s0_history": min_evaluated_s0_history,
                    "s0_b3_display_policy": "descriptive_population_typical_only_not_personal_prediction",
                    "retrospective_full_history_fit_allowed": False,
                    "s2_adaptation_implemented": False,
                    "lag_days": lag_days,
                },
            )
        )

    return trajectories
