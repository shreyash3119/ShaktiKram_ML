"""Causal historical observation access contract for Model 2 (B0–B3 & V3).

Enforces:
  - Strictly participant-specific history.
  - Dataset-specific target semantics (separate tracks; no harmonisation).
  - Inclusion of ALL valid, causally available responses — including those on
    anchors that were NOT themselves eligible supervised training anchors.
  - Conflict and ambiguous-zero withholding (never returned as valid observations;
    withheld entries remain auditable separately).
  - Strict observation availability cutoff (observation_date <= cutoff_date).
  - Deterministic chronological ordering (observation_date ascending).
  - Support for expanding and calendar-window retrieval.

Note: This module provides the causal data-access contract only. It does NOT
implement B0–B3 prediction algorithms (deferred to E2.2).
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

import pandas as pd

from .data_loader import DataIntegrityError, Model2Dataset
from .protocol import REPO_ROOT


@dataclass(frozen=True)
class HistoricalObservation:
    """One participant-day response record with explicit causal validity flags."""

    observation_date: date
    value: float | None
    structural_valid: bool
    semantic_valid: bool
    zero_present: bool
    conflict: bool
    reason: str


@dataclass(frozen=True)
class HistoryWindowResult:
    """Result of querying a participant's causal history up to a cutoff date."""

    track: str
    target_id: str
    participant_id: str
    cutoff_date: date
    window_start: date | None
    window_days: int | None
    observations: tuple[HistoricalObservation, ...]

    @property
    def values(self) -> tuple[float, ...]:
        return tuple(o.value for o in self.observations if o.value is not None)

    @property
    def dates(self) -> tuple[date, ...]:
        return tuple(o.observation_date for o in self.observations)

    @property
    def count(self) -> int:
        return len(self.observations)


def _parse_iso_date(value: str | date) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _parse_optional_float(raw: str | float | None) -> float | None:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    text = str(raw).strip()
    if not text:
        return None
    return float(text)


