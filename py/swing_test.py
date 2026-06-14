"""Test daily swing trend-follower: works overall AND recently? (with $0.30 cost)"""
from dataclasses import replace
import pandas as pd
from swing_engine import SParams, run

df = pd.read_parquet(r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet")
df["yr"] = df["time"].dt.year
early = df[df["yr"] <= 2018]; recent = df[df["yr"] >= 2019]

def fmt(m):
    if m.get("trades", 0) == 0: return f"{'-':>5}{'-':>7}{'-':>7}{'-':>8}"
    return f"{m['trades']:>5}{m['win_rate']:>7}{m['profit_factor']:>7}{m['net_return_pct']:>8}"

def line(label, p):
    print(f"{label:<26}| FULL{fmt(run(df,p))} | '10-18{fmt(run(early,p))} | '19-26{fmt(run(recent,p))}")

print("config                    |      trd  win%   PF    ret% |       trd  win%   PF    ret% |       trd  win%   PF    ret%")
BASE = SParams()
line("base ema200 brk20 atr2", BASE)
line("ema50 brk20", replace(BASE, trend_ema=50))
line("ema100 brk20", replace(BASE, trend_ema=100))
line("brk10", replace(BASE, breakout=10))
line("brk40", replace(BASE, breakout=40))
line("atr_stop3", replace(BASE, atr_stop=3.0))
line("no ema filter", replace(BASE, use_ema=False))
line("long only", replace(BASE, direction="long"))

print("\n=== YEAR-BY-YEAR (ema100 brk20 atr2, $0.30 cost) ===")
best = replace(BASE, trend_ema=100)
print(f"{'year':<8}{'trades':>8}{'win%':>8}{'PF':>8}{'ret%':>8}{'maxDD%':>9}")
pos = tot = 0
for y in range(2010, 2027):
    m = run(df[df["yr"] == y], best)
    if m.get("trades", 0) == 0:
        print(f"{y:<8}{'(none)':>8}"); continue
    print(f"{y:<8}{m['trades']:>8}{m['win_rate']:>8}{m['profit_factor']:>8}{m['net_return_pct']:>8}{m['max_dd_pct']:>9}")
    tot += 1; pos += 1 if m['net_return_pct'] > 0 else 0
print(f"\nProfitable years: {pos}/{tot}")
