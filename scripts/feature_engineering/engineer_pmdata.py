"""Build the PMData manual Group A feature release (Phase D specification v1.0)."""
import argparse
import csv
import hashlib
import json
import logging
import os
import shutil
import tempfile
import uuid
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

VERSION = "0.1.0"
SPEC_VERSION = "1.0"
SOURCE_RUN = "f34a9a46-5074-42c9-ab6e-fc57e9436e76"
ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets/recovery_performance"
DOC = ROOT / "docs/feature_engineering_specifications/Model_2_Recovery_Performance"
SPEC = DOC / "PMData_Phase_D_v1.0.md"
REFERENCE = DOC / "PMData_D3_manual_coverage_v1.0.csv"
ISSUES = ROOT / "docs/preprocessing_specifications/Model_2_Recovery_Performance/model2_open_issues_unified_v1.0.csv"
W = "pmdata_daily_wellness.csv"
S = "pmdata_session_rpe.csv"
SOURCE = ["participant_id", "source_dataset", "source_modality", "source_file", "source_row"]
METRICS = ("readiness", "fatigue", "soreness", "mood", "stress", "sleep_quality", "sleep_duration_h")
INPUTS = {
    W: (1747, "6b54e2f6a887d059a6ac5acf0ed2bc008797783246af6a4bd35001bed61e66dc",
        SOURCE + "effective_time_frame fatigue mood readiness sleep_duration_h sleep_quality soreness soreness_area stress".split()),
    S: (783, "78061691967af071f1ed7e5f1d48047e167d8d24fad6b5d664b88a97f75265a3",
        SOURCE + "end_date_time activity_names perceived_exertion duration_min".split()),
}
POLICY = "pmdata_utc_D_minus_1"
DAY = timedelta(days=1)
TARGETS = {"day_readiness": ("R", "readiness", 1), "day_fatigue": ("F", "fatigue", 1),
           "observed7": ("O", "readiness", 7)}
PREDICTORS = [f"{prefix}_{m}" for m in METRICS for prefix in ("last", "age")] + ["logged_days7", "recency28"]
KEY = ["participant_id", "anchor_date_utc", "cutoff_policy_id"]
TARGET_SCHEMA = ["participant_id", "anchor_date_utc", "target_id", "intended_start", "horizon_end",
                 "response_date", "gap_days", "original_observations_json", "structural_value",
                 "semantic_value", "zero_present", "conflict", "structural_valid", "semantic_valid",
                 "structural_baseline_labeled", "modeling_eligible", "reason"]
SCHEMAS = {
    "manual_features": KEY + ["history_end_utc", "calculated_at_utc"] + PREDICTORS,
    "session_records": INPUTS[S][2] + ["event_date_utc"],
    "coverage_eligibility": KEY + ["definition_id", "window_days", "in_span_days", "partial_window",
        "structural_days", "semantic_days", "structural_fraction", "semantic_fraction", "blank_days",
        "zero_days_present", "conflict_days", "structural_selected_date", "semantic_selected_date",
        "structural_eligible", "semantic_eligible", "reason"],
    "lineage": ["output_table", "participant_id", "anchor_date_utc", "definition_id", "window_start",
                "window_end", "source_run_id", "processed_table", "source_file", "source_row",
                "source_time", "source_field", "original_value", "role"],
    "feature_definitions": ["feature_id", "spec_version", "role", "source_fields", "unit", "window_days",
                            "minimum", "formula", "availability"],
    "validation_results": ["run_id", "check_id", "expected", "actual", "status"],
    "unresolved_issues": ["issue_id", "status", "restriction", "evidence"],
    "transformation_log": ["run_id", "output_table", "operation", "rows_out"],
    **{"target_" + t: TARGET_SCHEMA for t in TARGETS},
}
OPS = {"manual_features": "Select eligible historical wellness and logged dates",
       "session_records": "Preserve original manual session rows",
       "coverage_eligibility": "Record structural and semantic history eligibility",
       "lineage": "Record source locators, timestamps, original values and dispositions",
       "feature_definitions": "Publish allowlist and definitions",
       "validation_results": "Compare artifacts to source records and frozen D3 counts",
       "unresolved_issues": "Publish scoped issue states and downstream gates",
       **{"target_" + t: "Select response date before semantic filtering" for t in TARGETS}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path, columns=None):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if columns is not None:
            require(reader.fieldnames == columns, f"{path}: header mismatch")
        for row in reader:
            require(None not in row and None not in row.values(), f"{path}:{reader.line_num}: invalid width")
            yield row


