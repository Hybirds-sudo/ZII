"""Phase 3: does a daily-trend regime filter revive the decayed recent years?

Splits results into the golden era (2010-2018) vs the dead zone (2019-2026)
so we can see whether the filter fixes RECENT performance, not just the average.
"""
from dataclasses import replace
import pandas as pd
from engine import Params, run

df = pd.read_parquet(r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet")
df["yr"] = df["time"].dt.year
early = df[df["yr"] <= 2018]
recent = df[df["yr"] >= 2019]

BEST = Params(direction="both", use_slope=False, use_sweep=True, rr=2.0,
              ema_period=50, sweep_lookback=12, min_quality=40)

def line(label, p):
    f = run(df, p); e = run(early, p); r = run(recent, p)
    def fmt(m):
        if m.get("trades", 0) == 0: return f"{'-':>6}{'-':>8}{'-':>8}"
        return f"{m['trades']:>6}{m['profit_factor']:>8}{m['net_return_pct']:>8}"
    print(f"{label:<16}| FULL{fmt(f)}  | 2010-18{fmt(e)}  | 2019-26{fmt(r)}")

print("config          |       trd   PF   ret% |          trd   PF   ret% |          trd   PF   ret%")
line("no regime", BEST)
for rm in (0.5, 1.0, 1.5, 2.0):
    line(f"regime>={rm}", replace(BEST, use_regime=True, regime_min=rm))
