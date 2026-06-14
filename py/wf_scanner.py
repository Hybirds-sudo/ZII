"""Walk-forward validation of the day-trade scanner (Phase 4 gate).

For each test year: choose the best (vol_mult, rr) using ONLY prior years
(in-sample), then trade that year out-of-sample with those settings. Chain the
OOS years into one honest equity curve. Daily top-3 selection is independent of
the split, so we pre-simulate each combo once.
"""
import os, glob, itertools
from collections import defaultdict
from dataclasses import replace
import numpy as np
import pandas as pd
from orb_engine import ORBParams, simulate

DATA = r"C:\Users\Ego\Desktop\trades\data"
SPREAD = {"gold": 0.30, "silver": 0.02, "wti": 0.03, "eurusd": 0.00010,
          "gbpusd": 0.00012, "usdjpy": 0.012, "audusd": 0.00012, "usdcad": 0.00015}
FILES = {"gold": "xauusd_m5_duka.parquet"}
for f in glob.glob(os.path.join(DATA, "m5_*.parquet")):
    name = os.path.basename(f)[3:-8]
    if "_" not in name and name in SPREAD:
        FILES[name] = os.path.basename(f)

BASE = ORBParams(open_h=9, open_m=30, or_minutes=30, use_trend=True,
                 use_volume=True, confirm_close=True)
GRID = list(itertools.product((1.5, 2.0, 2.5), (1.5, 2.0, 2.5)))  # vol_mult, rr
TOP_N = 3

# pre-simulate every combo across every pair, select top-3/day per combo
combo_sel = {}
for vm, rr in GRID:
    allt = []
    for name, fn in FILES.items():
        p = replace(BASE, vol_mult=vm, rr=rr, spread=SPREAD.get(name, 0.0))
        for t in simulate(pd.read_parquet(os.path.join(DATA, fn)), p):
            allt.append(t)
    byday = defaultdict(list)
    for t in allt:
        byday[t["day"]].append(t)
    sel = []
    for day, lst in byday.items():
        lst.sort(key=lambda x: x["score"], reverse=True)
        sel += lst[:TOP_N]
    combo_sel[(vm, rr)] = sel

def pf_of(trades):
    R = np.array([t["R"] for t in trades])
    if len(R) == 0: return 0, 0
    w, l = R[R > 0], R[R < 0]
    return (w.sum() / -l.sum() if len(l) else 99), len(R)

years = sorted({t["day"][:4] for sel in combo_sel.values() for t in sel})
TRAIN_MIN = 4
print(f"pairs: {list(FILES)}\ngrid: {len(GRID)} combos   years: {years[0]}-{years[-1]}\n")
print(f"{'year':<6}{'chosen vm/rr':<14}{'OOS trd':>8}{'OOS PF':>8}{'OOS R':>8}")

eq = 100000.0; peak = eq; maxdd = 0.0; pos = tot = 0
for i, ty in enumerate(years):
    if i < TRAIN_MIN:
        continue
    # choose best combo on in-sample (years < ty)
    best, best_pf = None, -1
    for combo, sel in combo_sel.items():
        ins = [t for t in sel if t["day"][:4] < ty]
        pf, n = pf_of(ins)
        if n >= 50 and pf > best_pf:
            best, best_pf = combo, pf
    if best is None:
        continue
    oos = [t for t in combo_sel[best] if t["day"][:4] == ty]
    pf, n = pf_of(oos)
    Rsum = sum(t["R"] for t in oos)
    print(f"{ty:<6}{str(best):<14}{n:>8}{round(pf,2):>8}{round(Rsum,1):>8}")
    eq *= (1 + 0.01 * Rsum); peak = max(peak, eq); maxdd = max(maxdd, (peak - eq) / peak)
    tot += 1; pos += 1 if Rsum > 0 else 0

print(f"\nOOS profitable years: {pos}/{tot}")
print(f"Chained OOS return: {round((eq/100000-1)*100,1)}%   OOS max drawdown: {round(maxdd*100,1)}%")