def dates(start, end):
    return (start + DAY*i for i in range((end-start).days+1))


def numeric(text):
    if not text.strip():
        return None
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid wellness source value {text!r}") from exc
    require(value.is_finite(), f"Nonfinite wellness source value {text!r}")
    return value


@dataclass(frozen=True)
class Cell:
    records: tuple
    values: frozenset

    @property
    def structural(self):
        return len(self.values) == 1

    @property
    def semantic(self):
        # Applied exclusively to the seven specified wellness metrics.
        return self.structural and 0 not in self.values

    @property
    def reason(self):
        if not self.values:
            return "no_nonblank_response"
        if len(self.values) > 1:
            return "conflicting_values"
        return "eligible" if self.semantic else "ambiguous_zero"

    def value(self):
        return next(iter(self.values)) if self.structural else None


EMPTY = Cell((), frozenset())


def cell(records, field):
    values = {numeric(row[field]) for row in records}
    values.discard(None)
    return Cell(tuple(records), frozenset(values))


def load_sources(src, reference):
    report = read_json(src / "preprocessing_report.json")
    manifest = read_json(src / "schema_manifest.json")
    require(report["run_id"] == SOURCE_RUN and report["complete"] and not report["failed_files"],
            "Phase C run identity or completion mismatch")
    indexed = {}
    for name, (expected, fingerprint, cols) in INPUTS.items():
        require(report["outputs"][name]["sha256"] == sha(src/name) == fingerprint and
                report["outputs"][name]["rows"] == expected, f"{name}: Phase C integrity mismatch")
        require(report["schema"][name] == manifest[name] and manifest[name]["columns"] == cols, f"{name}: schema")
        groups = {pid: defaultdict(list) for pid in reference}
        seen = set()
        wellness = name == W
        timestamp = "effective_time_frame" if wellness else "end_date_time"
        for row in rows(src/name, cols):
            pid = row["participant_id"]
            src_name = "wellness.csv" if wellness else "srpe.csv"
            loc = (row["source_file"], int(row["source_row"]))
            require(pid in groups and loc[0] == f"{pid}/pmsys/{src_name}" and loc[1] >= 2 and loc not in seen
                    and row["source_dataset"] == "PMData", f"{name}: invalid locator {loc}")
            seen.add(loc)
            require(row[timestamp].endswith("Z"), f"{loc}: unknown UTC clock")
            day = datetime.fromisoformat(row[timestamp]).date()
            groups[pid][day].append(row)
        require(len(seen) == expected, f"{name}: source count")
        indexed[name] = groups
    return indexed[W], indexed[S]


def summarize(history, sessions, anchor, first):
    """Return strictly historical candidates, in chronological order, for one participant."""
    week = [(d, history[d]) for d in dates(anchor-7*DAY, anchor-DAY) if d in history]
    logged = [d for d in dates(anchor-28*DAY, anchor-DAY) if d in sessions]
    selected = {}
    for metric in METRICS:
        observations = [(d, daily[metric]) for d, daily in week]
        structural = [d for d, c in observations if c.structural]
        semantic = [d for d, c in observations if c.semantic]
        selected[metric] = (observations, structural, semantic)
    return selected, logged, (anchor-first).days >= 7


def response(history, d, metric, horizon):
    for when in dates(d+DAY, d+horizon*DAY):
        c = history.get(when, {}).get(metric, EMPTY)
        if c.values:
            return when, c
    return None, EMPTY


def definitions():
    for m in METRICS:
        yield "last_"+m, W+":"+m, "hours" if m=="sleep_duration_h" else "source rating", 7, "1 qualifying day", "Latest agreeing nonzero metric-day"
        yield "age_"+m, W+":effective_time_frame", "calendar days", 7, "1 qualifying day", "H minus selected UTC date"
    yield "logged_days7", S+":end_date_time", "logged dates", 7, "7 in-span days", "Distinct session dates"
    yield "recency28", S+":end_date_time", "calendar days", 28, "1 logged date", "H minus latest logged date"


