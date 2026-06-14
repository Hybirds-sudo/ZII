"""Pull deep XAUUSD M5 history from Dukascopy (free) -> parquet, UTC timestamps.

Saves each year to its own file immediately (resume-safe: a hang never loses
finished years). Then combines into one parquet. UTC is clean for NY-session
logic: 10:00 New York = 14:00 UTC (EDT) / 15:00 UTC (EST).
"""
import datetime as dt
import os
import pandas as pd
import dukascopy_python
from dukascopy_python.instruments import INSTRUMENT_FX_METALS_XAU_USD

DATA = r"C:\Users\Ego\Desktop\trades\data"
OUT = os.path.join(DATA, "xauusd_m5_duka.parquet")
START_YEAR, END_YEAR = 2010, 2023      # 14 years: bull, bear & ranging gold

for y in range(START_YEAR, END_YEAR + 1):
    yf = os.path.join(DATA, f"duka_{y}.parquet")
    if os.path.exists(yf):
        print(f"{y}: already saved, skip", flush=True)
        continue
    try:
        df = dukascopy_python.fetch(
            INSTRUMENT_FX_METALS_XAU_USD,
            dukascopy_python.INTERVAL_MIN_5,
            dukascopy_python.OFFER_SIDE_BID,
            dt.datetime(y, 1, 1), dt.datetime(y + 1, 1, 1),
        )
        df = df.reset_index().rename(columns={"timestamp": "time"})
        df.to_parquet(yf, index=False)
        print(f"{y}: saved {len(df):,} bars", flush=True)
    except Exception as e:
        print(f"{y}: ERROR {e!r}", flush=True)

# combine
frames = []
for y in range(START_YEAR, END_YEAR + 1):
    yf = os.path.join(DATA, f"duka_{y}.parquet")
    if os.path.exists(yf):
        frames.append(pd.read_parquet(yf))
full = pd.concat(frames).drop_duplicates("time").sort_values("time").reset_index(drop=True)
full.to_parquet(OUT, index=False)
print(f"\nSAVED {len(full):,} bars  {full['time'].min()} -> {full['time'].max()}")
print(f"FILE {OUT}")
