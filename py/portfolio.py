"""Run the SAME trend system across the whole basket and combine into a portfolio.

The point: one market = lumpy/few trades; many uncorrelated markets = more trades,
diversified, smoother. Costs modelled as a flat 0.05R per trade (conservative for
a daily-swing system whose stop is ~3 ATR, so spread is a tiny fraction of risk).
"""
import glob, os
import numpy as np
import pandas as pd
from swing_engine import SParams, simulate

DATA = r"C:\Users\Ego\Desktop\trades\data"
P = SParams(trend_ema=200, breakout=20, atr_stop=3.0, direction="both", spread=0.0)
COST_R = 0.05            # generic per-trade cost in R
RISK_PER_TRADE = 0.5     # % equity risked per trade (12 markets -> keep modest)

files = sorted(glob.glob(os.path.join(DATA, "daily_*.parquet")))
all_trades = []
print(f"{'market':<10}{'trades':>8}{'win%':>8}{'PF':>8}{'expR':>8}")
for f in files:
    name = os.path.basename(f)[6:-8]
    df = pd.read_parquet(f)
    tr = simulate(df, P)
    for t in tr:
        t["R"] -= COST_R
        t["mkt"] = name
    all_trades += tr
    if tr:
        R = np.array([t["R"] for t in tr])
        w = R[R > 0]; l = R[R < 0]
        pf = round(w.sum() / -l.sum(), 2) if len(l) else float("inf")
        print(f"{name:<10}{len(tr):>8}{round(100*len(w)/len(tr),1):>8}{pf:>8}{round(R.mean(),3):>8}")

# combine chronologically
all_trades.sort(key=lambda t: t["exit"])
R = np.array([t["R"] for t in all_trades])
wins, losses = R[R > 0], R[R < 0]
eq = 100000.0; peak = eq; maxdd = 0.0; curve = []
for r in R:
    eq *= (1 + RISK_PER_TRADE / 100 * r)
    peak = max(peak, eq); maxdd = max(maxdd, (peak - eq) / peak)
    curve.append(eq)

print("\n=== COMBINED PORTFOLIO ===")
print(f"markets:        {len(files)}")
print(f"total trades:   {len(all_trades)}  (~{len(all_trades)/16:.0f}/yr)")
print(f"win rate:       {round(100*len(wins)/len(R),1)}%")
print(f"profit factor:  {round(wins.sum()/-losses.sum(),2)}")
print(f"expectancy:     {round(R.mean(),3)} R/trade")
print(f"net return:     {round((eq/100000-1)*100,1)}%  (at {RISK_PER_TRADE}%/trade)")
print(f"max drawdown:   {round(maxdd*100,2)}%")

# year-by-year combined
years = {}
for t in all_trades:
    y = pd.Timestamp(t["exit"]).year
    years.setdefault(y, []).append(t["R"])
print("\nyear   trades   PF    totalR")
pos = tot = 0
for y in sorted(years):
    rr = np.array(years[y]); w = rr[rr > 0]; l = rr[rr < 0]
    pf = round(w.sum()/-l.sum(), 2) if len(l) else float("inf")
    print(f"{y}   {len(rr):>5}  {pf:>5}  {round(rr.sum(),1):>6}")
    tot += 1; pos += 1 if rr.sum() > 0 else 0
print(f"\nProfitable years: {pos}/{tot}")
