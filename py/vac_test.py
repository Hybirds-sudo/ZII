"""Test the volume-cluster (value-area breakout) setup standalone, with era split."""
from dataclasses import replace
import pandas as pd
from vac_engine import VACParams, run

df = pd.read_parquet(r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet")
df["yr"] = df["time"].dt.year
early = df[df["yr"] <= 2018]; recent = df[df["yr"] >= 2019]

def fmt(m):
    if m.get("trades", 0) == 0: return f"{'-':>6}{'-':>7}{'-':>7}{'-':>8}"
    return f"{m['trades']:>6}{m['win_rate']:>7}{m['profit_factor']:>7}{m['net_return_pct']:>8}"

def line(label, p):
    print(f"{label:<22}| FULL{fmt(run(df,p))} | '10-18{fmt(run(early,p))} | '19-26{fmt(run(recent,p))}")

print("config                |       trd  win%   PF    ret% |        trd  win%   PF    ret% |        trd  win%   PF    ret%")
B = VACParams()
line("VA-break rr2", B)
line("VA-break rr3", replace(B, rr=3.0))
line("+trend rr2", replace(B, use_trend=True))
line("+trend rr3", replace(B, use_trend=True, rr=3.0))
line("+trend ema200 rr2", replace(B, use_trend=True, trend_ema=200))
