"""Silver Bullet backtest engine (Python port of the EA logic).

Fast, fully scriptable. Works on a DataFrame of M5 bars with a tz-aware UTC
'time' column (Dukascopy format). Session timing uses real NY timezone with
automatic DST. P&L is modelled in R-multiples (win = +RR, loss = -1R) with
fixed % risk compounding — clean for comparing ideas; final $ check is in MT5.
"""
from dataclasses import dataclass, field
import numpy as np
import pandas as pd


@dataclass
class Params:
    ny_start: tuple = (10, 0)
    ny_end:   tuple = (11, 0)
    ema_period: int = 50
    bias_rule: str = "1h"          # H1 EMA bias
    use_slope: bool = True
    slope_bars: int = 10
    direction: str = "long"        # long | short | both
    use_sweep: bool = True
    sweep_lookback: int = 12
    rr: float = 2.0
    sl_buffer: float = 0.20        # price units beyond swing
    atr_period: int = 14
    min_quality: float = 0.0       # 0 = take all
    risk_pct: float = 1.0
    spread: float = 0.0            # cost per trade in price units (each side)
    # Phase 3 regime filter: only trade when the DAILY market is trending
    # (price at least `regime_min` daily-ATRs away from the daily EMA).
    use_regime: bool = False
    regime_ema: int = 20
    regime_min: float = 1.0


def _prep(df: pd.DataFrame, p: Params) -> pd.DataFrame:
    d = df.copy()
    if d["time"].dt.tz is None:
        d["time"] = d["time"].dt.tz_localize("UTC")
    d = d.drop_duplicates("time").sort_values("time").reset_index(drop=True)

    ny = d["time"].dt.tz_convert("America/New_York")
    d["ny_date"] = ny.dt.strftime("%Y%m%d")
    mins = ny.dt.hour * 60 + ny.dt.minute
    start = p.ny_start[0] * 60 + p.ny_start[1]
    end = p.ny_end[0] * 60 + p.ny_end[1]
    d["in_win"] = (mins >= start) & (mins < end)

    # H1 bias features, aligned to the last CLOSED H1 bar per M5 bar.
    h1 = d.set_index("time").resample("1h").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    ema = h1["close"].ewm(span=p.ema_period, adjust=False).mean()
    h1f = pd.DataFrame({
        "ctime": h1.index + pd.Timedelta(hours=1),     # bar becomes usable when it closes
        "h1_close": h1["close"].values,
        "h1_ema": ema.values,
        "h1_ema_prev": ema.shift(p.slope_bars).values,
        "atr_bias": (h1["high"] - h1["low"]).rolling(p.atr_period).mean().values,
    })
    h1f["ctime"] = h1f["ctime"].astype(d["time"].dtype)   # match time resolution
    d = pd.merge_asof(d, h1f.sort_values("ctime"), left_on="time",
                      right_on="ctime", direction="backward")

    # M5 ATR (simple high-low range proxy, fine for normalising).
    d["atr_m5"] = (d["high"] - d["low"]).rolling(p.atr_period).mean()

    # Daily regime: trend strength = distance of daily close from daily EMA,
    # in daily-ATR units. High = trending, low = chop.
    dly = d.set_index("time").resample("1D").agg(
        {"close": "last", "high": "max", "low": "min"}).dropna()
    dema = dly["close"].ewm(span=p.regime_ema, adjust=False).mean()
    datr = (dly["high"] - dly["low"]).rolling(p.atr_period).mean()
    dlyf = pd.DataFrame({
        "dtime": dly.index + pd.Timedelta(days=1),
        "d_close": dly["close"].values, "d_ema": dema.values, "d_atr": datr.values,
    })
    dlyf["dtime"] = dlyf["dtime"].astype(d["time"].dtype)
    d = pd.merge_asof(d, dlyf.sort_values("dtime"), left_on="time",
                      right_on="dtime", direction="backward")
    with np.errstate(divide="ignore", invalid="ignore"):
        d["regime_str"] = np.abs(d["d_close"] - d["d_ema"]) / d["d_atr"]
    return d


