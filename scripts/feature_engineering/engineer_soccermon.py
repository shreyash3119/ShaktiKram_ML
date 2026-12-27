"""Build the SoccerMon D4 Group A release against Phase D specification v1.0."""
import argparse
import csv
import hashlib
import json
import logging
import math
import os
import shutil
import sys
import tempfile
import uuid
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

VERSION = "0.1.0"
SPEC_VERSION = "1.0"
SOURCE_RUN = "c652a23f-bc69-4bad-bc28-08742604e095"
ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets/recovery_performance"
DOCS = ROOT / "docs/feature_engineering_specifications/Model_2_Recovery_Performance"
SPEC = DOCS / "SoccerMon_Phase_D_v1.0.md"
REFERENCE = DOCS / "SoccerMon_D3_coverage_by_player_v1.0.csv"
ISSUES = ROOT / "docs/preprocessing_specifications/Model_2_Recovery_Performance/model2_open_issues_unified_v1.0.csv"
W = "soccermon_daily_wellness.csv"
S = "soccermon_session_records.csv"
E = "soccermon_injury_events.csv"
REPORT = "preprocessing_report.json"
MANIFEST = "schema_manifest.json"
PINNED = {
    W: "39890fa65f71eb3fb96f3351e2765b541baf7b3e3a45544d80784d5dfbc3b232",
    S: "e1939e21e22b6afebcf3df1a30821dddb0bce2b863efdcce4a80501d8abdd449",
    E: "f282c83dc7a5c0bbbf691c6eb62dcdd1ddcd1b813e17640e8f547172ecaecb4f",
}
METRICS = ("readiness", "fatigue", "soreness", "mood", "stress", "sleep_quality", "sleep_duration")
PREDICTORS = [name for m in METRICS for name in ("last_" + m, "age_" + m)] + ["logged_days7", "recency28"]
TARGETS = {"day_readiness": ("readiness", 1), "day_fatigue": ("fatigue", 1), "observed7": ("readiness", 7)}
EXPECTED = {"day_readiness": (16997, 16675, 16675), "day_fatigue": (16992, 16670, 16670),
            "observed7": (21560, 20236, 16732)}
START = date(2020, 1, 1)
POLICY = "soc_calendar_D_minus_1"
LIMIT = "historical report time unknown"
KEY = ["player_id", "anchor_date", "cutoff_policy_id"]
DATE = {i: (START + timedelta(days=i)).isoformat() for i in range(-28, 738)}
DAY = {v: i for i, v in DATE.items() if 0 <= i <= 730}
SCHEMAS = {
    "participant_day_features": KEY + ["history_end", "calculated_at_utc", "availability_evidence"] + PREDICTORS,
    "session_features": ["source_run_id", "source_file", "player_id", "source_array_index", "date_raw",
                         "date_parsed", "rpe", "duration", "srpe", "identical_payload"],
    "coverage_eligibility": KEY + ["definition_id", "window_days", "in_release_days", "observed_days",
                                    "coverage_fraction", "observed_span_days", "partial_window",
                                    "eligible", "reason"],
    "lineage": ["output_table", "player_id", "anchor_date", "field_id", "source_run_id", "processed_table",
                "window_start", "window_end", "source_file", "source_row_or_index", "source_date", "reason"],
    "feature_definitions": ["feature_id", "version", "role", "source_fields", "unit", "formula", "window_days",
                            "minimum", "grain", "availability", "approval"],
    "validation_results": ["run_id", "check_id", "expected", "observed", "status"],
    "unresolved_issues": ["issue_id", "status", "restriction", "evidence"],
    "transformation_log": ["run_id", "output_table", "operation", "rows_out"],
}
TARGET_COLUMNS = ["player_id", "anchor_date", "target_id", "intended_start", "horizon_end", "response_date",
                  "gap_days", "source_value", "source_file", "source_row", "label_eligible", "reason",
                  "baseline_labeled"]
