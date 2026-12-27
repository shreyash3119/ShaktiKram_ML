"""Conservative D-2 availability sensitivity reconstruction from Phase C daily inputs.

Rebuilds all 16 Group A predictors, feature ages, rolling session windows,
training recency, coverage metadata, and baseline feature eligibility under a
conservative cutoff H = D - lag_days (lag_days=2 for D-2; lag_days=1 reproduces
Phase D v1.0 exactly for verification).

Key invariants:
  - Preserves the original prediction anchor `D` and target dates/labels untouched.
  - Reconstructs wellness & session features directly from Phase C daily records
    using exact Phase D conflict-withholding and PMData ambiguous-zero policies.
  - Does NOT merely shift completed Phase D feature rows or mask age-zero values.
  - Never writes to or alters published Phase D releases.
  - Does NOT assume historical reporting timestamps are known.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd

from .data_loader import DataIntegrityError, Model2Dataset
from .protocol import REPO_ROOT

PMDATA_METRICS = (
    "readiness",
    "fatigue",
    "soreness",
    "mood",
    "stress",
    "sleep_quality",
    "sleep_duration_h",
)
SOCCERMON_METRICS = (
    "readiness",
    "fatigue",
    "soreness",
    "mood",
    "stress",
    "sleep_quality",
    "sleep_duration",
)


@dataclass(frozen=True)
class ReconstructedFeatureResult:
    """Output container for reconstructed features (kept separate from Phase D v1.0)."""

    track: str
    lag_days: int
    availability_id: str
    age_convention: Literal["from_cutoff", "from_d_minus_1"]
    cutoff_policy_id: str
    predictor_cols: tuple[str, ...]
    features: pd.DataFrame
    eligibility_summary: dict[str, int]
    limitations: tuple[str, ...]


def _parse_decimal(raw: str) -> Decimal | None:
    text = raw.strip()
    if not text:
        return None
    try:
        val = Decimal(text)
    except InvalidOperation as exc:
        raise DataIntegrityError(f"Invalid numeric wellness value {raw!r}") from exc
    if not val.is_finite():
        raise DataIntegrityError(f"Non-finite wellness value {raw!r}")
    return val


def _load_pmdata_phase_c_indexed(
    processed_dir: Path,
) -> tuple[
    dict[str, dict[str, dict[date, tuple[float | None, bool, bool]]]],
    dict[str, list[date]],
    dict[str, tuple[date, date]],
]:
    """Load PMData Phase C daily wellness and session dates with exact Phase D semantics.

    Returns:
      - wellness[pid][metric][day] = (semantic_value_or_None, structural_valid, semantic_valid)
      - session_dates[pid] = sorted list of distinct UTC session dates
      - spans[pid] = (first_wellness_date, last_wellness_date)
    """
    w_df = pd.read_csv(processed_dir / "pmdata_daily_wellness.csv", dtype=str, keep_default_na=False)
    s_df = pd.read_csv(processed_dir / "pmdata_session_rpe.csv", dtype=str, keep_default_na=False)

    raw_cells: dict[str, dict[date, dict[str, set[Decimal]]]] = defaultdict(
        lambda: defaultdict(lambda: {m: set() for m in PMDATA_METRICS})
    )
    for row in w_df.to_dict(orient="records"):
        pid = row["participant_id"]
        ts = row["effective_time_frame"]
        if not ts.endswith("Z"):
            raise DataIntegrityError(f"PMData wellness timestamp missing UTC Z: {ts}")
        d = date.fromisoformat(ts[:10])
        bucket = raw_cells[pid][d]
        for m in PMDATA_METRICS:
            val = _parse_decimal(row[m])
            if val is not None:
                bucket[m].add(val)

    wellness: dict[str, dict[str, dict[date, tuple[float | None, bool, bool]]]] = {}
    spans: dict[str, tuple[date, date]] = {}
    for pid, day_map in raw_cells.items():
        dates_sorted = sorted(day_map.keys())
        spans[pid] = (dates_sorted[0], dates_sorted[-1])
        m_map: dict[str, dict[date, tuple[float | None, bool, bool]]] = {
            m: {} for m in PMDATA_METRICS
        }
        for d, metrics_dict in day_map.items():
            for m in PMDATA_METRICS:
                vals = metrics_dict[m]
                if not vals:
                    continue
                struct_ok = len(vals) == 1
                sem_ok = struct_ok and (Decimal(0) not in vals)
                val_f = float(next(iter(vals))) if sem_ok else None
                m_map[m][d] = (val_f, struct_ok, sem_ok)
        wellness[pid] = m_map

    session_sets: dict[str, set[date]] = defaultdict(set)
    for row in s_df.to_dict(orient="records"):
        ts = row["end_date_time"]
        if not ts.endswith("Z"):
            raise DataIntegrityError(f"PMData session timestamp missing UTC Z: {ts}")
        session_sets[row["participant_id"]].add(date.fromisoformat(ts[:10]))
    session_dates = {pid: sorted(ds) for pid, ds in session_sets.items()}

    return wellness, session_dates, spans


def _load_soccermon_phase_c_indexed(
    processed_dir: Path,
) -> tuple[
    dict[str, dict[str, dict[date, tuple[float | None, bool, bool]]]],
    dict[str, list[date]],
    dict[str, tuple[date, date]],
]:
    """Load SoccerMon Phase C daily wellness and session dates with exact Phase D semantics."""
    w_df = pd.read_csv(processed_dir / "soccermon_daily_wellness.csv", dtype=str, keep_default_na=False)
    s_df = pd.read_csv(processed_dir / "soccermon_session_records.csv", dtype=str, keep_default_na=False)

    wellness: dict[str, dict[str, dict[date, tuple[float | None, bool, bool]]]] = defaultdict(
        lambda: {m: {} for m in SOCCERMON_METRICS}
    )
    players: set[str] = set()
    for row in w_df.itertuples(index=False):
        pid = row.player_id
        players.add(pid)
        m = row.metric_name
        raw_val = row.metric_value.strip()
        if not raw_val:
            continue
        d = date.fromisoformat(row.date_parsed)
        val_f = float(raw_val)
        if d in wellness[pid][m]:
            raise DataIntegrityError(f"Duplicate SoccerMon wellness key ({pid}, {m}, {d}).")
        wellness[pid][m][d] = (val_f, True, True)

    # SoccerMon analytical grid is fixed 2020-01-01 through 2021-12-31 (anchors 2020-01-01..2021-12-30)
    spans = {pid: (date(2020, 1, 1), date(2021, 12, 31)) for pid in players}

    session_sets: dict[str, set[date]] = defaultdict(set)
    for row in s_df.itertuples(index=False):
        session_sets[row.player_id].add(date.fromisoformat(row.date_parsed))
    session_dates = {pid: sorted(ds) for pid, ds in session_sets.items()}

    return wellness, session_dates, spans


def reconstruct_features_for_lag(
    track: str,
    *,
    lag_days: int = 2,
    age_convention: Literal["from_cutoff", "from_d_minus_1"] = "from_cutoff",
    processed_dir: Path | None = None,
    repo_root: Path = REPO_ROOT,
    participants_subset: set[str] | None = None,
) -> ReconstructedFeatureResult:
    """Reconstruct all 16 Group A predictors and baseline eligibility for a given lag.

    Parameters
    ----------
    track : {"PMData", "SoccerMon"}
        Independent dataset track.
    lag_days : int
        Availability lag in calendar days (`1` reproduces Phase D v1.0; `2` is
        the conservative D-2 availability sensitivity).
    age_convention : {"from_cutoff", "from_d_minus_1"}
        - "from_cutoff": age = (D - lag_days) - selected_date (mirrors Phase D formula
          relative to the lagged cutoff H = D - lag_days; values remain in 0..6 for wellness
          and 0..27 for recency28).
        - "from_d_minus_1": age = (D - 1) - selected_date (expresses extra staleness
          relative to the primary D-1 boundary; values shift by +1 for D-2).
    """
    if lag_days not in (1, 2):
        raise ValueError(f"lag_days must be 1 (D-1) or 2 (D-2), got {lag_days}.")
    if age_convention not in ("from_cutoff", "from_d_minus_1"):
        raise ValueError(f"Unsupported age_convention '{age_convention}'.")

    if processed_dir is None:
        processed_dir = repo_root / "datasets" / "recovery_performance" / "processed" / track

    if track == "PMData":
        metrics = PMDATA_METRICS
        policy_id = f"pmdata_utc_D_minus_{lag_days}"
        wellness, session_dates, spans = _load_pmdata_phase_c_indexed(processed_dir)
    elif track == "SoccerMon":
        metrics = SOCCERMON_METRICS
        policy_id = f"soc_calendar_D_minus_{lag_days}"
        wellness, session_dates, spans = _load_soccermon_phase_c_indexed(processed_dir)
    else:
        raise DataIntegrityError(f"Unsupported track for D-2 reconstruction: {track}")

    predictor_cols = tuple(
        [f"{prefix}_{m}" for m in metrics for prefix in ("last", "age")]
        + ["logged_days7", "recency28"]
    )
    one_day = timedelta(days=1)

    rows: list[dict[str, object]] = []
    n_anchors = 0
    n_struct_elig = 0
    n_sem_elig = 0
    n_abstain = 0
    n_partial_week = 0

    for pid in sorted(spans.keys()):
        if participants_subset is not None and pid not in participants_subset:
            continue
        first_d, last_d = spans[pid]
        p_well = wellness[pid]
        p_well_dates = {m: sorted(p_well[m].keys()) for m in metrics}
        p_well_struct_dates = {
            m: [d for d in p_well_dates[m] if p_well[m][d][1]] for m in metrics
        }
        p_well_sem_dates = {
            m: [d for d in p_well_dates[m] if p_well[m][d][2]] for m in metrics
        }
        p_sess = session_dates.get(pid, [])

        # Preserve the exact original anchor grid: first_d through last_d - 1
        d = first_d
        end_anchor = last_d - one_day
        while d <= end_anchor:
            n_anchors += 1
            cutoff = d - timedelta(days=lag_days)
            age_ref = cutoff if age_convention == "from_cutoff" else (d - one_day)
            w7_start = cutoff - timedelta(days=6)
            w28_start = cutoff - timedelta(days=27)

            # Full 7-day in-span check relative to cutoff window [cutoff-6, cutoff]:
            # requires w7_start >= first_d (for lag_days=1, identical to (d - first_d).days >= 7)
            full_w7 = w7_start >= first_d
            if not full_w7:
                n_partial_week += 1

            rec: dict[str, object] = {
                "participant_id": pid,
                "anchor_date": d.isoformat(),
                "history_end": cutoff.isoformat(),
                "cutoff_policy_id": policy_id,
                "lag_days": lag_days,
                "age_convention": age_convention,
                "partial_window_7d": int(not full_w7),
            }

            any_struct = False
            any_sem = False
            metric_sem_days_total = 0
            for m in metrics:
                sd_list = p_well_struct_dates[m]
                sr = bisect_right(sd_list, cutoff)
                sl = bisect_left(sd_list, w7_start)
                if sr > sl:
                    any_struct = True

                ed_list = p_well_sem_dates[m]
                er = bisect_right(ed_list, cutoff)
                el = bisect_left(ed_list, w7_start)
                if er > el:
                    any_sem = True
                    metric_sem_days_total += (er - el)
                    sel_d = ed_list[er - 1]
                    val = p_well[m][sel_d][0]
                    rec[f"last_{m}"] = val
                    rec[f"age_{m}"] = float((age_ref - sel_d).days)
                else:
                    rec[f"last_{m}"] = np.nan
                    rec[f"age_{m}"] = np.nan

            # Session windows over [cutoff-6, cutoff] and [cutoff-27, cutoff]
            sess_r = bisect_right(p_sess, cutoff)
            sess_l7 = bisect_left(p_sess, w7_start)
            sess_l28 = bisect_left(p_sess, w28_start)
            n_logged_7 = sess_r - sess_l7
            n_logged_28 = sess_r - sess_l28

            rec["logged_days7"] = float(n_logged_7) if full_w7 else np.nan
            if n_logged_28 > 0:
                latest_sess = p_sess[sess_r - 1]
                rec["recency28"] = float((age_ref - latest_sess).days)
            else:
                rec["recency28"] = np.nan

            rec["feature_structural_eligible"] = int(any_struct)
            rec["feature_eligible"] = int(any_sem)
            rec["semantic_metric_days_in_window"] = metric_sem_days_total
            rec["feature_eligibility_reason"] = (
                "eligible"
                if any_sem
                else (
                    "abstain_no_qualifying_wellness"
                    if track == "PMData"
                    else "abstain_no_recent_wellness"
                )
            )
            if any_struct:
                n_struct_elig += 1
            if any_sem:
                n_sem_elig += 1
            else:
                n_abstain += 1

            rows.append(rec)
            d += one_day

    out_df = pd.DataFrame(rows)
    for col in predictor_cols:
        out_df[col] = pd.to_numeric(out_df[col], errors="raise").astype("float64")

    limitations = (
        "Actual historical reporting timestamps are unknown; D-2 emulates a conservative 1-day lag.",
        "D-2 sensitivity does not change C1-C9 accept/reject class; it conditions product freshness claims.",
        "PMData wellness zero-value semantics remain unresolved; ambiguous zeros remain withheld.",
        "All 16 Group A predictors are reconstructable from Phase C daily wellness and session records; "
        "Group B/C/wearable predictors are excluded from the v1.0 allowlist.",
    )
    return ReconstructedFeatureResult(
        track=track,
        lag_days=lag_days,
        availability_id=f"D_minus_{lag_days}",
        age_convention=age_convention,
        cutoff_policy_id=policy_id,
        predictor_cols=predictor_cols,
        features=out_df,
        eligibility_summary={
            "analytical_anchors": n_anchors,
            "feature_structural_eligible": n_struct_elig,
            "feature_eligible": n_sem_elig,
            "abstentions": n_abstain,
            "partial_window_7d_anchors": n_partial_week,
        },
        limitations=limitations,
    )


def attach_original_targets(
    reconstructed: ReconstructedFeatureResult,
    dataset: Model2Dataset,
) -> pd.DataFrame:
    """Attach original prediction anchor targets and recompute modeling eligibility.

    Preserves the exact original anchor_date, target_date (`response_date`),
    native target values, zero/conflict flags, and target validity from the
    published Phase D target table, while replacing features and
    `feature_eligible` with the reconstructed D-2 values.
    """
    if reconstructed.track != dataset.track:
        raise DataIntegrityError(
            f"Track mismatch: reconstructed={reconstructed.track}, dataset={dataset.track}."
        )
    target_cols = [
        "participant_id",
        "anchor_date",
        "target_id",
        "intended_start",
        "horizon_end",
        "response_date",
        "gap_days",
        "target_value",
        "target_structural_value",
        "target_valid",
        "target_structural_valid",
        "zero_present",
        "conflict",
        "target_reason",
    ]
    if "team_id" in dataset.frame.columns:
        target_cols.append("team_id")

    merged = reconstructed.features.merge(
        dataset.frame[target_cols],
        on=["participant_id", "anchor_date"],
        how="inner",
        validate="one_to_one",
    )
    if len(merged) != len(reconstructed.features):
        raise DataIntegrityError(
            f"D-2 anchor/target merge changed row count ({len(reconstructed.features)} -> {len(merged)})."
        )
    merged["modeling_eligible"] = (
        (merged["feature_eligible"] == 1) & (merged["target_valid"] == 1)
    ).astype(int)
    return merged.sort_values(["participant_id", "anchor_date"], kind="mergesort").reset_index(drop=True)
