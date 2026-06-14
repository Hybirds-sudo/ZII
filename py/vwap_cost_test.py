"""THE decisive test: does VWAP-momentum survive realistic trading costs?
~270 trades/year means spread+commission matter enormously."""
import pandas as pd
from vwap_engine import VParams, run

df = pd.read_parquet(r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet")
df["yr"] = df["time"].dt.year
recent = df[df["yr"] >= 2019]

def fmt(m):
    if m.get("trades", 0) == 0: return f"{'-':>6}{'-':>8}{'-':>9}"
    return f"{m['trades']:>6}{m['profit_factor']:>8}{m['expectancy_R']:>9}"

print("Gold spread+slippage per trade is roughly $0.2-$0.5. Testing each:\n")
print(f"{'spread($)':<10}| FULL  trd      PF   expR | RECENT trd      PF   expR")
for sp in (0.0, 0.1, 0.2, 0.3, 0.5):
    p = VParams(mode="momentum", band_k=1.0, rr=1.5, risk_sigma=1.0, once_per_day=True, spread=sp)
    print(f"{sp:<10}|{fmt(run(df,p))} |{fmt(run(recent,p))}")

print("\n=== YEAR-BY-YEAR with realistic $0.30 cost ===")
best = VParams(mode="momentum", band_k=1.0, rr=1.5, risk_sigma=1.0, once_per_day=True, spread=0.30)
print(f"{'year':<8}{'trades':>8}{'win%':>8}{'PF':>8}{'expR':>8}")
pos = tot = 0
for y in range(2010, 2027):
    m = run(df[df["yr"] == y], best)
    if m.get("trades", 0) == 0:
        print(f"{y:<8}{'(none)':>8}"); continue
    print(f"{y:<8}{m['trades']:>8}{m['win_rate']:>8}{m['profit_factor']:>8}{m['expectancy_R']:>8}")
    tot += 1; pos += 1 if m['expectancy_R'] > 0 else 0
print(f"\nProfitable years (after costs): {pos}/{tot}")