for target in TARGETS:
    SCHEMAS["target_" + target] = TARGET_COLUMNS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def records(path, columns=None):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if columns is not None:
            require(reader.fieldnames == columns, f"{path}: unexpected columns {reader.fieldnames}")
        for row in reader:
            require(None not in row and None not in row.values(), f"{path}:{reader.line_num}: invalid width")
            yield row


def source_file(metric):
    return f"subjective/wellness/{metric}.csv"


SESSION_FILE = "subjective/training-load/session.json"


def load_inputs(src, ref):
    report = read_json(src / REPORT)
    schema = read_json(src / MANIFEST)
    require(report["run_id"] == SOURCE_RUN and report["complete"] and not report["failed_files"],
            "Expected completed Phase C SoccerMon run")
    wellness = {p: {m: {} for m in METRICS} for p in ref}
    sessions = {p: defaultdict(list) for p in ref}
    counts = Counter()
    raw_dates = {i: date.fromisoformat(d).strftime("%d.%m.%Y") for d, i in DAY.items()}
    for name in (W, S, E):
        require(report["schema"][name] == schema[name], f"{name}: manifest/report mismatch")
        require(digest(src / name) == report["outputs"][name]["sha256"] == PINNED[name], f"{name}: hash mismatch")
        for row in records(src / name, schema[name]["columns"]):
            counts[name] += 1
            require(row["source_dataset"] == "SoccerMon", f"{name}: dataset mismatch")
            if name == E:
                if counts[name] == 1:
                    require((row["source_file"], row["source_row"], row["player_name"], row["type"], row["timestamp"])
                            == ("subjective/injury/injury.csv", "2", "TeamA-b58af410-da77-479e-b93c-e03617b9f36d",
                                '{"right_thigh":"minor"}', "20.03.2020"), "D2 event sample mismatch")
                continue
            player = row["player_id"]
            day = DAY[row["date_parsed"]]
            require(player in ref and raw_dates[day] == row["date_raw"], f"{name}: source identity/date mismatch")
            if name == W:
                metric = row["metric_name"]
                value = row["metric_value"]
                cells = wellness[player][metric]
                require(day not in cells and row["source_file"] == source_file(metric), f"{name}: ambiguous cell")
                require(not value or math.isfinite(float(value)), f"{name}: invalid numeric cell {row['source_row']}")
                cells[day] = (value, int(row["source_row"]))
            else:
                require(row["source_file"] == SESSION_FILE, "Unexpected session source")
                sessions[player][day].append(row)
        require(counts[name] == report["outputs"][name]["rows"], f"{name}: row count mismatch")
    player_a = "TeamA-d7299614-fa73-4f69-b5e9-f913e3154ff6"
    player_b = "TeamB-2f23d7d5-2326-49ce-b9c8-5a6303f785c5"
    for player, value in ((player_a, ""), (player_b, "3.0")):
        require(wellness[player]["fatigue"][8] == (value, 10), "D2 wide-cell sample mismatch")
    march17 = sessions[player_a][DAY["2020-03-17"]]
    samples = {r["source_array_index"]: (r["srpe"], r["rpe"], r["duration"]) for r in march17}
    require(samples["0"] == ("300", "5", "60") and samples["1"] == ("120", "3", "40"), "D2 session mismatch")
    for player, metrics in wellness.items():
        for metric, cells in metrics.items():
            require(len(cells) == 731 and len({v[1] for v in cells.values()}) == 731,
                    f"{player}/{metric}: incomplete date grid or duplicate source locator")
        indices = [int(row["source_array_index"]) for day in sessions[player].values() for row in day]
        require(indices and sorted(indices) == list(range(len(indices))), f"{player}: incomplete session indices")
    return wellness, sessions


