"""Walk-forward validation (Phase 4) — the real robustness test.

For each test year: optimise a small param grid on ALL prior years (in-sample),
pick the best, then trade the test year with those settings (out-of-sample).
Chain the OOS years into one honest equity curve. If THAT is profitable and
consistent, the edge is real — not curve-fit.
"""
import itertools
import pandas as pd
from engine import Params, run

DATA = r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet"
df = pd.read_parquet(DATA)
df["yr"] = df["time"].dt.year
years = sorted(df["yr"].unique())
print(f"Data: {len(df):,} bars  {years[0]}-{years[-1]}")

# small grid (only the params we're unsure about) -> low overfit risk
GRID = [Params(direction="both", use_slope=False, use_sweep=True, ema_period=50,
               min_quality=q, sweep_lookback=look, rr=rr)
        for q, look, rr in itertools.product((0, 40), (6, 12), (1.5, 2.0, 2.5))]

TRAIN_MIN = 4            # need >=4 prior years before we trade a year live
COLS = ["trades", "win_rate", "profit_factor", "net_return_pct", "max_dd_pct"]

print("\n=== WALK-FORWARD (out-of-sample years) ===")
print(f"{'year':<8}{'chosen params':<28}" + "".join(f"{c:>14}" for c in COLS))

oos_R = []
eq = 100000.0
peak = eq; maxdd = 0.0
pos = tot = 0
for ty in years:
    if ty - years[0] < TRAIN_MIN:
        continue
    insample = df[df["yr"] < ty]
    oos = df[df["yr"] == ty]
    # optimise on in-sample by profit factor (need enough trades)
    best, best_pf = None, -1
    for p in GRID:
        m = run(insample, p)
        if m.get("trades", 0) >= 30 and m["profit_factor"] > best_pf:
            best, best_pf = p, m["profit_factor"]
    if best is None:
        continue
    m = run(oos, best)
    tag = f"Q{best.min_quality} L{best.sweep_lookback} RR{best.rr}"
    if m.get("trades", 0) == 0:
        print(f"{ty:<8}{tag:<28}{'(no trades)':>14}"); continue
    print(f"{ty:<8}{tag:<28}" + "".join(f"{str(m.get(c,'')):>14}" for c in COLS))
    # chain OOS equity at 1% risk
    r = m["net_return_pct"] / 100.0
    eq *= (1 + r)
    peak = max(peak, eq); maxdd = max(maxdd, (peak - eq) / peak)
    tot += 1; pos += 1 if m["net_return_pct"] > 0 else 0

print(f"\nOut-of-sample years profitable: {pos}/{tot}")
print(f"Chained OOS return: {round((eq/100000-1)*100,1)}%   OOS max drawdown: {round(maxdd*100,2)}%")
