"""Strategy #3 — Daily swing trend-following (Donchian breakout + ATR trail).

Few trades a year, each aiming at a LARGE move, so a $0.30 spread is irrelevant.
Classic, robust style (turtle-like): cut losers fast at 1 ATR-ish, let winners
run via a trailing stop. Profit comes from a few big trends.

Resamples our M5 data to daily bars. P&L in R-multiples (variable R: winners
run), 1% risk, reuses the SB metrics.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from engine import _metrics


@dataclass
class SParams:
    tf: str = "1D"
    trend_ema: int = 200          # long-term trend filter
    breakout: int = 20            # N-bar high/low breakout
    atr_period: int = 14
    atr_stop: float = 2.0         # initial + trailing stop distance in ATR
    use_ema: bool = True
    direction: str = "both"
    risk_pct: float = 1.0
    spread: float = 0.30          # cost per trade in price units (negligible here)


def simulate(df: pd.DataFrame, p: SParams = None) -> list:
    """Return the list of trades (with exit times and R)."""
    p = p or SParams()
    d = df.copy()
    if d["time"].dt.tz is None:
        d["time"] = d["time"].dt.tz_localize("UTC")
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "regime_ok" in d.columns:
        agg["regime_ok"] = "last"
    bars = d.set_index("time").resample(p.tf).agg(agg).dropna().reset_index()
    tcol = bars["time"].values
    reg_ok = bars["regime_ok"].values.astype(bool) if "regime_ok" in bars.columns else np.ones(len(bars), bool)

    o, h, l, c = (bars[x].values for x in ("open", "high", "low", "close"))
    n = len(bars)
    ema = bars["close"].ewm(span=p.trend_ema, adjust=False).mean().values
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.roll(c, 1)), np.abs(l - np.roll(c, 1))))
    tr[0] = h[0] - l[0]
    atr = pd.Series(tr).rolling(p.atr_period).mean().values
    don_hi = pd.Series(h).rolling(p.breakout).max().shift(1).values
    don_lo = pd.Series(l).rolling(p.breakout).min().shift(1).values

    want_long = p.direction in ("long", "both")
    want_short = p.direction in ("short", "both")

    trades = []
    pos = 0          # 0 flat, 1 long, -1 short
    entry = stop = risk = 0.0
    extreme = 0.0    # highest high (long) / lowest low (short) since entry
    start = max(p.breakout, p.atr_period, p.trend_ema)

    for i in range(start, n):
        if pos == 0:
            if not np.isfinite(atr[i]) or atr[i] <= 0:
                continue
            if not reg_ok[i]:                 # HMM says unfavorable regime -> stand aside
                continue
            long_sig = want_long and c[i] > don_hi[i] and (not p.use_ema or c[i] > ema[i])
            short_sig = want_short and c[i] < don_lo[i] and (not p.use_ema or c[i] < ema[i])
            if long_sig:
                pos, entry, entry_t = 1, c[i], tcol[i]
                stop = entry - p.atr_stop * atr[i]; risk = entry - stop; extreme = h[i]
            elif short_sig:
                pos, entry, entry_t = -1, c[i], tcol[i]
                stop = entry + p.atr_stop * atr[i]; risk = stop - entry; extreme = l[i]
            continue

        # manage open position
        if pos == 1:
            extreme = max(extreme, h[i])
            stop = max(stop, extreme - p.atr_stop * atr[i])   # chandelier trail
            if l[i] <= stop:
                trades.append({"entry": entry_t, "exit": tcol[i], "R": (stop - entry - p.spread) / risk}); pos = 0
        else:
            extreme = min(extreme, l[i])
            stop = min(stop, extreme + p.atr_stop * atr[i])
            if h[i] >= stop:
                trades.append({"entry": entry_t, "exit": tcol[i], "R": (entry - stop - p.spread) / risk}); pos = 0

    if pos != 0:   # close at last close
        r = (((c[-1] - entry) if pos == 1 else (entry - c[-1])) - p.spread) / risk
        trades.append({"entry": entry_t, "exit": tcol[-1], "R": r})
    return trades


def run(df: pd.DataFrame, p: SParams = None) -> dict:
    p = p or SParams()
    return _metrics(simulate(df, p), p)


if __name__ == "__main__":
    import sys, json
    path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet"
    df = pd.read_parquet(path)
    print(f"Loaded {len(df):,} bars  {df['time'].min().date()} -> {df['time'].max().date()}\n")
    print(json.dumps(run(df, SParams()), indent=2))