def definitions():
    for metric in METRICS:
        yield ("last_" + metric, "predictor", f"{W}: {metric}/metric_value", "source scale/unit",
               "Latest nonblank cell through H", 7, "1 observed day")
        yield ("age_" + metric, "predictor", f"{W}: {metric}/date_parsed", "calendar days",
               "H minus latest observed date", 7, "1 observed day")
        yield ("coverage_" + metric, "quality", f"{W}: {metric}/metric_value", "days and fraction",
               "Count observed dates; fraction=count/7; null counts and fraction for partial weeks", 7, "7 in-release days")
    yield ("logged_days7", "predictor", S + ": date_parsed", "logged dates",
           "Distinct logged session dates through H", 7, "7 in-release days")
    yield ("recency28", "predictor", S + ": date_parsed", "calendar days",
           "H minus latest logged session date", 28, "1 logged date")
    yield ("baseline", "eligibility", W + ": metric_value", "boolean",
           "Any recent nonblank wellness cell", 7, "1 observed wellness cell")


def history(metrics, sessions, d):
    """All lookups are for one player, clipped to the release and strictly before D."""
    wellness_days = {m: [i for i in range(max(0, d-7), d) if metrics[m][i][0]] for m in METRICS}
    session_days = [i for i in range(max(0, d-28), d) if i in sessions]
    return wellness_days, session_days


