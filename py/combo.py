"""Combine the robust winners and check year-by-year consistency."""
import sys
from dataclasses import replace
import pandas as pd
from engine import Params, run

DATA = r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet"
df = pd.read_parquet(DATA)

# Robust combo: BOTH directions, sweep ON, RR2, EMA50, no slope, no score.
ROBUST = Params(direction="both", use_slope=False, use_sweep=True,
                rr=2.0, ema_period=50, sweep_lookback=12, min_quality=0)

COLS = ["trades", "win_rate", "profit_factor", "expectancy_R", "net_return_pct", "max_dd_pct"]

def row(label, m):
    if m.get("trades", 0) == 0:
        return f"{label:<20}{'(no trades)':>14}"
    return f"{label:<20}" + "".join(f"{str(m.get(c,'')):>14}" for c in COLS)

print(f"Data: {len(df):,} bars  {df['time'].min().date()} -> {df['time'].max().date()}")
print("\n=== COMBINE THE GOOD STUFF (full 14yr) ===")
print(f"{'config':<20}" + "".join(f"{c:>14}" for c in COLS))
variants = {
    "robust base": ROBUST,
    "+ minQ40": replace(ROBUST, min_quality=40),
    "+ lookback6": replace(ROBUST, sweep_lookback=6),
    "+ minQ40+look6": replace(ROBUST, min_quality=40, sweep_lookback=6),
}
for label, p in variants.items():
    print(row(label, run(df, p)))

print("\n=== YEAR-BY-YEAR (robust base) — is it consistent? ===")
print(f"{'year':<20}" + "".join(f"{c:>14}" for c in COLS))
df["yr"] = df["time"].dt.year
pos = neg = 0
for y in range(2010, 2027):
    sub = df[df["yr"] == y]
    m = run(sub, ROBUST)
    print(row(str(y), m))
    if m.get("trades", 0):
        if m["net_return_pct"] > 0: pos += 1
        else: neg += 1
print(f"\nProfitable years: {pos}/{pos+neg}")