class CausalHistoryStore:
    """Immutable, indexed store of participant-specific daily target observations.

    Supports both:
      - `from_dataset(...)`: built from verified Phase D v1.0 target tables
        (all rows with a non-null `response_date`, regardless of baseline feature
        eligibility). For O1/O2 this captures every response from `first_date + 1`
        through `last_date`.
      - `from_phase_c_daily(...)`: built directly from Phase C daily wellness
        inputs using exact Phase D conflict/zero rules (additionally captures the
        very first wellness day per participant, which cannot be a D+1 target of
        an earlier anchor inside the release span).
    """

    def __init__(
        self,
        *,
        track: str,
        target_id: str,
        source_mode: Literal["phase_d_target_table", "phase_c_daily_wellness", "in_memory"],
        observations_by_participant: dict[str, list[HistoricalObservation]],
        withheld_by_participant: dict[str, list[HistoricalObservation]] | None = None,
    ) -> None:
        self.track = track
        self.target_id = target_id
        self.source_mode = source_mode
        self._valid: dict[str, tuple[HistoricalObservation, ...]] = {}
        self._valid_dates: dict[str, list[date]] = {}
        self._withheld: dict[str, tuple[HistoricalObservation, ...]] = {}
        self._withheld_dates: dict[str, list[date]] = {}

        for pid, items in sorted(observations_by_participant.items()):
            ordered = sorted(items, key=lambda o: o.observation_date)
            seen: set[date] = set()
            for obs in ordered:
                if obs.observation_date in seen:
                    raise DataIntegrityError(
                        f"Duplicate valid observation for {track}/{target_id}/{pid} on {obs.observation_date}."
                    )
                if not obs.semantic_valid or obs.conflict or obs.value is None:
                    raise DataIntegrityError(
                        f"Invalid/withheld observation entered valid history for {pid} on {obs.observation_date}: {obs}"
                    )
                seen.add(obs.observation_date)
            self._valid[pid] = tuple(ordered)
            self._valid_dates[pid] = [o.observation_date for o in ordered]

        withheld_src = withheld_by_participant or {}
        for pid, items in sorted(withheld_src.items()):
            ordered = sorted(items, key=lambda o: o.observation_date)
            self._withheld[pid] = tuple(ordered)
            self._withheld_dates[pid] = [o.observation_date for o in ordered]

    @property
    def participants(self) -> tuple[str, ...]:
        return tuple(sorted(set(self._valid.keys()) | set(self._withheld.keys())))

    def total_valid_observations(self) -> int:
        return sum(len(v) for v in self._valid.values())

    def total_withheld_observations(self) -> int:
        return sum(len(v) for v in self._withheld.values())

    def get_expanding(
        self,
        participant_id: str,
        cutoff_date: str | date,
        *,
        max_date_guard: str | date | None = None,
    ) -> HistoryWindowResult:
        """Retrieve all valid observations for `participant_id` with date <= `cutoff_date`."""
        cutoff = _parse_iso_date(cutoff_date)
        if max_date_guard is not None:
            guard = _parse_iso_date(max_date_guard)
            if cutoff > guard:
                raise ValueError(
                    f"Causal cutoff violation: requested cutoff {cutoff} exceeds max_date_guard {guard}."
                )
        dates = self._valid_dates.get(participant_id, [])
        obs = self._valid.get(participant_id, ())
        right = bisect_right(dates, cutoff)
        selected = obs[:right]
        # Defense-in-depth assertion
        if selected and selected[-1].observation_date > cutoff:
            raise AssertionError("Future observation leaked past cutoff in get_expanding.")
        return HistoryWindowResult(
            track=self.track,
            target_id=self.target_id,
            participant_id=participant_id,
            cutoff_date=cutoff,
            window_start=None,
            window_days=None,
            observations=selected,
        )

    def get_calendar_window(
        self,
        participant_id: str,
        cutoff_date: str | date,
        window_days: int,
        *,
        max_date_guard: str | date | None = None,
    ) -> HistoryWindowResult:
        """Retrieve all valid observations in [cutoff_date - (window_days - 1), cutoff_date].

        Example: window_days=7 with cutoff_date=2020-01-07 spans [2020-01-01, 2020-01-07]
        inclusive (exactly 7 calendar days).
        """
        if window_days < 1:
            raise ValueError(f"window_days must be >= 1, got {window_days}.")
        cutoff = _parse_iso_date(cutoff_date)
        if max_date_guard is not None:
            guard = _parse_iso_date(max_date_guard)
            if cutoff > guard:
                raise ValueError(
                    f"Causal cutoff violation: requested cutoff {cutoff} exceeds max_date_guard {guard}."
                )
        window_start = cutoff - timedelta(days=window_days - 1)
        dates = self._valid_dates.get(participant_id, [])
        obs = self._valid.get(participant_id, ())
        left = bisect_left(dates, window_start)
        right = bisect_right(dates, cutoff)
        selected = obs[left:right]
        if any(o.observation_date < window_start or o.observation_date > cutoff for o in selected):
            raise AssertionError("Observation outside requested calendar window.")
        return HistoryWindowResult(
            track=self.track,
            target_id=self.target_id,
            participant_id=participant_id,
            cutoff_date=cutoff,
            window_start=window_start,
            window_days=window_days,
            observations=selected,
        )

    def get_withheld_up_to(
        self,
        participant_id: str,
        cutoff_date: str | date,
    ) -> tuple[HistoricalObservation, ...]:
        """Return withheld (conflict / ambiguous-zero) records dated <= cutoff_date for auditing."""
        cutoff = _parse_iso_date(cutoff_date)
        dates = self._withheld_dates.get(participant_id, [])
        obs = self._withheld.get(participant_id, ())
        return obs[: bisect_right(dates, cutoff)]

    @classmethod
    def from_dataset(cls, dataset: Model2Dataset) -> "CausalHistoryStore":
        """Build causal observation store from a loaded Model2Dataset target table.

        Deduplicates by (participant_id, response_date) so irregular-horizon targets
        such as O3 (`observed7`) never double-count the same response date.
        Includes valid responses regardless of whether their anchor was feature-eligible.
        """
        df = dataset.frame
        if dataset.target_id == "observed7":
            # Guard against duplicate response dates across multiple anchors
            sub = df.loc[df["response_date"].notna()].copy()
            sub = sub.drop_duplicates(subset=["participant_id", "response_date"], keep="first")
        else:
            sub = df.loc[df["response_date"].notna()].copy()

        valid_map: dict[str, list[HistoricalObservation]] = {}
        withheld_map: dict[str, list[HistoricalObservation]] = {}

        for row in sub.itertuples(index=False):
            pid = str(row.participant_id)
            obs_date = _parse_iso_date(str(row.response_date))
            sem_valid = bool(int(row.target_valid) == 1)
            struct_valid = bool(int(row.target_structural_valid) == 1)
            zero_present = bool(int(row.zero_present) == 1)
            conflict = bool(int(row.conflict) == 1)
            reason = str(row.target_reason)
            val = _parse_optional_float(row.target_value) if sem_valid else None
            obs = HistoricalObservation(
                observation_date=obs_date,
                value=val,
                structural_valid=struct_valid,
                semantic_valid=sem_valid,
                zero_present=zero_present,
                conflict=conflict,
                reason=reason,
            )
            if sem_valid and not conflict and val is not None:
                valid_map.setdefault(pid, []).append(obs)
            else:
                withheld_map.setdefault(pid, []).append(obs)

        return cls(
            track=dataset.track,
            target_id=dataset.target_id,
            source_mode="phase_d_target_table",
            observations_by_participant=valid_map,
            withheld_by_participant=withheld_map,
        )

    @classmethod
    def from_phase_c_daily(
        cls,
        track: str,
        target_id: str,
        *,
        processed_dir: Path | None = None,
        repo_root: Path = REPO_ROOT,
    ) -> "CausalHistoryStore":
        """Build causal history directly from Phase C daily wellness inputs.

        Applies exact Phase D conflict and ambiguous-zero withholding rules and
        additionally includes each participant's earliest wellness day.
        """
        metric = "fatigue" if target_id == "day_fatigue" else "readiness"
        if processed_dir is None:
            processed_dir = repo_root / "datasets" / "recovery_performance" / "processed" / track

        valid_map: dict[str, list[HistoricalObservation]] = {}
        withheld_map: dict[str, list[HistoricalObservation]] = {}

        if track == "PMData":
            df = pd.read_csv(processed_dir / "pmdata_daily_wellness.csv", dtype=str, keep_default_na=False)
            grouped: dict[tuple[str, str], set[Decimal]] = {}
            for row in df.itertuples(index=False):
                pid = row.participant_id
                utc_day = row.effective_time_frame[:10]
                raw_val = getattr(row, metric).strip()
                key = (pid, utc_day)
                grouped.setdefault(key, set())
                if raw_val:
                    try:
                        val = Decimal(raw_val)
                    except InvalidOperation as exc:
                        raise DataIntegrityError(f"Invalid PMData {metric} value {raw_val!r}") from exc
                    if not val.is_finite():
                        raise DataIntegrityError(f"Non-finite PMData {metric} value {raw_val!r}")
                    grouped[key].add(val)

            for (pid, day_str), vals in sorted(grouped.items()):
                if not vals:
                    continue
                d = date.fromisoformat(day_str)
                conflict = len(vals) > 1
                zero_present = Decimal(0) in vals
                struct_valid = len(vals) == 1
                sem_valid = struct_valid and not zero_present
                if not struct_valid:
                    reason = "conflicting_values"
                elif zero_present:
                    reason = "ambiguous_zero"
                else:
                    reason = "eligible"
                val_f = float(next(iter(vals))) if sem_valid else None
                obs = HistoricalObservation(
                    observation_date=d,
                    value=val_f,
                    structural_valid=struct_valid,
                    semantic_valid=sem_valid,
                    zero_present=zero_present,
                    conflict=conflict,
                    reason=reason,
                )
                if sem_valid:
                    valid_map.setdefault(pid, []).append(obs)
                else:
                    withheld_map.setdefault(pid, []).append(obs)

        elif track == "SoccerMon":
            df = pd.read_csv(processed_dir / "soccermon_daily_wellness.csv", dtype=str, keep_default_na=False)
            sub = df.loc[df["metric_name"] == metric]
            seen_keys: set[tuple[str, str]] = set()
            for row in sub.itertuples(index=False):
                pid = row.player_id
                day_str = row.date_parsed
                key = (pid, day_str)
                if key in seen_keys:
                    raise DataIntegrityError(f"Duplicate SoccerMon wellness cell on {key} for {metric}.")
                seen_keys.add(key)
                raw_val = row.metric_value.strip()
                if not raw_val:
                    continue
                val_f = float(raw_val)
                obs = HistoricalObservation(
                    observation_date=date.fromisoformat(day_str),
                    value=val_f,
                    structural_valid=True,
                    semantic_valid=True,
                    zero_present=(val_f == 0.0),
                    conflict=False,
                    reason="observed",
                )
                valid_map.setdefault(pid, []).append(obs)
        else:
            raise DataIntegrityError(f"Unsupported track for Phase C daily history: {track}")

        return cls(
            track=track,
            target_id=target_id,
            source_mode="phase_c_daily_wellness",
            observations_by_participant=valid_map,
            withheld_by_participant=withheld_map,
        )
