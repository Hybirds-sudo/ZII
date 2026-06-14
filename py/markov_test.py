"""Add a Hidden Markov Model regime filter to the gold trend strategy.

HONEST design (no look-ahead in the decision that matters):
  1. Fit a 3-state HMM on 2010-2018 daily features (return, volatility) only.
  2. Decide which states are FAVOURABLE using 2010-2018 trades only.
  3. Apply forward to 2019-2026 (true out-of-sample) and see if the filter helps.
"""
import numpy as np
import pandas as pd
from hmmlearn import hmm
from swing_engine import SParams, simulate, run
from engine import _metrics

df = pd.read_parquet(r"C:\Users\Ego\Desktop\trades\data\daily_gold.parquet").copy()
df["time"] = pd.to_datetime(df["time"], utc=True)
df = df.sort_values("time").reset_index(drop=True)

# features: daily log return + 20d realized vol
ret = np.log(df["close"]).diff()
vol = ret.rolling(20).std()
feat = pd.DataFrame({"ret": ret, "vol": vol}).fillna(0.0)
df["yr"] = df["time"].dt.year
train_mask = df["yr"] <= 2018

# standardise using TRAIN stats only
mu, sd = feat[train_mask].mean(), feat[train_mask].std()
X = ((feat - mu) / sd).values

model = hmm.GaussianHMM(n_components=3, covariance_type="diag", n_iter=200, random_state=42)
model.fit(X[train_mask.values])
states = model.predict(X)                 # state per day (params from train)
df["state"] = states

# describe states (train) — directionality = |mean ret| / vol
print("HMM states (train era):")
for s in range(3):
    m = train_mask.values & (states == s)
    print(f"  state {s}: days={m.sum():4d}  mean_ret={feat['ret'][m].mean():+.5f}  vol={feat['vol'][m].mean():.5f}")

# FAVOURABLE states = where the trend strategy made money on TRAIN only
P = SParams(trend_ema=200, breakout=20, atr_stop=3.0, direction="both", spread=0.30)
train_df = df[train_mask].copy()
tr_train = simulate(train_df, P)
state_by_date = dict(zip(df["time"].values, df["state"].values))
buckets = {s: [] for s in range(3)}
for t in tr_train:
    s = state_by_date.get(t["entry"])
    if s is not None:
        buckets[s].append(t["R"])
print("\nTrend-strategy avg R per state (TRAIN):")
favourable = []
for s in range(3):
    rs = buckets[s]
    avg = np.mean(rs) if rs else float("nan")
    print(f"  state {s}: trades={len(rs):3d}  avgR={avg:+.3f}")
    if rs and avg > 0:
        favourable.append(s)
print("Favourable states:", favourable)

df["regime_ok"] = df["state"].isin(favourable)

# compare baseline vs HMM-filtered on full / early / recent
def era(d):
    return {"full": d, "10-18": d[d["yr"] <= 2018], "19-26": d[d["yr"] >= 2019]}

base_df = df.drop(columns=["regime_ok"])
print("\n=== RESULTS (gold trend, $0.30 cost) ===")
print(f"{'slice':<8}{'':<10}{'trades':>8}{'win%':>7}{'PF':>7}{'ret%':>8}{'maxDD%':>8}")
for label, d in era(df).items():
    b = run(d.drop(columns=["regime_ok"]), P)
    hm = run(d, P)
    def row(tag, m):
        if m.get("trades", 0) == 0: return f"{label:<8}{tag:<10}{'(none)':>8}"
        return f"{label:<8}{tag:<10}{m['trades']:>8}{m['win_rate']:>7}{m['profit_factor']:>7}{m['net_return_pct']:>8}{m['max_dd_pct']:>8}"
    print(row("baseline", b))
    print(row("+HMM", hm))
