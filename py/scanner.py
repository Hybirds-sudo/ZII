"""THE DAY-TRADE SCANNER.

Runs the volume-breakout setup across all pairs. Each day it ranks every
triggered setup by volume strength (the order-flow score) and keeps only the
TOP N — your daily 2-3 best setups. Backtests that combined watchlist so we
see the real, diversified, day-trade performance.
"""
import os, sys
from collections import defaultdict
from dataclasses import replace
import numpy as np
import pandas as pd
from orb_engine import ORBParams, simulate

DATA = r"C:\Users\Ego\Desktop\trades\data"
PAIRS = {   # the 10 pairs that PASSED the objective scorecard (PF_recent>=1.15)
    "gold":   ("xauusd_m5_duka.parquet", 0.30),
    "silver": ("m5_silver.parquet", 0.02),
    "wti":    ("m5_wti.parquet", 0.03),
    "eurusd": ("m5_eurusd.parquet", 0.00010),
    "gbpusd": ("m5_gbpusd.parquet", 0.00012),
    "usdjpy": ("m5_usdjpy.parquet", 0.012),
    "audusd": ("m5_audusd.parquet", 0.00012),
    "usdcad": ("m5_usdcad.parquet", 0.00015),
    "sp500":  ("m5_sp500.parquet", 0.5),
    "nikkei": ("m5_nikkei.parquet", 8.0),
}
# NOTE: indices/crypto were tested but HURT (crypto volume spikes hijack the
# ranking; NY-9:30 session doesn't fit them). They need per-market sessions +
# normalised scoring + their own validation before inclusion. Parked for now.
# m5_sp500/nas100/dow/dax/ftse/nikkei/btcusd/ethusd downloaded & available.
TOP_N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
RISK = 1.0   # % per trade

BASE = ORBParams(open_h=9, open_m=30, or_minutes=30, rr=2.5, use_trend=True,
                 use_volume=True, vol_mult=2.5, confirm_close=True)

# collect setups from every pair
all_tr = []
for name, (fn, sp) in PAIRS.items():
    path = os.path.join(DATA, fn)
    if not os.path.exists(path):
        continue
    df = pd.read_parquet(path)
    for t in simulate(df, replace(BASE, spread=sp)):
        t["pair"] = name
        all_tr.append(t)

# each day: rank by volume score, keep top N
byday = defaultdict(list)
for t in all_tr:
    byday[t["day"]].append(t)
selected = []
for day, lst in byday.items():
    lst.sort(key=lambda x: x["score"], reverse=True)
    selected += lst[:TOP_N]
selected.sort(key=lambda x: x["day"])


def metrics(trades, label):
    if not trades:
        print(f"{label}: no trades"); return
    R = np.array([t["R"] for t in trades])
    w, l = R[R > 0], R[R < 0]
    eq = 100000.0; peak = eq; maxdd = 0.0
    for r in R:
        eq *= (1 + RISK / 100 * r); peak = max(peak, eq); maxdd = max(maxdd, (peak - eq) / peak)
    print(f"{label}")
    print(f"  trades {len(R)}  (~{len(R)//11}/yr)   win {round(100*len(w)/len(R),1)}%   "
          f"PF {round(w.sum()/-l.sum(),2)}   exp {round(R.mean(),3)}R")
    print(f"  net {round((eq/100000-1)*100,1)}% at {RISK}%/trade   maxDD {round(maxdd*100,1)}%")


print(f"=== SCANNER — top {TOP_N} setups/day across {len(PAIRS)} pairs ===\n")
metrics(all_tr, "ALL setups (no ranking filter)")
print()
metrics(selected, f"TOP {TOP_N}/day (by volume score)")

# per-pair share of the selected watchlist
share = defaultdict(int)
for t in selected:
    share[t["pair"]] += 1
print("\nselected setups by pair:", dict(share))

# year-by-year (selected)
years = defaultdict(list)
for t in selected:
    years[t["day"][:4]].append(t["R"])
print(f"\n{'year':<6}{'trades':>8}{'PF':>7}{'totalR':>9}")
pos = tot = 0
for y in sorted(years):
    rr = np.array(years[y]); w = rr[rr > 0]; l = rr[rr < 0]
    pf = round(w.sum()/-l.sum(), 2) if len(l) else 99
    print(f"{y:<6}{len(rr):>8}{pf:>7}{round(rr.sum(),1):>9}")
    tot += 1; pos += 1 if rr.sum() > 0 else 0
print(f"\nprofitable years: {pos}/{tot}")

# sample recent watchlist
print("\n=== most recent 8 selected setups (your watchlist style) ===")
for t in selected[-8:]:
    d = t["day"]
    print(f"  {d[:4]}-{d[4:6]}-{d[6:]}  {t['pair']:<7} {'LONG ' if t['long'] else 'SHORT'}  "
          f"vol x{round(t['score'],1)}  -> {round(t['R'],2)}R")
