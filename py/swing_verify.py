"""Verify the candidate (ema200, brk20, atr_stop3, both dirs, $0.30 cost):
year-by-year consistency + full-period drawdown. Is it real or one lucky year?"""
import pandas as pd
from swing_engine import SParams, run

df = pd.read_parquet(r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet")
df["yr"] = df["time"].dt.year
CAND = SParams(trend_ema=200, breakout=20, atr_stop=3.0, direction="both", spread=0.30)

full = run(df, CAND)
print("FULL 2010-2026:", {k: full[k] for k in
      ("trades", "win_rate", "profit_factor", "expectancy_R", "net_return_pct", "max_dd_pct")})

print(f"\n{'year':<8}{'trades':>8}{'win%':>8}{'PF':>8}{'ret%':>8}{'maxDD%':>9}")
pos = tot = 0
for y in range(2010, 2027):
    m = run(df[df["yr"] == y], CAND)
    if m.get("trades", 0) == 0:
        print(f"{y:<8}{'(none)':>8}"); continue
    print(f"{y:<8}{m['trades']:>8}{m['win_rate']:>8}{m['profit_factor']:>8}{m['net_return_pct']:>8}{m['max_dd_pct']:>9}")
    tot += 1; pos += 1 if m['net_return_pct'] > 0 else 0
print(f"\nProfitable years: {pos}/{tot}")
