"""Test the MOMENTUM version: trade WITH the VWAP-band break (gold has momentum)."""
import pandas as pd
from vwap_engine import VParams, run

df = pd.read_parquet(r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet")
df["yr"] = df["time"].dt.year
early = df[df["yr"] <= 2018]; recent = df[df["yr"] >= 2019]

def fmt(m):
    if m.get("trades", 0) == 0: return f"{'-':>6}{'-':>7}{'-':>7}{'-':>8}"
    return f"{m['trades']:>6}{m['win_rate']:>7}{m['profit_factor']:>7}{m['net_return_pct']:>8}"

def line(label, p):
    print(f"{label:<22}| FULL{fmt(run(df,p))} | '10-18{fmt(run(early,p))} | '19-26{fmt(run(recent,p))}")

print("config                |       trd  win%   PF    ret% |        trd  win%   PF    ret% |        trd  win%   PF    ret%")
for bk in (1.0, 1.5, 2.0):
    for rr in (1.5, 2.0):
        line(f"mom band{bk} rr{rr} 1/day",
             VParams(mode="momentum", band_k=bk, rr=rr, risk_sigma=1.0, once_per_day=True))

print("\n=== YEAR-BY-YEAR (best guess: mom band1.5 rr2.0 1/day) ===")
best = VParams(mode="momentum", band_k=1.5, rr=2.0, risk_sigma=1.0, once_per_day=True)
print(f"{'year':<8}{'trades':>8}{'win%':>8}{'PF':>8}{'ret%':>8}{'maxDD%':>9}")
pos = tot = 0
for y in range(2010, 2027):
    m = run(df[df["yr"] == y], best)
    if m.get("trades", 0) == 0:
        print(f"{y:<8}{'(none)':>8}"); continue
    print(f"{y:<8}{m['trades']:>8}{m['win_rate']:>8}{m['profit_factor']:>8}{m['net_return_pct']:>8}{m['max_dd_pct']:>9}")
    tot += 1; pos += 1 if m['net_return_pct'] > 0 else 0
print(f"\nProfitable years: {pos}/{tot}")