def participant(pid, raw, sessions, reference, emit, check, now):
    history = {d: {m:cell(records, m) for m in METRICS} for d, records in raw.items()}
    first, last = min(history), max(history)
    check(pid+"/span", [reference["first_wellness_utc"], reference["last_wellness_utc"]], [str(first), str(last)])
    counts = Counter()
    unique = defaultdict(set)
    for m in METRICS:
        counts["zero_rows_"+m] = sum(numeric(row[m]) == 0 for group in raw.values() for row in group)
        counts["zero_days_"+m] = sum(day[m].values == {0} for day in history.values())
    for d, group in sorted(sessions.items()):
        for r in group:
            emit("session_records", *(r[k] for k in INPUTS[S][2]), d)
    for d in dates(first, last-DAY):
        key = (pid, d, POLICY)
        h = d-DAY
        choices, logged, full = summarize(history, sessions, d, first)
        if d in (first, first+7*DAY, first+28*DAY, last-DAY):
            trimmed = summarize({i:v for i,v in history.items() if i<d}, {i:v for i,v in sessions.items() if i<d}, d, first)
            require(trimmed == (choices, logged, full), f"{key}: future truncation changed history")
        predictors = []
        observed, usable = set(), set()

        def trace(table, field, start, end, name, sourcefield, rec, role):
            clock = "effective_time_frame" if name == W else "end_date_time"
            emit("lineage", table, pid, d, field, start, end, SOURCE_RUN, name,
                 rec["source_file"] if rec else "", rec["source_row"] if rec else "",
                 rec[clock] if rec else "", sourcefield, rec[sourcefield] if rec else "", role)

        def quality(field, window, structural, semantic, blanks, zeros, conflicts, old, new, eligible_s, eligible_m, reason):
            span = min((d-first).days, window)
            emit("coverage_eligibility", *key, field, window, span, int(span<window), structural, semantic,
                 structural/window if span==window else None, semantic/window if span==window else None,
                 blanks, zeros, conflicts, old, new, int(eligible_s), int(eligible_m), reason)

        for m,(obs, st, se) in choices.items():
            old = st[-1] if st else None
            new = se[-1] if se else None
            observed.update(st)
            usable.update(se)
            counts["struct_"+m] += bool(st)
            counts["sem_"+m] += bool(se)
            counts["replaced_"+m] += bool(new and new != old)
            predictors.extend((history[new][m].value() if new else None, (h-new).days if new else None))
            quality(m, 7, len(st), len(se), min((d-first).days,7)-sum(bool(c.values) for _,c in obs),
                    sum(0 in c.values for _,c in obs), sum(len(c.values)>1 for _,c in obs), old, new,
                    bool(st), bool(se), "eligible" if new else "no_qualifying_metric_day")
            for day,c in obs:
                for r in c.records:
                    role = c.reason if r[m].strip() else "blank"
                    trace("coverage_eligibility", m, d-7*DAY, h, W, m, r, role)
                    if day==new or not c.semantic:
                        for field in ("last_"+m, "age_"+m):
                            trace("manual_features", field, d-7*DAY, h, W, m, r,
                                  "selected" if day==new and r[m].strip() else role)
            if not new:
                for field in ("last_"+m, "age_"+m):
                    trace("manual_features", field, d-7*DAY, h, W, m, None, "no_qualifying_metric_day")
        recent = [i for i in logged if i >= d-7*DAY]
        predictors.extend((len(recent) if full else None, (h-logged[-1]).days if logged else None))
        for field, window, days_in_window, selected, valid in (
            ("logged_days7", 7, recent, recent, full), ("recency28", 28, logged, logged[-1:], bool(logged))
        ):
            counts[field] += valid
            latest = days_in_window[-1] if days_in_window else None
            reason = "partial_window" if field=="logged_days7" and not full else (
                "observed" if latest else "no_logged_session")
            quality(field, window, len(days_in_window), len(days_in_window), None, None, None, latest, latest,
                    valid, valid, reason)
            if valid and selected:
                for day in selected:
                    for r in sessions[day]:
                        trace("manual_features", field, d-window*DAY, h, S, "end_date_time", r, "logged")
            else:
                trace("manual_features", field, d-window*DAY, h, S, "end_date_time", None, reason)
        counts["anchors"] += 1
        counts["baseline_struct"] += bool(observed)
        counts["baseline_sem"] += bool(usable)
        require(bool(observed) == bool(usable), f"{key}: baseline differs from D3 zero-policy sensitivity")
        quality("baseline", 7, len(observed), len(usable), None, None, None, None, None, bool(observed), bool(usable),
                "eligible" if usable else "abstain_no_qualifying_wellness")
        emit("manual_features", *key, h, now, *predictors)
        for target,(code,m,horizon) in TARGETS.items():
            when,c = response(history,d,m,horizon)
            table = "target_"+target
            reason = c.reason if when else ("right_censored" if d+horizon*DAY>last else "no_response")
            originals = [{k:r[k] for k in ("source_file","source_row","effective_time_frame",m)} for r in c.records]
            emit(table, pid,d,target,d+DAY,d+horizon*DAY,when,(when-d).days if when else None,
                 json.dumps(originals, separators=(",",":")), c.value(), c.value() if c.semantic else None,
                 int(0 in c.values), int(len(c.values)>1), int(c.structural), int(c.semantic),
                 int(c.structural and bool(observed)), int(c.semantic and bool(usable)), reason)
            for r in c.records or (None,):
                trace(table, "response", d+DAY, d+horizon*DAY, W, m, r, reason)
            for stage, valid, baseline in (("struct", c.structural, observed), ("sem", c.semantic, usable)):
                for suffix, eligible in (("", valid), ("_baseline", valid and bool(baseline))):
                    label = f"{code}_{stage}{suffix}"
                    counts[label] += eligible
                    if eligible:
                        unique[label].add(when)
                    counts[label+"_uniq"] = len(unique[label])
    for field,n in counts.items():
        check(pid+"/"+field, int(reference[field]), n)
    return counts


