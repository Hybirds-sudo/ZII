"""Day-trade engine #2 — Volume-cluster (Value Area) breakout. Order-flow-lite.

Each session we build the PRIOR session's volume profile from tick volume:
  POC  = price level where the most volume traded (the biggest cluster)
  VAH/VAL = the high/low of the 70% value area (where most business happened)
Then we trade the break of that value area in the current session — price
accepting ABOVE yesterday's value = bullish, BELOW = bearish. Flat by session end.

Tick volume is a proxy (spot has no real volume), but it marks where price spent
time/activity. One trade/session, target several x the value range so spread is small.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from engine import _metrics


@dataclass
class VACParams:
    session_end_h: int = 16
    n_bins: int = 50
    va_pct: float = 0.70
    rr: float = 2.0
    direction: str = "both"
    use_trend: bool = False
    trend_ema: int = 50
    risk_pct: float = 1.0
    spread: float = 0.30


def _profile(ph, pl, pc, pv, n_bins, va_pct):
    lo, hi = pl.min(), ph.max()
    if hi <= lo:
        return None
    edges = np.linspace(lo, hi, n_bins + 1)
    tp = (ph + pl + pc) / 3.0
    idx = np.clip(np.digitize(tp, edges) - 1, 0, n_bins - 1)
    vol = np.zeros(n_bins)
    np.add.at(vol, idx, pv)
    if vol.sum() <= 0:
        return None
    poc = vol.argmax()
    centers = (edges[:-1] + edges[1:]) / 2
    # expand value area around POC to va_pct of volume
    total = vol.sum(); target = va_pct * total
    lo_i = hi_i = poc; acc = vol[poc]
    while acc < target and (lo_i > 0 or hi_i < n_bins - 1):
        down = vol[lo_i - 1] if lo_i > 0 else -1
        up = vol[hi_i + 1] if hi_i < n_bins - 1 else -1
        if up >= down:
            hi_i += 1; acc += vol[hi_i]
        else:
            lo_i -= 1; acc += vol[lo_i]
    return centers[poc], centers[hi_i], centers[lo_i]   # POC, VAH, VAL


def run(df: pd.DataFrame, p: VACParams = None) -> dict:
    p = p or VACParams()
    d = df.copy()
    if d["time"].dt.tz is None:
        d["time"] = d["time"].dt.tz_localize("UTC")
    d = d.drop_duplicates("time").sort_values("time").reset_index(drop=True)
    ny = d["time"].dt.tz_convert("America/New_York")
    d["day"] = ny.dt.strftime("%Y%m%d")
    mins = ny.dt.hour * 60 + ny.dt.minute
    d["in_sess"] = mins < p.session_end_h * 60

    # trend bias from prior session close vs EMA
    sess = d.groupby("day").agg(sclose=("close", "last")).reset_index()
    sema = sess["sclose"].ewm(span=p.trend_ema, adjust=False).mean()
    sess["bl"] = sess["sclose"].shift(1) > sema.shift(1)
    sess["bs"] = sess["sclose"].shift(1) < sema.shift(1)
    bias_long = dict(zip(sess["day"], sess["bl"]))
    bias_short = dict(zip(sess["day"], sess["bs"]))

    o, h, l, c = (d[x].values for x in ("open", "high", "low", "close"))
    vv = d["volume"].values
    day = d["day"].values
    in_sess = d["in_sess"].values
    n = len(d)

    want_long = p.direction in ("long", "both")
    want_short = p.direction in ("short", "both")

    # session index ranges
    bounds = {}
    i = 0
    while i < n:
        d0 = day[i]; j = i
        while j < n and day[j] == d0:
            j += 1
        bounds[d0] = (i, j); i = j
    days = list(bounds.keys())

    trades = []
    for di in range(1, len(days)):
        d0 = days[di]; prev = days[di - 1]
        ps, pe = bounds[prev]
        prof = _profile(h[ps:pe], l[ps:pe], c[ps:pe], vv[ps:pe], p.n_bins, p.va_pct)
        if prof is None:
            continue
        poc, vah, val = prof
        rng = vah - val
        if rng <= 0:
            continue
        s, e = bounds[d0]
        bl = bias_long.get(d0, False); bs = bias_short.get(d0, False)
        k = s
        while k < e:
            if in_sess[k]:
                long_brk = want_long and h[k] >= vah and (not p.use_trend or bl)
                short_brk = want_short and l[k] <= val and (not p.use_trend or bs)
                if long_brk or short_brk:
                    is_long = long_brk if not (long_brk and short_brk) else (c[k] >= o[k])
                    if is_long:
                        entry, stop, target = vah, val, vah + p.rr * rng
                    else:
                        entry, stop, target = val, vah, val - p.rr * rng
                    risk = abs(entry - stop)
                    res = None; m = k
                    while m < e:
                        if is_long:
                            if l[m] <= stop: res = -1.0; break
                            if h[m] >= target: res = p.rr; break
                        else:
                            if h[m] >= stop: res = -1.0; break
                            if l[m] <= target: res = p.rr; break
                        m += 1
                    if res is None:
                        ex = c[min(m, e - 1)]
                        res = ((ex - entry) if is_long else (entry - ex)) / risk
                    res -= p.spread / risk
                    trades.append({"day": d0, "long": is_long, "R": res})
                    break
            k += 1

    return _metrics(trades, p)


if __name__ == "__main__":
    import sys, json
    path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet"
    df = pd.read_parquet(path)
    print(f"Loaded {len(df):,} bars\n")
    print(json.dumps(run(df, VACParams()), indent=2))
