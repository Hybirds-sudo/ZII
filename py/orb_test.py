"""Does Opening Range Breakout have a real, cost-surviving day-trade edge on gold?
Sweep session open + OR length + RR, with era split (recent must work)."""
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
    print(f"{label:<24}| FULL{fmt(run(df,p))} | '10-18{fmt(run(early,p))} | '19-26{fmt(run(recent,p))}")

print("config                  |       trd  win%   PF    ret% |        trd  win%   PF    ret% |        trd  win%   PF    ret%")
print("# session open (NY), OR length, reward:risk")
for oh, om in ((3, 0), (8, 0), (9, 30)):                 # London, NY pre, NY equity open
    for orm in (15, 30, 60):
        line(f"open{oh}:{om:02d} OR{orm} rr2", ORBParams(open_h=oh, open_m=om, or_minutes=orm, rr=2.0))

print("\n# best-open RR sweep (open 9:30, OR 30)")
for rr in (1.0, 1.5, 2.0, 3.0):
    line(f"rr{rr}", ORBParams(open_h=9, open_m=30, or_minutes=30, rr=rr))