def audit_staged(stage, raw, sessions, sizes):
    """Independently reconstruct the staged values from participant-specific source rows."""
    def staged(name):
        return rows(stage/(name+".csv"), SCHEMAS[name])

    daily = staged("manual_features")
    quality = staged("coverage_eligibility")
    targets = {t:staged("target_"+t) for t in TARGETS}
    locators = {}
    for pid in sorted(raw):
        source = raw[pid]
        first,last = min(source),max(source)
        session_dates = sorted(sessions[pid])
        for name, grouped in ((W,source),(S,sessions[pid])):
            for day, group in grouped.items():
                for r in group:
                    locators[name,r["source_file"],r["source_row"]] = (pid,day,r)
        for d in dates(first,last-DAY):
            key = (pid,str(d),POLICY)
            f = next(daily)
            require(tuple(f[k] for k in KEY)==key and f["history_end_utc"]==str(d-DAY), f"{key}: feature grid")
            struct_days,sem_days = set(),set()
            for m in METRICS:
                old,new = [],[]
                for day in dates(max(first,d-7*DAY),d-DAY):
                    values = {numeric(r[m]) for r in source.get(day,[]) if r[m].strip()}
                    if len(values)==1:
                        old.append(day)
                        if values != {0}:
                            new.append((day,values.pop()))
                struct_days.update(old)
                sem_days.update(day for day,_ in new)
                value,age = (str(new[-1][1]),str((d-DAY-new[-1][0]).days)) if new else ("","")
                require((f["last_"+m],f["age_"+m])==(value,age), f"{key}/{m}: value, age or null mismatch")
                q=next(quality)
                require(tuple(q[k] for k in KEY)==key and q["definition_id"]==m and
                        (q["structural_selected_date"],q["semantic_selected_date"])==
                        (str(old[-1]) if old else "",str(new[-1][0]) if new else "") and
                        (int(q["structural_days"]),int(q["semantic_days"]))==(len(old),len(new)),
                        f"{key}/{m}: coverage mismatch")
            captured=[i for i in session_dates if 1<=(d-i).days<=28]
            n=sum((d-i).days<=7 for i in captured)
            full=(d-first).days>=7
            require(f["logged_days7"]==(str(n) if full else "") and
                    f["recency28"]==(str((d-DAY-captured[-1]).days) if captured else ""),f"{key}: session history")
            for field,valid in (("logged_days7",full),("recency28",bool(captured)),("baseline",bool(sem_days))):
                q=next(quality)
                require(tuple(q[k] for k in KEY)==key and q["definition_id"]==field and
                        int(q["semantic_eligible"])==valid,f"{key}/{field}: metadata mismatch")
                if field=="baseline":
                    require(int(q["structural_eligible"])==bool(struct_days) and
                            q["reason"]==("eligible" if valid else "abstain_no_qualifying_wellness"),
                            f"{key}: abstention mismatch")
            for target,stream in targets.items():
                _,m,gap=TARGETS[target]
                t=next(stream)
                options=[i for i in source if 1<=(i-d).days<=gap and any(r[m].strip() for r in source[i])]
                day=min(options) if options else None
                group=source.get(day,[])
                values={numeric(r[m]) for r in group if r[m].strip()}
                structural=len(values)==1
                semantic=structural and 0 not in values
                if day is None:
                    reason = "right_censored" if d+gap*DAY > last else "no_response"
                elif not structural:
                    reason = "conflicting_values"
                else:
                    reason = "eligible" if semantic else "ambiguous_zero"
                actual=json.loads(t["original_observations_json"])
                originals=[{k:r[k] for k in ("source_file","source_row","effective_time_frame",m)} for r in group]
                value=str(next(iter(values))) if structural else ""
                require((t["participant_id"],t["anchor_date_utc"],t["target_id"])==(pid,str(d),target) and
                        t["response_date"]==(str(day) if day else "") and
                        t["gap_days"]==(str((day-d).days) if day else "") and actual==originals and
                        t["intended_start"]==str(d+DAY) and t["horizon_end"]==str(d+gap*DAY) and
                        t["reason"]==reason and
                        t["structural_value"]==value and t["semantic_value"]==(value if semantic else "") and
                        int(t["conflict"])==(len(values)>1) and int(t["zero_present"])==(0 in values) and
                        int(t["structural_valid"])==structural and int(t["semantic_valid"])==semantic and
                        int(t["modeling_eligible"])==(semantic and bool(sem_days)) and
                        int(t["structural_baseline_labeled"])==(structural and bool(struct_days)),
                        f"{key}/{target}: response or eligibility mismatch")
    for stream in (daily,quality,*targets.values()):
        require(next(stream,None) is None,"Unexpected trailing participant-day rows")

    seen=set()
    for row in staged("session_records"):
        k=(S,row["source_file"],row["source_row"])
        pid,d,r=locators[k]
        require(k not in seen and row["event_date_utc"]==str(d) and all(row[c]==r[c] for c in INPUTS[S][2]),
                f"Session mismatch: {k}")
        seen.add(k)
    require(len(seen)==783,"Session preservation mismatch")
    evidence=set()
    line_count=0
    for row in staged("lineage"):
        line_count+=1
        if not row["source_row"]:
            require(not row["source_file"] and not row["source_time"] and row["role"] not in ("selected","logged"),
                    "Empty provenance with invalid role")
            continue
        name,file,index=row["processed_table"],row["source_file"],row["source_row"]
        pid,day,r=locators[name,file,index]
        field=row["source_field"]
        require(row["source_run_id"]==SOURCE_RUN and row["participant_id"]==pid and
                row["original_value"]==r[field] and row["source_time"]==r["effective_time_frame" if name==W else "end_date_time"]
                and row["window_start"]<=str(day)<=row["window_end"],f"Bad lineage: {file}:{index}/{field}")
        if row["output_table"]=="source_wellness":
            evidence.add((file,index,field))
        elif row["output_table"].startswith("target_"):
            require(str(day)>row["anchor_date_utc"],"Target lineage outside future")
        else:
            require(str(day)<row["anchor_date_utc"],"Predictor lineage includes anchor day or future")
    require(len(evidence)==1747*len(METRICS) and line_count==sizes["lineage"],"Incomplete source lineage")
    require(sizes["manual_features"]==2195 and sizes["coverage_eligibility"]==21950 and
            all(sizes["target_"+t]==2195 for t in TARGETS),"Anchor join cardinality mismatch")
    defs=list(staged("feature_definitions"))
    require([r["feature_id"] for r in defs if r["role"]=="predictor"]==PREDICTORS and len(PREDICTORS)==16,
            "Group A allowlist mismatch")


