#!/usr/bin/env python3
"""
ShaktiKram_ML - READ-ONLY inspection of the 3-7RM raw inputs (Phase C, Model 1, Step 1).

Prints structure facts needed to finish the preprocessing plan. It never modifies a raw file,
never writes next to the raw files, and is NOT a preprocessing script.
Output: console + <project root>/datasets/_audit/step1_3-7rm_input_inspection.txt (git-ignored folder).

Run from anywhere:  python inspect_3_7rm_inputs.py --project-root "F:\\Projects\\ShaktiKram_ML"
Needs: openpyxl
"""
import argparse, io, math, sys
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter as L

EXPECTED_SCAL = ['SUBJECT_NUMBER', 'GENDER', 'AGE-ANSUR88', 'WEIGHT', 'ACR_HT-SIT', 'ACR-RADL_LNTH', 'AXILLA_HT', 'BIACROMIAL_BRTH', 'BIDELTOID_BRTH', 'BUTT_DEPTH', 'CALF_HT', 'CERVIC_HT_SITTING', 'CHEST_BRTH', 'CHEST_DEPTH', 'CHEST_HT', 'CROTCH_HT', 'FOOT_BRTH', 'FOOT_LNTH', 'FOREARM-HAND_LENTH', 'HAND_BRTH_AT_METACARPALE', 'HAND_LNTH', 'HEAD_BRTH', 'HEAD_LNTH', 'HEEL_BRTH', 'HIP_BRTH', 'ILIOCRISTALE_HT', 'INTERPUPILLARY_DIST', 'PATELLA-MID_HT', 'LATERAL_FEMORAL_EPICONDYLE_HT', 'LATERAL-MALLEOUS_HT', 'RADIALE-STYLION_LNTH', 'SCYE_DEPTH', 'SHOULDER_ELBOW_LNTH', 'SHOULDER_LNTH', 'SLEEVE-OUTSEAM_LNTH', 'STATURE', 'SUPRASTERNALE_HT', 'TENTH_RIB', 'TROCHANTERION_HT', 'WRIST_CIRC-STYLION']
RAW = Path('datasets/progress_tracking/raw/3-7RM_Strength_Test')


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def decimals(v):
    s = repr(float(v))
    return len(s.split('.')[1]) if '.' in s and 'e' not in s else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project-root', required=True)
    a = ap.parse_args()
    root = Path(a.project_root)
    raw = root / RAW
    buf = io.StringIO()

    def out(*x):
        t = ' '.join(str(i) for i in x)
        print(t); buf.write(t + '\n')

    data_p, scal_p = raw / 'Data.xlsx', raw / 'ScalingData_all_measure_variables.xlsx'
    for p in (data_p, scal_p):
        if not p.exists():
            sys.exit(f'Missing input: {p}')
    out('== INPUT FILES'); [out(p, p.stat().st_size, 'bytes') for p in (data_p, scal_p)]
    wb = load_workbook(data_p, data_only=True)       # cached values
    wf = load_workbook(data_p, data_only=False)      # formulas
    out('\n== Data.xlsx sheets:', [(w.title, w.sheet_state, w.max_row, w.max_column) for w in wb.worksheets])
    nform = {w.title: sum(1 for row in w.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith('=')) for w in wf.worksheets}
    out('formula cells per sheet:', nform)

    # ---------------- 3-7RM
    ws = wb['3-7RM']
    out('\n== SHEET 3-7RM  merged ranges:', [str(r) for r in ws.merged_cells.ranges][:40])
    for r in (1, 2):
        out(f'row {r}:', [(f'{L(c)}{r}', ws.cell(r, c).value) for c in range(1, 34) if ws.cell(r, c).value is not None])
    ids = [ws.cell(r, 1).value for r in range(3, 31)]
    out('participant IDs rows 3-30 (col A):', ids)
    out('rows 31-36 any non-empty cell:', [(r, c, ws.cell(r, c).value) for r in range(31, 37) for c in range(1, 34) if ws.cell(r, c).value not in (None, '')][:10])
    out('\nper exercise pair (cols D..AG): header-row2 | n_numeric | n_missing | n_text | n_negative | n_zero | n_frac_reps | n_reps_outside_3_7 | max_load_decimals')
    for c in range(4, 34, 2):
        name = ws.cell(1, c).value
        h = (ws.cell(2, c).value, ws.cell(2, c + 1).value)
        loads = [ws.cell(r, c).value for r in range(3, 31)]; reps = [ws.cell(r, c + 1).value for r in range(3, 31)]
        out(f'{L(c)}:{L(c+1)} {name!r} {h} | num={sum(map(is_num, loads))}/{sum(map(is_num, reps))} '
            f'missing={sum(v in (None, "") for v in loads)}/{sum(v in (None, "") for v in reps)} '
            f'text={sum(isinstance(v, str) and v != "" for v in loads)}/{sum(isinstance(v, str) and v != "" for v in reps)} '
            f'neg={sum(is_num(v) and v < 0 for v in loads)} zero={sum(is_num(v) and v == 0 for v in loads)} '
            f'fracreps={sum(is_num(v) and v != int(v) for v in reps)} outside3_7={sum(is_num(v) and not 3 <= v <= 7 for v in reps)} '
            f'maxdec={max([decimals(v) for v in loads if is_num(v)] or [0])}')

    # ---------------- General descriptives
    g = wb['General descriptives']
    out('\n== SHEET General descriptives  merged:', [str(r) for r in g.merged_cells.ranges][:20])
    for r in (1, 2):
        out(f'row {r}:', [(f'{L(c)}{r}', g.cell(r, c).value) for c in range(1, 15) if g.cell(r, c).value is not None])
    gid = [g.cell(r, 3).value for r in range(3, 31)]
    out('participant IDs rows 3-30 (col C):', gid)
    for col, nm in ((4, 'gender'), (5, 'age'), (6, 'mass'), (7, 'height'), (8, 'BMI'), (9, 'bf_frac'), (10, 'bf_pct'), (11, 'experience'), (12, 'training_sessions')):
        vals = [g.cell(r, col).value for r in range(3, 31)]
        out(f'  col {L(col)} {nm}: numeric={sum(map(is_num, vals))} missing={sum(v in (None, "") for v in vals)} text/other={[v for v in vals if not is_num(v) and v not in (None, "")][:4]} sample={vals[:3]}')
    pairs = [(g.cell(r, 9).value, g.cell(r, 10).value) for r in range(3, 31)]
    out('  col J == col I*100 (tolerance 1e-6):', sum(is_num(i) and is_num(j) and abs(i * 100 - j) < 1e-6 for i, j in pairs), 'of', len(pairs))
    out('  rows 31-46, first non-empty cells per row:')
    for r in range(31, 47):
        cells = [(f'{L(c)}{r}', g.cell(r, c).value) for c in range(1, 15) if g.cell(r, c).value not in (None, '')]
        if cells: out('   ', cells[:5])

    # ---------------- ScalingData
    ws2 = load_workbook(scal_p, data_only=True)
    out('\n== ScalingData sheets:', [(w.title, w.sheet_state, w.max_row, w.max_column) for w in ws2.worksheets])
    s = ws2['Scal_dat']
    hdr = [s.cell(1, c).value for c in range(1, s.max_column + 1)]
    out('header row 1 equals the 40 expected names in order:', hdr == EXPECTED_SCAL)
    if hdr != EXPECTED_SCAL:
        out('  differences:', [(i + 1, h, e) for i, (h, e) in enumerate(zip(hdr, EXPECTED_SCAL)) if h != e], 'len', len(hdr))
    rows = [[s.cell(r, c).value for c in range(1, 41)] for r in range(2, s.max_row + 1)]
    out('data rows (non-empty first cell):', sum(1 for x in rows if x[0] not in (None, '')))
    sid = [x[0] for x in rows if x[0] not in (None, '')]
    out('SUBJECT_NUMBER values:', sid, '| unique:', len(set(sid)))
    out('GENDER values:', sorted({x[1] for x in rows}, key=str), '| AGE-ANSUR88 range:', (min(x[2] for x in rows if is_num(x[2])), max(x[2] for x in rows if is_num(x[2]))))
    bad = [(EXPECTED_SCAL[c], r + 2, rows[r][c]) for r in range(len(rows)) for c in range(3, 40) if rows[r][c] is not None and not is_num(rows[r][c])]
    miss = {EXPECTED_SCAL[c]: sum(x[c] is None for x in rows) for c in range(40) if any(x[c] is None for x in rows)}
    out('non-numeric / text cells in measurement columns:', bad[:10], '| columns with missing:', miss)

    # ---------------- ID cross-check
    a1, a2, a3 = set(map(str, ids)), set(map(str, gid)), set(map(str, sid))
    out('\n== ID CROSS-CHECK (exact string match)')
    out('3-7RM col A vs General descriptives col C equal:', a1 == a2, '| only-in-A:', sorted(a1 - a2), '| only-in-C:', sorted(a2 - a1))
    out('3-7RM col A vs Scal_dat SUBJECT_NUMBER equal:', a1 == a3, '| only-in-A:', sorted(a1 - a3)[:6], '| only-in-Scal:', sorted(a3 - a1)[:6])

    # ---------------- docs (read-only)
    for d in ('README.txt', 'TestProtocol.txt'):
        p = raw / d
        out(f'\n== {d}', '(missing)' if not p.exists() else '')
        if p.exists():
            out(p.read_text(encoding='utf-8', errors='replace')[:2500])
    tgt = root / 'datasets' / '_audit'; tgt.mkdir(exist_ok=True)
    (tgt / 'step1_3-7rm_input_inspection.txt').write_text(buf.getvalue(), encoding='utf-8')
    print('\nWritten:', tgt / 'step1_3-7rm_input_inspection.txt')


if __name__ == '__main__':
    main()