def run(df: pd.DataFrame, p: Params = None) -> dict:
    p = p or Params()
    d = _prep(df, p)
    o, h, l, c = d["open"].values, d["high"].values, d["low"].values, d["close"].values
    n = len(d)

    # --- vectorised signal building (uses bars i-1,i-2,i-3) ---
    low1, low2, low3 = np.roll(l, 1), np.roll(l, 2), np.roll(l, 3)
    high1, high3 = np.roll(h, 1), np.roll(h, 3)
    patLow = np.minimum(np.minimum(low1, low2), low3)
    patHigh = np.maximum(np.maximum(high1, np.roll(h, 2)), high3)

    bias_long = (d["h1_close"].values > d["h1_ema"].values)
    bias_short = (d["h1_close"].values < d["h1_ema"].values)
    slope = d["h1_ema"].values - d["h1_ema_prev"].values
    if p.use_slope:
        bias_long &= slope > 0
        bias_short &= slope < 0

    # priorLow/High = liquidity in the 'sweep_lookback' bars before the pattern
    priorLow = pd.Series(l).shift(4).rolling(p.sweep_lookback).min().values
    priorHigh = pd.Series(h).shift(4).rolling(p.sweep_lookback).max().values

    atr5 = d["atr_m5"].values
    atrb = d["atr_bias"].values

    # Bull setup
    bull_fvg = low1 > high3
    bull_entry = (low1 + high3) / 2.0
    bull_sl = patLow - p.sl_buffer
    bull_sweep = patLow < priorLow
    # Bear setup
    bear_fvg = high1 < low3
    bear_entry = (high1 + low3) / 2.0
    bear_sl = patHigh + p.sl_buffer
    bear_sweep = patHigh > priorHigh

    # quality score components
    def clip01(x):
        return np.clip(x, 0, 1)
    safe_atrb = np.where((atrb > 0) & np.isfinite(atrb), atrb, np.nan)
    safe_atr5 = np.where((atr5 > 0) & np.isfinite(atr5), atr5, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        f_trend = clip01(np.abs(d["h1_close"].values - d["h1_ema"].values) / safe_atrb)
        bull_gap = (low1 - high3)
        bear_gap = (low3 - high1)
        bull_score = (f_trend + clip01(bull_gap / safe_atr5) + clip01((priorLow - patLow) / safe_atr5)) / 3 * 100
        bear_score = (f_trend + clip01(bear_gap / safe_atr5) + clip01((patHigh - priorHigh) / safe_atr5)) / 3 * 100

    in_win = d["in_win"].values
    ny_date = d["ny_date"].values

    want_long = p.direction in ("long", "both")
    want_short = p.direction in ("short", "both")

    long_ok = want_long & bias_long & bull_fvg & (bull_entry < o)
    short_ok = want_short & bias_short & bear_fvg & (bear_entry > o)
    if p.use_sweep:
        long_ok &= bull_sweep
        short_ok &= bear_sweep
    valid = in_win & (long_ok | short_ok)
    if p.use_regime:
        valid &= np.nan_to_num(d["regime_str"].values, nan=0.0) >= p.regime_min

    trades = []
    seen_days = set()
    idxs = np.nonzero(valid)[0]
    for i in idxs:
        day = ny_date[i]
        if day in seen_days:
            continue
        is_long = long_ok[i]
        entry = bull_entry[i] if is_long else bear_entry[i]
        sl = bull_sl[i] if is_long else bear_sl[i]
        score = bull_score[i] if is_long else bear_score[i]
        if p.min_quality > 0 and (not np.isfinite(score) or score < p.min_quality):
            continue
        risk = (entry - sl) if is_long else (sl - entry)
        if not np.isfinite(risk) or risk <= 0:
            continue
        seen_days.add(day)               # we commit one attempt per day
        tp = entry + p.rr * risk if is_long else entry - p.rr * risk

        # fill: limit order, only alive during the rest of the window
        fill = -1
        k = i
        while k < n and in_win[k] and ny_date[k] == day:
            if is_long and l[k] <= entry:
                fill = k; break
            if (not is_long) and h[k] >= entry:
                fill = k; break
            k += 1
        if fill < 0:
            continue

        # exit: scan forward to SL or TP (SL assumed first if both in one bar)
        res = None
        for j in range(fill, n):
            if is_long:
                if l[j] <= sl:
                    res = -1.0; break
                if h[j] >= tp:
                    res = p.rr; break
            else:
                if h[j] >= sl:
                    res = -1.0; break
                if l[j] <= tp:
                    res = p.rr; break
        if res is None:                  # still open at data end
            res = ((c[-1] - entry) if is_long else (entry - c[-1])) / risk
        # spread cost in R
        if p.spread > 0:
            res -= p.spread / risk
        trades.append({"date": day, "long": is_long, "entry": entry,
                       "sl": sl, "tp": tp, "score": score, "R": res})

    return _metrics(trades, p)


def _metrics(trades, p) -> dict:
    if not trades:
        return {"trades": 0}
    R = np.array([t["R"] for t in trades])
    wins = R[R > 0]; losses = R[R < 0]
    eq = 100000.0
    curve = [eq]
    peak = eq; maxdd = 0.0
    for r in R:
        eq *= (1 + p.risk_pct / 100.0 * r)
        curve.append(eq)
        peak = max(peak, eq)
        maxdd = max(maxdd, (peak - eq) / peak)
    gp = wins.sum(); gl = -losses.sum()
    return {
        "trades": len(trades),
        "win_rate": round(100 * len(wins) / len(trades), 2),
        "profit_factor": round(gp / gl, 3) if gl > 0 else float("inf"),
        "expectancy_R": round(R.mean(), 4),
        "total_R": round(R.sum(), 1),
        "net_return_pct": round((eq / 100000.0 - 1) * 100, 1),
        "max_dd_pct": round(maxdd * 100, 2),
        "avg_win_R": round(wins.mean(), 2) if len(wins) else 0,
        "avg_loss_R": round(losses.mean(), 2) if len(losses) else 0,
        "final_equity": round(eq, 2),
    }


if __name__ == "__main__":
    import sys, json
    path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet"
    df = pd.read_parquet(path)
    print(f"Loaded {len(df):,} bars  {df['time'].min()} -> {df['time'].max()}\n")
    print(json.dumps(run(df, Params()), indent=2))
