"""Pull indices + crypto M5 (2019-2026, resume-safe) — best day-trade markets."""
import datetime as dt, os
import pandas as pd
import dukascopy_python as d
import dukascopy_python.instruments as I

DATA = r"C:\Users\Ego\Desktop\trades\data"
MARKETS = {
    "sp500":  I.INSTRUMENT_IDX_AMERICA_E_SANDP_500,
    "nas100": I.INSTRUMENT_IDX_AMERICA_E_NQ_100,
    "dow":    I.INSTRUMENT_IDX_AMERICA_E_D_J_IND,
    "dax":    I.INSTRUMENT_IDX_EUROPE_E_DAAX,
    "ftse":   I.INSTRUMENT_IDX_EUROPE_E_FUTSEE_100,
    "nikkei": I.INSTRUMENT_IDX_ASIA_E_N225JAP,
    "btcusd": I.INSTRUMENT_VCCY_BTC_USD,
    "ethusd": I.INSTRUMENT_VCCY_ETH_USD,
}
START, END = 2019, 2026

for name, inst in MARKETS.items():
    final = os.path.join(DATA, f"m5_{name}.parquet")
    if os.path.exists(final):
        print(f"{name}: done already", flush=True); continue
    frames = []
    for y in range(START, END + 1):
        yf = os.path.join(DATA, f"m5_{name}_{y}.parquet")
        if os.path.exists(yf):
            frames.append(pd.read_parquet(yf)); continue
        try:
            a = dt.datetime(y, 1, 1); b = dt.datetime(y + 1, 1, 1) if y < 2026 else dt.datetime(2026, 6, 1)
            df = d.fetch(inst, d.INTERVAL_MIN_5, d.OFFER_SIDE_BID, a, b)
            df = df.reset_index().rename(columns={"timestamp": "time"})
            df.to_parquet(yf, index=False); frames.append(df)
            print(f"{name} {y}: {len(df):,}", flush=True)
        except Exception as e:
            print(f"{name} {y}: ERROR {e!r}", flush=True)
    if frames:
        full = pd.concat(frames).drop_duplicates("time").sort_values("time").reset_index(drop=True)
        full.to_parquet(final, index=False)
        print(f"{name}: SAVED {len(full):,}", flush=True)
print("ALL DONE")
