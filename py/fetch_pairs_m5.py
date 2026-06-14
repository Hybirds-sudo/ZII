"""Pull M5 history for a few liquid pairs (year-by-year, resume-safe) to test
whether the day-trade edges generalise beyond gold."""
import datetime as dt, os
import pandas as pd
import dukascopy_python as d
import dukascopy_python.instruments as I

DATA = r"C:\Users\Ego\Desktop\trades\data"
PAIRS = {
    "silver": I.INSTRUMENT_FX_METALS_XAG_USD,
    "wti":    I.INSTRUMENT_CMD_ENERGY_E_LIGHT,
    "eurusd": I.INSTRUMENT_FX_MAJORS_EUR_USD,
}
START, END = 2016, 2026

for name, inst in PAIRS.items():
    final = os.path.join(DATA, f"m5_{name}.parquet")
    if os.path.exists(final):
        print(f"{name}: done already", flush=True); continue
    frames = []
    for y in range(START, END + 1):
        yf = os.path.join(DATA, f"m5_{name}_{y}.parquet")
        if os.path.exists(yf):
            frames.append(pd.read_parquet(yf)); print(f"{name} {y}: cached", flush=True); continue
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
        print(f"{name}: SAVED {len(full):,}  {full['time'].min().date()}..{full['time'].max().date()}", flush=True)
print("ALL DONE")
