"""Score every market objectively so we KEEP the good pairs and DROP the bad.

Per market: how our setup actually performs (PF, full + recent) and the Kaufman
Efficiency Ratio (trendiness, 0-1, higher = cleaner trends = breakout-friendly).
Ranks them and flags KEEP vs DROP.
"""
import os
import numpy as np
import pandas as pd
from dataclasses import replace
from orb_engine import ORBParams, run

DATA = r"C:\Users\Ego\Desktop\trades\data"
MARKETS = {
    "gold": ("xauusd_m5_duka.parquet", 0.30), "silver": ("m5_silver.parquet", 0.02),
    "wti": ("m5_wti.parquet", 0.03), "eurusd": ("m5_eurusd.parquet", 0.00010),
    "gbpusd": ("m5_gbpusd.parquet", 0.00012), "usdjpy": ("m5_usdjpy.parquet", 0.012),
    "audusd": ("m5_audusd.parquet", 0.00012), "usdcad": ("m5_usdcad.parquet", 0.00015),
    "sp500": ("m5_sp500.parquet", 0.5), "nas100": ("m5_nas100.parquet", 2.0),
    "dow": ("m5_dow.parquet", 4.0), "dax": ("m5_dax.parquet", 2.0),
    "ftse": ("m5_ftse.parquet", 1.0), "nikkei": ("m5_nikkei.parquet", 8.0),
    "btcusd": ("m5_btcusd.parquet", 25.0), "ethusd": ("m5_ethusd.parquet", 2.0),
}
BASE = ORBParams(open_h=9, open_m=30, or_minutes=30, use_trend=True,
                 use_volume=True, vol_mult=2.5, rr=2.5, confirm_close=True)


def kaufman_er(df, n=10):
    daily = df.set_index("time").resample("1D")["close"].last().dropna()
    change = (daily - daily.shift(n)).abs()
    vol = daily.diff().abs().rolling(n).sum()
    return (change / vol).replace([np.inf, -np.inf], np.nan).mean()


rows = []
for name, (fn, sp) in MARKETS.items():
    path = os.path.join(DATA, fn)
    if not os.path.exists(path):
        continue
    df = pd.read_parquet(path)
    if df["time"].dt.tz is None:
        df["time"] = df["time"].dt.tz_localize("UTC")
    df["yr"] = df["time"].dt.year
    p = replace(BASE, spread=sp)
    mf = run(df, p)
    mr = run(df[df["yr"] >= 2019], p)
    rows.append({
        "pair": name,
        "trades": mf.get("trades", 0),
        "PF_full": mf.get("profit_factor", 0) if mf.get("trades", 0) else 0,
        "PF_recent": mr.get("profit_factor", 0) if mr.get("trades", 0) else 0,
        "KER": round(kaufman_er(df), 3),
    })

rows.sort(key=lambda r: r["PF_recent"], reverse=True)
print(f"{'pair':<9}{'trades':>7}{'PF_full':>9}{'PF_recent':>11}{'KER':>7}  verdict")
keep = []
for r in rows:
    good = r["PF_recent"] >= 1.15 and r["trades"] >= 40
    if good:
        keep.append(r["pair"])
    print(f"{r['pair']:<9}{r['trades']:>7}{r['PF_full']:>9}{r['PF_recent']:>11}{r['KER']:>7}  "
          f"{'KEEP' if good else 'drop'}")
print(f"\nKEEP ({len(keep)}): {keep}")
