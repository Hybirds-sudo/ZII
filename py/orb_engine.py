"""Day-trade engine #1 — Opening Range Breakout (ORB).

Each session: measure the high/low of the first `or_minutes` after the open
(the "opening range"). Trade the break of that range, targeting a multiple of
the range. Flat by session end (no overnight). Costs included — and we target
moves several x the range so the spread is a small fraction of risk.

Intraday, NY-session aware (tz). P&L in R-multiples, reuses SB metrics.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from engine import _metrics


@dataclass
class ORBParams:
    open_h: int = 8           # session open (NY hour)
    open_m: int = 0
    or_minutes: int = 30      # opening-range length
    session_end_h: int = 16   # close any trade by this NY hour
    rr: float = 2.0           # target = rr * range (stop = other side of range)
    min_range_atr: float = 0.0  # skip if OR range < this * daily ATR (0 = off)
    max_range_atr: float = 99.0
    direction: str = "both"
    use_trend: bool = False     # only break WITH the daily trend (prev close vs EMA)
    trend_ema: int = 50         # in sessions (days)
    use_volume: bool = False    # require the breakout bar to have volume confluence
    vol_mult: float = 1.5       # breakout-bar vol > vol_mult * session-so-far avg
    confirm_close: bool = False # CAUSAL: trigger on bar close + enter next bar open
    exit_mode: str = "fixed"    # "fixed" (full target) or "partial" (half at 1R + BE)
    risk_pct: float = 1.0
    spread: float = 0.30


def simulate(df: pd.DataFrame, p: ORBParams = None) -> list:
    p = p or ORBParams()
    d = df.copy()
    if d["time"].dt.tz is None:
        d["time"] = d["time"].dt.tz_localize("UTC")
    d = d.drop_duplicates("time").sort_values("time").reset_index(drop=True)
    ny = d["time"].dt.tz_convert("America/New_York")
    d["day"] = ny.dt.strftime("%Y%m%d")
    mins = ny.dt.hour * 60 + ny.dt.minute
    open_min = p.open_h * 60 + p.open_m
    d["in_or"] = (mins >= open_min) & (mins < open_min + p.or_minutes)
    d["in_sess"] = (mins >= open_min + p.or_minutes) & (mins < p.session_end_h * 60)

    # per-session trend bias from previous session close vs its EMA
    sess = d.groupby("day").agg(sclose=("close", "last")).reset_index()
    sema = sess["sclose"].ewm(span=p.trend_ema, adjust=False).mean()
    sess["bias_long"] = sess["sclose"].shift(1) > sema.shift(1)
    sess["bias_short"] = sess["sclose"].shift(1) < sema.shift(1)
    bias_long = dict(zip(sess["day"], sess["bias_long"]))
    bias_short = dict(zip(sess["day"], sess["bias_short"]))

    o, h, l, c = (d[x].values for x in ("open", "high", "low", "close"))
    vol = d["volume"].values
    day = d["day"].values
    in_or = d["in_or"].values
    in_sess = d["in_sess"].values
    n = len(d)

    want_long = p.direction in ("long", "both")
    want_short = p.direction in ("short", "both")

    trades = []
    i = 0
    while i < n:
        d0 = day[i]
        # collect this session's OR (range + average bar volume)
        j = i
        or_hi, or_lo = -np.inf, np.inf
        or_vsum, or_vcnt = 0.0, 0
        while j < n and day[j] == d0:
            if in_or[j]:
                or_hi = max(or_hi, h[j]); or_lo = min(or_lo, l[j])
                or_vsum += vol[j]; or_vcnt += 1
            j += 1
        sess_end = j  # first index of next day
        if not np.isfinite(or_hi) or not np.isfinite(or_lo) or or_hi <= or_lo:
            i = sess_end; continue
        rng = or_hi - or_lo
        or_vavg = or_vsum / or_vcnt if or_vcnt else 0.0
        bl = bias_long.get(d0, False); bs = bias_short.get(d0, False)

        # walk the session looking for the first breakout
        k = i
        took = False
        while k < sess_end:
            if in_sess[k]:
                vol_ok = (not p.use_volume) or (or_vavg > 0 and vol[k] > p.vol_mult * or_vavg)
                if p.confirm_close:   # causal: need a CLOSE beyond the level
                    long_brk = want_long and c[k] > or_hi and (not p.use_trend or bl) and vol_ok
                    short_brk = want_short and c[k] < or_lo and (not p.use_trend or bs) and vol_ok
                else:
                    long_brk = want_long and h[k] >= or_hi and (not p.use_trend or bl) and vol_ok
                    short_brk = want_short and l[k] <= or_lo and (not p.use_trend or bs) and vol_ok
                if long_brk or short_brk:
                    is_long = long_brk if not (long_brk and short_brk) else (c[k] >= o[k])
                    # entry index: intrabar at the level, or next bar's open if confirm_close
                    if p.confirm_close:
                        if k + 1 >= sess_end:
                            break
                        entry_idx = k + 1
                        entry = o[entry_idx]
                        stop = or_lo if is_long else or_hi
                        target = entry + p.rr * rng if is_long else entry - p.rr * rng
                    else:
                        entry_idx = k
                        if is_long:
                            entry, stop = or_hi, or_lo
                            target = entry + p.rr * rng
                        else:
                            entry, stop = or_lo, or_hi
                            target = entry - p.rr * rng
                    risk = abs(entry - stop)
                    if risk <= 0:
                        break
                    # manage to target / stop / session end
                    res = None
                    cur_stop = stop
                    half_done = False
                    one_r = entry + risk if is_long else entry - risk
                    m = entry_idx
                    while m < sess_end:
                        if p.exit_mode == "partial" and not half_done:
                            if (is_long and h[m] >= one_r) or ((not is_long) and l[m] <= one_r):
                                half_done = True; cur_stop = entry   # bank half, runner to BE
                        if is_long:
                            if l[m] <= cur_stop:
                                runner = (cur_stop - entry) / risk
                                res = (0.5 + 0.5 * runner) if half_done else -1.0; break
                            if h[m] >= target:
                                res = (0.5 + 0.5 * p.rr) if half_done else p.rr; break
                        else:
                            if h[m] >= cur_stop:
                                runner = (entry - cur_stop) / risk
                                res = (0.5 + 0.5 * runner) if half_done else -1.0; break
                            if l[m] <= target:
                                res = (0.5 + 0.5 * p.rr) if half_done else p.rr; break
                        m += 1
                    if res is None:
                        ex = c[min(m, sess_end - 1)]
                        full = ((ex - entry) if is_long else (entry - ex)) / risk
                        res = (0.5 + 0.5 * full) if half_done else full
                    res -= p.spread / risk
                    score = (vol[k] / or_vavg) if or_vavg > 0 else 1.0
                    trades.append({"day": d0, "long": is_long, "R": res, "score": score})
                    took = True
                    break
            k += 1
        i = sess_end

    return trades


def run(df: pd.DataFrame, p: ORBParams = None) -> dict:
    p = p or ORBParams()
    return _metrics(simulate(df, p), p)


if __name__ == "__main__":
    import sys, json
    path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Ego\Desktop\trades\data\xauusd_m5_duka.parquet"
    df = pd.read_parquet(path)
    print(f"Loaded {len(df):,} bars  {df['time'].min().date()} -> {df['time'].max().date()}\n")
    print(json.dumps(run(df, ORBParams()), indent=2))