def build(stage,src):
    run_id=str(uuid.uuid4())
    now=datetime.now(timezone.utc).isoformat()
    inputs=[src/f for f in (*INPUTS,"preprocessing_report.json","schema_manifest.json")]+[SPEC,REFERENCE,ISSUES,Path(__file__).resolve()]
    hashes={str(p):sha(p) for p in inputs}
    reference_rows=list(rows(REFERENCE))
    ref={r["participant_id"]:r for r in reference_rows}
    require(len(reference_rows)==len(ref)==16,"D3 participant inventory mismatch")
    wellness,sessions=load_sources(src,ref)
    sizes=Counter()
    ledger=[]
    def check(name, expected, actual):
        require(actual==expected,f"{name}: expected {expected!r}, got {actual!r}")
        ledger.append((run_id,name,expected,actual,"PASS"))

    with ExitStack() as stack:
        writers={}
        for table,fields in SCHEMAS.items():
            f=stack.enter_context((stage/(table+".csv")).open("x",encoding="utf-8",newline=""))
            writers[table]=csv.writer(f)
            writers[table].writerow(fields)
        def emit(table,*values):
            require(len(values)==len(SCHEMAS[table]),f"{table}: row width")
            writers[table].writerow(values)
            sizes[table]+=1
        for fid,source,unit,window,minimum,formula in definitions():
            emit("feature_definitions",fid,SPEC_VERSION,"predictor",source,unit,window,minimum,formula,
                 "D-1 UTC research boundary; actual reporting time unknown")
        total=Counter()
        all_zero=[]
        for pid in sorted(ref):
            for day,group in wellness[pid].items():
                for r in group:
                    if all(numeric(r[m])==0 for m in METRICS):
                        all_zero.append((pid,int(r["source_row"]),str(day)))
                    for m in METRICS:
                        value=numeric(r[m])
                        role="blank" if value is None else ("ambiguous_zero" if value==0 else "original")
                        emit("lineage","source_wellness",pid,day,m,day,day,SOURCE_RUN,W,r["source_file"],
                             r["source_row"],r["effective_time_frame"],m,r[m],role)
            total.update(participant(pid,wellness[pid],sessions[pid],ref[pid],emit,check,now))
        check("entirely zero source rows",[("p05",40,"2019-12-12"),("p05",48,"2019-12-20")],sorted(all_zero))
        for k,expected in {"anchors":2195,"baseline_struct":2168,"baseline_sem":2168,
                           "logged_days7":2083,"recency28":1926}.items():
            check(k,expected,total[k])
        check("abstentions",27,total["anchors"]-total["baseline_sem"])
        for m in METRICS:
            check("newly null/"+m,50 if m=="readiness" else 0,total["struct_"+m]-total["sem_"+m])
            check("older source/"+m,{"readiness":33,"mood":1,"stress":1}.get(m,0),total["replaced_"+m])
        target_fields=["struct","struct_baseline","sem","sem_baseline","sem_baseline_uniq"]
        expected={"R":[1708,1691,1638,1623,1623],"F":[1708,1691,1708,1691,1691],"O":[2175,2149,2098,2075,1623]}
        for code,values in expected.items():
            check("target/"+code,values,[total[code+"_"+k] for k in target_fields])
        regs={r["issue_id"]:r for r in rows(ISSUES) if r["dataset"]=="PMData"}
        for i in range(1,6):
            k=f"M2-PMD-{i:03}"
            r=regs[k]
            check("issue/"+k,"closed" if i==1 else "open",r["status"])
            emit("unresolved_issues",k,r["status"],r["resolution"] or r["safe_handling"],r["evidence_reference"] or ISSUES.name)
        for k,restriction in {
            "phase_c":"Formal Phase C owner sign-off and explicit-path execution verification pending.",
            "availability":"UTC effective/end time does not establish availability, local calendar or enrollment.",
            "application":"Verify scale, unit, available_at and edit versions. Same-day inputs need separate validation.",
            "zero":"Wellness zero semantics unresolved. Retain source values; withhold ambiguous predictors and labels.",
            "wearable":"Native-day assessment retained in D3. Wearable features conditional; paired calendar unresolved.",
            "scope":"No Group C calculations, deferred Group D features, session-only fallback, imputation or pooling.",
            "rights":"PMData non-commercial licence and attribution require clearance before deployment or redistribution."
        }.items():
            emit("unresolved_issues",k,"pending",restriction,SPEC.name)
    audit_staged(stage,wellness,sessions,sizes)
    for name in ("source hashes, schemas and source locators","staged history, participant isolation and calendar boundaries",
                 "truncated-history invariance","staged first response, conflicts, zeros, distinct labels and abstentions",
                 "staged session preservation, lineage and join cardinality","predictor allowlist"):
        check(name,"pass","pass")
    require(hashes=={str(p):sha(p) for p in inputs},"Input hashes changed during execution")
    check("unchanged input hashes","pass","pass")
    with (stage/"validation_results.csv").open("a",encoding="utf-8",newline="") as f:
        csv.writer(f).writerows(ledger)
    sizes["validation_results"]=len(ledger)
    with (stage/"transformation_log.csv").open("a",encoding="utf-8",newline="") as f:
        writer=csv.writer(f)
        for name,operation in OPS.items():
            writer.writerow((run_id,name,operation,sizes[name]))
    sizes["transformation_log"]=len(OPS)
    outputs={}
    for table,fields in SCHEMAS.items():
        path=stage/(table+".csv")
        require(sum(1 for _ in rows(path,fields))==sizes[table],f"{table}: staged schema/count mismatch")
        outputs[path.name]={"columns":fields,"rows":sizes[table],"sha256":sha(path)}
    report={"dataset":"PMData","run_id":run_id,"source_run_id":SOURCE_RUN,"version":VERSION,
            "specification_version":SPEC_VERSION,"calculation_time_utc":now,"processed_dir":str(src),
            "inputs_sha256_before_and_after":hashes,"outputs":outputs,"predictors":PREDICTORS,
            "participants":len(ref),"counts":dict(total),"abstentions":27,"cutoff_policy":POLICY,
            "availability":"Historical reporting time and local-day alignment unverified",
            "status":"PASS with documented restrictions"}
    path=stage/"execution_report.json"
    path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    (stage/"execution_report.sha256").write_text(sha(path)+"  execution_report.json\n",encoding="ascii")
    return report


