"""Risk analysis on the validated scanner — what to expect on a $200k account.

1. Position sizing: return vs drawdown at different risk-per-trade levels.
2. Monte Carlo: shuffle trade order 2000x to find the REALISTIC worst-case
   drawdown (not just the one lucky historical path).
"""
import os
from collections import defaultdict
from dataclasses import replace
import numpy as np
import pandas as pd
from orb_engine import ORBParams, simulate

DATA = r"C:\Users\Ego\Desktop\trades\data"
ACCOUNT = 200_000
PAIRS = {
    "gold": ("xauusd_m5_duka.parquet", 0.30), "silver": ("m5_silver.parquet", 0.02),
    "wti": ("m5_wti.parquet", 0.03), "eurusd": ("m5_eurusd.parquet", 0.00010),
    "gbpusd": ("m5_gbpusd.parquet", 0.00012), "usdjpy": ("m5_usdjpy.parquet", 0.012),
    "audusd": ("m5_audusd.parquet", 0.00012), "usdcad": ("m5_usdcad.parquet", 0.00015),
    "sp500": ("m5_sp500.parquet", 0.5), "nikkei": ("m5_nikkei.parquet", 8.0),
}
BASE = ORBParams(open_h=9, open_m=30, or_minutes=30, use_trend=True,
                 use_volume=True, vol_mult=2.5, rr=2.5, confirm_close=True)

# scanner selection: top 3/day by volume score
all_tr = []
for name, (fn, sp) in PAIRS.items():
    path = os.path.join(DATA, fn)
    if not os.path.exists(path):
        continue
    for t in simulate(pd.read_parquet(path), replace(BASE, spread=sp)):
        t["pair"] = name
        all_tr.append(t)
byday = defaultdict(list)
for t in all_tr:
    byday[t["day"]].append(t)
sel = []
for day, lst in byday.items():
    lst.sort(key=lambda x: x["score"], reverse=True)
    sel += lst[:3]
sel.sort(key=lambda x: x["day"])
R = np.array([t["R"] for t in sel])
days = sorted(set(t["day"] for t in sel))
years = (int(days[-1][:4]) - int(days[0][:4])) + 1
n_trade_days = len(set(t["day"] for t in sel))

def curve(R, risk_pct):
    eq = ACCOUNT; peak = eq; mdd = 0.0
    for r in R:
        eq *= (1 + risk_pct / 100 * r); peak = max(peak, eq); mdd = max(mdd, (peak - eq) / peak)
    return eq, mdd

print(f"Scanner: {len(R)} trades over {years} yrs ({days[0]}..{days[-1]}), {n_trade_days} trading days\n")
print(f"{'risk/trade':<12}{'$/trade':>9}{'total return':>14}{'maxDD %':>10}{'maxDD $':>11}{'~$/day':>9}")
for rp in (0.25, 0.5, 1.0, 1.5, 2.0):
    eq, mdd = curve(R, rp)
    gain = eq - ACCOUNT
    per_day = gain / (years * 252)
    print(f"{str(rp)+'%':<12}{ACCOUNT*rp/100:>9,.0f}{(eq/ACCOUNT-1)*100:>13,.0f}%{mdd*100:>9.1f}%"
          f"{mdd*eq:>11,.0f}{per_day:>9,.0f}")

# Monte Carlo at 0.5% and 1.0%
print("\n=== Monte Carlo (2000 shuffles) — realistic worst case ===")
rng = np.random.default_rng(42)
for rp in (0.5, 1.0):
    dds = []
    for _ in range(2000):
        s = rng.permutation(R)
        _, mdd = curve(s, rp)
        dds.append(mdd * 100)
    dds = np.array(dds)
    print(f"  risk {rp}%:  median maxDD {np.median(dds):.1f}%   "
          f"bad case (95th) {np.percentile(dds,95):.1f}%   worst {dds.max():.1f}%")
