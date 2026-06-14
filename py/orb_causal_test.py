"""Make-or-break: does the breakout-volume edge survive CAUSAL execution?
intrabar (uses full breakout-bar volume = look-ahead) vs confirm_close
(trigger on bar close, enter next bar open = no look-ahead)."""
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

BASE = ORBParams(open_h=9, open_m=30, or_minutes=30, rr=3.0, use_trend=True, use_volume=True)
print("config                    |       trd  win%   PF    ret% |        trd  win%   PF    ret% |        trd  win%   PF    ret%")
line("vol2x look-ahead", replace(BASE, vol_mult=2.0, confirm_close=False))
line("vol2x CAUSAL", replace(BASE, vol_mult=2.0, confirm_close=True))
line("vol1.5 look-ahead", replace(BASE, vol_mult=1.5, confirm_close=False))
line("vol1.5 CAUSAL", replace(BASE, vol_mult=1.5, confirm_close=True))
line("rr2 vol2x CAUSAL", replace(BASE, rr=2.0, vol_mult=2.0, confirm_close=True))