def run(src,output,overwrite=False,dry_run=False):
    require(not output.is_symlink(),"Output must not be a symbolic link")
    src,output=src.resolve(),output.resolve()
    for protected in (src,BASE/"raw",BASE/"processed",BASE/"features/SoccerMon",ROOT/"docs",ROOT/"scripts"):
        protected=protected.resolve()
        require(not (output.is_relative_to(protected) or protected.is_relative_to(output)),
                f"Output overlaps protected path {protected}")
    require(src.is_dir(),f"Missing processed directory {src}")
    if dry_run:
        with tempfile.TemporaryDirectory(prefix="pmdata-d4-") as tmp:
            report=build(Path(tmp),src)
            print(f"Dry run passed: {report['counts']['baseline_sem']} eligible anchors.")
        return
    output.parent.mkdir(parents=True,exist_ok=True)
    lock=output.with_name("."+output.name+".lock")
    with lock.open("x") as f:
        f.write(f"PMData D4 process {os.getpid()}")
    try:
        existed=output.exists()
        if existed:
            require(overwrite and output.is_dir(),f"Destination exists; --overwrite required: {output}")
            if any(output.iterdir()):
                owned={k+".csv" for k in SCHEMAS}|{"execution_report.json","execution_report.sha256"}
                require({p.name for p in output.iterdir()}==owned and
                        all(p.is_file() and not p.is_symlink() for p in output.iterdir()),
                        "Destination contains unrelated entries")
                old=read_json(output/"execution_report.json")
                require(old.get("dataset")=="PMData" and old.get("source_run_id")==SOURCE_RUN,
                        "Destination is not a PMData feature release")
        with tempfile.TemporaryDirectory(dir=output.parent,prefix=".pmdata-d4-") as tmp:
            stage=Path(tmp)/"release"
            stage.mkdir()
            report=build(stage,src)
            backup=output.with_name(f".{output.name}.{uuid.uuid4().hex}.previous")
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
            print(f"Published {report['run_id']} to {output}; {report['counts']['baseline_sem']} eligible anchors.")
    finally:
        lock.unlink()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=VERSION)
    parser.add_argument("--processed-dir",type=Path,default=BASE/"processed/PMData")
    parser.add_argument("--output-dir",type=Path,default=BASE/"features/PMData/v1.0")
    parser.add_argument("--dry-run",action="store_true",help="Validate in temporary storage")
    parser.add_argument("--overwrite",action="store_true",help="Replace a previous PMData release")
    args=parser.parse_args()
    try:
        run(args.processed_dir,args.output_dir,args.overwrite,args.dry_run)
    except (OSError,ValueError,KeyError,csv.Error,StopIteration) as exc:
        logging.error("[FAIL] %s",exc)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