def build(stage, src):
    run_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    paths = [src / n for n in (W, S, E, REPORT, MANIFEST)] + [REFERENCE, SPEC, ISSUES, Path(__file__).resolve()]
    before = {str(path): digest(path) for path in paths}
    ref_rows = list(records(REFERENCE))
    ref = {r["player_id"]: r for r in ref_rows}
    require(len(ref) == len(ref_rows) == 50, "Expected 50 distinct D3 participants")
    wellness, sessions = load_inputs(src, ref)
    counts = Counter()
    total = Counter()
    distinct = defaultdict(set)
    checks = {}

    def check(key, expected, observed):
        require(expected == observed, f"{key}: expected {expected}, observed {observed}")
        checks[key] = (expected, observed)

    with ExitStack() as stack:
        writers = {}
        for table, columns in SCHEMAS.items():
            stream = stack.enter_context((stage / (table + ".csv")).open("w", encoding="utf-8", newline=""))
            writers[table] = csv.writer(stream)
            writers[table].writerow(columns)

        def emit(table, *values):
            require(len(values) == len(SCHEMAS[table]), f"{table}: row width mismatch")
            writers[table].writerow(values)
            counts[table] += 1

        for fid, role, fields, unit, formula, window, minimum in definitions():
            emit("feature_definitions", fid, SPEC_VERSION, role, fields, unit, formula, window, minimum,
                 "player-anchor", LIMIT, "Group A")
        for player in sorted(ref):
            metrics, logs = wellness[player], sessions[player]
            audit = Counter()
            for day_rows in logs.values():
                payloads = Counter((r["rpe"], r["duration"], r["srpe"]) for r in day_rows)
                for r in day_rows:
                    payload = (r["rpe"], r["duration"], r["srpe"])
                    emit("session_features", SOURCE_RUN, SESSION_FILE, player, r["source_array_index"],
                         r["date_raw"], r["date_parsed"], *payload, int(payloads[payload] > 1))
            for d in range(730):
                key = (player, DATE[d], POLICY)
                hist, logged = history(metrics, logs, d)
                # Replay boundary/interior anchors with all same-day and future inputs physically removed.
                if d in (0, 1, 6, 7, 27, 28, 365, 729):
                    truncated = {m: {i: cell for i, cell in cells.items() if i < d} for m, cells in metrics.items()}
                    require(history(truncated, {i: v for i, v in logs.items() if i < d}, d) == (hist, logged),
                            f"{key}: future-information invariance failed")
                values = []
                baseline = any(hist.values())
                audit["anchor_count"] += 1
                audit["any_wellness"] += baseline
                audit["coverage7"] += d >= 7

                def trace(table, field, processed, start, end, file, locator="", source_day=None, reason="observed"):
                    emit("lineage", table, player, DATE[d], field, SOURCE_RUN, processed, DATE[start], DATE[end],
                         file, locator, DATE[source_day] if source_day is not None else "", reason)

                def quality(field, window, dates, fraction, eligible, reason, require_full=False):
                    measured = not require_full or d >= window
                    span = max(dates) - min(dates) if measured and dates else None
                    emit("coverage_eligibility", *key, field, window, min(d, window),
                         len(dates) if measured else None, fraction, span, int(d < window), int(eligible), reason)

                for m in METRICS:
                    days = hist[m]
                    file = source_file(m)
                    reason = "observed" if days else "no_recent_wellness_observation"
                    latest = days[-1] if days else None
                    val, locator = metrics[m][latest] if days else (None, "")
                    age = d-1-latest if days else None
                    values.extend((val, age))
                    audit["last_" + m] += bool(days)
                    for field in ("last_" + m, "age_" + m):
                        trace("participant_day_features", field, W, d-7, d-1, file, locator, latest, reason)
                    quality("coverage_" + m, 7, days,
                            len(days)/7 if d >= 7 else None, bool(days),
                            "partial_window;" + reason if d < 7 else reason, require_full=True)
                    for i in days:
                        trace("coverage_eligibility", "coverage_" + m, W, d-7, d-1, file, metrics[m][i][1], i)
                    if not days:
                        trace("coverage_eligibility", "coverage_" + m, W, d-7, d-1, file, reason=reason)
                week = [i for i in logged if i >= d-7]
                values.extend((len(week) if d >= 7 else None, d-1-logged[-1] if logged else None))
                audit["logged_days7"] += d >= 7
                audit["recency28"] += bool(logged)
                for field, window, days, usable in (("logged_days7", 7, week, d >= 7),
                                                    ("recency28", 28, logged[-1:], bool(logged))):
                    reason = "partial_window" if not usable and d < window else "no_logged_session"
                    if days and usable:
                        reason = "observed"
                    quality(field, window, week if window == 7 else logged, None, usable, reason,
                            require_full=window == 7)
                    if usable and days:
                        for i in days:
                            for r in logs[i]:
                                trace("participant_day_features", field, S, d-window, d-1, SESSION_FILE,
                                      r["source_array_index"], i)
                    else:
                        trace("participant_day_features", field, S, d-window, d-1, SESSION_FILE, reason=reason)
                quality("baseline", 7, set().union(*hist.values()), None, baseline,
                        "eligible" if baseline else "abstain_no_recent_wellness")
                emit("participant_day_features", *key, DATE[d-1], now, LIMIT, *values)

                for target, (metric, horizon) in TARGETS.items():
                    table = "target_" + target
                    end = d+horizon
                    result = next((i for i in range(d+1, min(730, end)+1) if metrics[metric][i][0]), None)
                    observed = result is not None
                    reason = "observed" if observed else ("right_censored" if end > 730 else "no_response")
                    value, locator = metrics[metric][result] if observed else (None, "")
                    emit(table, player, DATE[d], target, DATE[d+1], DATE[end], DATE[result] if observed else None,
                         result-d if observed else None, value, source_file(metric), locator, int(observed), reason,
                         int(baseline and observed))
                    trace(table, "source_value", W, d+1, end, source_file(metric), locator, result, reason)
                    audit[target] += observed
                    audit["baseline_" + target] += baseline and observed
                    if baseline and observed:
                        distinct[target].add((player, locator))
            for field, actual in audit.items():
                check(f"D3/{player}/{field}", int(ref[player][field]), actual)
            total.update(audit)

        check("candidate anchors", 36500, total["anchor_count"])
        check("eligible anchors", 21454, total["any_wellness"])
        check("session locators retained", 16265, counts["session_features"])
        for target, expected in EXPECTED.items():
            observed = (total[target], total["baseline_" + target], len(distinct[target]))
            check(target, expected, observed)
        restrictions = {r["issue_id"]: r for r in records(ISSUES) if r["dataset"] == "SoccerMon"}
        for i in range(1, 8):
            r = restrictions[f"M2-SOC-{i:03}"]
            require(r["status"] == ("closed" if i <= 4 else "open"), "Unexpected issue state: " + r["issue_id"])
            emit("unresolved_issues", r["issue_id"], r["status"], r["resolution"] or r["safe_handling"], r["evidence_reference"] or ISSUES.name)
        for issue, restriction in {
            "availability": LIMIT + "; date tests do not establish report or edit times.",
            "application": "Verify units, check-in timing and available_at; validate same-day input separately.",
            "rights": "Confirm reported licence and attribution before redistribution or deployment.",
            "phase_c": "Explicit-path execution evidence and formal owner sign-off pending.",
            "sessions": "Capture completeness and duplicate interpretation unknown; Group B/C excluded.",
        }.items():
            emit("unresolved_issues", issue, "open", restriction, SPEC.name)

        for table in list(counts):
            emit("transformation_log", run_id, table, OPERATIONS[table], counts[table])
        for key, (expected, observed) in checks.items():
            emit("validation_results", run_id, key, expected, observed, "PASS")

    audit_staged(stage, ref, wellness, sessions, counts)
    require(before == {str(p): digest(p) for p in paths}, "Input hashes changed during execution")
    with (stage / "validation_results.csv").open("a", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        for key in ("input schemas, pinned hashes and five accepted Phase C sample locators",
                    "participant-isolated windows and future truncation replay", "staged keys, values and row counts",
                    "input hashes unchanged"):
            writer.writerow([run_id, key, "pass", "pass", "PASS"])
            counts["validation_results"] += 1
    require(sum(1 for _ in records(stage / "validation_results.csv", SCHEMAS["validation_results"]))
            == counts["validation_results"], "Final validation ledger row count mismatch")
    outputs = {}
    for table, columns in SCHEMAS.items():
        path = stage / (table + ".csv")
        outputs[path.name] = {"rows": counts[table], "columns": columns, "sha256": digest(path)}
    report = {"dataset": "SoccerMon", "run_id": run_id, "source_run_id": SOURCE_RUN, "version": VERSION,
              "specification_version": SPEC_VERSION, "calculation_time_utc": now, "processed_dir": str(src),
              "inputs_sha256_before_and_after": before, "outputs": outputs, "predictors": PREDICTORS,
              "availability": LIMIT, "anchor_count": total["anchor_count"], "eligible": total["any_wellness"],
              "target_counts": {t: {"observed": total[t], "baseline_labeled": total["baseline_"+t],
                                    "distinct_eligible_responses": len(distinct[t])} for t in TARGETS},
              "status": "PASS with documented limitations"}
    dump(stage / "execution_report.json", report)
    (stage / "execution_report.sha256").write_text(digest(stage / "execution_report.json") + "  execution_report.json\n")
    return report


OPERATIONS = {"participant_day_features": "Select historical Group A predictors",
              "session_features": "Preserve session locators and flag identical payloads",
              "coverage_eligibility": "Record window coverage and abstention",
              "feature_definitions": "Publish approved predictor and metadata registry",
              "lineage": "Trace player-specific source cells and session locators",
              "unresolved_issues": "Retain scoped issue dispositions and outstanding gates",
              **{"target_" + t: "Select separate future source response" for t in TARGETS}}


def audit_staged(stage, ref, wellness, sessions, counts):
    """Read the staged CSVs. Independently reconstruct each anchor from its source dates."""
    def staged(table):
        return records(stage / (table + ".csv"), SCHEMAS[table])

    expected_counts = {"participant_day_features": 36500, "session_features": 16265,
                       "coverage_eligibility": 36500 * (len(METRICS) + 3),
                       **{"target_" + t: 36500 for t in TARGETS}}
    for table, n in expected_counts.items():
        require(counts[table] == n, f"{table}: wrong output cardinality")

    quality = staged("coverage_eligibility")
    features = staged("participant_day_features")
    targets = {t: staged("target_" + t) for t in TARGETS}
    for player in sorted(ref):
        metrics, logs = wellness[player], sessions[player]
        session_dates = sorted(logs)
        for d in range(730):
            key = (player, DATE[d], POLICY)
            row = next(features)
            require(tuple(row[k] for k in KEY) == key and row["history_end"] == DATE[d-1], f"{key}: feature key")
            recent_days = set()
            for m in METRICS:
                dates = [i for i in range(d-1, max(-1, d-8), -1) if metrics[m][i][0]]
                recent_days.update(dates)
                value, age = (metrics[m][dates[0]][0], str(d-1-dates[0])) if dates else ("", "")
                require((row["last_"+m], row["age_"+m]) == (value, age), f"{key}/{m}: latest source mismatch")
                q = next(quality)
                require(tuple(q[k] for k in KEY) == key and q["definition_id"] == "coverage_"+m,
                        f"{key}/{m}: coverage key mismatch")
                require(q["in_release_days"] == str(min(d, 7)) and q["eligible"] == str(int(bool(dates))) and
                        q["observed_days"] == (str(len(dates)) if d >= 7 else "") and
                        q["coverage_fraction"] == (str(len(dates)/7) if d >= 7 else ""), f"{key}/{m}: coverage")
            # Count distinct dates, irrespective of how many source locators share a date.
            recent = [i for i in session_dates if 1 <= d-i <= 28]
            nweek = sum(d-i <= 7 for i in recent)
            require(row["logged_days7"] == (str(nweek) if d >= 7 else "") and
                    row["recency28"] == (str(d-1-max(recent)) if recent else ""), f"{key}: session window")
            active = bool(recent_days)
            for field, eligible in (("logged_days7", d >= 7), ("recency28", bool(recent)), ("baseline", active)):
                q = next(quality)
                require(tuple(q[k] for k in KEY) == key and q["definition_id"] == field and
                        q["eligible"] == str(int(eligible)), f"{key}/{field}: eligibility mismatch")
                window = 28 if field == "recency28" else 7
                observed_dates = recent_days if field == "baseline" else {
                    i for i in recent if d-i <= window}
                dates_available = field != "logged_days7" or d >= 7
                require(q["partial_window"] == str(int(d < window)) and
                        q["observed_days"] == (str(len(observed_dates)) if dates_available else ""),
                        f"{key}/{field}: window metadata mismatch")
                if field == "baseline":
                    require(q["reason"] == ("eligible" if active else "abstain_no_recent_wellness"),
                            f"{key}: incorrect abstention")
            for target, stream in targets.items():
                result = next(stream)
                m, horizon = TARGETS[target]
                dates = [i for i in range(min(730, d+horizon), d, -1) if metrics[m][i][0]]
                actual = dates[-1] if dates else None
                value, locator = metrics[m][actual] if dates else ("", "")
                expected = [player, DATE[d], target, DATE[d+1], DATE[d+horizon], DATE[actual] if dates else "",
                            str(actual-d) if dates else "", value, source_file(m), str(locator), str(int(bool(dates))),
                            "observed" if dates else ("right_censored" if d+horizon > 730 else "no_response"),
                            str(int(active and bool(dates)))]
                require(list(result.values()) == expected, f"{key}/{target}: staged label or cardinality mismatch")
    for stream in [features, quality, *targets.values()]:
        require(next(stream, None) is None, "Unexpected trailing staged anchor")

    session_by_key = {}
    for player, logs in sessions.items():
        for i, group in logs.items():
            tally = Counter((r["rpe"], r["duration"], r["srpe"]) for r in group)
            for r in group:
                payload = (r["rpe"], r["duration"], r["srpe"])
                session_by_key[player, r["source_array_index"]] = (i, r["date_raw"], *payload, int(tally[payload] > 1))
    seen = set()
    for row in staged("session_features"):
        key = (row["player_id"], row["source_array_index"])
        require(key not in seen and row["source_file"] == SESSION_FILE and row["source_run_id"] == SOURCE_RUN,
                f"Session key mismatch: {key}")
        seen.add(key)
        require(session_by_key[key] == (DAY[row["date_parsed"]], row["date_raw"], row["rpe"], row["duration"],
                                         row["srpe"], int(row["identical_payload"])), f"Session source mismatch: {key}")
    require(seen == session_by_key.keys(), "Staged session inventory mismatch")

    lineage_count = 0
    for row in staged("lineage"):
        lineage_count += 1
        p, file, locator = row["player_id"], row["source_file"], row["source_row_or_index"]
        require(p in ref and row["source_run_id"] == SOURCE_RUN, "Lineage source mismatch")
        if not locator:
            require(row["reason"] != "observed" and not row["source_date"], "Empty lineage lacks reason")
            continue
        when = row["source_date"]
        require(row["window_start"] <= when <= row["window_end"], f"Locator outside window: {row}")
        i = DAY[when]
        if row["processed_table"] == W:
            m = Path(file).stem
            value, source_row = wellness[p][m][i]
            require(file == source_file(m) and value and source_row == int(locator), f"Invalid wellness lineage: {row}")
        else:
            require(row["processed_table"] == S and file == SESSION_FILE and session_by_key[p, locator][0] == i,
                    f"Invalid session lineage: {row}")
        is_target = row["output_table"].startswith("target_")
        require((when > row["anchor_date"]) if is_target else (when < row["anchor_date"]), "Lineage crosses cutoff")
    require(lineage_count == counts["lineage"], "Staged lineage count mismatch")
    for table in ("feature_definitions", "unresolved_issues", "validation_results", "transformation_log"):
        rows = list(staged(table))
        require(len(rows) == counts[table], f"{table}: staged count mismatch")
        if table == "feature_definitions":
            require([r["feature_id"] for r in rows if r["role"] == "predictor"] == PREDICTORS,
                    "Predictor registry differs from Group A allowlist")


def run(src, output, overwrite=False, dry_run=False):
    require(not output.is_symlink(), "Output path must not be a symbolic link")
    src, output = src.resolve(), output.resolve()
    for protected in (src, BASE / "raw", BASE / "processed", ROOT / "docs", ROOT / "scripts"):
        protected = protected.resolve()
        require(not (output.is_relative_to(protected) or protected.is_relative_to(output)),
                f"Output overlaps protected storage: {protected}")
    require(src.is_dir(), f"Missing processed input directory: {src}")
    if dry_run:
        with tempfile.TemporaryDirectory(prefix="soccermon-d4-") as scratch:
            report = build(Path(scratch), src)
            print(f"Dry run passed: {report['eligible']} eligible anchors. Temporary release discarded.")
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.with_name("." + output.name + ".lock")
    with lock.open("x") as stream:
        stream.write(f"SoccerMon D4 process {os.getpid()}")
    try:
        existed = output.exists()
        if existed:
            require(output.is_dir() and overwrite, f"Output exists; explicit --overwrite required: {output}")
            if any(output.iterdir()):
                previous = read_json(output / "execution_report.json")
                owned = {table + ".csv" for table in SCHEMAS} | {"execution_report.json", "execution_report.sha256"}
                require(previous.get("dataset") == "SoccerMon" and previous.get("source_run_id") == SOURCE_RUN and
                        {p.name for p in output.iterdir()} == owned and
                        all(p.is_file() and not p.is_symlink() for p in output.iterdir()),
                        "Refusing to replace unrelated output")
        with tempfile.TemporaryDirectory(dir=output.parent, prefix=".soccermon-d4-") as scratch:
            stage = Path(scratch) / "release"
            stage.mkdir()
            report = build(stage, src)
            backup = output.with_name(f".{output.name}.{uuid.uuid4().hex}.previous")
            if existed:
                output.rename(backup)
            try:
                stage.rename(output)
            except BaseException:
                if existed:
                    backup.rename(output)
                raise
            if existed:
                shutil.rmtree(backup)
            print(f"Published {report['run_id']} to {output}; {report['eligible']} eligible anchors.")
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--processed-dir", type=Path, default=BASE / "processed/SoccerMon")
    parser.add_argument("--output-dir", type=Path, default=BASE / "features/SoccerMon/v1.0")
    parser.add_argument("--dry-run", action="store_true", help="Build and validate in temporary storage")
    parser.add_argument("--overwrite", action="store_true", help="Replace a previous SoccerMon release")
    args = parser.parse_args()
    try:
        run(args.processed_dir, args.output_dir, args.overwrite, args.dry_run)
    except (OSError, ValueError, KeyError, csv.Error, StopIteration) as exc:
        logging.error("[FAIL] %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
