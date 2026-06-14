"""Do the two day-trade edges generalise beyond gold?
Run ORB+volume(causal) and Value-Area(cluster) on each pair, era split, real spreads."""
import os
import pandas as pd
from orb_engine import ORBParams, run as orb_run
from vac_engine import VACParams, run as vac_run

DATA = r"C:\Users\Ego\Desktop\trades\data"
PAIRS = {                       # file, realistic spread (price units)
    "gold":   ("xauusd_m5_duka.parquet", 0.30),
    "silver": ("m5_silver.parquet", 0.02),
    "wti":    ("m5_wti.parquet", 0.03),
    "eurusd": ("m5_eurusd.parquet", 0.00010),
}

def split(df):
    df = df.copy(); df["yr"] = df["time"].dt.year
    return df, df[df["yr"] <= 2018], df[df["yr"] >= 2019]

def pf(m):
    return m.get("profit_factor", "-") if m.get("trades", 0) else "(none)"
def tr(m):
    return m.get("trades", 0)

print(f"{'pair':<9}{'setup':<16}{'trd':>6}{'PF full':>9}{'PF 10-18':>10}{'PF 19-26':>10}")
for name, (fn, sp) in PAIRS.items():
    path = os.path.join(DATA, fn)
    if not os.path.exists(path):
        print(f"{name:<9}(no data yet)"); continue
    df = pd.read_parquet(path)
    full, early, recent = split(df)

    orbp = ORBParams(open_h=9, open_m=30, or_minutes=30, rr=2.0, use_trend=True,
                     use_volume=True, vol_mult=2.0, confirm_close=True, spread=sp)
    mf, me, mr = orb_run(full, orbp), orb_run(early, orbp), orb_run(recent, orbp)
    print(f"{name:<9}{'ORB+volume':<16}{tr(mf):>6}{str(pf(mf)):>9}{str(pf(me)):>10}{str(pf(mr)):>10}")

    vacp = VACParams(rr=3.0, spread=sp)
    mf, me, mr = vac_run(full, vacp), vac_run(early, vacp), vac_run(recent, vacp)
    print(f"{name:<9}{'VA-cluster':<16}{tr(mf):>6}{str(pf(mf)):>9}{str(pf(me)):>10}{str(pf(mr)):>10}")
