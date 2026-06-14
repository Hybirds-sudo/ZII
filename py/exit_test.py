"""Fixed target vs partial-profit+breakeven exit, on the full scanner.
For a prop account we care about PF, expectancy AND drawdown smoothness."""
import os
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


def scan(exit_mode):
    all_tr = []
    for name, (fn, sp) in PAIRS.items():
        path = os.path.join(DATA, fn)
        if not os.path.exists(path):
            continue
        for t in simulate(pd.read_parquet(path), replace(BASE, spread=sp, exit_mode=exit_mode)):
            all_tr.append(t)
    byday = defaultdict(list)
    for t in all_tr:
        byday[t["day"]].append(t)
    sel = []
    for day, lst in byday.items():
        lst.sort(key=lambda x: x["score"], reverse=True)
        sel += lst[:3]
    sel.sort(key=lambda x: x["day"])
    return np.array([t["R"] for t in sel])


def report(name, R):
    w, l = R[R > 0], R[R < 0]
    eq = 100000.0; peak = eq; mdd = 0.0
    for r in R:
        eq *= (1 + 0.005 * r); peak = max(peak, eq); mdd = max(mdd, (peak - eq) / peak)
    print(f"{name:<10}{len(R):>7}{round(100*len(w)/len(R),1):>8}%{round(w.sum()/-l.sum(),2):>8}"
          f"{round(R.mean(),3):>9}{round(mdd*100,1):>9}%")


print(f"{'exit':<10}{'trades':>7}{'win':>8}{'PF':>9}{'expR':>9}{'maxDD@0.5%':>11}")
report("fixed", scan("fixed"))
report("partial", scan("partial"))
