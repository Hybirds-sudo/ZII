"""Does adding trend + volume confluence rescue the breakout edge on gold?
Base = NY 9:30 open, OR 30, rr 3 (the least-bad plain config)."""
from dataclasses import replace
import pandas as pd
from orb_engine import ORBParams, run

df = pd.read_parquet(r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet")
df["yr"] = df["time"].dt.year
early = df[df["yr"] <= 2018]; recent = df[df["yr"] >= 2019]

def fmt(m):
    if m.get("trades", 0) == 0: return f"{'-':>6}{'-':>7}{'-':>7}{'-':>8}"
    return f"{m['trades']:>6}{m['win_rate']:>7}{m['profit_factor']:>7}{m['net_return_pct']:>8}"

def line(label, p):
    print(f"{label:<26}| FULL{fmt(run(df,p))} | '10-18{fmt(run(early,p))} | '19-26{fmt(run(recent,p))}")

BASE = ORBParams(open_h=9, open_m=30, or_minutes=30, rr=3.0)
print("config                    |       trd  win%   PF    ret% |        trd  win%   PF    ret% |        trd  win%   PF    ret%")
line("plain", BASE)
line("+trend", replace(BASE, use_trend=True, trend_ema=50))
line("+volume", replace(BASE, use_volume=True, vol_mult=1.5))
line("+trend+volume", replace(BASE, use_trend=True, trend_ema=50, use_volume=True, vol_mult=1.5))
line("+trend+vol(2x)", replace(BASE, use_trend=True, use_volume=True, vol_mult=2.0))
line("+trend ema200", replace(BASE, use_trend=True, trend_ema=200, use_volume=True, vol_mult=1.5))
print("\n# rr2 variants")
B2 = replace(BASE, rr=2.0)
line("rr2 +trend+volume", replace(B2, use_trend=True, use_volume=True, vol_mult=1.5))
line("rr2 +trend", replace(B2, use_trend=True))
