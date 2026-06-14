"""Strategy #2 — VWAP-band mean reversion (order-flow-lite).

Idea: each day price oscillates around its volume-weighted average price (VWAP),
which is where the most volume actually traded ("fair value"). When price stretches
far from VWAP (band_k standard deviations), it tends to revert. We fade the stretch
back toward VWAP. This THRIVES in chop — the opposite regime to Silver Bullet.

Spot gold has no real volume, so we use tick volume as the weighting proxy.
P&L in R-multiples, 1% risk, same as the SB engine (reuses its metrics).
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from engine import _metrics


@dataclass
class VParams:
    mode: str = "revert"      # "revert" (fade) or "momentum" (go with the break)
    band_k: float = 2.0       # enter when price is this many std from VWAP
    stop_k: float = 3.0       # revert mode: stop this many std from VWAP
    risk_sigma: float = 1.0   # momentum mode: stop = entry -/+ this many std
    rr: float = 2.0           # momentum mode: target = rr * risk
    warmup_bars: int = 12     # let VWAP form before trading (12 = 1h)
    ny_start: int = 3         # only trade active hours (NY)
    ny_end: int = 16
    once_per_day: bool = False  # momentum: at most one trade per day
    risk_pct: float = 1.0
    spread: float = 0.0


def run(df: pd.DataFrame, p: VParams = None) -> dict:
    p = p or VParams()
    d = df.copy()
    if d["time"].dt.tz is None:
        d["time"] = d["time"].dt.tz_localize("UTC")
    d = d.drop_duplicates("time").sort_values("time").reset_index(drop=True)

    ny = d["time"].dt.tz_convert("America/New_York")
    d["day"] = ny.dt.strftime("%Y%m%d")
    d["nyh"] = ny.dt.hour
    vol = d["volume"].clip(lower=1e-9)
    tp = (d["high"] + d["low"] + d["close"]) / 3.0

    g = d.groupby("day")
    cum_vol = g["volume"].cumsum().clip(lower=1e-9)
    cum_vp = (tp * vol).groupby(d["day"]).cumsum()
    vwap = cum_vp / cum_vol
    cum_vp2 = (vol * tp * tp).groupby(d["day"]).cumsum()
    var = (cum_vp2 / cum_vol) - vwap ** 2
    std = np.sqrt(var.clip(lower=0))
    bar_no = g.cumcount()

    o, h, l, c = (d[x].values for x in ("open", "high", "low", "close"))
    vw, sd = vwap.values, std.values
    nyh, day, bn = d["nyh"].values, d["day"].values, bar_no.values
    n = len(d)

    tradeable = (sd > 0) & (bn >= p.warmup_bars) & (nyh >= p.ny_start) & (nyh < p.ny_end)
    up_band = vw + p.band_k * sd
    dn_band = vw - p.band_k * sd

    trades = []
    seen_days = set()
    i = 0
    while i < n:
        if not tradeable[i]:
            i += 1; continue
        touch_up = h[i] >= up_band[i]
        touch_dn = l[i] <= dn_band[i]
        if not (touch_up or touch_dn) or (touch_up and touch_dn):
            i += 1; continue
        if p.once_per_day and day[i] in seen_days:
            i += 1; continue

        if p.mode == "momentum":
            # trade WITH the break: buy the upper break, sell the lower break
            is_sell = touch_dn
            if touch_up:
                entry = up_band[i]; stop = entry - p.risk_sigma * sd[i]
                risk = entry - stop; target = entry + p.rr * risk
            else:
                entry = dn_band[i]; stop = entry + p.risk_sigma * sd[i]
                risk = stop - entry; target = entry - p.rr * risk
        else:
            # fade back to VWAP
            is_sell = touch_up
            if touch_up:
                entry = up_band[i]; stop = vw[i] + p.stop_k * sd[i]; target = vw[i]
                risk = stop - entry
            else:
                entry = dn_band[i]; stop = vw[i] - p.stop_k * sd[i]; target = vw[i]
                risk = entry - stop
        if risk <= 0:
            i += 1; continue
        seen_days.add(day[i])

        # manage to stop / target / end-of-day
        res = None
        j = i
        while j < n and day[j] == day[i]:
            if is_sell:
                if h[j] >= stop:
                    res = -1.0; break
                if l[j] <= target:
                    res = (entry - target) / risk; break
            else:
                if l[j] <= stop:
                    res = -1.0; break
                if h[j] >= target:
                    res = (target - entry) / risk; break
            j += 1
        if res is None:                       # close at last bar of day
            j = min(j, n - 1)
            res = ((entry - c[j]) if is_sell else (c[j] - entry)) / risk
        if p.spread > 0:
            res -= p.spread / risk
        trades.append({"day": day[i], "sell": is_sell, "R": res})
        i = j + 1                              # no overlapping positions

    return _metrics(trades, p)


if __name__ == "__main__":
    import sys, json
    path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet"
    df = pd.read_parquet(path)
    print(f"Loaded {len(df):,} bars  {df['time'].min().date()} -> {df['time'].max().date()}\n")
    print(json.dumps(run(df, VParams()), indent=2))
