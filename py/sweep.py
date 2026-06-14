"""Run many Silver Bullet configs at once and print ranked comparison tables.

This is the payoff of the Python workflow: test dozens of ideas in seconds,
one variable at a time (proper science), hands-off.
"""
import sys
from dataclasses import replace
import pandas as pd
from engine import Params, run

DATA = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet"
df = pd.read_parquet(DATA)
print(f"Data: {len(df):,} bars  {df['time'].min().date()} -> {df['time'].max().date()}\n")

BASE = Params()   # proven config: long-only + slope + sweep, RR2

COLS = ["trades", "win_rate", "profit_factor", "expectancy_R",
        "net_return_pct", "max_dd_pct"]

def show(title, rows):
    print(f"\n=== {title} ===")
    print(f"{'config':<22}" + "".join(f"{c:>15}" for c in COLS))
    for label, p in rows:
        m = run(df, p)
        if m.get("trades", 0) == 0:
            print(f"{label:<22}{'(no trades)':>15}"); continue
        print(f"{label:<22}" + "".join(f"{str(m.get(c,'')):>15}" for c in COLS))

# Baseline
show("BASELINE", [("long+slope+sweep RR2", BASE)])

# One variable at a time
show("DIRECTION", [(d, replace(BASE, direction=d)) for d in ("long", "short", "both")])
show("TREND SLOPE", [(f"slope={v}", replace(BASE, use_slope=v)) for v in (True, False)])
show("SWEEP FILTER", [(f"sweep={v}", replace(BASE, use_sweep=v)) for v in (True, False)])
show("REWARD:RISK", [(f"RR={v}", replace(BASE, rr=v)) for v in (1.0, 1.5, 2.0, 2.5, 3.0)])
show("QUALITY SCORE", [(f"minQ={v}", replace(BASE, min_quality=v)) for v in (0, 30, 40, 50, 60, 70)])
show("EMA PERIOD", [(f"ema={v}", replace(BASE, ema_period=v)) for v in (20, 50, 100, 200)])
show("SWEEP LOOKBACK", [(f"look={v}", replace(BASE, sweep_lookback=v)) for v in (6, 12, 20, 30)])
show("WINDOW END", [(f"end={h}:{m:02d}", replace(BASE, ny_end=(h, m)))
                    for (h, m) in ((10, 30), (10, 45), (11, 0), (11, 30))])
