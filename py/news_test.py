"""News-avoidance check: how does our setup perform on big-news days vs normal?

Start with NFP day (first Friday of the month, 8:30 NY) — the biggest recurring
USD event, exactly computable with zero external data. If our trades do worse on
those days, a news filter helps (and we need it for the prop firm anyway).
"""
import os, datetime
from collections import defaultdict
from dataclasses import replace
import numpy as np
import pandas as pd
from orb_engine import ORBParams, simulate

DATA = r"C:\Users\Ego\Desktop\trades\data"
PAIRS = {
    "gold": ("xauusd_m5_duka.parquet", 0.30), "silver": ("m5_silver.parquet", 0.02),
    "wti": ("m5_wti.parquet", 0.03), "eurusd": ("m5_eurusd.parquet", 0.00010),
    "gbpusd": ("m5_gbpusd.parquet", 0.00012), "usdjpy": ("m5_usdjpy.parquet", 0.012),
    "audusd": ("m5_audusd.parquet", 0.00012), "usdcad": ("m5_usdcad.parquet", 0.00015),
    "sp500": ("m5_sp500.parquet", 0.5), "nikkei": ("m5_nikkei.parquet", 8.0),
}
BASE = ORBParams(open_h=9, open_m=30, or_minutes=30, use_trend=True,
                 use_volume=True, vol_mult=2.5, rr=2.5, confirm_close=True)


def is_nfp(day):   # first Friday of the month
    y, m, d = int(day[:4]), int(day[4:6]), int(day[6:])
    dt = datetime.date(y, m, d)
    return dt.weekday() == 4 and d <= 7


# collect scanner's selected setups (top 3/day by volume score)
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


def stats(trades):
    R = np.array([t["R"] for t in trades])
    if len(R) == 0:
        return "no trades"
    w, l = R[R > 0], R[R < 0]
    pf = w.sum() / -l.sum() if len(l) else 99
    return f"{len(R):>5} trades   win {round(100*len(w)/len(R),1)}%   PF {round(pf,2)}   exp {round(R.mean(),3)}R"


nfp = [t for t in sel if is_nfp(t["day"])]
normal = [t for t in sel if not is_nfp(t["day"])]
print("NFP days (1st Fri):", stats(nfp))
print("Normal days:       ", stats(normal))
print("\nAll days:          ", stats(sel))
print("Without NFP days:  ", stats(normal))
